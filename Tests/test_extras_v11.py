"""Tests für Export-Namen, Gruppieren und die Versionsprüfung (v1.1)."""
from datetime import date

from wishlist.export import export_file_name, export_xlsx, reserves_text
from wishlist.logic import group_items, is_newer, version_numbers
from wishlist.models import Item


def wish(name, category=""):
    return Item(id=len(name), name=name, price=10.0, priority=1, bought=False, category=category)


def test_export_file_name_with_and_without_account():
    day = date(2026, 12, 22)
    assert export_file_name(day) == "Wishlist_2026-12-22.xlsx"
    assert export_file_name(day, "Kasse") == "Wishlist_Kasse_2026-12-22.xlsx"
    assert export_file_name(day, "Spar/Konto 2", "csv") == "Wishlist_Spar-Konto-2_2026-12-22.csv"


def test_reserves_text_names_each_account():
    item = Item(1, "Helm", 400.0, 1, False, reserves={1: 150.0, 2: 100.0})
    assert reserves_text(item, {1: "Kasse", 2: "Sparkonto"}) == "Kasse 150.00 · Sparkonto 100.00"
    assert reserves_text(Item(2, "Nichts", 1.0, 1, False)) == ""


def test_xlsx_wishes_sheet_has_reserves_per_account(tmp_path):
    from openpyxl import load_workbook
    item = Item(1, "Helm", 400.0, 1, False, reserves={2: 100.0})
    path = tmp_path / "w.xlsx"
    export_xlsx(path, [], [item], {2: "Sparkonto"})
    sheet = load_workbook(path)["Wünsche"]
    assert sheet["H1"].value == "Zurückgelegt auf" and sheet["H2"].value == "Sparkonto 100.00"


def test_group_items_sorts_groups_and_keeps_order_inside():
    items = [wish("Helm", "Töff"), wish("Buch"), wish("Kurs", "Ausbildung"), wish("Kette", "töff")]
    groups = group_items(items)
    assert [name for name, members in groups] == ["Ausbildung", "Töff", "töff", "Ohne Kategorie"]
    assert [item.name for item in groups[1][1]] == ["Helm"]


def test_version_comparison():
    assert version_numbers("v1.10") == (1, 10)
    assert is_newer("v1.2", "1.1") and is_newer("v2.0", "1.10")
    assert not is_newer("v1.1", "1.1") and not is_newer("v1.1.0", "1.1")
    assert not is_newer("v1.0", "1.1") and not is_newer("beta", "1.1")
