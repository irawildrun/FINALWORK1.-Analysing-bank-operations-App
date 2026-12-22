from unittest.mock import patch
from src import main
import pandas as pd


# тест выхода из главного меню
def test_main_exit(capsys):
    with patch("builtins.input", return_value="0"):
        main.main()

    captured = capsys.readouterr()
    assert "Работа приложения завершена" in captured.out


# тест сценария последовательной навигации по меню
def test_main_menu_navigation():
    with (
        patch("builtins.input", side_effect=["1", "2", "3", "4", "0"]),
        patch("src.main.show_main_page") as mock_main_page,
        patch("src.main.show_events_page") as mock_events_page,
        patch("src.main.show_reports_menu") as mock_reports_menu,
        patch("src.main.show_services_menu") as mock_services_menu,
    ):
        main.main()

    mock_main_page.assert_called_once()
    mock_events_page.assert_called_once()
    mock_reports_menu.assert_called_once()
    mock_services_menu.assert_called_once()


# тест сценария Событий
def test_show_events_page():
    with (
        patch("builtins.input", side_effect=["5", "1", "0"]),
        patch("src.main.events.events_page") as mock_events,
    ):
        main.show_events_page()

    mock_events.assert_called_once_with(main.ANALYSIS_DATE, "M")


# тест работы сценария Отчеты
def test_show_reports_menu_invalid_choice(capsys):
    with patch("builtins.input", side_effect=["9", "0"]):
        main.show_reports_menu()

    captured = capsys.readouterr()
    assert "Некорректный выбор" in captured.out


# выбор Отчетов и проверка получения транзакций и вызова функций
def test_show_reports_menu_spending_by_category():
    transactions = pd.DataFrame({"Сумма платежа": [-100]})

    with (
        patch("builtins.input", side_effect=["1", "Супермаркеты", "0"]),
        patch("src.main.get_transactions", return_value=transactions),
        patch("src.main.reports.spending_by_category", return_value="Результат отчёта") as mock_report,
    ):
        main.show_reports_menu()

    mock_report.assert_called_once_with(
        transactions, "Супермаркеты", main.REPORT_DATE
    )


# тест Простого поиска в меню выбора Сервисов
def test_show_services_menu_simple_search():
    import pandas as pd

    transactions = pd.DataFrame({
        "Описание": ["Покупка в магазине"]
    })

    with (
        patch("builtins.input", side_effect=["3", "магазин", "0"]),
        patch("src.main.get_transactions", return_value=transactions),
        patch(
            "src.main.services.simple_search",
            return_value='{"result": "Найдено"}'
        ) as mock_search,
    ):
        main.show_services_menu()

    mock_search.assert_called_once_with(
        "магазин",
        transactions.to_dict(orient="records")
    )


# проверка правильности передачи времени и вывода результата
def test_show_main_page():
    result = '{"greeting": "Добрый день"}'

    with (
        patch("src.main.views.main_page", return_value=result) as mock_page,
        patch("src.main.print_json") as mock_print,
    ):
        main.show_main_page()

    mock_page.assert_called_once_with(main.ANALYSIS_DATE)
    mock_print.assert_called_once_with(result)
