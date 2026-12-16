import csv
import json
import shutil
from datetime import datetime

from .models import Item, Recurring, Saving

DATA_FILES = ("items.csv", "savings.csv", "recurring.csv", "settings.json")
BACKUP_FORMAT = "%Y-%m-%d_%H-%M-%S"   # Name eines Backup-Ordners, z.B. 2026-12-16_09-41-05


# ---------- CSV-Dateien ----------

def load_rows(path):
    """Liest eine CSV-Datei und gibt eine Liste von Dictionaries zurück (leer, wenn es sie nicht gibt)."""
    try:
        with open(path, encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        return []


def save_rows(path, fieldnames, rows):
    """Schreibt Dictionaries in eine CSV-Datei (überschreibt sie komplett)."""
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def load_items(path):
    """Liest items.csv und gibt eine Liste von Item-Objekten zurück."""
    return [Item.from_row(row) for row in load_rows(path)]


def load_savings(path):
    """Liest savings.csv und gibt eine Liste von Saving-Objekten zurück."""
    return [Saving.from_row(row) for row in load_rows(path)]


def load_recurring(path):
    """Liest recurring.csv (wiederkehrende Einnahmen)."""
    return [Recurring.from_row(row) for row in load_rows(path)]


def save_items(path, items):
    save_rows(path, Item.FIELDS, [item.to_row() for item in items])


def save_savings(path, savings):
    save_rows(path, Saving.FIELDS, [saving.to_row() for saving in savings])


def save_recurring(path, recurring):
    save_rows(path, Recurring.FIELDS, [entry.to_row() for entry in recurring])


# ---------- Einstellungen (z.B. hell/dunkel) ----------

def load_settings(path):
    """Liest settings.json. Fehlt die Datei oder ist sie kaputt -> leeres Dictionary."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_settings(path, settings):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)


# ---------- Datenordner und Backups ----------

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


def make_backup(data_dir, keep=10, now=None):
    """Kopiert alle Datendateien in einen neuen Ordner data_dir/backup/<Datum_Zeit>/.

    Es bleiben nur die neuesten `keep` Backups, ältere werden gelöscht.
    Gibt den neuen Ordner zurück (oder None, wenn es noch keine Daten gibt).
    """
    files = [data_dir / name for name in DATA_FILES if (data_dir / name).exists()]
    if not files:
        return None
    now = now or datetime.now()
    folder = data_dir / "backup" / now.strftime(BACKUP_FORMAT)
    folder.mkdir(parents=True, exist_ok=True)
    for file in files:
        shutil.copy2(file, folder / file.name)   # copy2 behält auch die Änderungszeit

    for old in list_backups(data_dir)[keep:]:
        shutil.rmtree(old)
    return folder


def list_backups(data_dir):
    """Alle Backup-Ordner, der neueste zuerst."""
    backup_dir = data_dir / "backup"
    if not backup_dir.exists():
        return []
    folders = []
    for folder in backup_dir.iterdir():
        try:
            datetime.strptime(folder.name, BACKUP_FORMAT)   # nur Ordner mit richtigem Namen
        except ValueError:
            continue
        if folder.is_dir():
            folders.append(folder)
    return sorted(folders, key=lambda folder: folder.name, reverse=True)


def backup_time(folder):
    """Wann ein Backup gemacht wurde (aus dem Ordnernamen)."""
    return datetime.strptime(folder.name, BACKUP_FORMAT)


def restore_backup(folder, data_dir):
    """Holt die Dateien aus einem Backup zurück.

    Vorher wird der jetzige Stand selbst noch gesichert – so geht nie etwas verloren.
    """
    # Zuerst alles aus dem Backup lesen (falls das neue Sicherheits-Backup im selben Ordner landet)
    contents = {name: (folder / name).read_bytes() for name in DATA_FILES if (folder / name).exists()}
    make_backup(data_dir, keep=10**6)   # hier nichts löschen (das macht der nächste normale Start)
    for name, data in contents.items():
        (data_dir / name).write_bytes(data)
