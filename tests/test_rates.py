from decimal import Decimal

import pytest

from app.rates import RateBook


def test_default_ranges_have_no_gap(tmp_path):
    book = RateBook(tmp_path / "rates.json")
    assert book.calculate(100).range_key == "100_999"
    assert book.calculate(999).range_key == "100_999"
    assert book.calculate(1000).range_key == "1000_4999"
    assert book.calculate(4999).range_key == "1000_4999"
    assert book.calculate(5000).range_key == "5000_9999"
    assert book.calculate(30000).range_key == "30000_49999"
    assert book.calculate(50000).range_key == "50000_plus"


def test_formula_calculation_applies_hidden_adjustment(tmp_path):
    book = RateBook(tmp_path / "rates.json")
    result = book.calculate(5000)
    assert result.net_amount == Decimal("4995")
    assert result.course == Decimal("101.64")
    assert result.total == Decimal("507688.52")


def test_manual_course_and_markup_are_persisted(tmp_path):
    path = tmp_path / "rates.json"
    book = RateBook(path)
    book.update_range("100_999", manual_course="100", markup="2")
    book.set_mode("manual")

    restored = RateBook(path)
    result = restored.calculate(100)
    assert result.mode == "manual"
    assert result.course == Decimal("102.00")
    assert result.total == Decimal("9690.00")


def test_invalid_configuration_is_rejected(tmp_path):
    book = RateBook(tmp_path / "rates.json")
    with pytest.raises(ValueError, match="����� ���"):
        book.update_range("100_999", coefficient="0")
    with pytest.raises(ValueError, match="��������� ��������"):
        book.update_range("missing", coefficient="1")


