from pathlib import Path

from wishlist.app import WishlistApp
from wishlist.storage import make_backup, prepare_data_dir

# Hier liegen deine Daten – ausserhalb des Projekts, damit auch die Wishlist.exe sie findet.
# Unter Windows z.B. C:\Users\stefa\.wishlist
DATA_DIR = Path.home() / ".wishlist"

# Beim allerersten Start werden die CSV-Dateien aus dem Projektordner "data" dorthin kopiert.
STARTER_DIR = Path(__file__).parent / "data"

if __name__ == "__main__":
    prepare_data_dir(DATA_DIR, STARTER_DIR)
    make_backup(DATA_DIR)   # bei jedem Start eine Kopie nach .wishlist\backup (die letzten 10 bleiben)
    app = WishlistApp(DATA_DIR / "items.csv", DATA_DIR / "savings.csv")
    app.mainloop()
