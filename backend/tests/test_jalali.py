from datetime import date

from app.services.jalali import to_jalali


def test_to_jalali_maps_year_boundaries():
    assert to_jalali(date(2026, 3, 21)) == "۱۴۰۵/۰۱/۰۱"
    assert to_jalali(date(2026, 3, 20)) == "۱۴۰۴/۱۲/۲۹"
    assert to_jalali(date(2024, 3, 20)) == "۱۴۰۳/۰۱/۰۱"
    assert to_jalali(date(2026, 4, 1)) == "۱۴۰۵/۰۱/۱۲"


def test_to_jalali_handles_missing_dates():
    assert to_jalali(None) == "—"
