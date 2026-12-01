import csv
import datetime
from datetime import date

from models import Item, Saving


def load_rows(path):
    """Liest eine CSV-Datei und gibt eine Liste von Dictionaries zurück."""
    try:
        with open(path, encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        print(f"Datei nicht gefunden: {path}")
        return []


def load_items(path):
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
    """Schreibt alle Saving in die CSV-Datei (überschreibt sie komplett)."""
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["date", "amount", "source", "note"])
        writer.writeheader()
        for saving in savings:
            writer.writerow(saving.to_row())


def balance(savings):
    """Summe aller Ein- und Ausgaben."""
    return sum(s.amount for s in savings)


def open_total(items):
    """Summe der Preise aller Wünsche, die noch nicht gekauft sind."""
    return sum(item.price for item in items if not item.bought)


def missing(items, savings):
    """Wie viel Geld noch fehlt (negativ = es bleibt etwas übrig)."""
    return open_total(items) - balance(savings)


def mark_bought(items, savings, item_id):
    """Markiert einen Wunsch als gekauft und trägt die Ausgabe ins Kassenbuch ein."""
    for item in items:
        if item.id == item_id and not item.bought:
            item.bought = True
            savings.append(Saving(date.today(), -item.price, "bought", item.name))
            return True
    return False


def add_item(items, name, price, priority, note=""):
    """Fügt einen neuen, noch nicht gekauften Wunsch hinzu und gibt seine ID zurück."""
    new_id = max((item.id for item in items), default=0) + 1
    items.append(Item(id=new_id, name=name, price=price, priority=priority, bought=False, note=note))
    return new_id


def delete_item(items, item_id):
    """Löscht den Wunsch mit dieser ID. Gibt False zurück, wenn es ihn nicht gibt."""
    for item in items:
        if item.id == item_id:
            items.remove(item)
            return True
    return False

def add_saving(savings, amount, source, note):
    savings.append(Saving(date=date.today(),amount=amount, source=source, note=""))


if __name__ == "__main__":
    items = load_items("items.csv")
    savings = load_savings("savings.csv")

    mama_id = add_item(items, "Flowers", 12.0, 1, "für Mama")
    gf_id = add_item(items, "Flowers", 15.0, 1, "für Freundin")
    print(f"Neue IDs: {mama_id} und {gf_id}")

    delete_item(items, mama_id)

    for item in items:
        print(item)