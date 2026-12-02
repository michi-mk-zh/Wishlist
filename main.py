import csv
from datetime import date

from models import Item, Saving


# ---------- Laden und Speichern ----------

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


# ---------- Eingaben prüfen ----------

def to_number(value, field):
    """Wandelt eine Eingabe in eine Zahl um. Erlaubt auch ein Komma (12,50).

    Wirft einen ValueError mit verständlicher Meldung, wenn es keine Zahl ist.
    """
    try:
        return float(str(value).strip().replace(",", "."))
    except ValueError:
        raise ValueError(f"{field} muss eine Zahl sein, nicht '{value}'.") from None


def check_text(value, field):
    """Entfernt Leerzeichen am Rand und prüft, dass der Text nicht leer ist."""
    text = str(value).strip()
    if not text:
        raise ValueError(f"{field} darf nicht leer sein.")
    return text


def check_priority(value):
    """Prüft, dass die Priorität eine ganze Zahl von 1 bis 5 ist."""
    number = to_number(value, "Priorität")
    if not number.is_integer() or not 1 <= number <= 5:
        raise ValueError("Priorität muss eine ganze Zahl von 1 bis 5 sein.")
    return int(number)


# ---------- Rechnen ----------

def balance(savings):
    """Summe aller Ein- und Ausgaben."""
    return sum(s.amount for s in savings)


def open_total(items):
    """Summe der Preise aller Wünsche, die noch nicht gekauft sind."""
    return sum(item.price for item in items if not item.bought)


def missing(items, savings):
    """Wie viel Geld noch fehlt (negativ = es bleibt etwas übrig)."""
    return open_total(items) - balance(savings)


# ---------- Wünsche und Kassenbuch ändern ----------

def add_item(items, name, price, priority, note=""):
    """Fügt einen neuen, noch nicht gekauften Wunsch hinzu und gibt seine ID zurück.

    Wirft einen ValueError, wenn eine Eingabe ungültig ist.
    """
    name = check_text(name, "Name")
    price = to_number(price, "Preis")
    if price <= 0:
        raise ValueError("Preis muss grösser als 0 sein.")
    priority = check_priority(priority)

    new_id = max((item.id for item in items), default=0) + 1
    items.append(Item(id=new_id, name=name, price=price, priority=priority,
                      bought=False, note=str(note).strip()))
    return new_id


def delete_item(items, item_id):
    """Löscht den Wunsch mit dieser ID. Gibt False zurück, wenn es ihn nicht gibt."""
    for item in items:
        if item.id == item_id:
            items.remove(item)
            return True
    return False


def mark_bought(items, savings, item_id):
    """Markiert einen Wunsch als gekauft und trägt die Ausgabe ins Kassenbuch ein."""
    for item in items:
        if item.id == item_id and not item.bought:
            item.bought = True
            savings.append(Saving(date.today(), -item.price, "bought", item.name))
            return True
    return False


def add_saving(savings, amount, source, note=""):
    """Trägt eine Einzahlung (positiv) oder Ausgabe (negativ) mit heutigem Datum ein.

    Wirft einen ValueError, wenn eine Eingabe ungültig ist.
    """
    amount = to_number(amount, "Betrag")
    if amount == 0:
        raise ValueError("Betrag darf nicht 0 sein.")
    source = check_text(source, "Quelle")

    savings.append(Saving(date=date.today(), amount=amount, source=source, note=str(note).strip()))


def sort_items(items):
    """Gibt eine neue Liste zurück, sortiert nach Priorität (1 = zuerst)."""
    return sorted(items, key=lambda item: item.priority)


# ---------- Programmstart ----------

if __name__ == "__main__":
    items = load_items("items.csv")
    savings = load_savings("savings.csv")

    for item in sort_items(items):
        print(f"{item.priority}  {item.name:<12} {item.price:>7.2f} CHF")

    print()
    print(f"Kontostand:      {balance(savings):.2f} CHF")
    print(f"Offene Wünsche:  {open_total(items):.2f} CHF")
    print(f"Fehlt noch:      {missing(items, savings):.2f} CHF")
