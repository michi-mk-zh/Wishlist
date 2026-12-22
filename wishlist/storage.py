import csv
import json
import os
import shutil
from datetime import datetime

from .models import Account, Item, Loan, Recurring, Saving

DATA_FILES = ("items.csv", "savings.csv", "recurring.csv", "loans.csv", "accounts.csv", "trash.csv",
              "settings.json")


class DataError(Exception):
    """Eine Datendatei ist kaputt (z.B. von Hand falsch geändert)."""
BACKUP_FORMAT = "%Y-%m-%d_%H-%M-%S"   # Name eines Backup-Ordners, z.B. 2026-12-16_09-41-05


# ---------- CSV-Dateien ----------

def load_rows(path):
    """Liest eine CSV-Datei und gibt eine Liste von Dictionaries zurück (leer, wenn es sie nicht gibt)."""
    try:
        with open(path, encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        return []


def write_safely(path, write):
    """Schreibt eine Datei so, dass sie nie halb geschrieben sein kann.

    Zuerst kommt alles in eine Zwischendatei (z.B. items.csv.tmp). Erst wenn die fertig ist,
    ersetzt os.replace die echte Datei in einem einzigen Schritt. Fällt mittendrin der Strom aus,
    ist die alte Datei also noch ganz da.
    write: Funktion, die in die geöffnete Datei schreibt.
    """
    temp = f"{path}.tmp"
    with open(temp, "w", encoding="utf-8", newline="") as f:
        write(f)
        f.flush()
        os.fsync(f.fileno())   # wirklich auf die Festplatte schreiben, nicht nur in den Zwischenspeicher
    os.replace(temp, path)


def save_rows(path, fieldnames, rows):
    """Schreibt Dictionaries sicher in eine CSV-Datei (überschreibt sie komplett)."""
    def write(f):
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    write_safely(path, write)


def load_objects(path, cls):
    """Liest eine CSV-Datei als Liste von cls-Objekten (Item, Saving, …).

    Wirft DataError mit der Zeilennummer, wenn eine Zeile kaputt ist – statt einfach abzustürzen.
    """
    result = []
    for number, row in enumerate(load_rows(path), start=2):   # Zeile 1 ist die Überschrift
        try:
            result.append(cls.from_row(row))
        except (KeyError, ValueError, TypeError) as error:
            raise DataError(f"{path.name}, Zeile {number}: {error}") from error
    return result


def load_items(path):
    """Liest items.csv und gibt eine Liste von Item-Objekten zurück."""
    return load_objects(path, Item)


def load_savings(path):
    """Liest savings.csv und gibt eine Liste von Saving-Objekten zurück."""
    return load_objects(path, Saving)


def load_loans(path):
    """Liest loans.csv (verliehenes und geliehenes Geld)."""
    return load_objects(path, Loan)


def save_loans(path, loans):
    save_rows(path, Loan.FIELDS, [loan.to_row() for loan in loans])


def load_recurring(path):
    """Liest recurring.csv (wiederkehrende Einnahmen)."""
    return load_objects(path, Recurring)


def load_accounts(path):
    """Liest accounts.csv. Gibt es die Datei noch nicht (Daten von vor v1.1), gibt es ein Konto "Mein Konto".

    Alle alten Einträge haben Konto 1 – so gehört das ganze bisherige Geld automatisch zu diesem Konto.
    """
    accounts = load_objects(path, Account)
    return accounts or [Account(id=1, name="Mein Konto", kind="bank")]


def save_accounts(path, accounts):
    save_rows(path, Account.FIELDS, [account.to_row() for account in accounts])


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
    write_safely(path, lambda f: json.dump(settings, f, indent=2))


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


def check_data(data_dir):
    """Prüft, ob sich alle Datendateien lesen lassen. Gibt None zurück – oder die Fehlermeldung."""
    try:
        load_items(data_dir / "items.csv")
        load_savings(data_dir / "savings.csv")
        load_recurring(data_dir / "recurring.csv")
        load_loans(data_dir / "loans.csv")
        load_accounts(data_dir / "accounts.csv")
        load_items(data_dir / "trash.csv")
    except (DataError, UnicodeDecodeError, csv.Error) as error:
        return str(error)
    return None


def newest_good_backup(data_dir):
    """Das neueste Backup, dessen Dateien sich alle lesen lassen (oder None)."""
    for folder in list_backups(data_dir):
        if check_data(folder) is None:
            return folder
    return None
