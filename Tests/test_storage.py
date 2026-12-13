"""Tests für wishlist/storage.py.

`tmp_path` ist ein leerer Ordner, den pytest für jeden Test neu erstellt.
So schreiben die Tests nie in deine echten CSV-Dateien.
"""
from datetime import date

from wishlist.models import Item, Saving
from wishlist.storage import load_items, load_savings, prepare_data_dir, save_items, save_savings


def test_save_and_load_items_gives_same_items(tmp_path):
    path = tmp_path / "items.csv"
    items = [Item(id=1, name="Bike", price=250.0, priority=1, bought=False, note="rot")]

    save_items(path, items)

    assert load_items(path) == items


def test_load_items_missing_file_gives_empty_list(tmp_path):
    assert load_items(tmp_path / "gibt_es_nicht.csv") == []


def test_save_and_load_savings_gives_same_savings(tmp_path):
    path = tmp_path / "savings.csv"
    savings = [
        Saving(date=date(2026, 10, 5), amount=20.0, source="pocket money", note="weekly"),
        Saving(date=date(2026, 10, 15), amount=-10.0, source="spent", note="cinema"),
    ]

    save_savings(path, savings)

    assert load_savings(path) == savings


def test_prepare_data_dir_creates_folder_and_copies_starter_files(tmp_path):
    starter = tmp_path / "starter"
    starter.mkdir()
    (starter / "items.csv").write_text("id,item,price,priority,bought,note\n", encoding="utf-8")
    data_dir = tmp_path / "neu" / ".wishlist"

    prepare_data_dir(data_dir, starter)

    assert data_dir.is_dir()
    assert (data_dir / "items.csv").exists()
    assert not (data_dir / "savings.csv").exists()   # gab es im Starter-Ordner nicht


def test_prepare_data_dir_never_overwrites_existing_files(tmp_path):
    starter = tmp_path / "starter"
    starter.mkdir()
    (starter / "items.csv").write_text("alt", encoding="utf-8")
    data_dir = tmp_path / ".wishlist"
    data_dir.mkdir()
    (data_dir / "items.csv").write_text("meine Daten", encoding="utf-8")

    prepare_data_dir(data_dir, starter)

    assert (data_dir / "items.csv").read_text(encoding="utf-8") == "meine Daten"
