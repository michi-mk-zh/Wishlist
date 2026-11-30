import csv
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
        writer = csv.DictWriter(f, fieldnames=["item", "price", "priority", "bought"])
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


def mark_bought(items, savings, name):
    for item in items:
        if item.name == name and not item.bought:
            item.bought = True
            savings.append(Saving(date.today(), -item.price, 'bought', item.name))
            return True
    return False


if __name__ == "__main__":
    items = load_items("items.csv")
    savings = load_savings("savings.csv")

    if mark_bought(items, savings, "Helmet"):
        save_items("items.csv", items)
        save_savings("savings.csv", savings)
        print("Helmet gekauft!")

    for item in items:
        print(item)

    print(f"Kontostand:      {balance(savings):.2f} CHF")
    print(f"Offene Wünsche:  {open_total(items):.2f} CHF")
    print(f"Fehlt noch:      {missing(items, savings):.2f} CHF")
