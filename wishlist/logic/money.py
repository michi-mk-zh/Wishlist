"""Rechnen mit dem Geld: Kontostand, zurückgelegt, frei, fehlt noch."""

from .checks import chf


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


def insert_saving(savings, saving):
    """Fügt einen Eintrag nach Datum sortiert ein (hinter alle Einträge vom selben Tag).

    Gibt die Stelle zurück, an der er jetzt steht.
    """
    index = len(savings)
    while index > 0 and savings[index - 1].date > saving.date:
        index -= 1
    savings.insert(index, saving)
    return index


def check_free_money(savings, amount, reserved):
    """Wirft einen ValueError, wenn nicht so viel freies Geld da ist."""
    free = round(balance(savings) - reserved, 2)
    if amount > free:
        raise ValueError(f"Betrag: So viel Geld ist nicht frei – frei sind {chf(free)} CHF.")
