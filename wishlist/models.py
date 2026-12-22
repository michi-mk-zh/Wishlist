from dataclasses import dataclass, field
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
    reserves: dict = field(default_factory=dict)   # wo das Zurückgelegte liegt: {Konto-id: Betrag}
    deleted_on: date | None = None   # nur im Papierkorb (trash.csv): wann gelöscht

    # Die Spalten in items.csv (in dieser Reihenfolge)
    FIELDS = ["id", "item", "price", "priority", "bought", "note", "for", "reserved", "estimated", "due",
              "link", "bought_on", "paid", "category", "reserves", "deleted_on"]

    @classmethod
    def from_row(cls, row):
        """Macht aus einer CSV-Zeile (Dictionary mit Text) ein Item.

        Die neuen Spalten holen wir mit .get(): So funktionieren auch alte CSV-Dateien,
        in denen es "for", "reserved" und "estimated" noch gar nicht gibt.
        """
        reserved = float(row.get("reserved") or 0)
        # "reserves" sieht so aus: "1:2000.00;2:500.00" (Konto 1: 2000, Konto 2: 500).
        # Alte Dateien ohne diese Spalte: alles Zurückgelegte liegt auf dem ersten Konto (siehe __post_init__).
        reserves = {}
        for part in (row.get("reserves") or "").split(";"):
            if part.strip():
                account, amount = part.split(":")
                reserves[int(account)] = float(amount)
        if not reserves and reserved > 0 and row.get("reserve_account"):
            reserves = {int(row["reserve_account"]): reserved}   # Format der ersten v1.1-Version
        return cls(
            id=int(row["id"]),
            name=row["item"],
            price=float(row["price"]),
            priority=int(row["priority"]),
            bought=row["bought"] == "yes",
            note=row.get("note") or "",
            for_whom=row.get("for") or "",
            reserved=reserved,
            estimated=row.get("estimated") == "yes",
            due=date.fromisoformat(row["due"]) if row.get("due") else None,
            link=row.get("link") or "",
            bought_on=date.fromisoformat(row["bought_on"]) if row.get("bought_on") else None,
            paid=float(row.get("paid") or 0),
            category=row.get("category") or "",
            reserves=reserves,
            deleted_on=date.fromisoformat(row["deleted_on"]) if row.get("deleted_on") else None,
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
            "reserves": ";".join(f"{account}:{amount:.2f}" for account, amount in self.reserves.items()),
            "deleted_on": self.deleted_on.isoformat() if self.deleted_on else "",
        }

    def __post_init__(self):
        # Zurückgelegtes Geld ohne Konto (alte Daten, Tests): liegt auf dem ersten Konto
        if self.reserved > 0 and not self.reserves:
            self.reserves = {1: self.reserved}
        self.reserved = round(sum(self.reserves.values()), 2)

    def reserved_on(self, account):
        """Wie viel für diesen Wunsch auf einem Konto zurückgelegt ist."""
        return self.reserves.get(account, 0.0)

    def set_reserve(self, account, amount):
        """Zurückgelegtes auf einem Konto setzen (0 = dort nichts mehr). Die Summe "reserved" stimmt danach."""
        amount = round(amount, 2)
        if amount > 0:
            self.reserves[account] = amount
        else:
            self.reserves.pop(account, None)
        self.reserved = round(sum(self.reserves.values()), 2)

    def clear_reserves(self):
        """Alles Zurückgelegte weg (gekauft, erledigt oder freigegeben)."""
        self.reserves = {}
        self.reserved = 0.0

    def shrink_reserves(self, limit):
        """Höchstens `limit` zurückgelegt lassen – das Zuviel wird zuerst beim zuletzt genannten Konto abgezogen."""
        over = round(self.reserved - limit, 2)
        for account in reversed(list(self.reserves)):
            if over <= 0:
                break
            take = min(over, self.reserves[account])
            self.set_reserve(account, self.reserves[account] - take)
            over = round(over - take, 2)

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
    account: int = 1    # auf welchem Konto (alte Dateien ohne Spalte: das erste Konto)

    FIELDS = ["date", "amount", "source", "note", "auto", "category", "ref", "account"]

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
            account=int(row.get("account") or 1),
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
            "account": str(self.account),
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
    account: int = 1       # auf welches Konto es kommt bzw. von welchem es abgeht

    FIELDS = ["id", "amount", "source", "every", "next", "note", "category", "paused", "account"]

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
            account=int(row.get("account") or 1),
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
            "account": str(self.account),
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
    account: int = 1      # über welches Konto das Geld ging (Rückzahlungen kommen standardmässig dorthin)

    FIELDS = ["id", "person", "amount", "kind", "date", "note", "repaid", "account"]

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
            account=int(row.get("account") or 1),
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
            "account": str(self.account),
        }


@dataclass
class Account:
    """Ein Konto aus accounts.csv, z.B. Bankkonto, Sparkonto oder Bargeld.

    Der Kontostand steht nicht hier: Er ist die Summe aller Kassenbuch-Einträge mit diesem Konto.
    """
    id: int
    name: str
    kind: str = "bank"      # "bank", "spar", "bar" oder "andere" – bestimmt nur Farbe und Beschriftung
    archived: bool = False  # archiviert = wird nicht mehr angezeigt, alte Einträge bleiben

    FIELDS = ["id", "name", "kind", "archived"]

    @classmethod
    def from_row(cls, row):
        return cls(
            id=int(row["id"]),
            name=row["name"],
            kind=row.get("kind") or "bank",
            archived=row.get("archived") == "yes",
        )

    def to_row(self):
        return {
            "id": str(self.id),
            "name": self.name,
            "kind": self.kind,
            "archived": "yes" if self.archived else "no",
        }
