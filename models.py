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

    @classmethod
    def from_row(cls, row):
        """Macht aus einer CSV-Zeile (Dictionary mit Text) ein Item."""
        return cls(
            id=int(row["id"]),
            name=row["item"],
            price=float(row["price"]),
            priority=int(row["priority"]),
            bought=row["bought"] == "yes",
            note=row["note"],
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
        }


@dataclass
class Saving:
    """Eine Ein- oder Auszahlung aus savings.csv."""
    date: date
    amount: float  # positiv = Einnahme, negativ = Ausgabe
    source: str
    note: str = ""

    @classmethod
    def from_row(cls, row):
        """Macht aus einer CSV-Zeile (Dictionary mit Text) ein Saving."""
        return cls(
            date=date.fromisoformat(row["date"]),
            amount=float(row["amount"]),
            source=row["source"],
            note=row["note"],
        )

    def to_row(self):
        """Macht aus dem Saving wieder eine CSV-Zeile (Dictionary mit Text)."""
        return {
            "date": self.date.isoformat(),
            "amount": f"{self.amount:.2f}",
            "source": self.source,
            "note": self.note,
        }
