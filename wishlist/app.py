from tkinter import ttk

import customtkinter as ctk

from .logic import balance, missing, open_total, sort_items
from .storage import load_items, load_savings


class WishlistApp(ctk.CTk):
    """Das Hauptfenster der Wunschliste."""

    def __init__(self, items_file, savings_file):
        super().__init__()

        # Wo die Daten liegen – merken, damit wir später auch speichern können
        self.items_file = items_file
        self.savings_file = savings_file
        self.items = load_items(items_file)
        self.savings = load_savings(savings_file)

        # Fenster einrichten
        self.title("Wishlist")
        self.geometry("700x450")

        # Übersicht oben: drei Beschriftungen (Labels)
        self.balance_label = ctk.CTkLabel(self, font=ctk.CTkFont(size=16))
        self.balance_label.pack(pady=(20, 4))

        self.open_label = ctk.CTkLabel(self, font=ctk.CTkFont(size=16))
        self.open_label.pack(pady=4)

        self.missing_label = ctk.CTkLabel(self, font=ctk.CTkFont(size=16, weight="bold"))
        self.missing_label.pack(pady=4)

        # Tabelle mit allen Wünschen
        scale = ctk.ScalingTracker.get_widget_scaling(self)  # z.B. 1.5 bei 150 % Windows-Skalierung
        style = ttk.Style(self)
        style.configure("Treeview", font=("Segoe UI", -int(14 * scale)), rowheight=int(30 * scale))
        style.configure("Treeview.Heading", font=("Segoe UI", -int(14 * scale), "bold"))

        columns = ("name", "price", "priority", "note")
        self.table = ttk.Treeview(self, columns=columns, show="headings", height=10)
        self.table.heading("name", text="Wunsch")
        self.table.heading("price", text="Preis (CHF)")
        self.table.heading("priority", text="Priorität")
        self.table.heading("note", text="Notiz")
        self.table.column("price", width=int(100 * scale), anchor="e")
        self.table.column("priority", width=int(80 * scale), anchor="center")
        self.table.pack(fill="both", expand=True, padx=20, pady=20)

        self.update_summary()
        self.update_table()

    def update_summary(self):
        """Rechnet die drei Zahlen neu aus und zeigt sie an."""
        self.balance_label.configure(text=f"Kontostand: {balance(self.savings):.2f} CHF")
        self.open_label.configure(text=f"Offene Wünsche: {open_total(self.items):.2f} CHF")
        self.missing_label.configure(text=f"Fehlt noch: {missing(self.items, self.savings):.2f} CHF")

    def update_table(self):
        """Leert die Tabelle und füllt sie neu mit allen Wünschen."""
        self.table.delete(*self.table.get_children())
        for item in sort_items(self.items):
            self.table.insert("", "end", iid=str(item.id),
                              values=(item.name, f"{item.price:.2f}", item.priority, item.note))
