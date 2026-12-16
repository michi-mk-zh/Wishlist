import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

from wishlist.gui.app import WishlistApp
from wishlist.storage import backup_time, check_data, make_backup, newest_good_backup, prepare_data_dir, restore_backup

# Hier liegen deine Daten – ausserhalb des Projekts, damit auch die Wishlist.exe sie findet.
# Unter Windows z.B. C:\Users\stefa\.wishlist
DATA_DIR = Path.home() / ".wishlist"

# Beim allerersten Start werden die CSV-Dateien aus dem Projektordner "data" dorthin kopiert.
STARTER_DIR = Path(__file__).parent / "data"


def repair_if_broken(data_dir):
    """Ist eine Datei kaputt, bietet die App an, das letzte funktionierende Backup zu laden.

    Gibt False zurück, wenn die App nicht starten kann.
    """
    problem = check_data(data_dir)
    if problem is None:
        return True

    window = tk.Tk()
    window.withdraw()   # nur die Meldung zeigen, kein leeres Fenster
    good = newest_good_backup(data_dir)
    if good is not None:
        answer = messagebox.askyesno(
            "Wishlist – Datei kaputt",
            f"Eine Datendatei lässt sich nicht lesen:\n{problem}\n\n"
            f"Soll das letzte funktionierende Backup vom {backup_time(good):%d.%m.%Y um %H:%M} geladen werden?\n\n"
            "Der kaputte Stand wird vorher noch gesichert.",
        )
        if answer:
            restore_backup(good, data_dir)
            window.destroy()
            return True
    messagebox.showerror(
        "Wishlist – Datei kaputt",
        f"Eine Datendatei lässt sich nicht lesen:\n{problem}\n\n"
        f"Die Dateien liegen hier:\n{data_dir}\n\nDie App wird beendet.",
    )
    window.destroy()
    return False


if __name__ == "__main__":
    prepare_data_dir(DATA_DIR, STARTER_DIR)
    if not repair_if_broken(DATA_DIR):   # zuerst prüfen – sonst würde ein kaputter Stand ins Backup kommen
        sys.exit(1)
    make_backup(DATA_DIR)   # bei jedem Start eine Kopie nach .wishlist\backup (die letzten 10 bleiben)
    app = WishlistApp(DATA_DIR / "items.csv", DATA_DIR / "savings.csv")
    app.mainloop()
