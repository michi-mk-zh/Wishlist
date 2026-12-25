"""Eingaben prüfen (Zahlen, Texte, Daten, Links) und Beträge im Schweizer Format."""

from datetime import date, datetime


def to_number(value, field):
    """Wandelt eine Eingabe in eine Zahl um. Erlaubt auch ein Komma (12,50) und Schweizer
    Schreibweisen wie 1'000, 1'000.- oder "50 CHF".

    Wirft einen ValueError mit verständlicher Meldung, wenn es keine Zahl ist.
    """
    text = str(value).strip()
    if text.upper().endswith("CHF"):
        text = text[:-3]
    for mark in ("'", "’", "`", " "):   # Tausender-Trennzeichen
        text = text.replace(mark, "")
    if text.endswith((".-", ",-", ".–", ",–")):   # 1000.- = 1000 Franken
        text = text[:-2]
    try:
        return float(text.replace(",", "."))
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


def parse_day(value):
    """Datum für einen Kassenbuch-Eintrag: Pflicht und nicht in der Zukunft."""
    day = parse_due(value)
    if day is None:
        raise ValueError("Datum: Bitte ein Datum eingeben, z.B. 16.12.2026.")
    if day > date.today():
        raise ValueError("Datum: Das liegt in der Zukunft.")
    return day


def chf(amount):
    """Formatiert einen Betrag im Schweizer Stil, z.B. 1250.5 -> "1'250.50"."""
    return f"{amount:,.2f}".replace(",", "'")
