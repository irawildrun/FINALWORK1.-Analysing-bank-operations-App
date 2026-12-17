import json
import logging
from functools import wraps
from pathlib import Path
import pandas as pd
from datetime import datetime, timedelta
from typing import Optional

# Путь к папке с проектом
BASE_DIR = Path(__file__).resolve().parent.parent

# Путь к файлу с транзакциями
DATA_FILE = BASE_DIR / "data" / "operations.xls"

# Путь к папке для сохранения отчетов
REPORTS_DIR = BASE_DIR / "reports"

logger = logging.getLogger(__name__)

# УНИВЕРСАЛЬНЫЙ ДЕКОРАТОР ДЛЯ ВСЕХ ФУНКЦИЙ В ОТЧЕТАХ
def report_to_file(func=None, filename="report.txt"):
    """Декоратор для записи результата отчета в файл"""

    def decorator(function):

        @wraps(function)
        def wrapper(*args, **kwargs):
            result = function(*args, **kwargs)

            # Если результат - DataFrame, преобразуем его в JSON
            if isinstance(result, pd.DataFrame):
                report = result.to_json(
                    orient="records",
                    force_ascii=False,
                    indent=4,
                    date_format="iso"
                )
            else:
                report = json.dumps(
                    result,
                    ensure_ascii=False,
                    indent=4,
                    default=str
                )

            # Записываем отчет в файл
            REPORTS_DIR.mkdir(exist_ok=True)

            report_path = REPORTS_DIR / filename
            report_path.write_text(report, encoding="utf-8")

            logger.info("Отчет записан в файл %s", report_path)

            return result

        return wrapper

    # Декоратор без параметра: @report_to_file
    if func is not None:
        return decorator(func)

    # Декоратор с параметром: @report_to_file(filename="...")
    return decorator


# ТРАТЫ ПО КАТЕГОРИИ
@report_to_file
def spending_by_category(transactions: pd.DataFrame, category: str, date: Optional[str] = None) -> pd.DataFrame:
    """Возвращает расходы по категории за последние три месяца"""

    # Если дата не передана, используем сегодняшнюю дату
    if date is None:
        # новая конструкция Timestamp для определения сегодняшней даты в pandas
        # (равно как pd.to_datetime(datetime.today().date()))
        # .normalize() - обнулить время, оно не важно (остается дата с нулевым временем '2026-12-16 00:00:00')
        end_date = pd.Timestamp.today().normalize()
    else:
        end_date = pd.to_datetime(date).normalize()

    # Определяем начало периода - по заданию, три месяца назад, с помощью конструкции DateOffset в pandas
    start_date = end_date - pd.DateOffset(months=3)

    # Создаем копию таблицы
    transactions = transactions.copy()

    # Преобразуем даты в формат datetime, если дата отсутствует, заменяем на NaT (errors="coerce")
    transactions["Дата операции"] = pd.to_datetime(
        transactions["Дата операции"],
        dayfirst=True,
        errors="coerce"
    )

    # Отбираем нужные транзакции (отрицательные суммы и с учетом полного последнего дня из диапазона)
    result = transactions[
        (transactions["Категория"] == category)
        & (transactions["Сумма платежа"] < 0)
        & (transactions["Дата операции"] >= start_date)
        & (transactions["Дата операции"] < end_date + pd.Timedelta(days=1))
    ].copy()

    logger.info("Сформирован отчет по категории %s", category)

    return result



# ТРАТЫ ПО ДНЯМ НЕДЕЛИ
@report_to_file(filename="spending_by_weekday.json")
def spending_by_weekday(transactions: pd.DataFrame, date: Optional[str] = None) -> pd.DataFrame:
    """Возвращает средние траты для каждого дня недели за последние три месяца"""

    # Определяем конечную дату периода
    if date is None:
        end_date = pd.Timestamp.today().normalize()
    else:
        end_date = pd.to_datetime(date).normalize()

    # Определяем начало периода, по заданию тоже 3 месяца
    start_date = end_date - pd.DateOffset(months=3)

    # Создаем копию датафрейма
    transactions = transactions.copy()

    # Преобразуем даты и суммы в нужные типы, иначе NaT и NaN
    transactions["Дата операции"] = pd.to_datetime(
        transactions["Дата операции"], dayfirst=True, errors="coerce"
    ).dt.normalize()

    transactions["Сумма платежа"] = pd.to_numeric(
        transactions["Сумма платежа"], errors="coerce"
    )

    # Оставляем только расходы за выбранный период
    expenses = transactions[
        (transactions["Сумма платежа"] < 0)
        & (transactions["Дата операции"] >= start_date)
        & (transactions["Дата операции"] <= end_date)
    ].copy()

    # Переводим расходы в положительные значения (по модулю .abs())
    expenses["Сумма платежа"] = expenses["Сумма платежа"].abs()

    # Считаем общую сумму расходов за каждый день, группируем по дню недели
    daily_expenses = expenses.groupby("Дата операции")["Сумма платежа"].sum()

    # Т.к. в исходном Excel могут отсутствовать дни, когда не было покупок, а такие дни тоже должны учитываться
    # при расчете среднего, то создаем календарь всех дней периода, timedelta(days=1) - добавляет один день

    calendar = []
    current_date = start_date

    while current_date <= end_date:
        calendar.append(current_date)
        current_date += timedelta(days=1)

    # Добавляем дни без расходов с нулевыми значениями, они заполнятся нулями (fill_value=0)
    daily_expenses = daily_expenses.reindex(calendar, fill_value=0)

    # Считаем средние расходы по дням недели
    # pandas индексирует дни недели от 0 до 6
    average_expenses = (
        daily_expenses.groupby(daily_expenses.index.day_of_week)
        .mean()
        .reindex(range(7), fill_value=0)
    )

    # Формируем итоговый датафрейм с округлением расходов
    weekdays = [
        "Понедельник",
        "Вторник",
        "Среда",
        "Четверг",
        "Пятница",
        "Суббота",
        "Воскресенье"
    ]

    result = pd.DataFrame({
        "День недели": weekdays,
        "Средние траты": average_expenses.round(2).values
    })

    logger.info("Рассчитаны средние траты по дням недели за период с %s по %s",
                start_date.date(), end_date.date())

    return result


# ТРАТЫ В РАБОЧИЙ/ВЫХОДНОЙ ДЕНЬ
@report_to_file(filename="spending_by_workday.json")
def spending_by_workday(
    transactions: pd.DataFrame,
    date: Optional[str] = None
) -> pd.DataFrame:
    """Возвращает средние траты в рабочие и выходные дни за последние три месяца"""

    # Определяем конечную дату периода
    if date is None:
        end_date = pd.Timestamp.today().normalize()
    else:
        end_date = pd.to_datetime(date).normalize()

    # Определяем начало периода
    start_date = end_date - pd.DateOffset(months=3)

    # Создаем копию датафрейма
    transactions = transactions.copy()

    # Преобразуем даты и суммы
    transactions["Дата операции"] = pd.to_datetime(
        transactions["Дата операции"], dayfirst=True, errors="coerce"
    ).dt.normalize()

    transactions["Сумма платежа"] = pd.to_numeric(
        transactions["Сумма платежа"], errors="coerce"
    )

    # Оставляем только расходы за выбранный период
    expenses = transactions[
        (transactions["Сумма платежа"] < 0)
        & (transactions["Дата операции"] >= start_date)
        & (transactions["Дата операции"] <= end_date)
    ].copy()

    # Переводим расходы в положительные значения
    expenses["Сумма платежа"] = expenses["Сумма платежа"].abs()

    # Считаем общие расходы за каждый день
    daily_expenses = expenses.groupby("Дата операции")["Сумма платежа"].sum()

    # Создаем календарь всех дней периода
    calendar = []
    current_date = start_date

    while current_date <= end_date:
        calendar.append(current_date)
        current_date += timedelta(days=1)

    # Добавляем дни без расходов с нулевыми значениями
    daily_expenses = daily_expenses.reindex(calendar, fill_value=0)

    # Разделяем дни на рабочие и выходные, т.к. индексы дней недели от 0 до 6, то day_of_week сравниваем с 5
    workday_expenses = daily_expenses[daily_expenses.index.day_of_week < 5]
    weekend_expenses = daily_expenses[daily_expenses.index.day_of_week >= 5]

    # Считаем средние расходы
    result = pd.DataFrame({
        "Тип дня": ["Рабочий день", "Выходной день"],
        "Средние траты": [
            round(workday_expenses.mean(), 2),
            round(weekend_expenses.mean(), 2)
        ]
    })

    logger.info(
        "Рассчитаны средние траты в рабочие и выходные дни за период с %s по %s",
        start_date.date(), end_date.date()
    )

    return result



if __name__ == "__main__":

    # Читаем данные из Excel-файла
    transactions = pd.read_excel(DATA_FILE, engine="calamine")

    # Проверяем диапазон дат в файле
    transactions["Дата операции"] = pd.to_datetime(
        transactions["Дата операции"],
        dayfirst=True,
        errors="coerce"
    )

    print("Самая ранняя операция:", transactions["Дата операции"].min())
    print("Самая поздняя операция:", transactions["Дата операции"].max())

    # Выводим первые пять строк для проверки
    print(transactions.head())

    # Проверяем названия категорий
    print(transactions["Категория"].unique())

    # Траты по категории
    result = spending_by_category(
        transactions,
        category="Супермаркеты", date="2021-12-31"
    )

    # Траты по дням недели
    result2 = spending_by_weekday(transactions, date="2021-12-31")

    # Траты в рабочий/выходной день
    result3 = spending_by_workday(transactions, date="2021-12-31")

    print("\nТраты по категории:")
    print(result)

    print("\nТраты по дням недели:")
    print(result2)

    print("\nТраты в рабочий/выходной день:")
    print(result3)


