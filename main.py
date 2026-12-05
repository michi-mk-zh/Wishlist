from pathlib import Path

from wishlist.logic import balance, missing, open_total, sort_items
from wishlist.storage import load_items, load_savings

# Ordner "data" neben dieser Datei – funktioniert egal, von wo aus man startet
DATA_DIR = Path(__file__).parent / "data"
ITEMS_FILE = DATA_DIR / "items.csv"
SAVINGS_FILE = DATA_DIR / "savings.csv"


if __name__ == "__main__":
    items = load_items(ITEMS_FILE)
    savings = load_savings(SAVINGS_FILE)

    for item in sort_items(items):
        print(f"{item.priority}  {item.name:<12} {item.price:>7.2f} CHF")

    print()
    print(f"Kontostand:      {balance(savings):.2f} CHF")
    print(f"Offene Wünsche:  {open_total(items):.2f} CHF")
    print(f"Fehlt noch:      {missing(items, savings):.2f} CHF")
