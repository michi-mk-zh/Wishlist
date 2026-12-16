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
    chf,
    delete_item,
    delete_saving,
    days_text,
    display_name,
    due_gifts,
    edit_item,
    gift_text,
    free_money,
    item_status,
    mark_bought,
    missing,
    monthly_totals,
    now_affordable,
    open_total,
    parse_due,
    price_text,
    release,
    reserve,
    reserve_money,
    search_items,
    sort_items,
    unmark_bought,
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


def make_rich_savings():
    """Wie make_savings, aber mit genug Geld für das Bike (Kontostand 310)."""
    return make_savings() + [Saving(date=date(2026, 11, 1), amount=300.0, source="gift")]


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
    savings = make_rich_savings()
    response = mark_bought(items, savings, 1)
    assert response == True
    assert savings[-1].amount == -250
    assert items[0].bought == True
    assert len(savings) == 4

def test_mark_bought_twice_returns_false():
    items = make_items()
    savings = make_rich_savings()
    mark_bought(items, savings, 1)
    assert mark_bought(items, savings, 1) == False
    assert len(savings) == 4

def test_mark_bought_not_enough_money_raises():
    items = make_items()
    savings = make_savings()                 # nur 10 CHF, Bike kostet 250
    with pytest.raises(ValueError):
        mark_bought(items, savings, 1)
    assert items[0].bought is False          # nichts hat sich verändert
    assert len(savings) == 2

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


# ---------- Rückgängig, Bearbeiten, Suchen ----------

def test_unmark_bought_restores_item_and_balance():
    items = make_items()
    savings = make_rich_savings()
    mark_bought(items, savings, 1)           # Bike kaufen: -250

    result = unmark_bought(items, savings, 1)

    assert result is True
    assert items[0].bought is False
    assert len(savings) == 3                 # die Ausgabe ist wieder weg
    assert balance(savings) == 310.0


def test_unmark_bought_not_bought_returns_false():
    items = make_items()
    savings = make_savings()

    assert unmark_bought(items, savings, 1) is False   # Bike ist gar nicht gekauft
    assert len(savings) == 2


def test_edit_item_changes_fields():
    items = make_items()

    result = edit_item(items, 1, "Mountainbike", "299,90", 2, "rot")

    assert result is True
    assert items[0].name == "Mountainbike"
    assert items[0].price == 299.9
    assert items[0].priority == 2
    assert items[0].note == "rot"


def test_edit_item_rejects_empty_name():
    with pytest.raises(ValueError):
        edit_item(make_items(), 1, "", 10, 1)


def test_edit_item_unknown_id_returns_false():
    assert edit_item(make_items(), 99, "X", 10, 1) is False


def test_search_items_finds_name_and_note_ignoring_case():
    items = make_items()
    items[1].note = "für Mama"

    assert [i.name for i in search_items(items, "bike")] == ["Bike"]
    assert [i.name for i in search_items(items, "MAMA")] == ["Helmet"]
    assert len(search_items(items, "  ")) == 2


def test_add_saving_expense_bigger_than_balance_raises():
    savings = make_savings()                 # Kontostand 10
    with pytest.raises(ValueError):
        add_saving(savings, -11, "spent")
    assert len(savings) == 2


def test_add_saving_expense_exactly_balance_is_ok():
    savings = make_savings()
    add_saving(savings, -10, "spent")
    assert balance(savings) == 0.0


def test_chf_uses_swiss_format():
    assert chf(1250.5) == "1'250.50"
    assert chf(40) == "40.00"
    assert chf(-10) == "-10.00"
    assert chf(1234567) == "1'234'567.00"


def test_item_status_bought():
    items = make_items()                          # Helmet ist gekauft
    assert item_status(items[1], make_savings()) == "gekauft"


def test_item_status_affordable():
    cheap = Item(id=3, name="Bell", price=5.0, priority=1, bought=False)
    assert item_status(cheap, make_savings()) == "✓ leistbar"   # 5 <= 10


def test_item_status_missing():
    items = make_items()                          # Bike kostet 250, Kontostand 10
    assert item_status(items[0], make_savings()) == "fehlt 240.00"


def test_now_affordable_nothing_when_too_expensive():
    # Bike (250) ist zu teuer, Helmet ist schon gekauft -> nichts leistbar
    assert now_affordable(make_items(), make_savings()) == []


def test_now_affordable_finds_cheap_items_most_important_first():
    items = make_items() + [
        Item(id=3, name="Bell", price=5.0, priority=4, bought=False),
        Item(id=4, name="Gloves", price=8.0, priority=1, bought=False),
    ]

    result = now_affordable(items, make_savings())   # Kontostand 10

    assert result == ["Gloves", "Bell"]               # Priorität 1 vor 4


# ---------- 11. Geschenke ----------

def test_add_item_gift_and_estimated():
    items = []
    add_item(items, "Schal", "30", 2, for_whom=" Mama ", estimated=True)
    assert items[0].for_whom == "Mama"          # Leerzeichen weg
    assert items[0].estimated is True


def test_display_name_and_price_text():
    gift = Item(id=1, name="Schal", price=30.0, priority=1, bought=False, for_whom="Mama", estimated=True)
    assert display_name(gift) == "Schal (für Mama)"
    assert price_text(gift) == "ca. 30.00"
    assert display_name(make_items()[0]) == "Bike"    # kein Geschenk -> nur der Name


def test_search_finds_recipient():
    items = make_items() + [Item(id=3, name="Schal", price=30.0, priority=1, bought=False, for_whom="Mama")]
    assert [item.name for item in search_items(items, "mama")] == ["Schal"]


# ---------- 12. Geld zurücklegen ----------

def test_reserve_money_keeps_balance_but_lowers_free_money():
    items = make_items()
    savings = make_rich_savings()                    # Kontostand 310
    assert reserve_money(items, savings, 1, "100") is True
    assert balance(savings) == 310                   # Geld ist noch da ...
    assert free_money(items, savings) == 210         # ... aber 100 sind gesperrt


def test_reserve_money_not_more_than_price():
    with pytest.raises(ValueError):
        reserve_money(make_items(), make_rich_savings(), 1, 300)   # Bike kostet nur 250


def test_reserve_money_not_more_than_free_money():
    with pytest.raises(ValueError):
        reserve_money(make_items(), make_savings(), 1, 50)         # nur 10 CHF da


def test_reserve_zero_releases_money():
    items = make_items()
    savings = make_rich_savings()
    reserve_money(items, savings, 1, 100)
    reserve_money(items, savings, 1, 0)
    assert free_money(items, savings) == 310


def test_expense_cannot_use_reserved_money():
    items = make_items()
    savings = make_rich_savings()                    # 310
    reserve_money(items, savings, 1, 250)            # frei: 60
    with pytest.raises(ValueError):
        add_saving(savings, -100, "spent", reserved=250)
    add_saving(savings, -60, "spent", reserved=250)  # genau das freie Geld geht
    assert balance(savings) == 250


def test_other_item_status_counts_only_free_money():
    items = make_items() + [Item(id=3, name="Bell", price=80.0, priority=3, bought=False)]
    savings = make_rich_savings()                    # 310
    reserve_money(items, savings, 1, 250)            # frei: 60
    assert item_status(items[2], savings, items) == "fehlt 20.00"
    assert item_status(items[0], savings, items) == "✓ leistbar"   # Bike: Geld liegt bereit


def test_buying_uses_reserved_money():
    items = make_items()
    savings = make_rich_savings()
    reserve_money(items, savings, 1, 250)
    mark_bought(items, savings, 1)
    assert items[0].reserved == 0
    assert free_money(items, savings) == 60


# ---------- 14. Geschätzter Preis ----------

def test_mark_bought_with_real_price():
    items = [Item(id=1, name="Ninja", price=3000.0, priority=1, bought=False, estimated=True)]
    savings = [Saving(date=date(2026, 12, 1), amount=3500.0, source="job")]
    mark_bought(items, savings, 1, real_price="3'150".replace("'", ""))
    assert items[0].price == 3150
    assert items[0].estimated is False
    assert balance(savings) == 350


def test_mark_bought_real_price_too_high_raises():
    items = [Item(id=1, name="Ninja", price=3000.0, priority=1, bought=False, estimated=True)]
    savings = [Saving(date=date(2026, 12, 1), amount=3000.0, source="job")]
    with pytest.raises(ValueError):
        mark_bought(items, savings, 1, real_price=3100)
    assert items[0].bought is False


# ---------- 13. Kassenbuch ----------

def test_monthly_totals_newest_month_first():
    savings = make_savings() + [Saving(date=date(2026, 11, 3), amount=50.0, source="gift")]
    result = monthly_totals(savings)
    assert result[0] == {"month": "November 2026", "income": 50.0, "expense": 0.0, "total": 50.0}
    assert result[1] == {"month": "Oktober 2026", "income": 20.0, "expense": -10.0, "total": 10.0}


def test_delete_saving_removes_entry():
    savings = make_savings()
    delete_saving([], savings, 1)                    # die Ausgabe -10 löschen
    assert balance(savings) == 20


def test_delete_saving_purchase_makes_wish_open_again():
    items = make_items()
    savings = make_rich_savings()                    # 310
    mark_bought(items, savings, 1)                   # Bike 250
    delete_saving(items, savings, len(savings) - 1)
    assert items[0].bought is False
    assert balance(savings) == 310


def test_delete_saving_refuses_negative_balance():
    savings = make_savings()                         # +20, -10
    with pytest.raises(ValueError):
        delete_saving([], savings, 0)                # ohne die +20 wäre es -10
    assert len(savings) == 2


# ---------- Vorlage: Bis wann?, Zurücklegen mit +Betrag ----------

def test_parse_due_accepts_swiss_date_and_empty():
    assert parse_due("3.3.2027") == date(2027, 3, 3)
    assert parse_due("") is None
    with pytest.raises(ValueError):
        parse_due("morgen")


def test_gift_text_with_date():
    gift = Item(id=1, name="Schal", price=30.0, priority=1, bought=False,
                for_whom="Mama", due=date(2027, 3, 3))
    assert gift_text(gift) == "für Mama · bis 03.03.2027"
    assert gift_text(make_items()[0]) == ""            # kein Geschenk


def test_due_gifts_only_next_30_days_most_urgent_first():
    today = date(2027, 3, 1)
    items = [
        Item(id=1, name="Schal", price=30.0, priority=1, bought=False, for_whom="Mama", due=date(2027, 3, 20)),
        Item(id=2, name="Buch", price=20.0, priority=1, bought=False, for_whom="Papa", due=date(2027, 3, 2)),
        Item(id=3, name="Uhr", price=90.0, priority=1, bought=False, for_whom="Tim", due=date(2027, 6, 1)),
    ]
    result = due_gifts(items, today)
    assert [(item.name, days) for item, days in result] == [("Buch", 1), ("Schal", 19)]


def test_days_text():
    assert days_text(0) == "heute"
    assert days_text(1) == "morgen"
    assert days_text(5) == "in 5 Tagen"
    assert days_text(-2) == "seit 2 Tagen vorbei"


def test_reserve_adds_and_release_frees():
    items = make_items()
    savings = make_rich_savings()                      # 310
    reserve(items, savings, 1, 20)
    assert reserve(items, savings, 1, "10") == 30      # 20 + 10
    assert release(items, 1) == 30
    assert free_money(items, savings) == 310


def test_edit_item_can_remove_due_date():
    items = [Item(id=1, name="Schal", price=30.0, priority=1, bought=False, for_whom="Mama", due=date(2027, 3, 3))]
    edit_item(items, 1, "Schal", 30, 1, due="")
    assert items[0].due is None
