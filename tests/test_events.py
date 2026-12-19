import json
from unittest.mock import patch
import pandas as pd
import pytest
from src import events

# Проверяем фильтрацию операций по разным периодам
@pytest.mark.parametrize(
    "period, expected_amounts",
    [
        ("W", [-300, -400]),
        ("M", [-300, -400]),
        ("Y", [-200, -300, -400]),
        ("ALL", [-100, -200, -300, -400])
    ]
)
def test_filter_transactions_by_period(period, expected_amounts):
    transactions = pd.DataFrame({
        "Дата операции": [
            "31.12.2020 10:00:00",
            "01.01.2021 10:00:00",
            "13.12.2021 10:00:00",
            "15.12.2021 10:00:00",
            "16.12.2021 10:00:00"
        ],
        "Сумма платежа": [-100, -200, -300, -400, -500]
    })

    result = events.filter_transactions_by_period(
        transactions,
        "2021-12-15 12:00:00",
        period
    )

    assert result["Сумма платежа"].tolist() == expected_amounts


# Проверяем обработку неправильного периода
def test_filter_transactions_by_period_invalid():
    transactions = pd.DataFrame({
        "Дата операции": ["15.12.2021 10:00:00"],
        "Сумма платежа": [-100]
    })

    with pytest.raises(ValueError, match="Период должен быть W, M, Y или ALL"):
        events.filter_transactions_by_period(
            transactions,
            "2021-12-15 12:00:00",
            "D"
        )


# Проверяем формирование расходов
def test_get_expenses():
    transactions = pd.DataFrame({
        "Сумма платежа": [
            -800, -700, -600, -500, -400,
            -300, -200, -100, -300, -200, 1000
        ],
        "Категория": [
            "Категория 1", "Категория 2", "Категория 3",
            "Категория 4", "Категория 5", "Категория 6",
            "Категория 7", "Категория 8", "Наличные",
            "Переводы", "Зарплата"
        ]
    })

    result = events.get_expenses(transactions)

    assert result["total_amount"] == 4100

    assert result["main"] == [
        {"category": "Категория 1", "amount": 800},
        {"category": "Категория 2", "amount": 700},
        {"category": "Категория 3", "amount": 600},
        {"category": "Категория 4", "amount": 500},
        {"category": "Категория 5", "amount": 400},
        {"category": "Категория 6", "amount": 300},
        {"category": "Категория 7", "amount": 200},
        {"category": "Остальное", "amount": 100}
    ]

    assert result["transfers_and_cash"] == [
        {"category": "Наличные", "amount": 300},
        {"category": "Переводы", "amount": 200}
    ]


# Проверяем формирование поступлений
def test_get_income():
    transactions = pd.DataFrame({
        "Сумма платежа": [1000, 500, 200, -300],
        "Категория": ["Зарплата", "Зарплата", None, "Продукты"]
    })

    result = events.get_income(transactions)

    assert result == {
        "total_amount": 1700,
        "main": [
            {"category": "Зарплата", "amount": 1500},
            {"category": "Без категории", "amount": 200}
        ]
    }


# Проверяем главную функцию events_page
def test_events_page():
    transactions = pd.DataFrame({
        "Дата операции": [
            "01.12.2021 10:00:00",
            "10.12.2021 12:00:00",
            "15.12.2021 14:00:00"
        ],
        "Сумма платежа": [-500, 1000, -200],
        "Категория": ["Продукты", "Зарплата", "Кафе"]
    })

    settings = {
        "user_currencies": ["USD"],
        "user_stocks": ["AAPL"]
    }

    with patch("src.events.read_transactions", return_value=transactions):
        with patch("src.events.read_user_settings", return_value=settings):
            with patch(
                "src.events.get_currency_rates",
                return_value=[{"currency": "USD", "rate": 90.0}]
            ):
                with patch(
                    "src.events.get_stock_prices",
                    return_value=[{"stock": "AAPL", "price": 150.0}]
                ):
                    result = events.events_page("2021-12-15 12:00:00")

    data = json.loads(result)

    assert data["expenses"]["total_amount"] == 500
    assert data["income"]["total_amount"] == 1000
    assert data["currency_rates"] == [
        {"currency": "USD", "rate": 90.0}
    ]
    assert data["stock_prices"] == [
        {"stock": "AAPL", "price": 150.0}
    ]
