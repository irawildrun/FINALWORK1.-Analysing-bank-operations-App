import json
from unittest.mock import patch
import pandas as pd
import pytest
from src import views


# ТЕСТ ПРИВЕТСТВИЯ
@pytest.mark.parametrize(
    "hour, expected",
    [
        (2, "Доброй ночи"),
        (8, "Доброе утро"),
        (14, "Добрый день"),
        (20, "Добрый вечер")
    ]
)
def test_get_greeting(hour, expected):
    with patch("src.views.datetime") as mock_datetime:
        mock_datetime.now.return_value.hour = hour

        result = views.get_greeting()

    assert result == expected


# ТЕСТ ЧТЕНИЯ EXCEL-ФАЙЛА
def test_read_transactions():
    test_data = pd.DataFrame({
        "Сумма платежа": [-100, -200]
    })

    with patch("src.views.pd.read_excel", return_value=test_data):
        result = views.read_transactions()

    assert result.equals(test_data)


# ТЕСТ ФИЛЬТРАЦИИ ОПЕРАЦИЙ
def test_filter_transactions_by_date():
    transactions = pd.DataFrame({
        "Дата операции": [
            "2021-12-01 00:00:00",
            "2021-12-10 12:00:00",
            "2021-11-30 23:59:00",
            "2021-12-20 10:00:00"
        ],
        "Сумма платежа": [-100, -200, -300, -400]
    })

    result = views.filter_transactions_by_date(
        transactions,
        "2021-12-15 12:00:00"
    )

    assert len(result) == 2
    assert result["Сумма платежа"].tolist() == [-100, -200]


# ТЕСТ РАСХОДОВ И КЭШБЭКА ПО КАРТАМ
def test_get_cards_info():
    transactions = pd.DataFrame({
        "Номер карты": ["1234", "1234", "5678", None],
        "Сумма платежа": [-250, -150, -99, -500]
    })

    result = views.get_cards_info(transactions)

    assert result == [
        {
            "last_digits": "1234",
            "total_spent": 400,
            "cashback": 4
        },
        {
            "last_digits": "5678",
            "total_spent": 99,
            "cashback": 0
        }
    ]


# ТЕСТ ПЯТИ САМЫХ КРУПНЫХ ОПЕРАЦИЙ
def test_get_top_transactions():
    transactions = pd.DataFrame({
        "Дата операции": [
            "01.12.2021 10:00:00",
            "02.12.2021 12:00:00",
            "03.12.2021 14:00:00",
            "04.12.2021 16:00:00",
            "05.12.2021 18:00:00",
            "06.12.2021 20:00:00"
        ],
        "Сумма платежа": [100, -500, 200, -300, 400, 50],
        "Категория": [
            "Продукты",
            "Техника",
            "Кафе",
            "Продукты",
            "Одежда",
            "Продукты"
        ],
        "Описание": [
            "Магазин 1",
            "Магазин 2",
            "Кафе",
            "Магазин 3",
            "Магазин 4",
            "Магазин 5"
        ]
    })

    result = views.get_top_transactions(transactions)

    assert len(result) == 5
    assert [item["amount"] for item in result] == [
        500, 400, 300, 200, 100
    ]
    assert result[0]["category"] == "Техника"


# ТЕСТ ЧТЕНИЯ НАСТРОЕК ПОЛЬЗОВАТЕЛЯ
def test_read_user_settings(tmp_path):
    settings_file = tmp_path / "user_settings.json"

    settings_file.write_text(
        json.dumps({
            "user_currencies": ["USD", "EUR"],
            "user_stocks": ["AAPL"]
        }),
        encoding="utf-8"
    )

    with patch("src.views.SETTINGS_FILE", settings_file):
        result = views.read_user_settings()

    assert result["user_currencies"] == ["USD", "EUR"]
    assert result["user_stocks"] == ["AAPL"]


# ТЕСТ КУРСОВ ВАЛЮТ БЕЗ API-КЛЮЧА
def test_get_currency_rates_without_api_key():
    with patch("src.views.os.getenv", return_value=None):
        result = views.get_currency_rates(["RUB", "USD"])

    assert result == [
        {"currency": "RUB", "rate": 1.0}
    ]


# ТЕСТ ПОЛУЧЕНИЯ КУРСОВ ВАЛЮТ
def test_get_currency_rates():
    mock_data = {
        "success": True,
        "rates": {
            "USD": 0.01,
            "EUR": 0.02
        }
    }

    with patch("src.views.requests.get") as mock_get:
        mock_get.return_value.json.return_value = mock_data

        with patch("src.views.os.getenv", return_value="test_key"):
            result = views.get_currency_rates(["RUB", "USD", "EUR"])

    assert result == [
        {"currency": "RUB", "rate": 1.0},
        {"currency": "USD", "rate": 100.0},
        {"currency": "EUR", "rate": 50.0}
    ]


# ТЕСТ ПОЛУЧЕНИЯ СТОИМОСТИ АКЦИЙ
def test_get_stock_prices():
    mock_data = {
        "Global Quote": {
            "05. price": "150.50"
        }
    }

    with patch("src.views.requests.get") as mock_get:
        mock_get.return_value.json.return_value = mock_data

        with patch("src.views.os.getenv", return_value="test_key"):
            result = views.get_stock_prices(["AAPL"])

    assert result == [
        {"stock": "AAPL", "price": 150.50}
    ]


# ТЕСТ ГЛАВНОЙ СТРАНИЦЫ для проверки формирования json
def test_main_page():
    transactions = pd.DataFrame({
        "Сумма платежа": [-100]
    })

    with patch("src.views.read_transactions", return_value=transactions), \
         patch("src.views.read_user_settings", return_value={
             "user_currencies": ["USD"],
             "user_stocks": ["AAPL"]
         }), \
         patch("src.views.filter_transactions_by_date", return_value=transactions), \
         patch("src.views.get_cards_info", return_value=[
             {"last_digits": "1234", "total_spent": 100, "cashback": 1}
         ]), \
         patch("src.views.get_top_transactions", return_value=[]), \
         patch("src.views.get_currency_rates", return_value=[
             {"currency": "USD", "rate": 100.0}
         ]), \
         patch("src.views.get_stock_prices", return_value=[
             {"stock": "AAPL", "price": 150.5}
         ]), \
         patch("src.views.get_greeting", return_value="Добрый день"):

        result = views.main_page("2021-12-31 12:00:00")

    data = json.loads(result)

    assert data["greeting"] == "Добрый день"
    assert len(data["cards"]) == 1
    assert data["currency_rates"][0]["currency"] == "USD"
    assert data["stock_prices"][0]["stock"] == "AAPL"
