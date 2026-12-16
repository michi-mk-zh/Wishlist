"""Geschenke: für wen, bis wann, Texte für die Anzeige."""

from datetime import date

from .checks import chf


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
