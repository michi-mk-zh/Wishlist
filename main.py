from pathlib import Path

from wishlist.app import WishlistApp

DATA_DIR = Path(__file__).parent / "data"

if __name__ == "__main__":
    app = WishlistApp(DATA_DIR / "items.csv", DATA_DIR / "savings.csv")
    app.mainloop()