"""Rechnen mit dem Geld: Kontostand, zurückgelegt, frei, fehlt noch.

Überall gilt: account=None heisst "alle Konten zusammen", sonst nur dieses eine Konto (seine id).
"""

from .checks import chf


# Einträge, die nur Geld zwischen den eigenen Konten verschieben oder den Anfangsstand setzen.
# Sie ändern den Kontostand, sind aber keine echten Einnahmen oder Ausgaben (z.B. in der Statistik).
INTERNAL_SOURCES = {"transfer": "Umbuchung", "start": "Startbetrag"}


def is_internal(saving):
    """True bei Umbuchungen und Startbeträgen."""
    return saving.source in INTERNAL_SOURCES


def balance(savings, account=None):
    """Summe aller Ein- und Ausgaben (von allen Konten oder von einem Konto)."""
    return sum(s.amount for s in savings if account is None or s.account == account)


def open_total(items):
    """Summe der Preise aller Wünsche, die noch nicht gekauft sind."""
    return sum(item.remaining() for item in items if not item.bought)


def missing(items, savings):
    """Wie viel Geld noch fehlt (negativ = es bleibt etwas übrig)."""
    return open_total(items) - balance(savings)


def reserved_total(items, account=None):
    """Wie viel Geld für offene Wünsche zurückgelegt ist (insgesamt oder auf einem Konto)."""
    return sum(item.reserved for item in items
               if not item.bought and (account is None or item.account == account))


def free_money(items, savings, account=None):
    """Kontostand minus zurückgelegtes Geld = was man noch frei ausgeben kann."""
    return balance(savings, account) - reserved_total(items, account)


def available_for(item, items, savings, account=None):
    """So viel Geld steht für diesen Wunsch bereit: das freie Geld + was für ihn zurückgelegt ist.

    Mit account: nur auf diesem Konto. Das Zurückgelegte zählt nur, wenn es auch auf diesem Konto liegt.
    """
    if account is None:
        return round(free_money(items, savings) + item.reserved, 2)
    own = item.reserved if item.account == account else 0.0
    return round(free_money(items, savings, account) + own, 2)


def insert_saving(savings, saving):
    """Fügt einen Eintrag nach Datum sortiert ein (hinter alle Einträge vom selben Tag).

    Gibt die Stelle zurück, an der er jetzt steht.
    """
    index = len(savings)
    while index > 0 and savings[index - 1].date > saving.date:
        index -= 1
    savings.insert(index, saving)
    return index


def check_free_money(savings, amount, reserved, account=None):
    """Wirft einen ValueError, wenn nicht so viel freies Geld da ist (auf dem Konto, falls angegeben)."""
    free = round(balance(savings, account) - reserved, 2)
    if amount > free:
        raise ValueError(f"Betrag: So viel Geld ist nicht frei – frei sind {chf(free)} CHF.")


def account_problem(items, savings, names=None):
    """Prüft jedes Konto: nie unter 0 und nie weniger, als dort für Wünsche zurückgelegt ist.

    Gibt None zurück, wenn alles stimmt – sonst eine Meldung.
    names: {id: Name} für verständliche Meldungen (sonst "Konto 2").
    """
    ids = sorted({s.account for s in savings} | {item.account for item in items if item.account})
    for account in ids:
        name = (names or {}).get(account, f"Konto {account}")
        money = round(balance(savings, account), 2)
        if money < 0:
            return f"Auf „{name}“ wäre der Kontostand dann {chf(money)} CHF."
        if money < round(reserved_total(items, account), 2):
            return f"Auf „{name}“ wäre dann weniger Geld, als dort für Wünsche zurückgelegt ist."
    return None
