"""Kategorien und Budget pro Kategorie."""

import calendar
from datetime import date

from .checks import to_number, check_text
from .loans import LOAN_SOURCES, LOAN_CATEGORY
from .money import is_internal


DEFAULT_CATEGORIES = ["Essen", "Ausgang", "Kleider", "Töff", "Handy & Abos", "Ausbildung", "Geschenke",
                      "Sonstiges"]


WISH_CATEGORY = "Wünsche"   # Käufe und Teilzahlungen von Wünschen


def category_of(saving):
    """Die Kategorie eines Eintrags.

    Ohne eigene Kategorie: Käufe von Wünschen -> "Wünsche", andere Ausgaben -> "Sonstiges",
    Einnahmen -> "" (keine).
    """
    if is_internal(saving):
        return ""                      # Umbuchung / Startbetrag: keine Kategorie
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
    used = [category_of(s) for s in savings if s.amount < 0 and not is_internal(s)] + list(budgets or {})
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
        if saving.amount >= 0 or saving.source in LOAN_SOURCES or is_internal(saving):   # keine echten Ausgaben
            continue
        if month and saving.date.strftime("%Y-%m") != month:
            continue
        name = category_of(saving)
        totals[name] = totals.get(name, 0) - saving.amount
    return sorted(((name, round(total, 2)) for name, total in totals.items()), key=lambda pair: -pair[1])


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
