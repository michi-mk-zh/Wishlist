from datetime import date

from .models import Item, Saving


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
    """Markiert einen Wunsch als gekauft und trägt die Ausgabe ins Kassenbuch ein.

    Wirft einen ValueError, wenn das Geld nicht reicht (der Kontostand darf nie negativ werden).
    """
    for item in items:
        if item.id == item_id and not item.bought:
            money = round(balance(savings), 2)
            if item.price > money:
                raise ValueError(f"Dafür reicht das Geld nicht: Es fehlen noch {item.price - money:.2f} CHF.")
            item.bought = True
            savings.append(Saving(date.today(), -item.price, "bought", item.name))
            return True
    return False


def unmark_bought(items, savings, item_id):
    """Macht einen Kauf rückgängig: Wunsch wieder offen, Ausgabe aus dem Kassenbuch entfernt.

    Gibt False zurück, wenn es den Wunsch nicht gibt oder er gar nicht gekauft ist.
    """
    for item in items:
        if item.id == item_id and item.bought:
            item.bought = False
            # Die passende Ausgabe suchen – von hinten, damit die neueste gefunden wird
            for saving in reversed(savings):
                if saving.source == "bought" and saving.note == item.name and saving.amount == -item.price:
                    savings.remove(saving)
                    break
            return True
    return False


def edit_item(items, item_id, name, price, priority, note=""):
    """Ändert Name, Preis, Priorität und Notiz eines Wunsches.

    Gibt False zurück, wenn es den Wunsch nicht gibt.
    Wirft einen ValueError, wenn eine Eingabe ungültig ist.
    """
    name = check_text(name, "Name")
    price = to_number(price, "Preis")
    if price <= 0:
        raise ValueError("Preis muss grösser als 0 sein.")
    priority = check_priority(priority)

    for item in items:
        if item.id == item_id:
            item.name = name
            item.price = price
            item.priority = priority
            item.note = str(note).strip()
            return True
    return False


def search_items(items, text):
    """Gibt nur die Wünsche zurück, deren Name oder Notiz den Suchtext enthält (Gross/klein egal)."""
    text = text.strip().lower()
    if not text:
        return list(items)
    return [item for item in items if text in item.name.lower() or text in item.note.lower()]


def add_saving(savings, amount, source, note=""):
    """Trägt eine Einzahlung (positiv) oder Ausgabe (negativ) mit heutigem Datum ein.

    Wirft einen ValueError, wenn eine Eingabe ungültig ist oder der Kontostand negativ würde.
    """
    amount = to_number(amount, "Betrag")
    if amount == 0:
        raise ValueError("Betrag darf nicht 0 sein.")
    money = round(balance(savings), 2)
    if amount < 0 and -amount > money:
        raise ValueError(f"So viel Geld ist nicht da: Der Kontostand ist {money:.2f} CHF.")
    source = check_text(source, "Quelle")

    savings.append(Saving(date=date.today(), amount=amount, source=source, note=str(note).strip()))


def sort_items(items):
    """Gibt eine neue Liste zurück, sortiert nach Priorität (1 = zuerst)."""
    return sorted(items, key=lambda item: item.priority)


def chf(amount):
    """Formatiert einen Betrag im Schweizer Stil, z.B. 1250.5 -> "1'250.50"."""
    return f"{amount:,.2f}".replace(",", "'")


def item_status(item, savings):
    """Kurzer Text für die Status-Spalte: gekauft, leistbar oder wie viel fehlt."""
    if item.bought:
        return "gekauft"
    money = balance(savings)
    if item.price <= money:
        return "✓ leistbar"
    return f"fehlt {chf(item.price - money)}"


def now_affordable(items, savings):
    """Namen aller offenen Wünsche, die man sich jetzt leisten kann – wichtigste zuerst."""
    affordable_items = []
    for item in sort_items(items):
        if item_status(item, savings) == "✓ leistbar":
            affordable_items.append(item.name)
    return affordable_items

