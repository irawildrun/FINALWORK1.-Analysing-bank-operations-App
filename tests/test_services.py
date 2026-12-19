import json
import pandas as pd
import pytest
from src import services

# Проверяем расчет кешбэка по категориям
def test_profitable_cashback_categories():
    data = pd.DataFrame({
        "Дата операции": [
            "01.03.2021",
            "15.03.2021",
            "20.03.2021",
            "01.04.2021"
        ],
        "Категория": [
            "Супермаркеты",
            "Супермаркеты",
            "Кафе",
            "Кафе"
        ],
        "Кэшбэк": [10, 15.5, 20, 100]
    })

    result = services.profitable_cashback_categories(data, 2021, 3)

    assert json.loads(result) == {
        "Супермаркеты": 25.5,
        "Кафе": 20.0
    }


# Проверяем неправильный месяц при расчете кешбэка
def test_profitable_cashback_categories_invalid_month():
    data = pd.DataFrame({
        "Дата операции": ["01.03.2021"],
        "Категория": ["Кафе"],
        "Кэшбэк": [10]
    })

    with pytest.raises(ValueError, match="Месяц должен быть от 1 до 12"):
        services.profitable_cashback_categories(data, 2021, 13)


# Проверяем расчет инвесткопилки
def test_investment_bank():
    transactions = [
        {"Дата операции": "2021-03-01", "Сумма операции": -125},
        {"Дата операции": "2021-03-05", "Сумма операции": -250},
        {"Дата операции": "2021-03-10", "Сумма операции": 1000},
        {"Дата операции": "2021-04-01", "Сумма операции": -130}
    ]

    result = services.investment_bank("2021-03", transactions, 50)

    assert result == 25


# Проверяем неправильный лимит инвесткопилки
def test_investment_bank_invalid_limit():
    with pytest.raises(ValueError, match="Лимит должен быть 10, 50 или 100"):
        services.investment_bank("2021-03", [], 20)


# Проверяем простой поиск по описанию и категории
def test_simple_search():
    transactions = [
        {"Описание": "Покупка продуктов", "Категория": "Супермаркеты"},
        {"Описание": "Оплата кофе", "Категория": "Кафе"},
        {"Описание": "Покупка одежды", "Категория": "Одежда"}
    ]

    result = services.simple_search("кофе", transactions)

    assert json.loads(result) == [transactions[1]]


# Проверяем поиск телефонных номеров
def test_search_phone_numbers():
    transactions = [
        {"Описание": "Перевод по номеру +7 999 123-45-67"},
        {"Описание": "Покупка продуктов"},
        {"Описание": "Перевод по номеру 8 999 123 45 67"}
    ]

    result = services.search_phone_numbers(transactions)

    assert json.loads(result) == [
        transactions[0],
        transactions[2]
    ]


# Проверяем поиск переводов физическим лицам
def test_search_person_transfers():
    transactions = [
        {"Категория": "Переводы", "Описание": "Перевод Иван Иванов И."},
        {"Категория": "Переводы", "Описание": "Перевод Мария П."},
        {"Категория": "Супермаркеты", "Описание": "Покупка Иван И."}
    ]

    result = services.search_person_transfers(transactions)

    assert json.loads(result) == [
        transactions[0],
        transactions[1]
    ]
