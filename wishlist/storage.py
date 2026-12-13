import csv
import shutil

from .models import Item, Saving


def load_rows(path):
    """Liest eine CSV-Datei und gibt eine Liste von Dictionaries zurück."""
    try:
        with open(path, encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        print(f"Datei nicht gefunden: {path}")
        return []


def load_items(path):
    """Liest items.csv und gibt eine Liste von Item-Objekten zurück."""
    return [Item.from_row(row) for row in load_rows(path)]


def load_savings(path):
    """Liest savings.csv und gibt eine Liste von Saving-Objekten zurück."""
    return [Saving.from_row(row) for row in load_rows(path)]


def save_items(path, items):
    """Schreibt alle Items in die CSV-Datei (überschreibt sie komplett)."""
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "item", "price", "priority", "bought", "note"])
        writer.writeheader()
        for item in items:
            writer.writerow(item.to_row())


def save_savings(path, savings):
    """Schreibt alle Savings in die CSV-Datei (überschreibt sie komplett)."""
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["date", "amount", "source", "note"])
        writer.writeheader()
        for saving in savings:
            writer.writerow(saving.to_row())


def prepare_data_dir(data_dir, starter_dir=None):
    """Legt den Datenordner an, falls es ihn noch nicht gibt.

    Fehlt dort items.csv oder savings.csv, wird sie aus starter_dir kopiert (falls vorhanden).
    Bestehende Dateien werden nie überschrieben.
    """
    data_dir.mkdir(parents=True, exist_ok=True)
    if starter_dir is not None:
        for name in ("items.csv", "savings.csv"):
            target = data_dir / name
            source = starter_dir / name
            if not target.exists() and source.exists():
                shutil.copyfile(source, target)  # nur der Inhalt, keine Dateirechte
    return data_dir
