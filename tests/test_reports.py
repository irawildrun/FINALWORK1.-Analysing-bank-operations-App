import pandas as pd
import pytest
from unittest.mock import patch
from src import reports


@pytest.fixture
def transactions():
    """Тестовые транзакции для проверки отчетов"""
    return pd.DataFrame({
        "Дата операции": [
            "31.12.2021 16:44:00",
            "30.12.2021 12:00:00",
            "31.12.2021 10:00:00",
            "29.09.2021 10:00:00",
            "31.12.2021 09:00:00"
        ],
        "Категория": [
            "Супермаркеты",
            "Супермаркеты",
            "Рестораны",
            "Супермаркеты",
            "Супермаркеты"
        ],
        "Сумма платежа": [
            -100,
            -200,
            -300,
            -400,
            500
        ]
    })


# ТЕСТЫ ТРАТ ПО КАТЕГОРИИ

def test_spending_by_category(transactions, tmp_path):
    with patch("src.reports.REPORTS_DIR", tmp_path):
        result = reports.spending_by_category(
            transactions,
            category="Супермаркеты",
            date="2021-12-31"
        )

    assert len(result) == 2
    assert all(result["Категория"] == "Супермаркеты")
    assert all(result["Сумма платежа"] < 0)

    # Проверяем запись отчета в файл
    assert (tmp_path / "report.txt").exists()


def test_spending_by_category_empty(transactions, tmp_path):
    with patch("src.reports.REPORTS_DIR", tmp_path):
        result = reports.spending_by_category(
            transactions,
            category="Аптеки",
            date="2021-12-31"
        )

    assert result.empty


# ТЕСТЫ ТРАТ ПО ДНЯМ НЕДЕЛИ

def test_spending_by_weekday(transactions, tmp_path):
    with patch("src.reports.REPORTS_DIR", tmp_path):
        result = reports.spending_by_weekday(
            transactions,
            date="2021-12-31"
        )

    weekdays = [
        "Понедельник",
        "Вторник",
        "Среда",
        "Четверг",
        "Пятница",
        "Суббота",
        "Воскресенье"
    ]

    assert len(result) == 7
    assert list(result["День недели"]) == weekdays

    # 30 декабря 2021 года — четверг
    assert result.loc[3, "Средние траты"] > 0

    # 31 декабря 2021 года — пятница
    assert result.loc[4, "Средние траты"] > 0

    # Проверяем запись отчета в файл
    assert (tmp_path / "spending_by_weekday.json").exists()


# ТЕСТЫ ТРАТ В РАБОЧИЙ И ВЫХОДНОЙ ДНИ

def test_spending_by_workday(transactions, tmp_path):
    with patch("src.reports.REPORTS_DIR", tmp_path):
        result = reports.spending_by_workday(
            transactions,
            date="2021-12-31"
        )

    assert len(result) == 2
    assert list(result["Тип дня"]) == [
        "Рабочий день",
        "Выходной день"
    ]

    # В тестовых данных есть расходы в рабочие дни
    assert result.loc[0, "Средние траты"] > 0

    # В выходные расходов нет
    assert result.loc[1, "Средние траты"] == 0

    # Проверяем запись отчета в файл
    assert (tmp_path / "spending_by_workday.json").exists()
