import sys
from pathlib import Path
from tkinter import messagebox, ttk

import customtkinter as ctk

from .logic import (
    add_item,
    add_saving,
    balance,
    chf,
    delete_item,
    edit_item,
    item_status,
    mark_bought,
    missing,
    now_affordable,
    open_total,
    search_items,
    sort_items,
    to_number,
    unmark_bought,
)
from .storage import load_items, load_savings, save_items, save_savings

# Farben (passend zum dunklen Standard-Look von CustomTkinter)
BLUE = "#1f6aa5"
ORANGE = "#f0a35a"
GREEN = "#6cc48a"
GREY_TEXT = "#a3adb8"
BOUGHT_TEXT = "#8b949e"


def resource_path(relative):
    """Pfad zu einer mitgelieferten Datei (z.B. dem Icon).

    In der fertigen Wishlist.exe packt PyInstaller die Dateien in einen temporären Ordner
    (sys._MEIPASS). Beim normalen Starten mit Python ist es der Projektordner.
    """
    base = getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)
    return Path(base) / relative


class WishlistApp(ctk.CTk):
    """Das Hauptfenster der Wunschliste."""

    def __init__(self, items_file, savings_file):
        ctk.set_appearance_mode("dark")
        super().__init__()

        # Wo die Daten liegen – merken, damit wir auch speichern können
        self.items_file = items_file
        self.savings_file = savings_file
        self.items = load_items(items_file)
        self.savings = load_savings(savings_file)

        # Wie die Tabelle gerade angezeigt wird
        self.filter = "Offen"        # "Offen", "Gekauft" oder "Alle"
        self.sort_key = "priority"   # "priority", "name" oder "price"
        self.last_bought_id = None   # für den Button "Letzten Kauf rückgängig"

        # Fenster einrichten
        self.title("Wishlist")
        self.geometry("1150x820")
        icon = resource_path("assets/wishlist.ico")
        if sys.platform == "win32" and icon.exists():
            self.iconbitmap(str(icon))  # eigenes Icon oben links im Fenster und in der Taskleiste
        self.minsize(900, 600)

        self.build_welcome()
        self.build_summary()
        self.build_main_area()
        self.build_list(self.left_frame)
        self.build_sidebar(self.right_frame)


        self.refresh()

    # ---------- Aufbau: Übersicht oben ----------

    def build_welcome(self):
        """Grüner Kasten ganz oben: was man sich jetzt leisten kann."""
        names = now_affordable(self.items, self.savings)
        if not names:
            return  # nichts leistbar -> kein Kasten

        text = "Du hast genug Geld für: " + ", ".join(names[:5])
        if len(names) > 5:
            text += f" und {len(names) - 5} weitere"

        self.welcome_box = ctk.CTkFrame(self, fg_color="#1e3a2a", border_color="#2f6b46", border_width=1)
        self.welcome_box.pack(fill="x", padx=20, pady=(20, 0))

        ctk.CTkLabel(self.welcome_box, text="✓ Jetzt leistbar!", text_color="#9fe0b3",
                     font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=16, pady=(10, 0))
        ctk.CTkLabel(self.welcome_box, text=text, justify="left").pack(anchor="w", padx=16, pady=(0, 10))

        close = ctk.CTkButton(self.welcome_box, text="×", width=32, height=32, fg_color="transparent",
                              hover_color="#2f6b46", text_color="#9fe0b3", command=self.welcome_box.destroy)
        close.place(relx=1.0, x=-8, y=8, anchor="ne")

    def build_summary(self):
        """Drei Boxen nebeneinander + Fortschrittsbalken."""
        self.top_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.top_frame.pack(fill="x", padx=20, pady=(20, 0))
        # drei gleich breite Spalten, egal wie lang die Zahlen sind
        self.top_frame.grid_columnconfigure((0, 1, 2), weight=1, uniform="box")

        self.balance_label = self.make_box("Kontostand", column=0)
        self.open_label = self.make_box("Offene Wünsche", column=1)
        self.missing_label = self.make_box("Fehlt noch", column=2, caption="= Offene Wünsche − Kontostand")
        # Den Titel der dritten Box merken wir uns, weil er sich ändert ("Bleibt übrig")
        self.missing_title = self.last_box_title

        # Fortschrittsbalken: wie viel Prozent der offenen Wünsche schon gespart sind
        progress_row = ctk.CTkFrame(self, fg_color="transparent")
        progress_row.pack(fill="x", padx=20, pady=(14, 0))
        self.progress = ctk.CTkProgressBar(progress_row, height=12)
        self.progress.pack(side="left", fill="x", expand=True)
        self.progress_label = ctk.CTkLabel(progress_row, text_color=GREY_TEXT)
        self.progress_label.pack(side="left", padx=(12, 0))

    def make_box(self, title, column, caption=None):
        """Baut eine Box mit kleinem Titel, grosser Zahl und optionaler Erklärung darunter.

        Gibt das Zahl-Label zurück.
        """
        box = ctk.CTkFrame(self.top_frame)
        box.grid(row=0, column=column, sticky="nsew", padx=(0, 10) if column < 2 else 0)

        title_label = ctk.CTkLabel(box, text=title, text_color=GREY_TEXT, font=ctk.CTkFont(size=14))
        title_label.pack(anchor="w", padx=20, pady=(14, 0))

        value_label = ctk.CTkLabel(box, font=ctk.CTkFont(size=26, weight="bold"))
        value_label.pack(anchor="w", padx=20, pady=(0, 14) if caption is None else 0)

        if caption:
            ctk.CTkLabel(box, text=caption, text_color=GREY_TEXT, font=ctk.CTkFont(size=12)).pack(anchor="w", padx=20, pady=(0, 10))

        self.last_box_title = title_label
        return value_label

    # ---------- Aufbau: Hauptbereich ----------

    def build_main_area(self):
        """Unten: links die Liste, rechts die Seitenleiste."""
        self.main_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.main_frame.pack(fill="both", expand=True, padx=20, pady=20)

        self.right_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.right_frame.pack(side="right", fill="y")

        self.left_frame = ctk.CTkFrame(self.main_frame)
        self.left_frame.pack(side="left", fill="both", expand=True, padx=(0, 16))

    # ---------- Aufbau: Liste links ----------

    def build_list(self, parent):
        """Kopfzeile mit Umschalter, Tabelle und Buttons darunter."""
        # Kopfzeile: Titel links, Umschalter rechts
        header = ctk.CTkFrame(parent, fg_color="transparent")
        header.pack(fill="x", padx=16, pady=(14, 6))
        ctk.CTkLabel(header, text="Meine Wünsche", font=ctk.CTkFont(size=17, weight="bold")).pack(side="left")
        self.filter_switch = ctk.CTkSegmentedButton(
            header, values=["Offen", "Gekauft", "Alle"], command=self.on_filter
        )
        self.filter_switch.set(self.filter)
        self.filter_switch.pack(side="right")

        # Suchfeld: bei jedem Tastendruck wird die Tabelle neu gefiltert
        self.search_entry = ctk.CTkEntry(header, placeholder_text="Suchen …", width=180)
        self.search_entry.pack(side="right", padx=12)
        self.search_entry.bind("<KeyRelease>", lambda event: self.on_search())

        # Tabelle (ttk.Treeview) – dunkel gestylt und an die Windows-Skalierung angepasst
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(
            "Treeview",
            background="#2b2b2b", fieldbackground="#2b2b2b", foreground="#dce4ee",
            bordercolor="#2b2b2b", borderwidth=0,
            font=("Segoe UI", -int(14 * scale)), rowheight=int(32 * scale),
        )
        style.configure(
            "Treeview.Heading",
            background="#3a3a3a", foreground="#dce4ee", relief="flat",
            font=("Segoe UI", -int(14 * scale), "bold"),
        )
        style.map("Treeview", background=[("selected", BLUE)], foreground=[("selected", "#ffffff")])
        style.map("Treeview.Heading", background=[("active", "#474747")])
        style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])  # ohne weissen Rahmen

        table_box = ctk.CTkFrame(parent, fg_color="transparent")
        table_box.pack(fill="both", expand=True, padx=16)

        columns = ("priority", "name", "price", "note", "status")
        self.table = ttk.Treeview(table_box, columns=columns, show="headings", selectmode="browse")
        self.headings = {"priority": "Prio", "name": "Wunsch", "price": "Preis (CHF)", "note": "Notiz",
                         "status": "Status"}
        for key in ("priority", "name", "price"):
            # Klick auf die Überschrift sortiert nach dieser Spalte
            self.table.heading(key, command=lambda k=key: self.on_sort(k))
        self.table.heading("note", text="Notiz", anchor="w")
        self.table.heading("status", text="Status", anchor="e")
        self.table.heading("name", anchor="w")
        self.table.heading("price", anchor="e")
        self.table.column("priority", width=int(60 * scale), anchor="center", stretch=False)
        self.table.column("name", width=int(170 * scale))
        self.table.column("price", width=int(110 * scale), anchor="e", stretch=False)
        self.table.column("note", width=int(130 * scale))
        self.table.column("status", width=int(120 * scale), anchor="e", stretch=False)
        self.table.tag_configure("bought", foreground=BOUGHT_TEXT)
        self.table.tag_configure("even", background="#2b2b2b")
        self.table.tag_configure("odd", background="#323232")
        self.table.bind("<<TreeviewSelect>>", lambda event: self.update_buttons())
        self.table.bind("<Double-1>", lambda event: self.on_edit())  # Doppelklick = bearbeiten

        scrollbar = ctk.CTkScrollbar(table_box, command=self.table.yview)
        self.table.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.table.pack(side="left", fill="both", expand=True)

        # Buttons für die ausgewählte Zeile
        actions = ctk.CTkFrame(parent, fg_color="transparent")
        actions.pack(fill="x", padx=16, pady=14)
        self.buy_button = ctk.CTkButton(actions, text="Als gekauft markieren", command=self.on_buy, height=40)
        self.buy_button.pack(side="left")
        self.delete_button = ctk.CTkButton(
            actions, text="Löschen", command=self.on_delete, height=40,
            fg_color="transparent", border_width=1, border_color="#c0504d",
            text_color="#ff9a94", hover_color="#4a2321",
        )
        self.delete_button.pack(side="left", padx=10)
        self.undo_button = ctk.CTkButton(
            actions, text="↶ Letzten Kauf rückgängig", command=self.on_undo_last, height=40,
            fg_color="#3a3a3a", hover_color="#474747",
        )
        self.undo_button.pack(side="right")

        self.selection_hint = ctk.CTkLabel(parent, text_color=GREY_TEXT, anchor="w")
        self.selection_hint.pack(fill="x", padx=16, pady=(0, 12))

    # ---------- Aufbau: Seitenleiste rechts ----------

    def build_sidebar(self, parent):
        """Zwei Tabs: Wunsch hinzufügen und Geld erfassen."""
        tabs = ctk.CTkTabview(parent, width=360)
        tabs.pack(fill="y", expand=True)
        add_tab = tabs.add("Wunsch hinzufügen")
        money_tab = tabs.add("Geld erfassen")
        ledger_tab = tabs.add("Kassenbuch")

        # --- Tab 1: Wunsch hinzufügen ---
        self.name_entry = self.make_field(add_tab, "Name", "z.B. Fahrradkorb")
        self.price_entry = self.make_field(add_tab, "Preis (CHF)", "z.B. 24,90")

        ctk.CTkLabel(add_tab, text="Priorität (1 = am wichtigsten)", text_color=GREY_TEXT).pack(anchor="w", padx=10, pady=(10, 2))
        self.priority_switch = ctk.CTkSegmentedButton(add_tab, values=["1", "2", "3", "4", "5"])
        self.priority_switch.set("3")
        self.priority_switch.pack(fill="x", padx=10)

        self.note_entry = self.make_field(add_tab, "Notiz (optional)", "z.B. für Mama")
        ctk.CTkButton(add_tab, text="Hinzufügen", command=self.on_add_item, height=40).pack(fill="x", padx=10, pady=(18, 10))

        # Enter in einem dieser Felder = Wunsch hinzufügen
        for entry in (self.name_entry, self.price_entry, self.note_entry):
            entry.bind("<Return>", lambda event: self.on_add_item())

        # --- Tab 2: Geld erfassen ---
        self.money_type = ctk.CTkSegmentedButton(money_tab, values=["Einnahme", "Ausgabe"])
        self.money_type.set("Einnahme")
        self.money_type.pack(fill="x", padx=10, pady=(10, 0))

        self.amount_entry = self.make_field(money_tab, "Betrag (CHF)", "z.B. 20")
        self.source_entry = self.make_field(money_tab, "Quelle", "z.B. pocket money")
        self.money_note_entry = self.make_field(money_tab, "Notiz (optional)", "z.B. weekly")
        ctk.CTkButton(money_tab, text="Eintragen", command=self.on_add_money, height=40).pack(fill="x", padx=10, pady=(18, 10))

        # Enter in einem dieser Felder = Geld eintragen
        for entry in (self.amount_entry, self.source_entry, self.money_note_entry):
            entry.bind("<Return>", lambda event: self.on_add_money())

        # --- Tab 3: Kassenbuch (alle Ein- und Ausgaben, neueste zuerst) ---
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        self.ledger = ttk.Treeview(ledger_tab, columns=("date", "amount", "text"), show="headings", selectmode="none")
        self.ledger.heading("date", text="Datum", anchor="w")
        self.ledger.heading("amount", text="Betrag", anchor="e")
        self.ledger.heading("text", text="Wofür", anchor="w")
        self.ledger.column("date", width=int(90 * scale), stretch=False)
        self.ledger.column("amount", width=int(80 * scale), anchor="e", stretch=False)
        self.ledger.column("text", width=int(160 * scale))
        self.ledger.tag_configure("income", foreground=GREEN)
        self.ledger.tag_configure("expense", foreground=ORANGE)
        self.ledger.tag_configure("even", background="#2b2b2b")
        self.ledger.tag_configure("odd", background="#323232")
        self.ledger.pack(fill="both", expand=True, padx=4, pady=4)

    def make_field(self, parent, label, placeholder):
        """Beschriftung + Eingabefeld untereinander. Gibt das Eingabefeld zurück."""
        ctk.CTkLabel(parent, text=label, text_color=GREY_TEXT).pack(anchor="w", padx=10, pady=(10, 2))
        entry = ctk.CTkEntry(parent, placeholder_text=placeholder, height=36)
        entry.pack(fill="x", padx=10)
        return entry

    # ---------- Anzeige aktualisieren ----------

    def refresh(self):
        """Zahlen, Tabelle und Buttons neu anzeigen – nach jeder Änderung aufrufen."""
        self.update_summary()
        self.update_table()
        self.update_buttons()
        self.update_ledger()

    def update_summary(self):
        """Rechnet die Zahlen neu aus und zeigt sie an."""
        money = balance(self.savings)
        still_open = open_total(self.items)
        gap = missing(self.items, self.savings)

        self.balance_label.configure(text=f"{chf(money)} CHF")
        self.open_label.configure(text=f"{chf(still_open)} CHF")

        if gap > 0:
            self.missing_title.configure(text="Fehlt noch")
            self.missing_label.configure(text=f"{chf(gap)} CHF", text_color=ORANGE)
        else:
            self.missing_title.configure(text="Bleibt übrig")
            self.missing_label.configure(text=f"{chf(-gap)} CHF", text_color=GREEN)

        share = 1.0 if still_open == 0 else max(0.0, min(1.0, money / still_open))
        self.progress.set(share)
        self.progress_label.configure(text=f"{share * 100:.0f} % gespart")

    def visible_items(self):
        """Die Wünsche, die laut Umschalter und Sortierung angezeigt werden."""
        if self.filter == "Offen":
            items = [item for item in self.items if not item.bought]
        elif self.filter == "Gekauft":
            items = [item for item in self.items if item.bought]
        else:
            items = list(self.items)

        items = search_items(items, self.search_entry.get())

        if self.sort_key == "name":
            return sorted(items, key=lambda item: item.name.lower())
        if self.sort_key == "price":
            return sorted(items, key=lambda item: item.price, reverse=True)
        return sort_items(items)

    def update_table(self):
        """Leert die Tabelle und füllt sie neu."""
        for key, text in self.headings.items():
            arrow = " ▾" if key == self.sort_key else ""
            self.table.heading(key, text=text + arrow)

        self.table.delete(*self.table.get_children())
        for number, item in enumerate(self.visible_items()):
            name = item.name + ("  (gekauft)" if item.bought else "")
            tags = ("odd",) if number % 2 else ("even",)
            if item.bought:
                tags = tags + ("bought",)
            self.table.insert("", "end", iid=str(item.id), tags=tags,
                              values=(item.priority, name, chf(item.price), item.note,
                                      item_status(item, self.savings)))

    def selected_item(self):
        """Das ausgewählte Item oder None, wenn nichts ausgewählt ist."""
        selection = self.table.selection()
        if not selection:
            return None
        return self.find_item(int(selection[0]))

    def update_buttons(self):
        """Buttons nur aktiv, wenn eine passende Zeile ausgewählt ist."""
        item = self.selected_item()
        self.delete_button.configure(state="normal" if item else "disabled")

        # Ist der ausgewählte Wunsch schon gekauft, wird aus "Kaufen" ein "Rückgängig"
        money = round(balance(self.savings), 2)
        too_expensive = item is not None and not item.bought and item.price > money
        if item and item.bought:
            self.buy_button.configure(text="Kauf rückgängig machen", state="normal")
        else:
            can_buy = item is not None and not too_expensive
            self.buy_button.configure(text="Als gekauft markieren", state="normal" if can_buy else "disabled")

        last = self.find_item(self.last_bought_id)
        if last and last.bought:
            self.undo_button.configure(text=f"↶ Kauf von „{last.name}“ rückgängig", state="normal")
        else:
            self.undo_button.configure(text="↶ Letzten Kauf rückgängig", state="disabled")

        if too_expensive:
            self.selection_hint.configure(
                text=f"Ausgewählt: {item.name}  ·  Zu wenig Geld – es fehlen noch {chf(item.price - money)} CHF")
        elif item:
            self.selection_hint.configure(text=f"Ausgewählt: {item.name}  ·  Doppelklick zum Bearbeiten")
        else:
            self.selection_hint.configure(text="Zeile anklicken, um sie auszuwählen  ·  Doppelklick zum Bearbeiten")

    def update_ledger(self):
        """Füllt das Kassenbuch neu, die neuesten Einträge oben."""
        self.ledger.delete(*self.ledger.get_children())
        for number, saving in enumerate(reversed(self.savings)):
            text = saving.source + (f" – {saving.note}" if saving.note else "")
            tag = "income" if saving.amount > 0 else "expense"
            row_color = "odd" if number % 2 else "even"
            sign = "+" if saving.amount > 0 else ""
            self.ledger.insert("", "end", tags=(tag, row_color),
                               values=(saving.date.strftime("%d.%m.%Y"), sign + chf(saving.amount), text))

    def find_item(self, item_id):
        """Das Item mit dieser ID oder None."""
        for item in self.items:
            if item.id == item_id:
                return item
        return None

    # ---------- Aktionen (Buttons, Umschalter) ----------

    def on_filter(self, value):
        self.filter = value
        self.refresh()

    def on_search(self):
        self.update_table()
        self.update_buttons()

    def on_sort(self, key):
        self.sort_key = key
        self.update_table()
        self.update_buttons()

    def on_add_item(self):
        try:
            add_item(self.items, self.name_entry.get(), self.price_entry.get(),
                     self.priority_switch.get(), self.note_entry.get())
        except ValueError as error:
            messagebox.showerror("Eingabe prüfen", str(error), parent=self)
            return

        save_items(self.items_file, self.items)
        for entry in (self.name_entry, self.price_entry, self.note_entry):
            entry.delete(0, "end")
        self.priority_switch.set("3")
        self.focus()  # damit die grauen Beispieltexte wieder erscheinen
        if self.filter == "Gekauft":
            self.filter_switch.set("Offen")
            self.filter = "Offen"
        self.refresh()

    def on_buy(self):
        """Kaufen – oder, wenn schon gekauft, den Kauf rückgängig machen."""
        item = self.selected_item()
        if item is None:
            return
        if item.bought:
            self.undo_purchase(item.id)
            return
        try:
            bought = mark_bought(self.items, self.savings, item.id)
        except ValueError as error:   # zu wenig Geld
            messagebox.showerror("Nicht genug Geld", str(error), parent=self)
            return
        if bought:
            self.last_bought_id = item.id
            self.save_all()
            self.refresh()

    def on_undo_last(self):
        if self.last_bought_id is not None:
            self.undo_purchase(self.last_bought_id)

    def undo_purchase(self, item_id):
        if unmark_bought(self.items, self.savings, item_id):
            if item_id == self.last_bought_id:
                self.last_bought_id = None
            self.save_all()
            self.refresh()

    def save_all(self):
        save_items(self.items_file, self.items)
        save_savings(self.savings_file, self.savings)

    def on_edit(self):
        """Öffnet ein kleines Fenster, um den ausgewählten Wunsch zu bearbeiten."""
        item = self.selected_item()
        if item is not None:
            EditDialog(self, item)

    def save_edit(self, item_id, name, price, priority, note):
        """Wird vom Bearbeiten-Fenster aufgerufen. Gibt True zurück, wenn es geklappt hat."""
        edit_item(self.items, item_id, name, price, priority, note)  # ValueError geht ans Fenster
        save_items(self.items_file, self.items)
        self.refresh()
        if self.table.exists(str(item_id)):
            self.table.selection_set(str(item_id))  # Zeile bleibt ausgewählt
        return True

    def on_delete(self):
        item = self.selected_item()
        if item is None:
            return
        if not messagebox.askyesno("Löschen", f"„{item.name}“ wirklich löschen?", parent=self):
            return
        delete_item(self.items, item.id)
        save_items(self.items_file, self.items)
        self.refresh()

    def on_add_money(self):
        try:
            amount = to_number(self.amount_entry.get(), "Betrag")
            if amount <= 0:
                raise ValueError("Betrag muss grösser als 0 sein.")
            if self.money_type.get() == "Ausgabe":
                amount = -amount
            add_saving(self.savings, amount, self.source_entry.get(), self.money_note_entry.get())
        except ValueError as error:
            messagebox.showerror("Eingabe prüfen", str(error), parent=self)
            return

        save_savings(self.savings_file, self.savings)
        for entry in (self.amount_entry, self.source_entry, self.money_note_entry):
            entry.delete(0, "end")
        self.focus()
        self.refresh()


class EditDialog(ctk.CTkToplevel):
    """Kleines Fenster zum Bearbeiten eines Wunsches."""

    def __init__(self, app, item):
        super().__init__(app)
        self.app = app
        self.item_id = item.id

        self.title("Wunsch bearbeiten")
        self.geometry("380x400")
        self.resizable(False, False)
        self.transient(app)  # bleibt vor dem Hauptfenster

        self.name_entry = app.make_field(self, "Name", "")
        self.name_entry.insert(0, item.name)
        self.price_entry = app.make_field(self, "Preis (CHF)", "")
        self.price_entry.insert(0, f"{item.price:.2f}")

        ctk.CTkLabel(self, text="Priorität (1 = am wichtigsten)", text_color=GREY_TEXT).pack(anchor="w", padx=10, pady=(10, 2))
        self.priority_switch = ctk.CTkSegmentedButton(self, values=["1", "2", "3", "4", "5"])
        self.priority_switch.set(str(item.priority))
        self.priority_switch.pack(fill="x", padx=10)

        self.note_entry = app.make_field(self, "Notiz (optional)", "")
        self.note_entry.insert(0, item.note)

        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.pack(fill="x", padx=10, pady=20)
        ctk.CTkButton(buttons, text="Speichern", command=self.on_save, height=40).pack(side="left", expand=True, fill="x", padx=(0, 6))
        ctk.CTkButton(buttons, text="Abbrechen", command=self.destroy, height=40,
                      fg_color="#3a3a3a", hover_color="#474747").pack(side="left", expand=True, fill="x", padx=(6, 0))

        # Enter speichert, Esc schliesst das Fenster
        for entry in (self.name_entry, self.price_entry, self.note_entry):
            entry.bind("<Return>", lambda event: self.on_save())
        self.bind("<Escape>", lambda event: self.destroy())

        # Erst wenn das Fenster sichtbar ist, kann es alle Klicks für sich beanspruchen
        self.after(150, self.make_modal)

    def make_modal(self):
        self.grab_set()   # Hauptfenster ist gesperrt, solange dieses Fenster offen ist
        self.focus()

    def on_save(self):
        try:
            self.app.save_edit(self.item_id, self.name_entry.get(), self.price_entry.get(),
                               self.priority_switch.get(), self.note_entry.get())
        except ValueError as error:
            messagebox.showerror("Eingabe prüfen", str(error), parent=self)
            return
        self.destroy()
