import calendar
from datetime import date, datetime, timedelta

from .models import Item, Loan, Recurring, Saving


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


def parse_due(value):
    """Liest ein Datum wie "3.3.2027", "03.03.2027" oder "2027-03-03". Leer = None (kein Datum)."""
    text = str(value or "").strip()
    if not text:
        return None
    for pattern in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, pattern).date()
        except ValueError:
            pass
    raise ValueError(f"Datum: Bitte so schreiben: 03.03.2027 (nicht '{text}').")


def check_link(value):
    """Prüft einen Link zum Produkt. Leer ist erlaubt, sonst muss er mit http:// oder https:// beginnen."""
    link = str(value or "").strip()
    if link and not link.lower().startswith(("http://", "https://")):
        raise ValueError("Link muss mit https:// oder http:// beginnen.")
    return link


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
    return sum(item.remaining() for item in items if not item.bought)


def missing(items, savings):
    """Wie viel Geld noch fehlt (negativ = es bleibt etwas übrig)."""
    return open_total(items) - balance(savings)


def reserved_total(items):
    """Wie viel Geld insgesamt für offene Wünsche zurückgelegt ist."""
    return sum(item.reserved for item in items if not item.bought)


def free_money(items, savings):
    """Kontostand minus zurückgelegtes Geld = was man noch frei ausgeben kann."""
    return balance(savings) - reserved_total(items)


def available_for(item, items, savings):
    """So viel Geld steht für diesen Wunsch bereit: das freie Geld + was für ihn zurückgelegt ist."""
    return round(free_money(items, savings) + item.reserved, 2)


# ---------- Wünsche und Kassenbuch ändern ----------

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


def mark_bought(items, savings, item_id, real_price=None):
    """Markiert einen Wunsch als gekauft und trägt die Ausgabe ins Kassenbuch ein.

    real_price: der echte Preis an der Kasse (wichtig bei geschätzten Preisen).
    Leer lassen = der Preis aus der Liste.
    Das zurückgelegte Geld für diesen Wunsch wird dabei "aufgebraucht".

    Wirft einen ValueError, wenn das Geld nicht reicht (der Kontostand darf nie negativ werden).
    """
    for item in items:
        if item.id == item_id and not item.bought:
            price = item.price
            if real_price is not None:
                price = to_number(real_price, "Preis")
                if price <= 0:
                    raise ValueError("Preis muss grösser als 0 sein.")
            to_pay = round(price - item.paid, 2)   # Teilzahlungen sind schon im Kassenbuch
            if to_pay < 0:
                raise ValueError(f"Preis: Es wurden schon {chf(item.paid)} CHF bezahlt – mehr als dieser Preis.")
            money = available_for(item, items, savings)
            if to_pay > money:
                raise ValueError(f"Dafür reicht das Geld nicht: Es fehlen noch {chf(to_pay - money)} CHF.")
            item.price = price
            item.estimated = False   # jetzt kennen wir den echten Preis
            item.reserved = 0.0      # das zurückgelegte Geld ist jetzt ausgegeben
            item.bought = True
            item.bought_on = date.today()
            if to_pay > 0:
                savings.append(Saving(date.today(), -to_pay, "bought", item.name, category=item.category))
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


def parse_day(value):
    """Datum für einen Kassenbuch-Eintrag: Pflicht und nicht in der Zukunft."""
    day = parse_due(value)
    if day is None:
        raise ValueError("Datum: Bitte ein Datum eingeben, z.B. 16.12.2026.")
    if day > date.today():
        raise ValueError("Datum: Das liegt in der Zukunft.")
    return day


def insert_saving(savings, saving):
    """Fügt einen Eintrag nach Datum sortiert ein (hinter alle Einträge vom selben Tag).

    Gibt die Stelle zurück, an der er jetzt steht.
    """
    index = len(savings)
    while index > 0 and savings[index - 1].date > saving.date:
        index -= 1
    savings.insert(index, saving)
    return index


def add_saving(savings, amount, source, note="", reserved=0.0, category="", day=None):
    """Trägt eine Einzahlung (positiv) oder Ausgabe (negativ) ein.

    day: Datum (date oder Text wie "14.12.2026"); leer = heute.
    reserved: so viel Geld ist für Wünsche zurückgelegt – das darf man nicht für anderes ausgeben.
    Wirft einen ValueError, wenn eine Eingabe ungültig ist oder der Kontostand negativ würde.
    """
    amount = to_number(amount, "Betrag")
    if amount == 0:
        raise ValueError("Betrag darf nicht 0 sein.")
    money = round(balance(savings), 2)
    if amount < 0 and -amount > money:
        raise ValueError(f"So viel Geld ist nicht da: Der Kontostand ist {money:.2f} CHF.")
    if amount < 0 and -amount > round(money - reserved, 2):
        raise ValueError(f"So viel Geld ist nicht frei: Nur {chf(money - reserved)} CHF sind frei, "
                         f"{chf(reserved)} CHF sind für Wünsche zurückgelegt.")
    source = check_text(source, "Quelle")
    if day is None or day == "":
        day = date.today()
    elif not isinstance(day, date):
        day = parse_day(day)

    category = str(category).strip()
    insert_saving(savings, Saving(date=day, amount=amount, source=source, note=str(note).strip(),
                                  category=category))


def edit_saving(items, savings, index, day, amount, source, note="", category=""):
    """Ändert einen Kassenbuch-Eintrag. Gibt seine neue Stelle zurück (er wird nach Datum einsortiert).

    Käufe und Teilzahlungen gehören zu einem Wunsch: dort ändert man nur Datum, Notiz und Kategorie
    (Betrag und Quelle bleiben, sonst würde der Wunsch nicht mehr stimmen).
    Wirft einen ValueError bei falscher Eingabe oder wenn danach zu wenig Geld da wäre.
    """
    if not 0 <= index < len(savings):
        raise ValueError("Diesen Eintrag gibt es nicht.")
    saving = savings[index]
    day = parse_day(day) if not isinstance(day, date) else day
    linked = saving.source in ("bought", "paid") or saving.source in LOAN_SOURCES
    if linked:
        amount, source = saving.amount, saving.source
    else:
        amount = to_number(amount, "Betrag")
        if amount == 0:
            raise ValueError("Betrag darf nicht 0 sein.")
        source = check_text(source, "Quelle")
        money_after = round(balance(savings) - saving.amount + amount, 2)
        if money_after < 0:
            raise ValueError(f"Betrag: Dann wäre der Kontostand {chf(money_after)} CHF.")
        if money_after < round(reserved_total(items), 2):
            raise ValueError("Betrag: Dann wäre weniger Geld da, als für Wünsche zurückgelegt ist.")

    savings.pop(index)
    saving.date, saving.amount, saving.source = day, amount, source
    saving.note = str(note).strip()
    saving.category = str(category).strip()
    return insert_saving(savings, saving)


def sort_items(items):
    """Gibt eine neue Liste zurück, sortiert nach Priorität (1 = zuerst)."""
    return sorted(items, key=lambda item: item.priority)


def chf(amount):
    """Formatiert einen Betrag im Schweizer Stil, z.B. 1250.5 -> "1'250.50"."""
    return f"{amount:,.2f}".replace(",", "'")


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



# ---------- Geschenke ----------

def is_gift(item):
    """True, wenn der Wunsch für jemand anderen ist."""
    return item.for_whom != ""


def display_name(item):
    """Name mit Empfänger, z.B. "Schal (für Mama)" – für Meldungen und Fenstertitel."""
    if is_gift(item):
        return f"{item.name} (für {item.for_whom})"
    return item.name


def gift_text(item):
    """Text fürs Geschenk-Abzeichen, z.B. "für Mama · bis 03.03.2027". Leer, wenn kein Geschenk."""
    if not is_gift(item):
        return ""
    text = f"für {item.for_whom}"
    if item.due:
        text += f" · bis {item.due.strftime('%d.%m.%Y')}"
    return text


def due_gifts(items, today=None, days=30):
    """Offene Geschenke, die in den nächsten `days` Tagen fällig sind (oder schon vorbei).

    Gibt eine Liste von (item, tage_bis_fällig) zurück, das dringendste zuerst.
    """
    today = today or date.today()
    result = []
    for item in items:
        if not item.bought and is_gift(item) and item.due is not None:
            days_left = (item.due - today).days
            if days_left <= days:
                result.append((item, days_left))
    return sorted(result, key=lambda pair: pair[1])


def days_text(days_left):
    """0 -> "heute", 1 -> "morgen", 5 -> "in 5 Tagen", -2 -> "seit 2 Tagen vorbei"."""
    if days_left == 0:
        return "heute"
    if days_left == 1:
        return "morgen"
    if days_left == -1:
        return "seit gestern vorbei"
    if days_left < 0:
        return f"seit {-days_left} Tagen vorbei"
    return f"in {days_left} Tagen"


def price_text(item):
    """Preis für die Tabelle: geschätzte Preise mit "ca." davor."""
    return ("ca. " if item.estimated else "") + chf(item.price)


# ---------- Geld zurücklegen ----------

def reserve(items, savings, item_id, amount):
    """Legt für einen Wunsch ZUSÄTZLICH Geld zurück (z.B. +20). Gibt den neuen Gesamtbetrag zurück.

    Wirft einen ValueError, wenn der Betrag ungültig ist oder nicht genug freies Geld da ist.
    """
    amount = to_number(amount, "Betrag")
    if amount <= 0:
        raise ValueError("Betrag muss grösser als 0 sein.")
    for item in items:
        if item.id == item_id and not item.bought:
            reserve_money(items, savings, item_id, round(item.reserved + amount, 2))
            return item.reserved
    raise ValueError("Diesen offenen Wunsch gibt es nicht.")


def release(items, item_id):
    """Gibt das zurückgelegte Geld eines Wunsches wieder frei. Gibt den freigegebenen Betrag zurück."""
    for item in items:
        if item.id == item_id:
            amount = item.reserved
            item.reserved = 0.0
            return amount
    return 0.0


def reserve_money(items, savings, item_id, amount):
    """Legt für einen Wunsch Geld zurück (amount = neuer Gesamtbetrag, 0 = alles freigeben).

    Das Geld bleibt im Kontostand, ist aber für andere Ausgaben gesperrt.
    Gibt False zurück, wenn es den (offenen) Wunsch nicht gibt.
    Wirft einen ValueError, wenn der Betrag ungültig ist oder nicht genug freies Geld da ist.
    """
    amount = to_number(amount, "Betrag")
    if amount < 0:
        raise ValueError("Betrag darf nicht negativ sein.")
    for item in items:
        if item.id == item_id and not item.bought:
            if amount > item.remaining():
                raise ValueError(f"Mehr als der Preis ({chf(item.remaining())} CHF) braucht es nicht – "
                                 f"noch möglich: {chf(item.remaining() - item.reserved)} CHF.")
            money = available_for(item, items, savings)
            if amount > money:
                raise ValueError(f"So viel Geld ist nicht frei: Frei sind nur {chf(money - item.reserved)} CHF.")
            item.reserved = amount
            return True
    return False


# ---------- Kassenbuch ----------

MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni",
          "Juli", "August", "September", "Oktober", "November", "Dezember"]


def month_name(day):
    """z.B. date(2026, 12, 5) -> "Dezember 2026"."""
    return f"{MONTHS[day.month - 1]} {day.year}"


def monthly_totals(savings):
    """Einnahmen, Ausgaben und Saldo pro Monat – neuester Monat zuerst.

    Gibt eine Liste von Dictionaries zurück:
    {"month": "Dezember 2026", "income": 50.0, "expense": -10.0, "total": 40.0}
    """
    months = {}
    for saving in savings:
        key = (saving.date.year, saving.date.month)
        if key not in months:
            months[key] = {"month": month_name(saving.date), "income": 0.0, "expense": 0.0}
        if saving.amount > 0:
            months[key]["income"] += saving.amount
        else:
            months[key]["expense"] += saving.amount

    result = []
    for key in sorted(months, reverse=True):
        row = months[key]
        row["total"] = row["income"] + row["expense"]
        result.append(row)
    return result


def delete_saving(items, savings, index, loans=None):
    """Löscht den Eintrag an dieser Stelle aus dem Kassenbuch.

    Gehört der Eintrag zu einem Wunsch, wird der Wunsch passend zurückgesetzt:
    - Kauf ("bought") gelöscht -> der Wunsch ist wieder offen
    - Teilzahlung ("paid") gelöscht -> beim Wunsch ist entsprechend weniger bezahlt
    - Verliehen/Geliehen gelöscht -> der ganze Eintrag in "Verliehen" samt Rückzahlungen ist weg
    - Rückzahlung gelöscht -> beim verliehenen Geld ist wieder mehr offen

    Gibt einen kurzen Text zurück, was beim Wunsch geändert wurde ("" = nichts).
    Wirft einen ValueError, wenn danach zu wenig Geld da wäre.
    """
    if not 0 <= index < len(savings):
        raise ValueError("Diesen Eintrag gibt es nicht.")
    saving = savings[index]
    loan = loan_of(loans or [], saving)
    if loan is not None and saving.source in ("lent", "borrowed"):
        return delete_loan(items, savings, loans, loan)
    money_after = round(balance(savings) - saving.amount, 2)
    if money_after < 0:
        raise ValueError(f"Geht nicht: Der Kontostand wäre danach {chf(money_after)} CHF.")
    if money_after < round(reserved_total(items), 2):
        raise ValueError("Geht nicht: Dann wäre weniger Geld da, als für Wünsche zurückgelegt ist.")

    changed = ""
    if loan is not None:   # Rückzahlung gelöscht
        loan.repaid = round(max(0.0, loan.repaid - abs(saving.amount)), 2)
        changed = f"bei {loan.person} sind wieder {chf(loan.open_amount())} CHF offen"
    item = wish_of(items, saving)
    if item is not None and saving.source == "bought":
        item.bought = False
        item.bought_on = None
        changed = f"{item.name} ist wieder offen"
    elif item is not None and saving.source == "paid":
        item.paid = round(max(0.0, item.paid + saving.amount), 2)   # amount ist negativ
        if item.bought and item.price > item.paid:   # war mit "Fertig" abgeschlossen -> wieder offen
            item.bought = False
            item.bought_on = None
        changed = f"bei {item.name} jetzt {chf(item.paid)} CHF bezahlt"
    savings.pop(index)
    return changed


def wish_of(items, saving):
    """Der Wunsch, zu dem ein Kauf oder eine Teilzahlung gehört (oder None).

    Käufe haben als Notiz den Namen des Wunsches, Teilzahlungen "Name" oder "Name – Notiz".
    """
    if saving.source == "bought":
        matches = [item for item in items if item.bought and item.name == saving.note]
    elif saving.source == "paid":
        matches = [item for item in items
                   if saving.note == item.name or saving.note.startswith(item.name + " – ")]
    else:
        return None
    return matches[-1] if matches else None


# ---------- Teilzahlungen ("Teil bezahlen", z.B. Anzahlung oder einzelne Fahrlektionen) ----------

def pay_part(items, savings, item_id, amount, note=""):
    """Bezahlt einen Teil eines Wunsches, z.B. eine Anzahlung oder eine Fahrlektion.

    Das Geld kommt zuerst aus dem, was für diesen Wunsch zurückgelegt ist,
    der Rest aus dem freien Geld. Die Ausgabe kommt ins Kassenbuch (Quelle "paid").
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
            money = available_for(item, items, savings)   # zurückgelegt + frei
            if amount > money:
                raise ValueError(f"Betrag: So viel Geld ist nicht da – möglich sind {chf(money)} CHF.")
            from_reserve = min(item.reserved, amount)
            item.reserved = round(item.reserved - from_reserve, 2)
            item.paid = round(item.paid + amount, 2)
            text = item.name + (f" – {str(note).strip()}" if str(note).strip() else "")
            savings.append(Saving(date.today(), -amount, "paid", text, category=item.category))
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
            item.bought = True
            item.bought_on = date.today()
            return freed
    raise ValueError("Diesen offenen Wunsch gibt es nicht.")


def bought_text(item):
    """z.B. "gekauft am 12.12.2026" (leer, wenn nicht gekauft oder Datum unbekannt)."""
    if item.bought and item.bought_on:
        return f"gekauft am {item.bought_on.strftime('%d.%m.%Y')}"
    return ""


# ---------- Wiederkehrende Einnahmen ----------

EVERY = {"week": "jede Woche", "month": "jeden Monat"}


def next_date(day, every):
    """Das nächste Datum: eine Woche oder einen Monat später.

    Bei Monaten bleibt der Tag gleich – gibt es ihn nicht (31. Februar), nimmt man den letzten Tag.
    """
    if every == "week":
        return day + timedelta(days=7)
    year, month = (day.year + 1, 1) if day.month == 12 else (day.year, day.month + 1)
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(day.day, last_day))


def add_recurring(recurring, amount, source, every, note="", start=None, category=""):
    """Legt etwas Wiederkehrendes an: Einnahme (Betrag positiv) oder Abo/Ausgabe (Betrag negativ).

    Die erste Zahlung trägt man selbst ein, darum ist "next" eine Woche bzw. einen Monat
    nach start (Standard: heute). Gibt den neuen Eintrag zurück.
    """
    amount = to_number(amount, "Betrag")
    if amount == 0:
        raise ValueError("Betrag darf nicht 0 sein.")
    if every not in EVERY:
        raise ValueError("every muss 'week' oder 'month' sein.")
    source = check_text(source, "Quelle")
    entry = Recurring(id=max((r.id for r in recurring), default=0) + 1, amount=amount, source=source,
                      every=every, next=next_date(start or date.today(), every), note=str(note).strip(),
                      category=str(category).strip())
    recurring.append(entry)
    return entry


def delete_recurring(recurring, recurring_id):
    """Entfernt eine wiederkehrende Einnahme (bereits eingetragene Zahlungen bleiben)."""
    for entry in recurring:
        if entry.id == recurring_id:
            recurring.remove(entry)
            return True
    return False


def apply_recurring(recurring, savings, today=None):
    """Trägt alle wiederkehrenden Einnahmen ein, die bis heute fällig waren (auch mehrere verpasste).

    Gibt die Liste der neu eingetragenen Savings zurück.
    """
    today = today or date.today()
    added = []
    for entry in recurring:
        while entry.next <= today:
            # Auch Abos werden eingetragen, wenn wenig Geld da ist – die Firma bucht ja trotzdem ab.
            saving = Saving(entry.next, entry.amount, entry.source, entry.note, auto=True, category=entry.category)
            savings.append(saving)
            added.append(saving)
            entry.next = next_date(entry.next, entry.every)
    savings.sort(key=lambda saving: saving.date)   # Kassenbuch bleibt nach Datum geordnet
    return added


def recurring_text(entry):
    """z.B. "Taschengeld · jede Woche · nächste: 23.12.2026"."""
    return f"{entry.source} · {EVERY[entry.every]} · nächste: {entry.next.strftime('%d.%m.%Y')}"


def subscription_costs(recurring):
    """Was alle wiederkehrenden Ausgaben (Abos) kosten: (pro Monat, pro Jahr).

    Wöchentliche Abos: 52 Wochen im Jahr, also pro Monat 52 / 12 Mal.
    """
    yearly = 0.0
    for entry in recurring:
        if entry.amount < 0:
            times_per_year = 52 if entry.every == "week" else 12
            yearly += -entry.amount * times_per_year
    return round(yearly / 12, 2), round(yearly, 2)


# ---------- Kassenbuch: Filter, Suche, Diagramm ----------

def month_options(savings):
    """Alle Monate mit Einträgen, neuester zuerst: [("2026-12", "Dezember 2026"), …]."""
    keys = sorted({(s.date.year, s.date.month) for s in savings}, reverse=True)
    return [(f"{year}-{month:02d}", month_name(date(year, month, 1))) for year, month in keys]


def filter_savings(savings, kind="Alle", month="", text="", category=""):
    """Einträge nach Art ("Alle", "Einnahmen", "Ausgaben"), Monat ("2026-12" oder ""), Suchtext
    und Kategorie ("" = alle).

    Gibt eine Liste von (Stelle in savings, Saving) zurück – die Stelle braucht man zum Löschen.
    """
    text = text.strip().lower()
    result = []
    for index, saving in enumerate(savings):
        if kind == "Einnahmen" and saving.amount <= 0:
            continue
        if kind == "Ausgaben" and saving.amount >= 0:
            continue
        if month and saving.date.strftime("%Y-%m") != month:
            continue
        if text and text not in saving.source.lower() and text not in saving.note.lower():
            continue
        if category and category_of(saving) != category:
            continue
        result.append((index, saving))
    return result


def balance_by_month(savings, count=6):
    """Für das Diagramm: die letzten `count` Monate mit Einnahmen, Ausgaben und Kontostand am Monatsende.

    Liste von Dictionaries, ältester Monat zuerst. Monate ohne Einträge zählen auch (mit 0).
    """
    if not savings:
        return []
    last = max(s.date for s in savings)
    months = []
    year, month = last.year, last.month
    for _ in range(count):
        months.append((year, month))
        year, month = (year - 1, 12) if month == 1 else (year, month - 1)
    months.reverse()

    result = []
    for year, month in months:
        in_month = [s for s in savings if (s.date.year, s.date.month) == (year, month)]
        end = [s for s in savings if (s.date.year, s.date.month) <= (year, month)]
        result.append({
            "label": MONTHS[month - 1][:3],
            "income": sum(s.amount for s in in_month if s.amount > 0),
            "expense": sum(s.amount for s in in_month if s.amount < 0),
            "balance": sum(s.amount for s in end),
        })
    return result


# ---------- Kategorien ----------

DEFAULT_CATEGORIES = ["Essen", "Ausgang", "Kleider", "Töff", "Handy & Abos", "Ausbildung", "Geschenke",
                      "Sonstiges"]
WISH_CATEGORY = "Wünsche"   # Käufe und Teilzahlungen von Wünschen


def category_of(saving):
    """Die Kategorie eines Eintrags.

    Ohne eigene Kategorie: Käufe von Wünschen -> "Wünsche", andere Ausgaben -> "Sonstiges",
    Einnahmen -> "" (keine).
    """
    if saving.category:
        return saving.category
    if saving.source in LOAN_SOURCES:
        return LOAN_CATEGORY[saving.source]
    if saving.source in ("bought", "paid"):
        return WISH_CATEGORY
    return "Sonstiges" if saving.amount < 0 else ""


def add_category(categories, name):
    """Fügt eine eigene Kategorie hinzu. Wirft ValueError, wenn sie leer ist oder es sie schon gibt."""
    name = check_text(name, "Kategorie")
    if name.lower() in (c.lower() for c in categories):
        raise ValueError(f"Kategorie: „{name}“ gibt es schon.")
    categories.append(name)
    return name


def remove_category(categories, name):
    """Entfernt eine Kategorie aus der Auswahl. Einträge, die sie schon haben, behalten sie."""
    if name in categories:
        categories.remove(name)
        return True
    return False


def set_saving_category(savings, index, category):
    """Ändert die Kategorie eines Kassenbuch-Eintrags."""
    if not 0 <= index < len(savings):
        raise ValueError("Diesen Eintrag gibt es nicht.")
    savings[index].category = check_text(category, "Kategorie")


def all_categories(savings, budgets=None):
    """Die Standard-Kategorien plus alle selbst erfundenen (aus Kassenbuch und Budgets)."""
    names = list(DEFAULT_CATEGORIES)
    used = [category_of(s) for s in savings if s.amount < 0] + list(budgets or {})
    for name in used:
        if name not in names:
            names.append(name)
    return names


def spending_by_category(savings, month=""):
    """Ausgaben pro Kategorie (als positive Zahlen), die grösste zuerst.

    month: "2026-12" für einen Monat, "" für alles. Gibt eine Liste von (Kategorie, Betrag) zurück.
    """
    totals = {}
    for saving in savings:
        if saving.amount >= 0 or saving.source in LOAN_SOURCES:   # Verliehenes ist keine Ausgabe
            continue
        if month and saving.date.strftime("%Y-%m") != month:
            continue
        name = category_of(saving)
        totals[name] = totals.get(name, 0) - saving.amount
    return sorted(((name, round(total, 2)) for name, total in totals.items()), key=lambda pair: -pair[1])


# ---------- Budget pro Kategorie ----------

def set_budget(budgets, category, amount):
    """Setzt das Monatsbudget einer Kategorie. Betrag 0 oder leer = Budget löschen."""
    category = check_text(category, "Kategorie")
    amount = to_number(amount, "Budget") if str(amount).strip() else 0
    if amount < 0:
        raise ValueError("Budget darf nicht negativ sein.")
    if amount == 0:
        budgets.pop(category, None)
    else:
        budgets[category] = amount


def days_left_in_month(today):
    """Wie viele Tage der Monat noch hat – heute mitgezählt (am 16.12. sind es 16)."""
    last_day = calendar.monthrange(today.year, today.month)[1]
    return last_day - today.day + 1


def budget_status(savings, budgets, today=None):
    """Wie es um jedes Budget in diesem Monat steht.

    Liste von Dictionaries: category, budget, spent, left, share (0..), per_day, state
    state: "ok", "warn" (ab 80 %) oder "over" (überzogen).
    """
    today = today or date.today()
    month = today.strftime("%Y-%m")
    spent = dict(spending_by_category(savings, month))
    days = days_left_in_month(today)
    result = []
    for category, budget in budgets.items():
        used = spent.get(category, 0.0)
        left = round(budget - used, 2)
        share = used / budget if budget else 0
        state = "over" if left < 0 else ("warn" if share >= 0.8 else "ok")
        result.append({"category": category, "budget": budget, "spent": used, "left": left, "share": share,
                       "per_day": round(max(left, 0) / days, 2), "state": state})
    return sorted(result, key=lambda row: -row["share"])


def daily_allowance(savings, budgets, today=None):
    """Wie viel man pro Tag noch ausgeben kann: Rest aller Budgets / übrige Tage im Monat."""
    today = today or date.today()
    left = sum(max(row["left"], 0) for row in budget_status(savings, budgets, today))
    return round(left / days_left_in_month(today), 2)


# ---------- Geld verliehen / geliehen ----------

# Spezielle Quellen im Kassenbuch – das sind keine normalen Einnahmen/Ausgaben
LOAN_SOURCES = {"lent": "Verliehen", "repaid": "Zurückbekommen", "borrowed": "Geliehen", "payback": "Zurückbezahlt"}
LOAN_CATEGORY = {"lent": "Verliehen", "repaid": "Verliehen", "borrowed": "Geliehen", "payback": "Geliehen"}


def source_label(saving):
    """Lesbarer Name für spezielle Quellen im Kassenbuch (z.B. "bought" -> "Kauf")."""
    return {"bought": "Kauf", "paid": "Teilzahlung", **LOAN_SOURCES}.get(saving.source, saving.source)


def check_free_money(savings, amount, reserved):
    """Wirft einen ValueError, wenn nicht so viel freies Geld da ist."""
    free = round(balance(savings) - reserved, 2)
    if amount > free:
        raise ValueError(f"Betrag: So viel Geld ist nicht frei – frei sind {chf(free)} CHF.")


def lend_money(loans, savings, person, amount, kind, day=None, note="", reserved=0.0):
    """Trägt verliehenes ("lent") oder geliehenes ("borrowed") Geld ein. Gibt den neuen Eintrag zurück.

    Das Geld geht wirklich weg bzw. kommt dazu – darum gibt es auch einen Eintrag im Kassenbuch.
    """
    person = check_text(person, "Person")
    amount = to_number(amount, "Betrag")
    if amount <= 0:
        raise ValueError("Betrag muss grösser als 0 sein.")
    if kind not in ("lent", "borrowed"):
        raise ValueError("kind muss 'lent' oder 'borrowed' sein.")
    day = day if isinstance(day, date) else (parse_day(day) if day else date.today())
    if kind == "lent":
        check_free_money(savings, amount, reserved)
    loan = Loan(id=max((loan.id for loan in loans), default=0) + 1, person=person, amount=amount, kind=kind,
                date=day, note=str(note).strip())
    loans.append(loan)
    text = person + (f" – {loan.note}" if loan.note else "")
    insert_saving(savings, Saving(day, -amount if kind == "lent" else amount, kind, text,
                                  category=LOAN_CATEGORY[kind], ref=f"loan:{loan.id}"))
    return loan


def repay_loan(loans, savings, loan_id, amount="", day=None, reserved=0.0):
    """Rückzahlung eintragen. amount leer = alles, was noch offen ist. Gibt den Betrag zurück.

    Bei "lent" bekomme ich Geld zurück (Einnahme), bei "borrowed" zahle ich zurück (Ausgabe).
    """
    for loan in loans:
        if loan.id == loan_id:
            open_amount = loan.open_amount()
            amount = open_amount if str(amount).strip() == "" else to_number(amount, "Betrag")
            if amount <= 0:
                raise ValueError("Betrag muss grösser als 0 sein.")
            if amount > open_amount:
                raise ValueError(f"Betrag: Es sind nur noch {chf(open_amount)} CHF offen.")
            if loan.kind == "borrowed":
                check_free_money(savings, amount, reserved)
            day = day if isinstance(day, date) else (parse_day(day) if day else date.today())
            source = "repaid" if loan.kind == "lent" else "payback"
            insert_saving(savings, Saving(day, amount if loan.kind == "lent" else -amount, source, loan.person,
                                          category=LOAN_CATEGORY[source], ref=f"loan:{loan.id}"))
            loan.repaid = round(loan.repaid + amount, 2)
            return amount
    raise ValueError("Diesen Eintrag gibt es nicht.")


def loan_of(loans, saving):
    """Der Eintrag in "Verliehen", zu dem eine Kassenbuch-Zeile gehört (oder None)."""
    if not saving.ref.startswith("loan:"):
        return None
    loan_id = int(saving.ref.split(":")[1])
    return next((loan for loan in loans if loan.id == loan_id), None)


def delete_loan(items, savings, loans, loan):
    """Löscht verliehenes/geliehenes Geld samt allen Kassenbuch-Zeilen dazu (auch Rückzahlungen)."""
    ref = f"loan:{loan.id}"
    linked = [saving for saving in savings if saving.ref == ref]
    money_after = round(balance(savings) - sum(saving.amount for saving in linked), 2)
    if money_after < 0:
        raise ValueError(f"Geht nicht: Der Kontostand wäre danach {chf(money_after)} CHF.")
    if money_after < round(reserved_total(items), 2):
        raise ValueError("Geht nicht: Dann wäre weniger Geld da, als für Wünsche zurückgelegt ist.")
    savings[:] = [saving for saving in savings if saving.ref != ref]   # [:] ändert die Liste selbst
    loans.remove(loan)
    extra = len(linked) - 1
    return f"Eintrag „{loan.person}“ gelöscht" + (f" (samt {extra} Rückzahlung{'en' if extra > 1 else ''})"
                                                    if extra else "")


def loan_totals(loans):
    """(was man mir noch schuldet, was ich noch schulde) – nur offene Beträge."""
    owed_to_me = sum(loan.open_amount() for loan in loans if loan.kind == "lent")
    i_owe = sum(loan.open_amount() for loan in loans if loan.kind == "borrowed")
    return round(owed_to_me, 2), round(i_owe, 2)
