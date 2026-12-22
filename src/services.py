import json
import logging
import pandas as pd
import re

logger = logging.getLogger(__name__)

# ВЫГОДНЫЕ КАТЕГОРИИ ПОВЫШЕННОГО КЕШБЭКА
def profitable_cashback_categories(data, year, month):
    """Считает кешбэк по категориям за указанный месяц и год"""

    # делаем проверку на корректность введенного месяца
    if month < 1 or month > 12:
        raise ValueError("Месяц должен быть от 1 до 12")

    # Преобразуем таблицу в список словарей
    transactions = data.to_dict(orient="records")

    # Проверяем, относится ли операция к нужному месяцу и году
    def check_date(transaction):
        operation_date = pd.to_datetime(
            transaction["Дата операции"],
            dayfirst=True,
            errors="coerce"
        )

        # если есть Дата операции, а месяц и год совпадает с нужным
        return (
            pd.notna(operation_date)
            and operation_date.year == year
            and operation_date.month == month
        )

    # Оставляем только операции за нужный период
    filtered_transactions = filter(check_date, transactions)

    # Считаем кешбэк по категориям
    result = {}

    for transaction in filtered_transactions:
        category = transaction["Категория"]
        # переводим данные в колонке "Кэшбэк" в числа, иначе - NaN
        cashback = pd.to_numeric(transaction["Кэшбэк"], errors="coerce")

        # если не указана категория, заводим сами "Без категории"
        if pd.isna(category):
            category = "Без категории"

        # если кэшбэк есть по категории, суммируем к предыдущей сумме на этот момент
        if pd.notna(cashback):
            result[category] = result.get(category, 0) + cashback

    # Округляем значения
    result = {
        category: round(amount, 2)
        for category, amount in result.items()
    }

    # записываем лог с месяцем в формате двойного числа, например, 03, а не 3 (март)
    logger.info("Выполнен анализ кешбэка за %02d.%d", month, year)

    return json.dumps(result, ensure_ascii=False, indent=4)


# ИНВЕСТКОПИЛКА
def investment_bank(month: str, transactions: list[dict], limit: int) -> float:
    """Рассчитывает сумму отчислений в инвесткопилку за месяц"""

    if limit not in (10, 50, 100):
        raise ValueError("Лимит должен быть 10, 50 или 100")

    total = 0

    for transaction in transactions:
        operation_date = pd.to_datetime(
            transaction["Дата операции"],
            errors="coerce"
        )

        # Пропускаем операции с некорректной датой
        if pd.isna(operation_date):
            continue

        if operation_date.strftime("%Y-%m") == month:
            amount = pd.to_numeric(
                transaction["Сумма операции"],
                errors="coerce"
            )

            # берем только расходы (отрицательные транзакции)
            if pd.notna(amount) and amount < 0:
                amount = abs(amount)

                # Вычисляем остаток от деления на лимит
                remainder = amount % limit

                # Округляем расход вверх до установленного лимита
                if remainder != 0:
                    total += limit - remainder

    logger.info("Рассчитаны отчисления в инвесткопилку за %s", month)

    return round(total, 2)



# ПРОСТОЙ ПОИСК
def simple_search(search: str, transactions: list[dict]) -> str:
    """Ищет транзакции по описанию или категории"""

    result = []

    search = search.lower()

    for transaction in transactions:
        description = str(transaction.get("Описание", "")).lower()
        category = str(transaction.get("Категория", "")).lower()

        if search in description or search in category:
            result.append(transaction)

    logger.info("Выполнен поиск транзакций по запросу: %s", search)

    return json.dumps(result, ensure_ascii=False, indent=4)



# ПОИСК ПО ТЕЛЕФОННЫМ НОМЕРАМ
def search_phone_numbers(transactions: list[dict]) -> str:
    """Находит транзакции, в описании которых есть мобильные номера"""

    result = []

    # Шаблон российского мобильного номера
    pattern = (
        r"(?<!\d)(?:\+7|7|8)[\s-]*"
        r"\(?9\d{2}\)?[\s-]*"
        r"\d{3}[\s-]*\d{2}[\s-]*\d{2}(?!\d)"
    )

    for transaction in transactions:
        description = str(transaction.get("Описание", ""))

        if re.search(pattern, description):
            result.append(transaction)

    logger.info("Выполнен поиск транзакций с телефонными номерами")

    return json.dumps(result, ensure_ascii=False, indent=4)



# ПОИСК ПО ПЕРЕВОДАМ ФИЗ. ЛИЦАМ
def search_person_transfers(transactions: list[dict]) -> str:
    """Находит переводы физическим лицам"""

    result = []

    # Шаблон: Имя и первая буква фамилии с точкой
    pattern = r"\b[А-ЯЁ][а-яё]+\s+[А-ЯЁ]\."

    for transaction in transactions:
        category = transaction.get("Категория", "")
        description = str(transaction.get("Описание", ""))

        if category == "Переводы" and re.search(pattern, description):
            result.append(transaction)

    logger.info("Выполнен поиск переводов физическим лицам")

    return json.dumps(result, ensure_ascii=False, indent=4)
