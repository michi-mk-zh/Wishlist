"""Wünsche: hinzufügen, ändern, kaufen, Geld zurücklegen, Teil bezahlen."""

from datetime import date

from ..models import Item, Saving
from .checks import to_number, check_text, parse_due, check_link, check_priority, chf
from .money import balance, available_for


def add_item(items, name, price, priority, note="", for_whom="", estimated=False, due="", link="", category=""):
    """Fügt einen neuen, noch nicht gekauften Wunsch hinzu und gibt seine ID zurück.

    for_whom: leer = für mich, sonst ist es ein Geschenk für diese Person.
    estimated: True, wenn der Preis nur geschätzt ist.
    due: bis wann (Text wie "03.03.2027" oder leer).

    Wirft einen ValueError, wenn eine Eingabe ungültig ist.
    """
    name = check_text(name, "Name")
    price = to_number(price, "Preis")
    if price <= 0:
        raise ValueError("Preis muss grösser als 0 sein.")
    priority = check_priority(priority)
    due = parse_due(due)
    link = check_link(link)

    new_id = max((item.id for item in items), default=0) + 1
    items.append(Item(id=new_id, name=name, price=price, priority=priority,
                      bought=False, note=str(note).strip(),
                      for_whom=str(for_whom).strip(), estimated=bool(estimated), due=due, link=link,
                      category=str(category).strip()))
    return new_id


def delete_item(items, item_id):
    """Löscht den Wunsch mit dieser ID. Gibt False zurück, wenn es ihn nicht gibt."""
    for item in items:
        if item.id == item_id:
            items.remove(item)
            return True
    return False


def pick_account(item, account):
    """Von welchem Konto bezahlt wird: das gewählte, sonst das mit dem Zurückgelegten, sonst Konto 1."""
    return account or item.account or 1


def mark_bought(items, savings, item_id, real_price=None, account=None):
    """Markiert einen Wunsch als gekauft und trägt die Ausgabe ins Kassenbuch ein.

    real_price: der echte Preis an der Kasse (wichtig bei geschätzten Preisen).
    Leer lassen = der Preis aus der Liste.
    account: von welchem Konto bezahlt wird (siehe pick_account).
    Das zurückgelegte Geld für diesen Wunsch wird dabei "aufgebraucht".

    Wirft einen ValueError, wenn das Geld nicht reicht (kein Konto darf negativ werden).
    """
    for item in items:
        if item.id == item_id and not item.bought:
            account = pick_account(item, account)
            price = item.price
            if real_price is not None:
                price = to_number(real_price, "Preis")
                if price <= 0:
                    raise ValueError("Preis muss grösser als 0 sein.")
            to_pay = round(price - item.paid, 2)   # Teilzahlungen sind schon im Kassenbuch
            if to_pay < 0:
                raise ValueError(f"Preis: Es wurden schon {chf(item.paid)} CHF bezahlt – mehr als dieser Preis.")
            money = available_for(item, items, savings, account)
            if to_pay > money:
                raise ValueError(f"Dafür reicht das Geld nicht: Es fehlen noch {chf(to_pay - money)} CHF.")
            item.price = price
            item.estimated = False   # jetzt kennen wir den echten Preis
            item.reserved = 0.0      # das zurückgelegte Geld ist jetzt ausgegeben
            item.account = 0
            item.bought = True
            item.bought_on = date.today()
            if to_pay > 0:
                savings.append(Saving(date.today(), -to_pay, "bought", item.name, category=item.category,
                                      account=account))
            return True
    return False


def unmark_bought(items, savings, item_id):
    """Macht einen Kauf rückgängig: Wunsch wieder offen, Ausgabe aus dem Kassenbuch entfernt.

    Gibt False zurück, wenn es den Wunsch nicht gibt oder er gar nicht gekauft ist.
    """
    for item in items:
        if item.id == item_id and item.bought:
            item.bought = False
            item.bought_on = None
            # Die passende Ausgabe suchen – von hinten, damit die neueste gefunden wird
            for saving in reversed(savings):
                if saving.source == "bought" and saving.note == item.name and saving.amount == -item.remaining():
                    savings.remove(saving)
                    break
            return True
    return False


def edit_item(items, item_id, name, price, priority, note="", for_whom=None, estimated=None, due=None,
              link=None, category=None):
    """Ändert Name, Preis, Priorität, Notiz (und optional Empfänger und "geschätzt") eines Wunsches.

    for_whom / estimated / due / link / category: None = nicht ändern (due="" löscht das Datum).

    Gibt False zurück, wenn es den Wunsch nicht gibt.
    Wirft einen ValueError, wenn eine Eingabe ungültig ist.
    """
    name = check_text(name, "Name")
    price = to_number(price, "Preis")
    if price <= 0:
        raise ValueError("Preis muss grösser als 0 sein.")
    priority = check_priority(priority)
    new_due = parse_due(due) if due is not None else None   # prüfen, bevor etwas geändert wird
    new_link = check_link(link) if link is not None else None

    for item in items:
        if item.id == item_id:
            if price < item.paid:
                raise ValueError(f"Preis: Es wurden schon {chf(item.paid)} CHF bezahlt – der Preis kann nicht kleiner sein.")
            item.name = name
            item.price = price
            item.priority = priority
            item.note = str(note).strip()
            if for_whom is not None:
                item.for_whom = str(for_whom).strip()
            if estimated is not None:
                item.estimated = bool(estimated)
            if due is not None:
                item.due = new_due
            if link is not None:
                item.link = new_link
            if category is not None:
                item.category = str(category).strip()
            # Wird der Wunsch billiger, darf nicht mehr zurückgelegt sein als er kostet
            item.reserved = min(item.reserved, item.remaining())
            if item.reserved <= 0:
                item.account = 0
            return True
    return False


def search_items(items, text):
    """Gibt nur die Wünsche zurück, deren Name, Notiz oder Empfänger den Suchtext enthält (Gross/klein egal)."""
    text = text.strip().lower()
    if not text:
        return list(items)
    return [item for item in items
            if text in item.name.lower() or text in item.note.lower() or text in item.for_whom.lower()
            or text in item.category.lower()]


def sort_items(items):
    """Gibt eine neue Liste zurück, sortiert nach Priorität (1 = zuerst)."""
    return sorted(items, key=lambda item: item.priority)


def item_status(item, savings, items=()):
    """Kurzer Text für die Status-Spalte: gekauft, leistbar oder wie viel fehlt.

    items: alle Wünsche – nötig, damit zurückgelegtes Geld richtig gezählt wird.
    """
    if item.bought:
        return "gekauft"
    if items:
        money = available_for(item, items, savings)
    else:
        money = balance(savings)
    if item.remaining() <= money:
        return "✓ leistbar"
    return f"fehlt {chf(item.remaining() - money)}"


def now_affordable(items, savings):
    """Namen aller offenen Wünsche, die man sich jetzt leisten kann – wichtigste zuerst."""
    affordable_items = []
    for item in sort_items(items):
        if item_status(item, savings, items) == "✓ leistbar":
            affordable_items.append(item.name)
    return affordable_items


def reserve(items, savings, item_id, amount, account=None):
    """Legt für einen Wunsch ZUSÄTZLICH Geld zurück (z.B. +20). Gibt den neuen Gesamtbetrag zurück.

    account: auf welchem Konto (leer = dort, wo schon etwas liegt, sonst Konto 1).

    Wirft einen ValueError, wenn der Betrag ungültig ist oder nicht genug freies Geld da ist.
    """
    amount = to_number(amount, "Betrag")
    if amount <= 0:
        raise ValueError("Betrag muss grösser als 0 sein.")
    for item in items:
        if item.id == item_id and not item.bought:
            reserve_money(items, savings, item_id, round(item.reserved + amount, 2), account)
            return item.reserved
    raise ValueError("Diesen offenen Wunsch gibt es nicht.")


def release(items, item_id):
    """Gibt das zurückgelegte Geld eines Wunsches wieder frei. Gibt den freigegebenen Betrag zurück."""
    for item in items:
        if item.id == item_id:
            amount = item.reserved
            item.reserved = 0.0
            item.account = 0
            return amount
    return 0.0


def reserve_money(items, savings, item_id, amount, account=None):
    """Legt für einen Wunsch Geld zurück (amount = neuer Gesamtbetrag, 0 = alles freigeben).

    Das Geld bleibt im Kontostand, ist aber für andere Ausgaben gesperrt.
    Es liegt auf EINEM Konto: Ist schon etwas auf einem anderen Konto zurückgelegt, muss man es
    zuerst freigeben.
    Gibt False zurück, wenn es den (offenen) Wunsch nicht gibt.
    Wirft einen ValueError, wenn der Betrag ungültig ist oder nicht genug freies Geld da ist.
    """
    amount = to_number(amount, "Betrag")
    if amount < 0:
        raise ValueError("Betrag darf nicht negativ sein.")
    for item in items:
        if item.id == item_id and not item.bought:
            account = pick_account(item, account)
            if item.reserved > 0 and item.account and item.account != account:
                raise ValueError("Konto: Das Geld für diesen Wunsch liegt schon auf einem anderen Konto. "
                                 "Wähle dieses Konto oder gib das Geld zuerst frei.")
            if amount > item.remaining():
                raise ValueError(f"Mehr als der Preis ({chf(item.remaining())} CHF) braucht es nicht – "
                                 f"noch möglich: {chf(item.remaining() - item.reserved)} CHF.")
            money = available_for(item, items, savings, account)
            if amount > money:
                own = item.reserved if item.account == account else 0.0
                raise ValueError(f"So viel Geld ist nicht frei: Frei sind nur {chf(money - own)} CHF.")
            item.reserved = amount
            item.account = account if amount > 0 else 0
            return True
    return False


def pay_part(items, savings, item_id, amount, note="", account=None):
    """Bezahlt einen Teil eines Wunsches, z.B. eine Anzahlung oder eine Fahrlektion.

    Das Geld kommt zuerst aus dem, was für diesen Wunsch zurückgelegt ist,
    der Rest aus dem freien Geld. Die Ausgabe kommt ins Kassenbuch (Quelle "paid").
    account: von welchem Konto. Das Zurückgelegte hilft nur, wenn es auf diesem Konto liegt.
    Gibt zurück, wie viel danach noch zurückgelegt ist.
    """
    amount = to_number(amount, "Betrag")
    if amount <= 0:
        raise ValueError("Betrag muss grösser als 0 sein.")
    for item in items:
        if item.id == item_id and not item.bought:
            # Bei einem genauen Preis kann man nicht mehr bezahlen, als noch offen ist.
            # Bei "ca." schon – der echte Preis kann ja höher sein.
            if not item.estimated and amount > item.remaining():
                raise ValueError(f"Betrag: Es sind nur noch {chf(item.remaining())} CHF offen.")
            account = pick_account(item, account)
            money = available_for(item, items, savings, account)   # zurückgelegt + frei
            if amount > money:
                raise ValueError(f"Betrag: So viel Geld ist nicht da – möglich sind {chf(money)} CHF.")
            from_reserve = min(item.reserved, amount) if item.account == account else 0.0
            item.reserved = round(item.reserved - from_reserve, 2)
            if item.reserved <= 0:
                item.account = 0
            item.paid = round(item.paid + amount, 2)
            text = item.name + (f" – {str(note).strip()}" if str(note).strip() else "")
            savings.append(Saving(date.today(), -amount, "paid", text, category=item.category, account=account))
            return item.reserved
    raise ValueError("Diesen offenen Wunsch gibt es nicht.")


pay_from_reserve = pay_part   # alter Name – funktioniert weiterhin


def finish_item(items, item_id):
    """Wunsch ist erledigt (z.B. Fahrprüfung bestanden): gilt als gekauft, der Rest wird wieder frei.

    Der Preis wird auf das gesetzt, was wirklich bezahlt wurde. Gibt den freigegebenen Betrag zurück.
    """
    for item in items:
        if item.id == item_id and not item.bought:
            freed = item.reserved
            item.price = item.paid if item.paid > 0 else item.price
            item.estimated = False
            item.reserved = 0.0
            item.account = 0
            item.bought = True
            item.bought_on = date.today()
            return freed
    raise ValueError("Diesen offenen Wunsch gibt es nicht.")


def bought_text(item):
    """z.B. "gekauft am 12.12.2026" (leer, wenn nicht gekauft oder Datum unbekannt)."""
    if item.bought and item.bought_on:
        return f"gekauft am {item.bought_on.strftime('%d.%m.%Y')}"
    return ""
