"""Tests: Statistik – Zeitraum, Monats-Schlüssel und Monatsübersicht."""

from datetime import date

from wishlist.logic import balance_by_month, month_overview
from wishlist.models import Saving


def make():
    return [
        Saving(date(2025, 11, 3), 100.0, "Start"),
        Saving(date(2026, 1, 10), 50.0, "Taschengeld"),
        Saving(date(2026, 1, 20), -30.0, "Kino", category="Ausgang"),
        Saving(date(2026, 2, 5), -12.0, "Essen", category="Essen"),
        Saving(date(2026, 2, 6), -40.0, "Kleider", category="Kleider"),
        Saving(date(2026, 2, 7), -20.0, "lent"),         # an jemanden verliehen
    ]


def test_all_months_from_first_to_last():
    result = balance_by_month(make(), None)
    assert [row["key"] for row in result] == ["2025-11", "2025-12", "2026-01", "2026-02"]
    assert result[1]["income"] == 0 and result[1]["balance"] == 100.0     # leerer Monat zählt mit
    assert [row["year"] for row in result] == [2025, 2025, 2026, 2026]


def test_count_limits_months():
    assert len(balance_by_month(make(), 12)) == 12
    assert balance_by_month(make(), 2)[-1]["key"] == "2026-02"
    assert balance_by_month([], None) == []


def test_month_overview_for_one_month():
    overview = month_overview(make(), "2026-02")
    assert overview["name"] == "Februar 2026"
    assert overview["income"] == 0 and overview["expense"] == -72.0
    assert overview["saved"] == -72.0
    assert overview["top"] == ("Kleider", 40.0)          # Verliehenes zählt nicht als Ausgabe-Kategorie
    assert overview["previous"] == {"name": "Januar 2026", "expense": -30.0}
    assert overview["count"] == 3


def test_month_overview_whole_time():
    overview = month_overview(make(), "")
    assert overview["name"] == "Gesamte Zeit"
    assert overview["income"] == 150.0 and overview["saved"] == 48.0
    assert overview["months"] == 4
    assert overview["previous"] is None


def test_month_overview_without_previous_month():
    overview = month_overview(make(), "2026-01")
    assert overview["previous"] is None                  # Dezember 2025 hatte keine Einträge
    assert month_overview([], "2026-01")["top"] is None
