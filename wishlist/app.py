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
        self.geometry("1100x700")

        # Obere Leiste: unsichtbarer Kasten für die drei Boxen
        self.top_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.top_frame.pack(fill="x", padx=20, pady=(20, 0))

        # Box 1: Kontostand
        self.balance_box = ctk.CTkFrame(self.top_frame)
        self.balance_box.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.balance_label = ctk.CTkLabel(self.balance_box, font=ctk.CTkFont(size=16))
        self.balance_label.pack(padx=20, pady=20)

        # Box 2: Offene Wünsche
        self.open_box = ctk.CTkFrame(self.top_frame)
        self.open_box.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.open_label = ctk.CTkLabel(self.open_box, font=ctk.CTkFont(size=16))
        self.open_label.pack(padx=20, pady=20)

        # Box 3: Fehlt noch
        self.missing_box = ctk.CTkFrame(self.top_frame)
        self.missing_box.pack(side="left", fill="x", expand=True, padx=0)
        self.missing_label = ctk.CTkLabel(self.missing_box, font=ctk.CTkFont(size=16, weight="bold"))
        self.missing_label.pack(padx=20, pady=20)

        # Hauptbereich: links die Liste, rechts die Seitenleiste
        self.main_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.main_frame.pack(fill="both", expand=True, padx=20, pady=20)

        self.left_frame = ctk.CTkFrame(self.main_frame)
        self.left_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))

        self.right_frame = ctk.CTkFrame(self.main_frame)
        self.right_frame.pack(side="right", fill="y")

        placeholder = ctk.CTkLabel(self.right_frame, text="Hier kommt später das Formular hin")
        placeholder.pack(padx=20, pady=20)

        # Tabelle mit allen Wünschen
        scale = ctk.ScalingTracker.get_widget_scaling(self)  # z.B. 1.5 bei 150 % Windows-Skalierung
        style = ttk.Style(self)
        style.configure("Treeview", font=("Segoe UI", -int(14 * scale)), rowheight=int(30 * scale))
        style.configure("Treeview.Heading", font=("Segoe UI", -int(14 * scale), "bold"))

        columns = ("name", "price", "priority", "note")
        self.table = ttk.Treeview(self.left_frame, columns=columns, show="headings", height=10)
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
