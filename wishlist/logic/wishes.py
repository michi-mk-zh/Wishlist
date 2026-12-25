"""Wünsche: hinzufügen, ändern, kaufen, Geld zurücklegen, Teil bezahlen."""

from datetime import date

from ..models import Item, Saving
from .checks import to_number, check_text, parse_due, check_link, check_priority, chf
from .money import balance, available_for, free_money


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


def delete_item(items, item_id, trash=None, today=None):
    """Löscht den Wunsch mit dieser ID. Gibt False zurück, wenn es ihn nicht gibt.

    trash: Liste für den Papierkorb – dann kommt der Wunsch dorthin (mit Datum) statt ganz weg.
    Zurückgelegtes Geld wird dabei frei.
    """
    for item in items:
        if item.id == item_id:
            items.remove(item)
            if trash is not None:
                item.clear_reserves()
                item.deleted_on = today or date.today()
                trash.append(item)
            return True
    return False


TRASH_DAYS = 30   # so lange bleibt ein gelöschter Wunsch im Papierkorb


def restore_item(items, trash, item_id):
    """Holt einen Wunsch aus dem Papierkorb zurück. Gibt ihn zurück.

    Hat inzwischen ein anderer Wunsch dieselbe Nummer, bekommt er eine neue.
    """
    for item in trash:
        if item.id == item_id:
            trash.remove(item)
            item.deleted_on = None
            if any(other.id == item.id for other in items):
                item.id = max(other.id for other in items) + 1
            items.append(item)
            return item
    raise ValueError("Diesen Wunsch gibt es im Papierkorb nicht.")


def delete_forever(trash, item_id):
    """Löscht einen Wunsch endgültig aus dem Papierkorb."""
    trash[:] = [item for item in trash if item.id != item_id]


def empty_old_trash(trash, today=None, days=TRASH_DAYS):
    """Wirft alles weg, was länger als `days` Tage im Papierkorb ist. Gibt die Anzahl zurück."""
    today = today or date.today()
    old = [item for item in trash if item.deleted_on and (today - item.deleted_on).days > days]
    trash[:] = [item for item in trash if item not in old]
    return len(old)


def pick_account(item, account):
    """Welches Konto: das gewählte, sonst das erste mit Zurückgelegtem, sonst Konto 1."""
    return account or next(iter(item.reserves), 1)


def mark_bought(items, savings, item_id, real_price=None, account=None):
    """Markiert einen Wunsch als gekauft und trägt die Ausgabe ins Kassenbuch ein.

    real_price: der echte Preis an der Kasse (wichtig bei geschätzten Preisen).
    Leer lassen = der Preis aus der Liste.
    Bezahlt wird zuerst mit dem Zurückgelegten – von jedem Konto, auf dem etwas liegt –
    und was dann noch fehlt vom Konto `account` (siehe pick_account).
    Pro Konto gibt es eine Zeile im Kassenbuch; alle haben dieselbe ref ("buy:<id>").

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
            parts = {}                             # Konto -> Betrag
            rest = to_pay
            order = [account] + [a for a in item.reserves if a != account]
            for number in order:                  # zuerst das Zurückgelegte
                take = min(item.reserved_on(number), rest)
                if take > 0:
                    parts[number] = round(take, 2)
                    rest = round(rest - take, 2)
            if rest > 0:                          # der Rest vom gewählten Konto
                free = round(free_money(items, savings, account), 2)
                if rest > free:
                    raise ValueError(f"Dafür reicht das Geld nicht: Es fehlen noch {chf(rest - free)} CHF.")
                parts[account] = round(parts.get(account, 0) + rest, 2)
            item.price = price
            item.estimated = False   # jetzt kennen wir den echten Preis
            item.clear_reserves()    # das zurückgelegte Geld ist jetzt ausgegeben (oder wieder frei)
            item.bought = True
            item.bought_on = date.today()
            for number, amount in parts.items():
                savings.append(Saving(date.today(), -amount, "bought", item.name, category=item.category,
                                      ref=f"buy:{item.id}", account=number))
            return True
    return False


def unmark_bought(items, savings, item_id):
    """Macht einen Kauf rückgängig: Wunsch wieder offen, Ausgabe(n) aus dem Kassenbuch entfernt.

    Gibt False zurück, wenn es den Wunsch nicht gibt oder er gar nicht gekauft ist.
    """
    for item in items:
        if item.id == item_id and item.bought:
            item.bought = False
            item.bought_on = None
            ref = f"buy:{item.id}"
            if any(saving.ref == ref for saving in savings):   # neu: alle Zeilen dieses Kaufs
                savings[:] = [saving for saving in savings if saving.ref != ref]
                return True
            # Ältere Käufe ohne ref: die passende Ausgabe suchen – von hinten, damit die neueste gefunden wird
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
            item.shrink_reserves(item.remaining())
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


def group_items(items):
    """Wünsche nach Kategorie gruppieren (für die Ansicht "Gruppiert").

    Gibt eine Liste von (Kategorie, Wünsche) zurück – Kategorien alphabetisch, "Ohne Kategorie" zuletzt.
    Die Reihenfolge der Wünsche innerhalb einer Gruppe bleibt, wie sie war (also wie sortiert).
    """
    groups = {}
    for item in items:
        groups.setdefault(item.category.strip() or "Ohne Kategorie", []).append(item)
    names = sorted((name for name in groups if name != "Ohne Kategorie"), key=str.lower)
    if "Ohne Kategorie" in groups:
        names.append("Ohne Kategorie")
    return [(name, groups[name]) for name in names]


def needs_transfer(item, items, savings, account_ids):
    """True, wenn das Geld zusammen reicht, aber kein Konto allein den Rest (ohne Zurückgelegtes) hat.

    Dann muss man vor dem Kaufen umbuchen. account_ids: die aktiven Konten.
    """
    rest = round(item.remaining() - item.reserved, 2)
    if item.bought or rest <= 0 or len(account_ids) < 2:
        return False
    return all(round(free_money(items, savings, account), 2) < rest for account in account_ids)


def now_affordable(items, savings):
    """Namen aller offenen Wünsche, die man sich jetzt leisten kann – wichtigste zuerst."""
    affordable_items = []
    for item in sort_items(items):
        if item_status(item, savings, items) == "✓ leistbar":
            affordable_items.append(item.name)
    return affordable_items


def reserve(items, savings, item_id, amount, account=None):
    """Legt für einen Wunsch ZUSÄTZLICH Geld zurück (z.B. +20) – auf dem Konto `account`.

    Ein Wunsch kann Zurückgelegtes auf mehreren Konten haben. Gibt den neuen Gesamtbetrag zurück.
    Wirft einen ValueError, wenn der Betrag ungültig ist oder nicht genug freies Geld da ist.
    """
    amount = to_number(amount, "Betrag")
    if amount <= 0:
        raise ValueError("Betrag muss grösser als 0 sein.")
    for item in items:
        if item.id == item_id and not item.bought:
            account = pick_account(item, account)
            reserve_money(items, savings, item_id, round(item.reserved_on(account) + amount, 2), account)
            return item.reserved
    raise ValueError("Diesen offenen Wunsch gibt es nicht.")


def release(items, item_id, account=None):
    """Gibt das zurückgelegte Geld eines Wunsches wieder frei (account=None: von allen Konten).

    Gibt den freigegebenen Betrag zurück.
    """
    for item in items:
        if item.id == item_id:
            if account is None:
                amount = item.reserved
                item.clear_reserves()
            else:
                amount = item.reserved_on(account)
                item.set_reserve(account, 0)
            return amount
    return 0.0


def release_part(items, item_id, amount, account=None):
    """Gibt nur einen Teil des Zurückgelegten frei (z.B. 200 von 500). Gibt den Betrag zurück.

    account: von diesem Konto. None = zuerst vom Konto mit dem meisten Zurückgelegten, dann vom nächsten.
    Wirft einen ValueError, wenn der Betrag ungültig ist oder so viel gar nicht zurückgelegt ist.
    """
    amount = to_number(amount, "Betrag")
    if amount <= 0:
        raise ValueError("Betrag muss grösser als 0 sein.")
    for item in items:
        if item.id != item_id:
            continue
        there = item.reserved_on(account) if account is not None else item.reserved
        if amount > there + 0.001:
            raise ValueError(f"Betrag: Zurückgelegt sind nur {chf(there)} CHF – mehr kann man nicht freigeben.")
        order = [account] if account is not None else \
            sorted(item.reserves, key=lambda number: -item.reserved_on(number))
        rest = round(amount, 2)
        for number in order:
            take = min(item.reserved_on(number), rest)
            item.set_reserve(number, round(item.reserved_on(number) - take, 2))
            rest = round(rest - take, 2)
        return round(amount, 2)
    return 0.0


def reserve_money(items, savings, item_id, amount, account=None):
    """Legt für einen Wunsch Geld auf einem Konto zurück (amount = neuer Betrag auf DIESEM Konto, 0 = dort frei).

    Das Geld bleibt im Kontostand, ist aber für andere Ausgaben gesperrt.
    Gibt False zurück, wenn es den (offenen) Wunsch nicht gibt.
    Wirft einen ValueError, wenn der Betrag ungültig ist oder nicht genug freies Geld da ist.
    """
    amount = to_number(amount, "Betrag")
    if amount < 0:
        raise ValueError("Betrag darf nicht negativ sein.")
    for item in items:
        if item.id == item_id and not item.bought:
            account = pick_account(item, account)
            own = item.reserved_on(account)
            elsewhere = round(item.reserved - own, 2)        # was auf den anderen Konten liegt
            if elsewhere + amount > item.remaining() + 0.001:
                raise ValueError(f"Mehr als der Preis ({chf(item.remaining())} CHF) braucht es nicht – "
                                 f"noch möglich: {chf(item.remaining() - item.reserved)} CHF.")
            money = available_for(item, items, savings, account)
            if amount > money + 0.001:
                raise ValueError(f"So viel Geld ist nicht frei: Frei sind nur {chf(money - own)} CHF.")
            item.set_reserve(account, amount)
            return True
    return False


def pay_part(items, savings, item_id, amount, note="", account=None):
    """Bezahlt einen Teil eines Wunsches, z.B. eine Anzahlung oder eine Fahrlektion.

    Das Geld kommt zuerst aus dem, was für diesen Wunsch zurückgelegt ist,
    der Rest aus dem freien Geld. Die Ausgabe kommt ins Kassenbuch (Quelle "paid").
    account: von welchem Konto. Vom Zurückgelegten hilft nur, was auf diesem Konto liegt.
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
            from_reserve = min(item.reserved_on(account), amount)   # nur was auf diesem Konto liegt
            item.set_reserve(account, item.reserved_on(account) - from_reserve)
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
            item.clear_reserves()
            item.bought = True
            item.bought_on = date.today()
            return freed
    raise ValueError("Diesen offenen Wunsch gibt es nicht.")


def bought_text(item):
    """z.B. "gekauft am 12.12.2026" (leer, wenn nicht gekauft oder Datum unbekannt)."""
    if item.bought and item.bought_on:
        return f"gekauft am {item.bought_on.strftime('%d.%m.%Y')}"
    return ""
