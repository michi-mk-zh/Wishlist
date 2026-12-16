"""Tests für Kategorien, Abos (wiederkehrende Ausgaben) und Budgets."""
from datetime import date

import pytest

from wishlist.logic import (
    add_category,
    add_item,
    add_recurring,
    add_saving,
    all_categories,
    apply_recurring,
    budget_status,
    category_of,
    daily_allowance,
    edit_item,
    days_left_in_month,
    filter_savings,
    mark_bought,
    pay_part,
    search_items,
    remove_category,
    set_budget,
    set_saving_category,
    spending_by_category,
    subscription_costs,
)
from wishlist.models import Item, Recurring, Saving


def make_month():
    """Dezember: 500 Einnahmen, Ausgaben in drei Kategorien, dazu ein Wunsch-Kauf."""
    return [
        Saving(date(2026, 12, 1), 500.0, "Lohn"),
        Saving(date(2026, 12, 3), -40.0, "Kino", category="Ausgang"),
        Saving(date(2026, 12, 8), -80.0, "Club", category="Ausgang"),
        Saving(date(2026, 12, 9), -25.0, "Salt", category="Handy & Abos"),
        Saving(date(2026, 12, 10), -65.0, "bought", "Handschuhe"),
        Saving(date(2026, 11, 20), -30.0, "Pizza", category="Essen"),
    ]


# ---------- Kategorien ----------

def test_add_saving_with_category():
    savings = [Saving(date(2026, 12, 1), 100.0, "Lohn")]
    add_saving(savings, -20, "Kino", category=" Ausgang ")
    add_saving(savings, 50, "Grosi", category="Geschenk erhalten")   # Einnahmen dürfen auch eine haben
    assert savings[1].category == "Ausgang"
    assert savings[2].category == "Geschenk erhalten"
    assert spending_by_category(savings) == [("Ausgang", 20.0)]     # Diagramm: nur Ausgaben


def test_add_and_remove_own_category():
    categories = ["Essen", "Ausgang"]
    add_category(categories, " Töff-Benzin ")
    assert categories[-1] == "Töff-Benzin"
    with pytest.raises(ValueError):
        add_category(categories, "essen")          # gibt es schon (Gross/klein egal)
    with pytest.raises(ValueError):
        add_category(categories, "  ")
    remove_category(categories, "Essen")
    assert categories == ["Ausgang", "Töff-Benzin"]


def test_set_saving_category_afterwards():
    savings = make_month()
    set_saving_category(savings, 4, "Töff")        # Handschuhe waren "Wünsche"
    assert category_of(savings[4]) == "Töff"
    with pytest.raises(ValueError):
        set_saving_category(savings, 99, "Töff")


def test_category_of_wish_purchases_and_missing():
    assert category_of(Saving(date(2026, 12, 1), -65.0, "bought", "Helm")) == "Wünsche"
    assert category_of(Saving(date(2026, 12, 1), -90.0, "paid", "Fahrlektionen")) == "Wünsche"
    assert category_of(Saving(date(2026, 12, 1), -5.0, "Kiosk")) == "Sonstiges"


def test_spending_by_category_biggest_first():
    result = spending_by_category(make_month(), "2026-12")
    assert result == [("Ausgang", 120.0), ("Wünsche", 65.0), ("Handy & Abos", 25.0)]
    assert ("Essen", 30.0) in spending_by_category(make_month())     # ohne Monat: alles


def test_filter_savings_by_category():
    assert [i for i, s in filter_savings(make_month(), category="Ausgang")] == [1, 2]


def test_all_categories_adds_own_ones():
    savings = [Saving(date(2026, 12, 1), -10.0, "Zoo", category="Tiere")]
    names = all_categories(savings, {"Sport": 50})
    assert names[0] == "Essen"
    assert "Tiere" in names and "Sport" in names


# ---------- Abos ----------

def test_recurring_expense_is_applied_with_category():
    recurring = []
    add_recurring(recurring, -25, "Salt", "month", start=date(2026, 11, 9), category="Handy & Abos")
    savings = []
    apply_recurring(recurring, savings, today=date(2026, 12, 9))
    assert savings[0].amount == -25
    assert savings[0].category == "Handy & Abos"
    assert savings[0].auto is True


def test_subscription_costs_month_and_year():
    recurring = [
        Recurring(1, -25.0, "Salt", "month", date(2027, 1, 9)),
        Recurring(2, -3.0, "Zeitung", "week", date(2026, 12, 20)),
        Recurring(3, 20.0, "Taschengeld", "week", date(2026, 12, 20)),   # Einnahme zählt nicht
    ]
    monthly, yearly = subscription_costs(recurring)
    assert yearly == 25 * 12 + 3 * 52          # 456
    assert monthly == 38.0


# ---------- Budget ----------

def test_set_budget_and_remove_with_zero():
    budgets = {}
    set_budget(budgets, "Ausgang", "150")
    assert budgets == {"Ausgang": 150}
    set_budget(budgets, "Ausgang", "0")
    assert budgets == {}
    with pytest.raises(ValueError):
        set_budget(budgets, "Ausgang", "-5")


def test_days_left_in_month_counts_today():
    assert days_left_in_month(date(2026, 12, 16)) == 16
    assert days_left_in_month(date(2027, 2, 28)) == 1


def test_budget_status_ok_warn_over():
    budgets = {"Ausgang": 150, "Handy & Abos": 25, "Essen": 100}
    status = {row["category"]: row for row in budget_status(make_month(), budgets, date(2026, 12, 16))}
    assert status["Ausgang"]["left"] == 30 and status["Ausgang"]["state"] == "warn"    # 80 %
    assert status["Handy & Abos"]["state"] == "warn"                                  # genau 100 %
    assert status["Essen"]["spent"] == 0 and status["Essen"]["state"] == "ok"         # Pizza war im November
    budgets["Handy & Abos"] = 20
    status = {row["category"]: row for row in budget_status(make_month(), budgets, date(2026, 12, 16))}
    assert status["Handy & Abos"]["state"] == "over"


def test_daily_allowance():
    budgets = {"Ausgang": 150, "Essen": 100}
    # übrig: Ausgang 30 + Essen 100 = 130, am 16.12. noch 16 Tage
    assert daily_allowance(make_month(), budgets, date(2026, 12, 16)) == round(130 / 16, 2)


# ---------- Kategorie bei Wünschen ----------

def test_wish_category_goes_into_ledger_when_buying_and_paying():
    items = []
    add_item(items, "Ninja", 5000, 1, category=" Töff ", estimated=True)
    add_item(items, "Helm", 450, 2, category="Töff")
    savings = [Saving(date(2026, 12, 1), 6000.0, "Lohn")]
    pay_part(items, savings, 1, 1000, "Anzahlung")
    mark_bought(items, savings, 2)
    assert items[0].category == "Töff"
    assert [category_of(s) for s in savings[1:]] == ["Töff", "Töff"]
    assert spending_by_category(savings) == [("Töff", 1450.0)]


def test_wish_without_category_is_still_wuensche():
    items = [Item(id=1, name="Bike", price=100.0, priority=1, bought=False)]
    savings = [Saving(date(2026, 12, 1), 200.0, "Lohn")]
    mark_bought(items, savings, 1)
    assert category_of(savings[-1]) == "Wünsche"


def test_edit_item_category_and_search():
    items = [Item(id=1, name="Ninja", price=5000.0, priority=1, bought=False)]
    edit_item(items, 1, "Ninja", 5000, 1, category="Töff")
    assert items[0].category == "Töff"
    assert search_items(items, "töff") == items
