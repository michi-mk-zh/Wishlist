"""Tests für die Erweiterungen: Davon bezahlen, Gekauft am, Link, wiederkehrende Einnahmen,
Kassenbuch-Filter, Diagramm-Zahlen und Backups."""
from datetime import date, datetime

import pytest

from wishlist.logic import (
    add_item,
    add_recurring,
    apply_recurring,
    balance,
    balance_by_month,
    bought_text,
    delete_saving,
    filter_savings,
    finish_item,
    free_money,
    item_status,
    mark_bought,
    month_options,
    next_date,
    open_total,
    pay_from_reserve,
    pay_part,
    reserve,
    unmark_bought,
)
from wishlist.models import Item, Saving
from wishlist.storage import (
    list_backups,
    load_recurring,
    load_savings,
    load_settings,
    make_backup,
    restore_backup,
    save_recurring,
    save_settings,
)


def make_lessons():
    """Fahrlektionen ca. 4000, Papa hat 4000 gegeben, alles zurückgelegt."""
    items = [Item(id=1, name="Fahrlektionen", price=4000.0, priority=1, bought=False, estimated=True)]
    savings = [Saving(date=date(2026, 12, 2), amount=4000.0, source="Papa", note="für Fahrlektionen")]
    reserve(items, savings, 1, 4000)
    return items, savings


# ---------- Davon bezahlen ----------

def test_pay_from_reserve_lowers_reserve_and_writes_ledger():
    items, savings = make_lessons()
    left = pay_from_reserve(items, savings, 1, "90", "Lektion 1")
    assert left == 3910
    assert items[0].paid == 90
    assert savings[-1].amount == -90
    assert savings[-1].note == "Fahrlektionen – Lektion 1"
    assert balance(savings) == 3910


def test_pay_part_not_more_than_money():
    items, savings = make_lessons()                  # 4000 da, alles zurückgelegt
    with pytest.raises(ValueError):
        pay_part(items, savings, 1, 4100)


def test_pay_part_without_reserving_uses_free_money():
    # Anzahlung für die Ninja direkt vom Konto, ohne vorher etwas zurückzulegen
    items = [Item(id=1, name="Ninja", price=5000.0, priority=1, bought=False, estimated=True)]
    savings = [Saving(date=date(2026, 12, 14), amount=6120.45, source="Lohn")]
    left = pay_part(items, savings, 1, 1000, "Anzahlung")
    assert left == 0
    assert items[0].paid == 1000
    assert open_total(items) == 4000
    assert round(balance(savings), 2) == 5120.45


def test_pay_part_takes_reserved_money_first():
    items = [Item(id=1, name="Ninja", price=5000.0, priority=1, bought=False)]
    savings = [Saving(date=date(2026, 12, 14), amount=2000.0, source="Lohn")]
    reserve(items, savings, 1, 300)
    pay_part(items, savings, 1, 500)                  # 300 aus Zurückgelegtem, 200 aus freiem Geld
    assert items[0].reserved == 0
    assert free_money(items, savings) == 1500


def test_pay_part_not_more_than_exact_price():
    items = [Item(id=1, name="Helm", price=450.0, priority=1, bought=False)]
    savings = [Saving(date=date(2026, 12, 14), amount=2000.0, source="Lohn")]
    with pytest.raises(ValueError):
        pay_part(items, savings, 1, 500)


def test_paid_part_does_not_count_as_missing_any_more():
    items, savings = make_lessons()
    pay_from_reserve(items, savings, 1, 90)
    assert open_total(items) == 3910          # 4000 − 90 schon bezahlt
    assert item_status(items[0], savings, items) == "✓ leistbar"


def test_finish_item_frees_the_rest():
    items, savings = make_lessons()
    pay_from_reserve(items, savings, 1, 3200)
    freed = finish_item(items, 1)
    assert freed == 800
    assert items[0].bought is True
    assert items[0].price == 3200             # was es wirklich gekostet hat
    assert free_money(items, savings) == 800


def test_buying_after_partial_payments_only_pays_the_rest():
    items, savings = make_lessons()
    pay_from_reserve(items, savings, 1, 1000)
    mark_bought(items, savings, 1, real_price=3500)
    assert savings[-1].amount == -2500        # 3500 − 1000 schon bezahlt
    assert balance(savings) == 500


def test_delete_payment_lowers_paid():
    items, savings = make_lessons()
    pay_from_reserve(items, savings, 1, 90, "Lektion 1")
    pay_from_reserve(items, savings, 1, 90, "Lektion 2")
    changed = delete_saving(items, savings, len(savings) - 1)
    assert items[0].paid == 90
    assert balance(savings) == 3910
    assert "Fahrlektionen" in changed


def test_delete_payment_of_finished_wish_opens_it_again():
    items, savings = make_lessons()
    pay_from_reserve(items, savings, 1, 3200)
    finish_item(items, 1)                            # Preis = 3200, erledigt
    delete_saving(items, savings, len(savings) - 1)
    assert items[0].paid == 0
    assert items[0].bought is False


# ---------- Gekauft am ----------

def test_mark_bought_sets_date_and_unmark_removes_it():
    items = [Item(id=1, name="Helm", price=40.0, priority=1, bought=False)]
    savings = [Saving(date=date(2026, 12, 1), amount=100.0, source="job")]
    mark_bought(items, savings, 1)
    assert items[0].bought_on == date.today()
    assert bought_text(items[0]) == f"gekauft am {date.today().strftime('%d.%m.%Y')}"
    unmark_bought(items, savings, 1)
    assert items[0].bought_on is None
    assert balance(savings) == 100


# ---------- Link ----------

def test_add_item_with_link():
    items = []
    add_item(items, "Helm", 450, 2, link=" https://example.com/helm ")
    assert items[0].link == "https://example.com/helm"


def test_add_item_rejects_link_without_https():
    with pytest.raises(ValueError):
        add_item([], "Helm", 450, 2, link="example.com/helm")


# ---------- Wiederkehrende Einnahmen ----------

def test_next_date_month_end():
    assert next_date(date(2027, 1, 31), "month") == date(2027, 2, 28)
    assert next_date(date(2026, 12, 16), "month") == date(2027, 1, 16)
    assert next_date(date(2026, 12, 16), "week") == date(2026, 12, 23)


def test_apply_recurring_adds_all_missed_payments():
    recurring = []
    savings = []
    add_recurring(recurring, 20, "Taschengeld", "week", start=date(2026, 12, 1))   # nächste: 8.12.
    added = apply_recurring(recurring, savings, today=date(2026, 12, 22))
    assert [s.date for s in added] == [date(2026, 12, 8), date(2026, 12, 15), date(2026, 12, 22)]
    assert all(s.auto for s in added)
    assert recurring[0].next == date(2026, 12, 29)
    assert apply_recurring(recurring, savings, today=date(2026, 12, 22)) == []   # nicht doppelt


def test_add_recurring_not_zero():
    # Ausgaben (Abos) sind erlaubt, nur 0 nicht
    with pytest.raises(ValueError):
        add_recurring([], 0, "Handy-Abo", "month")


def test_save_and_load_recurring(tmp_path):
    recurring = []
    add_recurring(recurring, 150, "Lehrlingslohn", "month", note="Anteil", start=date(2026, 12, 25))
    save_recurring(tmp_path / "recurring.csv", recurring)
    assert load_recurring(tmp_path / "recurring.csv") == recurring


# ---------- Kassenbuch: Filter und Diagramm ----------

def make_ledger():
    return [
        Saving(date(2026, 11, 9), 50.0, "Grosi", "Geburtstag"),
        Saving(date(2026, 11, 18), -45.0, "Kleider", "Hoodie"),
        Saving(date(2026, 12, 2), 4000.0, "Papa", "für Fahrlektionen"),
        Saving(date(2026, 12, 5), -90.0, "paid", "Fahrlektionen – Lektion 1"),
    ]


def test_filter_savings_by_kind_month_and_text():
    savings = make_ledger()
    assert [i for i, s in filter_savings(savings, "Einnahmen")] == [0, 2]
    assert [i for i, s in filter_savings(savings, month="2026-12")] == [2, 3]
    assert [i for i, s in filter_savings(savings, text="papa")] == [2]
    assert [i for i, s in filter_savings(savings, "Ausgaben", "2026-11")] == [1]


def test_month_options_newest_first():
    assert month_options(make_ledger()) == [("2026-12", "Dezember 2026"), ("2026-11", "November 2026")]


def test_balance_by_month():
    result = balance_by_month(make_ledger(), count=3)
    assert [row["label"] for row in result] == ["Okt", "Nov", "Dez"]
    assert {k: result[1][k] for k in ("label", "income", "expense", "balance")} == \
        {"label": "Nov", "income": 50.0, "expense": -45.0, "balance": 5.0}
    assert result[1]["key"] == "2026-11"
    assert result[2]["balance"] == 3915.0


# ---------- Backups und Einstellungen ----------

def test_make_backup_keeps_only_the_newest(tmp_path):
    (tmp_path / "items.csv").write_text("id\n", encoding="utf-8")
    for minute in range(12):
        make_backup(tmp_path, keep=10, now=datetime(2026, 12, 16, 9, minute))
    backups = list_backups(tmp_path)
    assert len(backups) == 10
    assert backups[0].name == "2026-12-16_09-11-00"        # der neueste zuerst
    assert (backups[0] / "items.csv").exists()


def test_restore_backup_brings_old_data_back(tmp_path):
    savings_file = tmp_path / "savings.csv"
    savings_file.write_text("date,amount,source,note\n2026-12-01,20.00,a,\n", encoding="utf-8")
    old = make_backup(tmp_path, now=datetime(2026, 12, 16, 9, 0))
    savings_file.write_text("date,amount,source,note\n", encoding="utf-8")   # "aus Versehen gelöscht"

    restore_backup(old, tmp_path)

    assert len(load_savings(savings_file)) == 1


def test_settings_missing_file_is_empty(tmp_path):
    assert load_settings(tmp_path / "settings.json") == {}
    save_settings(tmp_path / "settings.json", {"theme": "light"})
    assert load_settings(tmp_path / "settings.json") == {"theme": "light"}
