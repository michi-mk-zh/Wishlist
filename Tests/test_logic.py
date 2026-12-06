"""Tests für wishlist/logic.py.

Starten: im Terminal `pytest` eingeben (oder in PyCharm Rechtsklick auf den Ordner > Run 'pytest').
Jede Funktion, die mit test_ beginnt, ist ein Test.
"""
from datetime import date

import pytest

from wishlist.logic import (
    add_item,
    add_saving,
    balance,
    delete_item,
    mark_bought,
    missing,
    open_total,
    sort_items,
)
from wishlist.models import Item, Saving


# ---------- Testdaten ----------
# Kleine, feste Listen statt der echten CSV-Dateien:

def make_items():
    return [
        Item(id=1, name="Bike", price=250.0, priority=1, bought=False),
        Item(id=2, name="Helmet", price=40.0, priority=2, bought=True),
    ]


def make_savings():
    return [
        Saving(date=date(2026, 10, 5), amount=20.0, source="pocket money"),
        Saving(date=date(2026, 10, 15), amount=-10.0, source="spent"),
    ]


# ---------- Tests ----------

def test_balance_adds_all_amounts():
    assert balance(make_savings()) == 10.0


def test_open_total_ignores_bought_items():
    assert open_total(make_items()) == 250.0


def test_add_item_gets_next_id():
    items = make_items()
    new_id = add_item(items, "Flowers", 12.0, 1)
    assert new_id == 3


def test_add_item_rejects_empty_name():
    with pytest.raises(ValueError):
        add_item(make_items(), "", 12.0, 1)


def test_missing():
    assert missing(make_items(), make_savings()) == 240.0


def test_add_item_first_id_is_1():
    items = []  # 1. Vorbereiten: leere Liste

    new_id = add_item(items, "Flowers", 12.0, 1)  # 2. Ausführen

    assert len(items) == 1  # 3. Prüfen: genau ein Item
    assert items[0].id == 1  # es hat die ID 1
    assert new_id == 1  # und add_item gibt 1 zurück


def test_add_item_accepts_comma():
    items = []

    add_item(items, "Flowers", "12,50", 1)  # Preis als Text mit Komma, wie aus einem Eingabefeld

    assert items[-1].price == 12.5  # wurde zur Zahl 12.5 umgewandelt


def test_add_item_rejects_negative_price():
    items = []
    with pytest.raises(ValueError):
        add_item(items, "Flowers", -10.0, 1)

def test_add_item_rejects_priority_6():
    items = []
    with pytest.raises(ValueError):
        add_item(items, "Flowers", 12.0, 6)

def test_delete_item_removes_only_that_id():
    items = make_items()
    delete_item(items, 1)
    assert len(items) == 1
    assert items[0].id == 2

def test_delete_item_unknown_id_returns_false():
    items = make_items()
    assert delete_item(items, 3) == False
    assert len(items) == 2


def test_mark_bought_adds_negative_saving():
    items = make_items()
    savings = make_savings()
    response = mark_bought(items, savings, 1)
    assert response == True
    assert savings[-1].amount == -250
    assert items[0].bought == True
    assert len(savings) == 3

def test_mark_bought_twice_returns_false():
    items = make_items()
    savings = make_savings()
    mark_bought(items, savings, 1)
    assert mark_bought(items, savings, 1) == False
    assert len(savings) == 3

def test_add_saving_rejects_zero():
    savings = make_savings()
    with pytest.raises(ValueError):
        add_saving(savings, 0, "Testing with 0 CHF.-")

def test_sort_items_by_priority():
    items = [
        Item(id=1, name="Bell", price=5.0, priority=3, bought=False),
        Item(id=2, name="Helmet", price=40.0, priority=1, bought=False),
        Item(id=3, name="Lock", price=25.0, priority=2, bought=False),
    ]
    sorted_items = sort_items(items)
    assert [item.priority for item in sorted_items] == [1,2,3]