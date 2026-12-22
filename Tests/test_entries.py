"""Tests für Datum beim Eintragen, Einträge bearbeiten und den Export."""
import csv
from datetime import date, timedelta

import pytest

from wishlist.export import export_csv, export_xlsx
from wishlist.logic import add_saving, balance, edit_saving, insert_saving, mark_bought, parse_day
from wishlist.models import Item, Saving


def make_ledger():
    return [
        Saving(date(2026, 12, 1), 500.0, "Lohn"),
        Saving(date(2026, 12, 10), -40.0, "Kino", category="Ausgang"),
    ]


# ---------- Datum beim Eintragen ----------

def test_parse_day_not_empty_not_future():
    assert parse_day("5.12.2026") == date(2026, 12, 5)
    with pytest.raises(ValueError):
        parse_day("")
    with pytest.raises(ValueError):
        parse_day((date.today() + timedelta(days=1)).strftime("%d.%m.%Y"))


def test_add_saving_with_past_date_is_sorted_in():
    savings = make_ledger()
    add_saving(savings, -15, "Pizza", day="05.12.2026", category="Essen")
    assert [s.source for s in savings] == ["Lohn", "Pizza", "Kino"]
    assert savings[1].date == date(2026, 12, 5)


def test_add_saving_without_date_is_today():
    savings = make_ledger()
    add_saving(savings, 20, "Grosi")
    assert savings[-1].date == date.today()


def test_insert_saving_same_day_goes_last():
    savings = make_ledger()
    index = insert_saving(savings, Saving(date(2026, 12, 1), 10.0, "Bonus"))
    assert index == 1


# ---------- Einträge bearbeiten ----------

def test_edit_saving_changes_everything_and_resorts():
    savings = make_ledger()
    new_index = edit_saving([], savings, 1, "02.11.2026", "-15", "Kino Pathé", "mit Lea", "Ausgang")
    assert new_index == 0                           # November -> ganz nach vorne
    assert savings[0].amount == -15 and savings[0].source == "Kino Pathé" and savings[0].note == "mit Lea"
    assert balance(savings) == 485


def test_edit_saving_cannot_make_balance_negative():
    savings = make_ledger()
    with pytest.raises(ValueError):
        edit_saving([], savings, 1, "10.12.2026", "-600", "Kino")
    assert savings[1].amount == -40                 # nichts geändert


def test_edit_purchase_keeps_amount_and_source():
    items = [Item(id=1, name="Helm", price=40.0, priority=1, bought=False)]
    savings = make_ledger()
    mark_bought(items, savings, 1)
    edit_saving(items, savings, 2, "11.12.2026", "-999", "egal", "neuer Helm", "Töff")
    purchase = savings[2]
    assert purchase.amount == -40 and purchase.source == "bought"
    assert purchase.date == date(2026, 12, 11) and purchase.category == "Töff"


# ---------- Export ----------

def test_export_csv_for_excel(tmp_path):
    path = tmp_path / "kassenbuch.csv"
    export_csv(path, make_ledger())
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")         # Markierung für Excel (ä, ö, ü)
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f, delimiter=";"))
    assert rows[0][0] == "Datum"
    # Seit v1.1 mit Spalte "Konto" (ohne Namen: "Mein Konto")
    assert rows[2] == ["10.12.2026", "Mein Konto", "Ausgabe", "Ausgang", "Kino", "", "-40.00"]


def test_export_xlsx_two_sheets_with_sum(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    path = tmp_path / "wishlist.xlsx"
    items = [Item(id=1, name="Ninja", price=5000.0, priority=1, bought=False, category="Töff", paid=1000.0)]
    export_xlsx(path, make_ledger(), items)
    workbook = openpyxl.load_workbook(path)
    assert workbook.sheetnames == ["Kassenbuch", "Wünsche"]
    sheet = workbook["Kassenbuch"]
    assert sheet["G3"].value == -40
    assert sheet["G4"].value == "=SUM(G2:G3)"
    assert sheet["B3"].value == "Mein Konto"
    assert workbook["Wünsche"]["B2"].value == "Ninja"
