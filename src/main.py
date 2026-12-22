import json
import logging
from datetime import datetime
from src import views, reports, events, services

# Дата анализа данных
ANALYSIS_DATE = "2021-12-31 23:59:59"
REPORT_DATE = "2021-12-31"


logger = logging.getLogger(__name__)


def print_json(data: str) -> None:
    """Выводит JSON в удобном для чтения формате"""
    try:
        print(json.dumps(json.loads(data), ensure_ascii=False, indent=4))
    except (json.JSONDecodeError, TypeError):
        print(data)


def get_transactions():
    """Загружает транзакции из Excel"""
    return views.read_transactions()


def show_main_page():
    """Выводит главную страницу приложения"""
    date_time = ANALYSIS_DATE
    result = views.main_page(date_time)
    print_json(result)


def show_events_page():
    """Выводит страницу событий"""

    periods = {
        "1": "M",
        "2": "W",
        "3": "Y",
        "4": "ALL"
    }

    while True:
        print("\n========== СТРАНИЦА СОБЫТИЙ ==========")
        print("1. Текущий месяц")
        print("2. Текущая неделя")
        print("3. Текущий год")
        print("4. За всё время")
        print("0. Вернуться в главное меню")

        choice = input("Выберите период: ")

        if choice == "0":
            return

        if choice not in periods:
            print("Некорректный выбор. Попробуйте ещё раз")
            continue

        period = periods[choice]
        events.events_page(ANALYSIS_DATE, period)


def show_reports_menu():
    """Меню формирования отчетов"""

    while True:
        print("\n========== ОТЧЕТЫ ==========")
        print("1. Расходы по категории")
        print("2. Расходы по дням недели")
        print("3. Расходы в рабочие и выходные дни")
        print("0. Вернуться в главное меню")

        choice = input("\nВыберите отчет: ")

        if choice == "0":
            break

        transactions = get_transactions()

        if transactions.empty:
            print("Нет данных для формирования отчета")
            continue

        date = REPORT_DATE

        if choice == "1":
            category = input("Введите категорию расходов: ")

            result = reports.spending_by_category(
                transactions,
                category,
                date
            )

            print(result)

        elif choice == "2":
            result = reports.spending_by_weekday(transactions, date)
            print(result)

        elif choice == "3":
            result = reports.spending_by_workday(transactions, date)
            print(result)

        else:
            print("Некорректный выбор. Попробуйте ещё раз")


def show_services_menu():
    """Меню дополнительных сервисов приложения"""

    while True:
        print("\n========== СЕРВИСЫ ==========")
        print("1. Выгодные категории кешбэка")
        print("2. Инвесткопилка")
        print("3. Поиск транзакций")
        print("4. Поиск телефонных номеров")
        print("5. Переводы физическим лицам")
        print("0. Вернуться в главное меню")

        choice = input("\nВыберите сервис: ")

        if choice == "0":
            break

        if choice not in ["1", "2", "3", "4", "5"]:
            print("Некорректный выбор. Попробуйте ещё раз")
            continue

        data = get_transactions()

        if data.empty:
            print("Нет данных для выполнения сервиса")
            continue

        # Сервисы 1 и 2 работают с месяцем
        if choice in ["1", "2"]:
            month = input("Введите месяц в формате ГГГГ-ММ: ")

            try:
                year, month_number = map(int, month.split("-"))

                if len(month) != 7 or not 1 <= month_number <= 12:
                    raise ValueError

            except ValueError:
                print("Неверный формат месяца. Пример: 2021-12")
                continue

        if choice == "1":
            result = services.profitable_cashback_categories(data, year, month_number)
            print_json(result)

        elif choice == "2":
            try:
                limit = int(input("Введите лимит округления (например, 50): "))

                if limit <= 0:
                    print("Лимит должен быть больше нуля")
                    continue

            except ValueError:
                print("Введите целое число")
                continue

            transactions = data.to_dict(orient="records")

            result = services.investment_bank(
                month,
                transactions,
                limit
            )

            print(f"Сумма для инвесткопилки: {result}")

        elif choice == "3":
            search = input("Введите слово или фразу для поиска: ")

            transactions = data.to_dict(orient="records")

            result = services.simple_search(search, transactions)
            print_json(result)

        elif choice == "4":
            transactions = data.to_dict(orient="records")

            result = services.search_phone_numbers(transactions)
            print_json(result)

        elif choice == "5":
            transactions = data.to_dict(orient="records")

            result = services.search_person_transfers(transactions)
            print_json(result)



def main():
    """Главное меню приложения"""
    while True:
        print("\n========== БАНКОВСКОЕ ПРИЛОЖЕНИЕ ==========")
        print("1. Главная страница")
        print("2. Страница событий")
        print("3. Отчеты")
        print("4. Сервисы")
        print("0. Выход")

        choice = input("\nВыберите пункт меню: ")

        if choice == "1":
            show_main_page()

        elif choice == "2":
            show_events_page()

        elif choice == "3":
            show_reports_menu()

        elif choice == "4":
            show_services_menu()

        elif choice == "0":
            print("Работа приложения завершена")
            break

        else:
            print("Некорректный выбор. Попробуйте ещё раз")



if __name__ == "__main__":
    main()
