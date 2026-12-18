from dataclasses import dataclass
from datetime import date


@dataclass
class Item:
    """Ein Wunsch aus items.csv."""
    id: int
    name: str
    price: float
    priority: int  # 1 = am wichtigsten
    bought: bool
    note: str = ""
    for_whom: str = ""       # leer = für mich, sonst Geschenk für diese Person
    reserved: float = 0.0    # so viel Geld ist schon für diesen Wunsch zurückgelegt
    estimated: bool = False  # True = Preis ist nur geschätzt ("ca.")
    due: date | None = None  # Geschenke: bis wann man es braucht (None = egal)
    link: str = ""               # Link zum Produkt im Internet (optional)
    bought_on: date | None = None  # wann gekauft
    paid: float = 0.0            # schon in Teilen bezahlt (z.B. Anzahlung, Fahrlektionen)
    category: str = ""           # z.B. "Töff" – Käufe und Teilzahlungen bekommen dann diese Kategorie

    # Die Spalten in items.csv (in dieser Reihenfolge)
    FIELDS = ["id", "item", "price", "priority", "bought", "note", "for", "reserved", "estimated", "due",
              "link", "bought_on", "paid", "category"]

    @classmethod
    def from_row(cls, row):
        """Macht aus einer CSV-Zeile (Dictionary mit Text) ein Item.

        Die neuen Spalten holen wir mit .get(): So funktionieren auch alte CSV-Dateien,
        in denen es "for", "reserved" und "estimated" noch gar nicht gibt.
        """
        return cls(
            id=int(row["id"]),
            name=row["item"],
            price=float(row["price"]),
            priority=int(row["priority"]),
            bought=row["bought"] == "yes",
            note=row.get("note") or "",
            for_whom=row.get("for") or "",
            reserved=float(row.get("reserved") or 0),
            estimated=row.get("estimated") == "yes",
            due=date.fromisoformat(row["due"]) if row.get("due") else None,
            link=row.get("link") or "",
            bought_on=date.fromisoformat(row["bought_on"]) if row.get("bought_on") else None,
            paid=float(row.get("paid") or 0),
            category=row.get("category") or "",
        )

    def to_row(self):
        """Macht aus dem Item wieder eine CSV-Zeile (Dictionary mit Text)."""
        return {
            "id": str(self.id),
            "item": self.name,
            "price": f"{self.price:.2f}",
            "priority": str(self.priority),
            "bought": "yes" if self.bought else "no",
            "note": self.note,
            "for": self.for_whom,
            "reserved": f"{self.reserved:.2f}",
            "estimated": "yes" if self.estimated else "no",
            "due": self.due.isoformat() if self.due else "",
            "link": self.link,
            "bought_on": self.bought_on.isoformat() if self.bought_on else "",
            "paid": f"{self.paid:.2f}",
            "category": self.category,
        }

    def remaining(self):
        """Was noch zu bezahlen ist: Preis minus das, was schon in Teilen bezahlt wurde."""
        return round(self.price - self.paid, 2)


@dataclass
class Saving:
    """Eine Ein- oder Auszahlung aus savings.csv."""
    date: date
    amount: float  # positiv = Einnahme, negativ = Ausgabe
    source: str
    note: str = ""
    auto: bool = False  # True = automatisch eingetragen (wiederkehrende Einnahme/Ausgabe)
    category: str = ""  # z.B. "Ausgang"
    ref: str = ""       # gehört zu etwas anderem, z.B. "loan:3" = zum verliehenen Geld Nr. 3

    FIELDS = ["date", "amount", "source", "note", "auto", "category", "ref"]

    @classmethod
    def from_row(cls, row):
        """Macht aus einer CSV-Zeile (Dictionary mit Text) ein Saving."""
        return cls(
            date=date.fromisoformat(row["date"]),
            amount=float(row["amount"]),
            source=row["source"],
            note=row.get("note") or "",
            auto=row.get("auto") == "yes",
            category=row.get("category") or "",
            ref=row.get("ref") or "",
        )

    def to_row(self):
        """Macht aus dem Saving wieder eine CSV-Zeile (Dictionary mit Text)."""
        return {
            "date": self.date.isoformat(),
            "amount": f"{self.amount:.2f}",
            "source": self.source,
            "note": self.note,
            "auto": "yes" if self.auto else "no",
            "category": self.category,
            "ref": self.ref,
        }


@dataclass
class Recurring:
    """Etwas Wiederkehrendes aus recurring.csv: Einnahme (z.B. jede Woche 20 CHF Taschengeld)
    oder Ausgabe/Abo (Betrag negativ, z.B. jeden Monat −25 CHF Handy-Abo)."""
    id: int
    amount: float     # positiv = Einnahme, negativ = Ausgabe (Abo)
    source: str
    every: str        # "week" oder "month"
    next: date        # wann sie das nächste Mal eingetragen wird
    note: str = ""
    category: str = ""
    paused: bool = False   # pausiert = wird im Moment nicht eingetragen

    FIELDS = ["id", "amount", "source", "every", "next", "note", "category", "paused"]

    @classmethod
    def from_row(cls, row):
        return cls(
            id=int(row["id"]),
            amount=float(row["amount"]),
            source=row["source"],
            every=row["every"],
            next=date.fromisoformat(row["next"]),
            note=row.get("note") or "",
            category=row.get("category") or "",
            paused=row.get("paused") == "yes",   # alte Dateien ohne Spalte: nicht pausiert
        )

    def to_row(self):
        return {
            "id": str(self.id),
            "amount": f"{self.amount:.2f}",
            "source": self.source,
            "every": self.every,
            "next": self.next.isoformat(),
            "note": self.note,
            "category": self.category,
            "paused": "yes" if self.paused else "no",
        }


@dataclass
class Loan:
    """Verliehenes oder geliehenes Geld aus loans.csv.

    kind "lent":     ich habe jemandem Geld gegeben – die Person schuldet es mir
    kind "borrowed": ich habe Geld bekommen – ich schulde es der Person
    """
    id: int
    person: str
    amount: float
    kind: str
    date: date
    note: str = ""
    repaid: float = 0.0   # so viel ist schon zurückbezahlt

    FIELDS = ["id", "person", "amount", "kind", "date", "note", "repaid"]

    def open_amount(self):
        """Was noch offen ist."""
        return round(self.amount - self.repaid, 2)

    @classmethod
    def from_row(cls, row):
        return cls(
            id=int(row["id"]),
            person=row["person"],
            amount=float(row["amount"]),
            kind=row["kind"],
            date=date.fromisoformat(row["date"]),
            note=row.get("note") or "",
            repaid=float(row.get("repaid") or 0),
        )

    def to_row(self):
        return {
            "id": str(self.id),
            "person": self.person,
            "amount": f"{self.amount:.2f}",
            "kind": self.kind,
            "date": self.date.isoformat(),
            "note": self.note,
            "repaid": f"{self.repaid:.2f}",
        }
