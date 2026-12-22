import json
import logging
from datetime import datetime
from bisect import bisect_right
from pathlib import Path
import pandas as pd
import os
import requests
from dotenv import load_dotenv


load_dotenv()

# настраиваем логирование
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# читаем Excel-файл с данными
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = BASE_DIR / "data" / "operations.xls"


# ПРИВЕТСТВУЕМ ПОЛЬЗОВАТЕЛЯ
def get_greeting():
    """Возвращает приветствие в зависимости от текущего времени"""
    current_hour = datetime.now().hour

    time_boundaries = [5, 12, 18]
    greetings = [
        "Доброй ночи",
        "Доброе утро",
        "Добрый день",
        "Добрый вечер"
    ]

    return greetings[bisect_right(time_boundaries, current_hour)]


# ЧИТАЕМ Excel-файл
def read_transactions():
    """Читает операции из Excel-файла"""
    try:
        transactions = pd.read_excel(DATA_FILE, engine="calamine")
        logging.info("Файл с транзакциями успешно прочитан")
        return transactions

    except FileNotFoundError:
        logging.error("Файл с транзакциями не найден")
        return pd.DataFrame()

    except Exception as error:
        logging.error(f"Ошибка при чтении Excel-файла: {error}")
        return pd.DataFrame()


# ФИЛЬТРУЕМ ОПЕРАЦИИ
def filter_transactions_by_date(transactions, date_time):
    """Отбирает операции с начала месяца по указанную дату"""

    end_date = datetime.strptime(date_time, "%Y-%m-%d %H:%M:%S")

    start_date = end_date.replace(
        day=1,
        hour=0,
        minute=0,
        second=0
    )

    transactions = transactions.copy()

    # обрабатываем ошибку, если дата и время операции отсутствует, - заменяем на NaT (Not a Time) (errors="coerce")
    # пробуем также европейский формат дат, стандартный ДД.ММ.ГГГГ
    dates = transactions["Дата операции"]

    transactions["Дата операции"] = pd.to_datetime(
        dates,
        format="ISO8601",
        errors="coerce"
    )

    missing_dates = transactions["Дата операции"].isna()

    transactions.loc[missing_dates, "Дата операции"] = pd.to_datetime(
        dates[missing_dates],
        dayfirst=True,
        errors="coerce"
    )

    filtered_transactions = transactions[
        (transactions["Дата операции"] >= start_date)
        & (transactions["Дата операции"] <= end_date)
    ].copy()

    return filtered_transactions


# ФОРМИРУЕМ РАСХОДЫ И КЭШБЭК
def get_cards_info(transactions):
    """Возвращает расходы и кэшбэк по каждой карте"""

    # убираем карты без номера (не будем учитывать транзакции по таким картам)
    expenses = transactions[
        (transactions["Сумма платежа"] < 0)
        & (transactions["Номер карты"].notna())
        ].copy()

    cards = expenses.groupby("Номер карты").agg(
        total_spent=("Сумма платежа", lambda values: abs(values.sum()))
    )

    result = []

    for card_number, row in cards.iterrows():
        total_spent = round(row["total_spent"], 2)

        result.append({
            "last_digits": str(card_number)[-4:],
            "total_spent": total_spent,
            "cashback": int(total_spent // 100)
        })

    return result


# ВЫВОДИМ ИНФО О КРУПНЫХ ОПЕРАЦИЯХ
def get_top_transactions(transactions):
    """Возвращает пять самых крупных транзакций"""

    top_transactions = transactions.copy()

    # Преобразуем даты в формат datetime
    top_transactions["Дата операции"] = pd.to_datetime(
        top_transactions["Дата операции"],
        dayfirst=True,
        errors="coerce"
    )

    # переводим значение в столбце "Сумма платежа" в число
    top_transactions["Сумма платежа"] = pd.to_numeric(
        top_transactions["Сумма платежа"],
        # если встретилось значение, которое невозможно преобразовать в число, заменим его на NaN
        # (отсутствующее или не корректное число)
        errors="coerce"
    )

    # удаляем строки с NaN в колонке "Сумма платежа"
    top_transactions = top_transactions.dropna(
        subset=["Дата операции", "Сумма платежа"]
    )

    # Получаем абсолютные значения сумм
    top_transactions["Сумма по модулю"] = (
        top_transactions["Сумма платежа"].abs()
    )

    # получаем несколько наибольших значений (n=5)
    top_transactions = top_transactions.nlargest(5, "Сумма по модулю")

    result = []

    # индекс транзакции нам не важен, поэтому _
    for _, transaction in top_transactions.iterrows():
        result.append({
            "date": transaction["Дата операции"].strftime("%Y-%m-%d"),
            "amount": round(abs(transaction["Сумма платежа"]), 2),
            "category": transaction["Категория"],
            "description": transaction["Описание"]
        })

    return result


SETTINGS_FILE = BASE_DIR / "user_settings.json"


# ЧИТАЕМ НАСТРОЙКИ ПОЛЬЗОВАТЕЛЯ
def read_user_settings() -> dict:
    """Читает настройки пользователя"""
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as file:
            return json.load(file)

    except (FileNotFoundError, json.JSONDecodeError) as error:
        logging.error(f"Ошибка чтения настроек: {error}")
        return {}


# ПОЛУЧАЕМ КУРСЫ ВАЛЮТ И СТОИМОСТЬ АКЦИЙ
def get_currency_rates(currencies):
    """Получает курсы валют относительно российского рубля"""

    base_currency = "EUR"
    result = []

    # Если рубль запрошен, добавляем его самостоятельно
    if "RUB" in currencies:
        result.append({
            "currency": "RUB",
            "rate": 1.0
        })

    # Исключаем EUR и RUB из списка запрашиваемых валют
    target_currencies = [
        currency for currency in currencies
        if currency not in [base_currency, "RUB"]
    ]

    # Проверяем наличие API-ключа
    api_key = os.getenv("API_KEY_EXCHRATE")

    if not api_key:
        logging.error("Не найден API-ключ API_KEY_EXCHRATE")
        return result

    url = "https://api.apilayer.com/exchangerates_data/latest"

    headers = {
        "apikey": api_key
    }

    params = {
        "symbols": ",".join(set(target_currencies + ["RUB"]))
    }

    try:
        response = requests.get(
            url,
            headers=headers,
            params=params,
            timeout=10
        )

        response.raise_for_status()

        data = response.json()

        if not data.get("success"):
            logging.error(f"Ошибка API курсов валют: {data}")
            return result

        rates = data.get("rates", {})
        rub_rate = rates.get("RUB")

        if not rub_rate:
            logging.error("API не вернул курс RUB")
            return result

        # Добавляем EUR, если он есть в настройках
        if "EUR" in currencies:
            result.append({
                "currency": "EUR",
                "rate": round(float(rub_rate), 2)
            })

        # Рассчитываем стоимость остальных валют в рублях
        for currency in target_currencies:
            rate = rates.get(currency)

            if rate:
                result.append({
                    "currency": currency,
                    "rate": round(float(rub_rate) / float(rate), 2)
                })

        return result

    except requests.RequestException as error:
        logging.error(f"Ошибка запроса курсов валют: {error}")
        return result

    except (ValueError, TypeError) as error:
        logging.error(f"Ошибка обработки курсов валют: {error}")
        return result


def get_stock_prices(stocks):
    """Получает стоимость акций через Alpha Vantage"""

    api_key = os.getenv("API_KEY_FOREX")

    if not api_key:
        logging.warning("Не указан API-ключ Alpha Vantage")
        return []

    url = "https://www.alphavantage.co/query"
    result = []

    for stock in stocks:
        try:
            response = requests.get(
                url,
                params={
                    "function": "GLOBAL_QUOTE",
                    "symbol": stock,
                    "apikey": api_key
                },
                timeout=10
            )
            response.raise_for_status()

            data = response.json()
            print(f"\nОтвет Alpha Vantage для {stock}:")
            print(data)
            quote = data.get("Global Quote", {})

            if quote:
                result.append({
                    "stock": stock,
                    "price": float(quote["05. price"])
                })
            else:
                logging.warning(
                    f"Не удалось получить котировку для {stock}: {data}"
                )

        except (requests.RequestException, ValueError, KeyError) as error:
            logging.error(f"Ошибка получения акции {stock}: {error}")

    return result



# ГЛАВНАЯ ФУНКЦИЯ, СТРАНИЦА "ГЛАВНАЯ"
def main_page(date_time):
    """Формирует JSON-ответ для главной страницы"""

    try:
        # Проверяем формат входной даты
        datetime.strptime(date_time, "%Y-%m-%d %H:%M:%S")

        # Читаем операции и настройки пользователя
        transactions = read_transactions()
        settings = read_user_settings()

        # Отбираем операции за нужный период
        if not transactions.empty:
            filtered_transactions = filter_transactions_by_date(
                transactions,
                date_time
            )

            cards = get_cards_info(filtered_transactions)
            top_transactions = get_top_transactions(filtered_transactions)

        else:
            cards = []
            top_transactions = []

        # Получаем курсы валют и стоимость акций
        currencies = settings.get("user_currencies", [])
        stocks = settings.get("user_stocks", [])

        currency_rates = get_currency_rates(currencies)
        stock_prices = get_stock_prices(stocks)

        # Формируем ответ
        result = {
            "greeting": get_greeting(),
            "cards": cards,
            "top_transactions": top_transactions,
            "currency_rates": currency_rates,
            "stock_prices": stock_prices
        }

        return json.dumps(result, ensure_ascii=False, indent=4)

    except ValueError:
        logging.error("Неверный формат даты и времени")
        return json.dumps(
            {"error": "Неверный формат даты. Используйте YYYY-MM-DD HH:MM:SS"},
            ensure_ascii=False
        )
