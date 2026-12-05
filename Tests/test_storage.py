"""Tests für wishlist/storage.py.

`tmp_path` ist ein leerer Ordner, den pytest für jeden Test neu erstellt.
So schreiben die Tests nie in deine echten CSV-Dateien.
"""
from wishlist.models import Item
from wishlist.storage import load_items, save_items


def test_save_and_load_items_gives_same_items(tmp_path):
    path = tmp_path / "items.csv"
    items = [Item(id=1, name="Bike", price=250.0, priority=1, bought=False, note="rot")]

    save_items(path, items)

    assert load_items(path) == items


def test_load_items_missing_file_gives_empty_list(tmp_path):
    assert load_items(tmp_path / "gibt_es_nicht.csv") == []


# TODO test_save_and_load_savings_gives_same_savings
