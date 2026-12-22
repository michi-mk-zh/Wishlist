"""Kassenbuch: Einträge erfassen, bearbeiten, löschen, filtern und pro Monat zusammenzählen."""

from datetime import date

from ..models import Saving
from .checks import to_number, check_text, parse_day, chf
from .money import account_problem, balance, reserved_total, insert_saving, is_internal
from .loans import LOAN_SOURCES, loan_of, delete_loan
from .categories import category_of, spending_by_category


def add_saving(savings, amount, source, note="", reserved=0.0, category="", day=None, account=1):
    """Trägt eine Einzahlung (positiv) oder Ausgabe (negativ) ein.

    day: Datum (date oder Text wie "14.12.2026"); leer = heute.
    account: auf welches Konto (id).
    reserved: so viel Geld ist auf diesem Konto für Wünsche zurückgelegt – das darf man nicht für
    anderes ausgeben.
    Wirft einen ValueError, wenn eine Eingabe ungültig ist oder der Kontostand negativ würde.
    """
    amount = to_number(amount, "Betrag")
    if amount == 0:
        raise ValueError("Betrag darf nicht 0 sein.")
    money = round(balance(savings, account), 2)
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
                                  category=category, account=account))


def is_linked(saving):
    """Gehört der Eintrag zu etwas anderem (Wunsch, verliehenes Geld, Umbuchung, Startbetrag)?

    Dann bleiben Betrag, Quelle und Konto fest.
    """
    return saving.source in ("bought", "paid") or saving.source in LOAN_SOURCES or is_internal(saving)


def transfer_partner(savings, saving):
    """Bei einer Umbuchung: die andere Hälfte (die Zeile auf dem anderen Konto) – sonst None."""
    if saving.source != "transfer" or not saving.ref:
        return None
    return next((other for other in savings if other is not saving and other.ref == saving.ref), None)


def edit_saving(items, savings, index, day, amount, source, note="", category="", account=None, names=None):
    """Ändert einen Kassenbuch-Eintrag. Gibt seine neue Stelle zurück (er wird nach Datum einsortiert).

    Käufe und Teilzahlungen gehören zu einem Wunsch: dort ändert man nur Datum, Notiz und Kategorie
    (Betrag und Quelle bleiben, sonst würde der Wunsch nicht mehr stimmen). Gleich bei Umbuchungen
    (dort ändern sich beide Hälften mit) und Startbeträgen.
    account: anderes Konto (None = bleibt). names: {id: Name} für die Fehlermeldungen.
    Wirft einen ValueError bei falscher Eingabe oder wenn danach zu wenig Geld da wäre.
    """
    if not 0 <= index < len(savings):
        raise ValueError("Diesen Eintrag gibt es nicht.")
    saving = savings[index]
    day = parse_day(day) if not isinstance(day, date) else day
    linked = is_linked(saving) and saving.source != "start"    # beim Startbetrag darf man den Betrag ändern
    new_account = saving.account if is_linked(saving) or account is None else account
    if linked:
        amount, source = saving.amount, saving.source
    else:
        amount = to_number(amount, "Betrag")
        if amount == 0:
            raise ValueError("Betrag darf nicht 0 sein.")
        if saving.source == "start":     # Startbetrag: nur der Betrag ist änderbar, er muss positiv sein
            if amount < 0:
                raise ValueError("Betrag: Der Startbetrag muss grösser als 0 sein (sonst den Eintrag löschen).")
            source = "start"
        else:
            source = check_text(source, "Quelle")
        money_after = round(balance(savings) - saving.amount + amount, 2)
        if money_after < 0:
            raise ValueError(f"Betrag: Dann wäre der Kontostand {chf(money_after)} CHF.")
        if money_after < round(reserved_total(items), 2):
            raise ValueError("Betrag: Dann wäre weniger Geld da, als für Wünsche zurückgelegt ist.")
        # Auch jedes einzelne Konto muss stimmen: zur Probe mit einer geänderten Kopie rechnen
        trial = [Saving(saving.date, amount, source, account=new_account) if s is saving else s for s in savings]
        problem = account_problem(items, trial, names, before=savings)
        if problem:
            raise ValueError("Betrag: " + problem)

    partner = transfer_partner(savings, saving)
    savings.pop(index)
    saving.date, saving.amount, saving.source = day, amount, source
    saving.account = new_account
    saving.note = str(note).strip()
    saving.category = "" if is_internal(saving) else str(category).strip()
    if partner is not None:   # die andere Hälfte der Umbuchung bekommt dasselbe Datum und dieselbe Notiz
        savings.remove(partner)
        partner.date, partner.note = day, saving.note
        insert_saving(savings, partner)
    insert_saving(savings, saving)
    return savings.index(saving)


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
        if is_internal(saving):
            continue   # Umbuchungen und Startbeträge sind weder Einnahme noch Ausgabe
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


def delete_saving(items, savings, index, loans=None, names=None):
    """Löscht den Eintrag an dieser Stelle aus dem Kassenbuch.

    Gehört der Eintrag zu einem Wunsch, wird der Wunsch passend zurückgesetzt:
    - Kauf ("bought") gelöscht -> der Wunsch ist wieder offen
    - Teilzahlung ("paid") gelöscht -> beim Wunsch ist entsprechend weniger bezahlt
    - Verliehen/Geliehen gelöscht -> der ganze Eintrag in "Verliehen" samt Rückzahlungen ist weg
    - Rückzahlung gelöscht -> beim verliehenen Geld ist wieder mehr offen
    - Umbuchung gelöscht -> beide Hälften sind weg (das Geld ist wieder auf dem alten Konto)

    Gibt einen kurzen Text zurück, was beim Wunsch geändert wurde ("" = nichts).
    Wirft einen ValueError, wenn danach zu wenig Geld da wäre.
    """
    if not 0 <= index < len(savings):
        raise ValueError("Diesen Eintrag gibt es nicht.")
    saving = savings[index]
    loan = loan_of(loans or [], saving)
    if loan is not None and saving.source in ("lent", "borrowed"):
        return delete_loan(items, savings, loans, loan, names)
    partner = transfer_partner(savings, saving)
    if saving.source == "bought" and saving.ref.startswith("buy:"):
        # Ein Kauf von mehreren Konten hat mehrere Zeilen (gleiche ref) – sie gehören zusammen
        rest = [s for s in savings if s.ref != saving.ref]
        problem = account_problem(items, rest, names, before=savings)
        if problem:
            raise ValueError("Geht nicht: " + problem)
        item = wish_of(items, saving)
        savings[:] = rest
        if item is None:
            return ""
        item.bought = False
        item.bought_on = None
        return f"{item.name} ist wieder offen"
    if partner is not None:
        rest = [s for s in savings if s is not saving and s is not partner]
        problem = account_problem(items, rest, names, before=savings)
        if problem:
            raise ValueError("Geht nicht: " + problem)
        savings[:] = rest
        return "Umbuchung ganz rückgängig gemacht"
    money_after = round(balance(savings) - saving.amount, 2)
    if money_after < 0:
        raise ValueError(f"Geht nicht: Der Kontostand wäre danach {chf(money_after)} CHF.")
    if money_after < round(reserved_total(items), 2):
        raise ValueError("Geht nicht: Dann wäre weniger Geld da, als für Wünsche zurückgelegt ist.")
    problem = account_problem(items, savings[:index] + savings[index + 1:], names, before=savings)
    if problem:
        raise ValueError("Geht nicht: " + problem)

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


def month_options(savings):
    """Alle Monate mit Einträgen, neuester zuerst: [("2026-12", "Dezember 2026"), …]."""
    keys = sorted({(s.date.year, s.date.month) for s in savings}, reverse=True)
    return [(f"{year}-{month:02d}", month_name(date(year, month, 1))) for year, month in keys]


def filter_savings(savings, kind="Alle", month="", text="", category="", account=None):
    """Einträge nach Art ("Alle", "Einnahmen", "Ausgaben"), Monat ("2026-12" oder ""), Suchtext,
    Kategorie ("" = alle) und Konto (None = alle Konten).

    Umbuchungen erscheinen bei "Alle Konten" nur einmal (die Hälfte, die vom Konto abgeht),
    bei einem einzelnen Konto die Hälfte dieses Kontos. Bei "Einnahmen"/"Ausgaben" sind sie nicht dabei.
    Gibt eine Liste von (Stelle in savings, Saving) zurück – die Stelle braucht man zum Löschen.
    """
    text = text.strip().lower()
    result = []
    for index, saving in enumerate(savings):
        if account is not None and saving.account != account:
            continue
        if account is None and saving.source == "transfer" and saving.amount > 0:
            continue
        if kind in ("Einnahmen", "Ausgaben") and is_internal(saving):
            continue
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


def add_months(key, count):
    """Monate weiterzählen: add_months("2026-11", 3) -> "2027-02" (negativ = zurück)."""
    year, month = (int(part) for part in key.split("-"))
    total = year * 12 + (month - 1) + count
    return f"{total // 12}-{total % 12 + 1:02d}"


def chart_window(savings, count, end=""):
    """Welche Monate zeigt das Diagramm? Gibt (end, kann_zurück, kann_vor) zurück.

    end: letzter angezeigter Monat ("2026-10"); leer = Monat des neuesten Eintrags.
    Man kann zurück, solange der erste Eintrag noch nicht im Bild ist, und vor bis zum neuesten Monat.
    """
    if not savings:
        return "", False, False
    newest = max(s.date for s in savings).strftime("%Y-%m")
    oldest = min(s.date for s in savings).strftime("%Y-%m")
    if count is None:
        return newest, False, False
    end = min(end or newest, newest)
    earliest_end = min(add_months(oldest, count - 1), newest)   # weiter zurück wäre leer
    end = max(end, earliest_end)
    return end, end > earliest_end, end < newest


def only_account(savings, account):
    """Nur die Einträge eines Kontos (account=None: alle)."""
    return [s for s in savings if account is None or s.account == account]


def balance_by_month(savings, count=6, end="", account=None):
    """Für das Diagramm: `count` Monate bis und mit `end` mit Einnahmen, Ausgaben und Kontostand am Monatsende.

    end: z.B. "2026-10"; leer = Monat des neuesten Eintrags.
    count=None: alle Monate vom ersten bis zum letzten Eintrag.
    Liste von Dictionaries, ältester Monat zuerst. Monate ohne Einträge zählen auch (mit 0).
    "key" ist z.B. "2026-12" – gleich wie beim Monatsfilter, darum kann man einen Balken anklicken.
    account: nur dieses Konto. Umbuchungen und Startbeträge zählen beim Kontostand, aber nicht als
    Einnahme oder Ausgabe.
    """
    savings = only_account(savings, account)
    if not savings:
        return []
    last = max(s.date for s in savings)
    first = min(s.date for s in savings)
    months = []
    year, month = last.year, last.month
    if end and count is not None:
        year, month = (int(part) for part in end.split("-"))
    while True:
        months.append((year, month))
        if count is not None and len(months) >= count:
            break
        if count is None and (year, month) <= (first.year, first.month):
            break
        year, month = (year - 1, 12) if month == 1 else (year, month - 1)
    months.reverse()

    result = []
    for year, month in months:
        in_month = [s for s in savings if (s.date.year, s.date.month) == (year, month) and not is_internal(s)]
        end = [s for s in savings if (s.date.year, s.date.month) <= (year, month)]
        result.append({
            "key": f"{year}-{month:02d}",
            "year": year,
            "label": MONTHS[month - 1][:3],
            "income": sum(s.amount for s in in_month if s.amount > 0),
            "expense": sum(s.amount for s in in_month if s.amount < 0),
            "balance": sum(s.amount for s in end),
        })
    return result


def month_overview(savings, month="", account=None):
    """Zusammenfassung für die Zeile über der Tabelle.

    month: "2026-12" für einen Monat oder "" für die ganze Zeit. Gibt ein Dictionary zurück:
    name, income, expense (negativ), saved (= income + expense), count, top (Kategorie, Betrag) oder None,
    previous (Name und Ausgaben des Vormonats) oder None, months (Anzahl Monate, für den Durchschnitt).
    account: nur dieses Konto (None = alle). Umbuchungen und Startbeträge zählen nicht mit.
    """
    all_months = len(balance_by_month(savings, None, account=account))
    savings = [s for s in only_account(savings, account) if not is_internal(s)]
    if month:
        year, number = (int(part) for part in month.split("-"))
        chosen = [s for s in savings if (s.date.year, s.date.month) == (year, number)]
        name = month_name(date(year, number, 1))
    else:
        chosen = list(savings)
        name = "Gesamte Zeit"
    income = round(sum(s.amount for s in chosen if s.amount > 0), 2)
    expense = round(sum(s.amount for s in chosen if s.amount < 0), 2)
    spending = spending_by_category(savings, month)
    previous = None
    if month:
        year, number = (year - 1, 12) if number == 1 else (year, number - 1)
        before = [s for s in savings if (s.date.year, s.date.month) == (year, number)]
        if before:
            previous = {"name": month_name(date(year, number, 1)),
                        "expense": round(sum(s.amount for s in before if s.amount < 0), 2)}
    return {
        "name": name,
        "income": income,
        "expense": expense,
        "saved": round(income + expense, 2),
        "count": len(chosen),
        "top": spending[0] if spending else None,
        "previous": previous,
        "months": all_months,
    }
