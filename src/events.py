from datetime import datetime, timedelta
import pandas as pd
from src.views import read_transactions, read_user_settings
from src.views import get_currency_rates, get_stock_prices
import json
import logging


# ФИЛЬТРУЕМ ОПЕРАЦИИ ПО ПЕРИОДУ
def filter_transactions_by_period(transactions, date_time, period = "M"):
    """Отбирает операции за указанный период"""

    end_date = datetime.strptime(date_time, "%Y-%m-%d %H:%M:%S")

    # Определяем начало периода
    if period == "W":
        # 1ый день недели (понедельник), на которую приходится дата,
        # если понедельник - вернет 0, воскресенье - 6
        start_date = (end_date - timedelta(days=end_date.weekday())).replace(
            hour=0,
            minute=0,
            second=0
        )

    elif period == "M":
        # 1ый день месяца, на которую приходится дата
        start_date = end_date.replace(
            day=1,
            hour=0,
            minute=0,
            second=0
        )

    elif period == "Y":
        # 1ый день года (1 января), на который приходится дата
        start_date = end_date.replace(
            month=1,
            day=1,
            hour=0,
            minute=0,
            second=0
        )

    elif period == "ALL":
        start_date = None

    else:
        raise ValueError("Период должен быть W, M, Y или ALL")

    transactions = transactions.copy()

    # обрабатываем ошибку, если дата и время операции отсутствует, - заменяем на NaT (Not a Time) (errors="coerce")
    transactions["Дата операции"] = pd.to_datetime(
        transactions["Дата операции"],
        # явно указываем, что в формате фаты сначала идет день, а потом месяц
        dayfirst=True,
        errors="coerce"
    )

    # Отбираем операции до указанной даты
    filtered_transactions = transactions[
        transactions["Дата операции"] <= end_date
    ]

    # Если период не ALL, добавляем нижнюю границу
    if start_date is not None:
        filtered_transactions = filtered_transactions[
            filtered_transactions["Дата операции"] >= start_date
        ]

    return filtered_transactions.copy()


# ФОРМИРУЕМ РАСХОДЫ
def get_expenses(transactions):
    """Формирует информацию о расходах по категориям"""

    # Оставляем только расходные операции (операции со знаком "-", т.е.<0)
    expenses = transactions[transactions["Сумма платежа"] < 0].copy()

    # Переводим отрицательные суммы в положительные
    expenses["Сумма платежа"] = expenses["Сумма платежа"].abs()

    # Если категория не указана, записываем "Без категории"
    expenses["Категория"] = expenses["Категория"].fillna("Без категории")

    # Общая сумма расходов
    total_amount = round(expenses["Сумма платежа"].sum())

    # Отдельно получаем наличные и переводы, isin - внутри категорий "Наличные" и "Переводы",
    # группируем в одну категорию и сортируем по убыванию
    transfers_and_cash = expenses[expenses["Категория"].isin(["Наличные", "Переводы"])]

    transfers_and_cash = (
        transfers_and_cash.groupby("Категория")["Сумма платежа"]
        .sum()
        .sort_values(ascending=False)
    )

    transfers_and_cash_result = [
        {
            "category": category,
            "amount": round(amount)
        }
        for category, amount in transfers_and_cash.items()
    ]

    # Исключаем наличные и переводы из основных категорий, используем тильду "~" в pandas (все, кроме ~указанных)
    main_expenses = expenses[~expenses["Категория"].isin(["Наличные", "Переводы"])]

    # Считаем расходы по категориям и сортируем по убыванию
    categories = (
        main_expenses.groupby("Категория")["Сумма платежа"]
        .sum()
        .sort_values(ascending=False)
    )

    # Выбираем 7 категорий с наибольшими расходами, т.е. верхних 7 (по заданию)
    top_categories = categories.head(7)

    main_result = [
        {
            "category": category,
            "amount": round(amount)
        }
        for category, amount in top_categories.items()
    ]

    # Остальные категории объединяем в "Остальное", что ниже 7 категорий, т.е. от 8ой и ниже
    other_amount = categories.iloc[7:].sum()

    if other_amount > 0:
        main_result.append({
            "category": "Остальное",
            "amount": round(other_amount)
        })

    return {
        "total_amount": total_amount,
        "main": main_result,
        "transfers_and_cash": transfers_and_cash_result
    }



# ФОРМИРУЕМ ПОСТУПЛЕНИЯ
def get_income(transactions):
    """Формирует информацию о поступлениях по категориям"""

    # Оставляем только операции с положительной суммой (>0)
    income = transactions[transactions["Сумма платежа"] > 0].copy()

    # заполняем категорию, если не указана
    income["Категория"] = income["Категория"].fillna("Без категории")

    # Общая сумма поступлений
    total_amount = round(income["Сумма платежа"].sum())

    # Группируем поступления по категориям
    categories = (
        income.groupby("Категория")["Сумма платежа"]
        .sum()
        .sort_values(ascending=False)
    )

    main_result = [
        {
            "category": category,
            "amount": round(amount)
        }
        for category, amount in categories.items()
    ]

    return {
        "total_amount": total_amount,
        "main": main_result
    }


# ГЛАВНАЯ ФУНКЦИЯ, СТРАНИЦА "СОБЫТИЯ"
def events_page(date_time, period = "M"):
    """Формирует JSON-ответ для страницы События"""

    try:
        # Проверяем формат даты
        datetime.strptime(date_time, "%Y-%m-%d %H:%M:%S")

        # Читаем операции из Excel
        transactions = read_transactions()

        # Отбираем операции за нужный период, по-умолчанию - с начала месяца ("M")
        filtered_transactions = filter_transactions_by_period(transactions, date_time, period)

        # Формируем расходы и поступления
        expenses = get_expenses(filtered_transactions)
        income = get_income(filtered_transactions)

        # Читаем настройки пользователя
        settings = read_user_settings()

        # Получаем курсы валют и стоимость акций
        currency_rates = get_currency_rates(settings.get("user_currencies", []))

        stock_prices = get_stock_prices(settings.get("user_stocks", []))

        # Формируем JSON-ответ
        result = {
            "expenses": expenses,
            "income": income,
            "currency_rates": currency_rates,
            "stock_prices": stock_prices
        }

        return json.dumps(result, ensure_ascii=False, indent=4)

    except ValueError as error:
        logging.error(f"Ошибка при формировании страницы События: {error}")

        return json.dumps(
            {"error": str(error)},
            ensure_ascii=False
        )
