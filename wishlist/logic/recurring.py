"""Wiederkehrende Einnahmen und Ausgaben (z.B. Lohn, Abos)."""

import calendar
from datetime import date, timedelta

from ..models import Recurring, Saving
from .checks import to_number, check_text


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
