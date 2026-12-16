import math
import os
import subprocess
import sys
import tkinter as tk
import webbrowser
from tkinter import filedialog
from copy import deepcopy
from datetime import date
from pathlib import Path
from tkinter import ttk

import customtkinter as ctk

from .export import export_csv, export_xlsx
from .itemlist import ItemList
from .logic import (
    EVERY,
    add_item,
    add_recurring,
    DEFAULT_CATEGORIES,
    add_category,
    add_saving,
    apply_recurring,
    available_for,
    balance,
    balance_by_month,
    bought_text,
    budget_status,
    category_of,
    chf,
    daily_allowance,
    days_left_in_month,
    days_text,
    delete_item,
    delete_recurring,
    delete_saving,
    display_name,
    due_gifts,
    edit_item,
    edit_saving,
    lend_money,
    loan_totals,
    filter_savings,
    finish_item,
    free_money,
    gift_text,
    is_gift,
    item_status,
    mark_bought,
    missing,
    month_name,
    month_options,
    now_affordable,
    open_total,
    parse_day,
    pay_part,
    price_text,
    recurring_text,
    release,
    remove_category,
    repay_loan,
    reserve,
    reserved_total,
    search_items,
    set_budget,
    set_saving_category,
    sort_items,
    source_label,
    spending_by_category,
    subscription_costs,
    to_number,
    unmark_bought,
)
from .storage import (
    backup_time,
    list_backups,
    load_items,
    load_loans,
    load_recurring,
    load_savings,
    load_settings,
    make_backup,
    restore_backup,
    save_items,
    save_loans,
    save_recurring,
    save_savings,
    save_settings,
)
from .theme import (
    BADGE, BLUE, BLUE_TEXT, BORDER, DUE_BG, DUE_BORDER, GIFT_PANEL, GREEN, GREY_TEXT, HOVER,
    INFO_BG, INFO_BORDER, INFO_BUTTON_BORDER, LINK, NEUTRAL, NEUTRAL_HOVER, OK_BG, OK_BORDER, OK_BUTTON,
    OK_BUTTON_HOVER, OK_TITLE, ORANGE, PANEL, PANEL_BORDER, QUICK, QUICK_HOVER, RED, RED_BORDER, RED_HOVER,
    RED_TEXT, ROW_EVEN, ROW_ODD, TEXT, TOAST_BG, TOAST_BORDER, WELCOME_BG, apply_ctk_theme, is_dark, now,
    DISABLED_BG, DISABLED_BORDER, DISABLED_TEXT, EXPENSE_BAR, EXPENSE_ROWS, INCOME_BAR, INCOME_ROWS,
    BUDGET_OK, BUDGET_OVER, BUDGET_WARN, CATEGORY_COLORS,
)
from .widgets import Tooltip, make_icon

SHORTCUTS = (
    "Tastenkürzel\n\n"
    "Strg+N   neuer Wunsch\n"
    "Strg+F   suchen\n"
    "↑ / ↓      Zeile wählen\n"
    "Strg+K   kaufen\n"
    "Strg+R   Geld zurücklegen\n"
    "Strg+B   Wünsche ↔ Kassenbuch\n"
    "Strg+L   hell ↔ dunkel\n"
    "Strg+H   Beträge verstecken/zeigen\n"
    "Rechtsklick auf Wunsch = Menü\n"
    "Entf       löschen\n"
    "Strg+Z   rückgängig (mehrmals)\n"
    "Enter     Formular abschicken\n"
    "Esc         Auswahl aufheben"
)

REPEAT = {"Einmal": None, "Jede Woche": "week", "Jeden Monat": "month"}


def resource_path(relative):
    """Pfad zu einer mitgelieferten Datei (z.B. dem Icon).

    In der fertigen Wishlist.exe packt PyInstaller die Dateien in einen temporären Ordner
    (sys._MEIPASS). Beim normalen Starten mit Python ist es der Projektordner.
    """
    base = getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)
    return Path(base) / relative


# Beträge verstecken (Auge-Knopf): wird von WishlistApp.toggle_hidden umgeschaltet
HIDDEN = {"on": False}


def show_chf(amount):
    """Betrag im Schweizer Format – oder "••••", wenn die Beträge versteckt sind."""
    return "••••" if HIDDEN["on"] else chf(amount)


def plural(count, one, many):
    """plural(1, "Preis", "Preise") -> "1 Preis", plural(2, …) -> "2 Preise"."""
    return f"{count} {one if count == 1 else many}"


def set_enabled(button, enabled):
    """Knopf ein- oder ausschalten.

    Ausgeschaltet bekommt er einen hellgrauen Hintergrund mit dunkelgrauer Schrift – so ist er gut
    lesbar, sieht aber klar "aus" aus (statt blauer Knopf mit kaum sichtbarer grauer Schrift).
    """
    if not hasattr(button, "normal_colors"):   # beim ersten Mal die normalen Farben merken
        button.normal_colors = {"fg_color": button.cget("fg_color"), "border_color": button.cget("border_color")}
    if enabled:
        button.configure(state="normal", **button.normal_colors)
    else:
        button.configure(state="disabled", fg_color=DISABLED_BG, border_color=DISABLED_BORDER)


def clear_entry(entry):
    """Feld leeren – und den grauen Beispieltext (z.B. "Betrag") sofort wieder zeigen.

    CTkEntry zeigt den Beispieltext nach delete() erst wieder, wenn man einmal hinein- und
    wieder hinausgeklickt hat. Darum setzen wir ihn hier selbst neu – ausser man tippt gerade
    in diesem Feld (dann soll dort der Cursor stehen, nicht der Beispieltext).
    """
    if entry.get():                       # get() ist "", wenn nur der Beispieltext drinsteht
        entry.delete(0, "end")
    try:
        focused = str(entry.focus_get() or "")
    except KeyError:                      # kommt bei tkinter selten vor, z.B. bei offenen Menüs
        focused = ""
    if not focused.startswith(str(entry)):
        entry.configure(placeholder_text=entry.cget("placeholder_text"))


def open_folder(folder):
    """Öffnet einen Ordner im Explorer (Windows) bzw. Finder/Dateimanager."""
    if sys.platform == "win32":
        os.startfile(folder)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(folder)])
    else:
        subprocess.Popen(["xdg-open", str(folder)])


class WishlistApp(ctk.CTk):
    """Das Hauptfenster der Wunschliste."""

    def __init__(self, items_file, savings_file):
        # Alle Dateien liegen im selben Ordner wie items.csv
        self.items_file = Path(items_file)
        self.savings_file = Path(savings_file)
        self.data_dir = self.items_file.parent
        self.recurring_file = self.data_dir / "recurring.csv"
        self.loans_file = self.data_dir / "loans.csv"
        self.settings_file = self.data_dir / "settings.json"

        self.settings = load_settings(self.settings_file)
        apply_ctk_theme()                                              # eigene, gut lesbare Grundfarben
        ctk.set_appearance_mode(self.settings.get("theme", "dark"))   # hell oder dunkel – wie zuletzt
        super().__init__()

        self.items = load_items(self.items_file)
        self.savings = load_savings(self.savings_file)
        self.recurring = load_recurring(self.recurring_file)
        self.loans = load_loans(self.loans_file)          # verliehenes und geliehenes Geld
        self.budgets = self.settings.setdefault("budgets", {})   # z.B. {"Ausgang": 150.0}
        # Die eigenen Kategorien (beim ersten Start die Standard-Liste) – im Tab "Kategorien" änderbar
        self.categories = self.settings.setdefault("categories", list(DEFAULT_CATEGORIES))

        # Wiederkehrende Einnahmen nachtragen, die seit dem letzten Start fällig waren
        self.auto_added = apply_recurring(self.recurring, self.savings)
        if self.auto_added:
            self.save_all()

        # Wie die Liste gerade angezeigt wird
        self.filter = "Offen"        # "Offen", "Geschenke", "Gekauft" oder "Alle"
        self.sort_key = "priority"   # "priority", "name" oder "price"
        self.view = "Wünsche"        # "Wünsche" oder "Kassenbuch"
        self.undo_stack = []         # Kopien der Daten vor den letzten Aktionen (für "Rückgängig", max. 20)
        self.toast = None            # die Meldung unten
        self.toast_timer = None
        self.reserve_item_id = None

        # Fenster einrichten
        self.title("Wishlist")
        self.geometry("1150x860")
        icon = resource_path("assets/wishlist.ico")
        if sys.platform == "win32" and icon.exists():
            self.iconbitmap(str(icon))  # eigenes Icon oben links im Fenster und in der Taskleiste
        self.minsize(950, 640)

        self.icon_check = make_icon("check")
        self.icon_check_off = make_icon("check", color=DISABLED_TEXT)
        self.icon_undo = make_icon("undo", color=LINK)
        self.icon_sun = make_icon("sun", color=GREY_TEXT, size=18)
        self.icon_moon = make_icon("moon", color=GREY_TEXT, size=18)
        self.setup_table_style()

        self.build_header()
        self.build_welcome()
        self.build_auto_notice()
        self.build_summary()
        self.build_main_area()
        self.build_list(self.left_frame)
        self.build_sidebar(self.right_frame)
        self.ledger_view = LedgerView(self.content, self)
        self.bind_shortcuts()

        self.refresh()

    def setup_table_style(self):
        """Look der ttk-Tabelle im Kassenbuch – passend zu hell/dunkel und zur Windows-Skalierung."""
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        style = ttk.Style(self)
        style.theme_use("clam")
        background = now(ROW_EVEN)
        style.configure(
            "Treeview",
            background=background, fieldbackground=background, foreground=now(TEXT),
            bordercolor=background, borderwidth=0,
            font=("Segoe UI", -int(14 * scale)), rowheight=int(32 * scale),
        )
        style.configure(
            "Treeview.Heading",
            background=now(BADGE), foreground=now(TEXT), relief="flat",
            font=("Segoe UI", -int(14 * scale), "bold"),
        )
        style.map("Treeview", background=[("selected", BLUE)], foreground=[("selected", "#ffffff")])
        style.map("Treeview.Heading", background=[("active", now(HOVER))])
        style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])  # ohne weissen Rahmen

    # ---------- Aufbau: Kopfzeile und Übersicht oben ----------

    def build_header(self):
        """Ganz oben: Titel links; rechts Backup, hell/dunkel, Tasten und Wünsche | Kassenbuch."""
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(14, 0))
        ctk.CTkLabel(header, text=" Wishlist", image=make_icon("gift", color=LINK, size=22),
                     compound="left", font=ctk.CTkFont(size=22, weight="bold")).pack(side="left")

        self.view_switch = ctk.CTkSegmentedButton(header, values=["Wünsche", "Kassenbuch"],
                                                  command=self.show_view, height=34)
        self.view_switch.set(self.view)
        self.view_switch.pack(side="right")
        keys = ctk.CTkButton(header, text="Tasten", width=70, height=34, fg_color="transparent",
                             border_width=1, border_color=BORDER, text_color=GREY_TEXT, hover_color=HOVER)
        keys.pack(side="right", padx=10)
        Tooltip(keys, SHORTCUTS)
        self.theme_button = ctk.CTkButton(header, text="", width=90, height=34, fg_color="transparent",
                                          border_width=1, border_color=BORDER, text_color=GREY_TEXT,
                                          hover_color=HOVER, compound="left", command=self.toggle_theme)
        self.theme_button.pack(side="right")
        self.backup_button = ctk.CTkButton(header, text="", height=34, fg_color=OK_BG, border_width=1,
                                           border_color=OK_BORDER, text_color=OK_TITLE, hover_color=QUICK,
                                           image=make_icon("shield", color=OK_TITLE), compound="left",
                                           command=lambda: BackupDialog(self))
        self.backup_button.pack(side="right", padx=10)
        self.icon_eye = make_icon("eye", color=GREY_TEXT, size=18)
        self.icon_eye_off = make_icon("eye_off", color=GREY_TEXT, size=18)
        self.eye_button = ctk.CTkButton(header, text="", width=44, height=34, fg_color="transparent",
                                        border_width=1, border_color=BORDER, hover_color=HOVER,
                                        image=self.icon_eye, command=self.toggle_hidden)
        self.eye_button.pack(side="right")
        Tooltip(self.eye_button, "Beträge verstecken oder zeigen (Strg+H)\n"
                                 "Praktisch, wenn jemand neben dir sitzt.")
        self.update_header()

    def update_header(self):
        """Text auf dem Backup- und dem Hell/Dunkel-Knopf."""
        backups = list_backups(self.data_dir)
        if backups:
            when = backup_time(backups[0])
            self.backup_button.configure(text=f"Backup {when.strftime('%d.%m. %H:%M')}")
        else:
            self.backup_button.configure(text="Noch kein Backup")
        self.eye_button.configure(image=self.icon_eye_off if HIDDEN["on"] else self.icon_eye)
        if is_dark():
            self.theme_button.configure(text="Hell", image=self.icon_sun)
        else:
            self.theme_button.configure(text="Dunkel", image=self.icon_moon)

    def build_welcome(self):
        """Grüner Kasten: was man sich jetzt leisten kann."""
        names = now_affordable(self.items, self.savings)
        if not names:
            return  # nichts leistbar -> kein Kasten

        text = "Du hast genug Geld für: " + ", ".join(names[:5])
        if len(names) > 5:
            text += f" und {len(names) - 5} weitere"

        box = ctk.CTkFrame(self, fg_color=WELCOME_BG, border_color=OK_BORDER, border_width=1)
        box.pack(fill="x", padx=20, pady=(14, 0))
        ctk.CTkLabel(box, text="✓ Jetzt leistbar!", text_color=OK_TITLE,
                     font=ctk.CTkFont(size=15, weight="bold")).pack(side="left", padx=(16, 10), pady=8)
        ctk.CTkLabel(box, text=text, justify="left").pack(side="left", pady=8)
        ctk.CTkButton(box, text="×", width=32, height=32, fg_color="transparent", hover_color=OK_BORDER,
                      text_color=OK_TITLE, command=box.destroy).place(relx=1.0, x=-8, rely=0.5, anchor="e")

    def build_auto_notice(self):
        """Blauer Hinweis: welche wiederkehrenden Einnahmen beim Start eingetragen wurden."""
        if not self.auto_added:
            return
        groups = {}   # (Quelle, Betrag) -> Anzahl
        for saving in self.auto_added:
            key = (saving.source, saving.amount)
            groups[key] = groups.get(key, 0) + 1
        text = ", ".join(f"{count} × +{show_chf(amount)} {source}" for (source, amount), count in groups.items())

        box = ctk.CTkFrame(self, fg_color=INFO_BG, border_color=INFO_BORDER, border_width=1)
        box.pack(fill="x", padx=20, pady=(10, 0))
        ctk.CTkLabel(box, text="↻ Automatisch eingetragen:", text_color=BLUE_TEXT,
                     font=ctk.CTkFont(size=14, weight="bold")).pack(side="left", padx=(16, 10), pady=8)
        ctk.CTkLabel(box, text=text, justify="left").pack(side="left", pady=8)
        ctk.CTkButton(box, text="×", width=32, height=32, fg_color="transparent", hover_color=INFO_BORDER,
                      text_color=BLUE_TEXT, command=box.destroy).place(relx=1.0, x=-8, rely=0.5, anchor="e")

    def build_summary(self):
        """Drei Boxen nebeneinander + Fortschrittsbalken."""
        self.top_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.top_frame.pack(fill="x", padx=20, pady=(14, 0))
        # drei gleich breite Spalten, egal wie lang die Zahlen sind
        self.top_frame.grid_columnconfigure((0, 1, 2), weight=1, uniform="box")

        self.balance_label = self.make_box(
            "Kontostand", column=0, caption=" ",
            tip="Alle Einnahmen minus alle Ausgaben aus dem Kassenbuch.\n"
                "Zurückgelegtes Geld gehört noch dazu, ist aber für einen bestimmten Wunsch reserviert.")
        self.balance_caption = self.last_box_caption
        self.open_label = self.make_box(
            "Offene Wünsche", column=1, caption=" ",
            tip="Was alle Wünsche zusammen noch kosten, die du nicht gekauft hast – "
                "auch die Geschenke. Schon in Teilen Bezahltes ist abgezogen.")
        self.open_caption = self.last_box_caption
        self.missing_label = self.make_box(
            "Fehlt noch", column=2, caption="= Offene Wünsche − Kontostand",
            tip="Offene Wünsche minus Kontostand.\nBeim Kaufen bleibt die Zahl gleich: "
                "Geld und Wünsche werden beide um denselben Betrag kleiner.")
        # Den Titel der dritten Box merken wir uns, weil er sich ändert ("Bleibt übrig")
        self.missing_title = self.last_box_title

        # Fortschrittsbalken: wie viel Prozent der offenen Wünsche schon gespart sind
        progress_row = ctk.CTkFrame(self, fg_color="transparent")
        progress_row.pack(fill="x", padx=20, pady=(12, 0))
        self.progress = ctk.CTkProgressBar(progress_row, height=12)
        self.progress.pack(side="left", fill="x", expand=True)
        self.progress_label = ctk.CTkLabel(progress_row, text_color=GREY_TEXT)
        self.progress_label.pack(side="left", padx=(12, 0))

    def make_box(self, title, column, caption=None, tip=None):
        """Baut eine Box mit kleinem Titel, grosser Zahl und optionaler Erklärung darunter.

        Gibt das Zahl-Label zurück.
        """
        box = ctk.CTkFrame(self.top_frame, border_width=1)
        box.grid(row=0, column=column, sticky="nsew", padx=(0, 10) if column < 2 else 0)

        title_row = ctk.CTkFrame(box, fg_color="transparent")
        title_row.pack(anchor="w", padx=20, pady=(12, 0))
        title_label = ctk.CTkLabel(title_row, text=title, text_color=GREY_TEXT, font=ctk.CTkFont(size=14))
        title_label.pack(side="left")
        if tip:
            info = ctk.CTkButton(title_row, text="i", width=26, height=26, corner_radius=13,
                                 fg_color="transparent", border_width=1, border_color=INFO_BUTTON_BORDER,
                                 text_color=TEXT, hover_color=HOVER, font=ctk.CTkFont(size=14, weight="bold"))
            info.pack(side="left", padx=(8, 0))
            Tooltip(info, tip)

        value_label = ctk.CTkLabel(box, font=ctk.CTkFont(size=26, weight="bold"))
        value_label.pack(anchor="w", padx=20, pady=(0, 12) if caption is None else 0)

        self.last_box_caption = None
        if caption:
            self.last_box_caption = ctk.CTkLabel(box, text=caption, text_color=GREY_TEXT, font=ctk.CTkFont(size=13),
                                                 justify="left")
            self.last_box_caption.pack(anchor="w", padx=20, pady=(0, 8))

        self.last_box_title = title_label
        return value_label

    # ---------- Aufbau: Hauptbereich ----------

    def build_main_area(self):
        """Unten: entweder Wünsche (Liste + Seitenleiste) oder das Kassenbuch."""
        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.pack(fill="both", expand=True, padx=20, pady=(14, 20))

        self.main_frame = ctk.CTkFrame(self.content, fg_color="transparent")
        self.main_frame.pack(fill="both", expand=True)

        self.right_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.right_frame.pack(side="right", fill="y")

        self.left_frame = ctk.CTkFrame(self.main_frame, border_width=1)
        self.left_frame.pack(side="left", fill="both", expand=True, padx=(0, 16))

    def show_view(self, view):
        """Umschalter oben rechts: Wünsche oder Kassenbuch anzeigen."""
        self.view = view
        self.view_switch.set(view)
        if view == "Kassenbuch":
            self.main_frame.pack_forget()
            self.ledger_view.pack(fill="both", expand=True)
            self.ledger_view.fill()
        else:
            self.ledger_view.pack_forget()
            self.main_frame.pack(fill="both", expand=True)

    def toggle_view(self):
        self.show_view("Wünsche" if self.view == "Kassenbuch" else "Kassenbuch")

    def toggle_hidden(self):
        """Auge-Knopf: alle Beträge durch •••• ersetzen oder wieder zeigen."""
        HIDDEN["on"] = not HIDDEN["on"]
        self.update_header()
        self.refresh()
        self.show_toast("Beträge versteckt" if HIDDEN["on"] else "Beträge sichtbar")

    def toggle_theme(self):
        """Hell <-> dunkel. CTk-Widgets wechseln selbst, Tabelle und Diagramm färben wir neu ein."""
        mode = "light" if is_dark() else "dark"
        ctk.set_appearance_mode(mode)
        self.settings["theme"] = mode
        save_settings(self.settings_file, self.settings)
        self.setup_table_style()
        self.ledger_view.apply_theme()
        self.update_header()

    # ---------- Aufbau: Liste links ----------

    def build_list(self, parent):
        """Kopfzeile, bald fällige Geschenke, Liste, Buttons und der Kasten fürs Zurücklegen/Bezahlen."""
        header = ctk.CTkFrame(parent, fg_color="transparent")
        header.pack(fill="x", padx=16, pady=(12, 6))
        ctk.CTkLabel(header, text="Meine Wünsche", font=ctk.CTkFont(size=17, weight="bold")).pack(side="left")
        self.filter_switch = ctk.CTkSegmentedButton(
            header, values=["Offen", "Geschenke", "Gekauft", "Alle"], command=self.on_filter
        )
        self.filter_switch.set(self.filter)
        self.filter_switch.pack(side="right")

        # Suchfeld: bei jedem Tastendruck wird die Liste neu gefiltert
        self.search_entry = ctk.CTkEntry(header, placeholder_text="Suchen …", width=160)
        self.search_entry.pack(side="right", padx=12)
        self.search_entry.bind("<KeyRelease>", lambda event: self.on_search())

        # Bald fällige Geschenke (nur sichtbar, wenn es welche gibt)
        self.due_box = ctk.CTkFrame(parent, fg_color=DUE_BG, border_color=DUE_BORDER, border_width=1)
        ctk.CTkLabel(self.due_box, text=" Bald fällige Geschenke", image=make_icon("bell", color=ORANGE),
                     compound="left", text_color=ORANGE,
                     font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=12, pady=(6, 0))
        self.due_lines = []

        # Unterer Teil (Buttons, Hinweis, grüner Kasten) ZUERST unten festmachen (side="bottom").
        # So bekommt er immer seinen Platz, und die Liste darüber nimmt nur, was übrig bleibt –
        # der grüne Kasten wird nie unten abgeschnitten.
        self.bottom = ctk.CTkFrame(parent, fg_color="transparent")
        self.bottom.pack(side="bottom", fill="x")

        # Die Liste selbst
        self.list_box = ctk.CTkFrame(parent, fg_color="transparent")
        self.list_box.pack(fill="both", expand=True, padx=16)
        self.table = ItemList(self.list_box, on_sort=self.on_sort, on_select=self.update_buttons,
                              on_double=self.on_edit, on_link=self.open_link, on_menu=self.show_item_menu,
                              gift_icon=make_icon("gift", color=BLUE_TEXT, size=14),
                              link_icon=make_icon("link", color=LINK, size=12))
        self.table.pack(fill="both", expand=True)

        # Buttons für die ausgewählte Zeile
        self.actions = ctk.CTkFrame(self.bottom, fg_color="transparent")
        self.actions.pack(fill="x", padx=16, pady=(10, 0))
        self.buy_button = ctk.CTkButton(self.actions, text="Als gekauft markieren", command=self.on_buy,
                                        height=40, image=self.icon_check, compound="left")
        self.buy_button.pack(side="left")
        self.delete_button = ctk.CTkButton(
            self.actions, text="Löschen", command=self.on_delete, height=40,
            image=make_icon("trash", color=RED_TEXT), compound="left",
            fg_color="transparent", border_width=1, border_color=RED_BORDER,
            text_color=RED_TEXT, hover_color=RED_HOVER,
        )
        self.delete_button.pack(side="left", padx=10)

        self.selection_hint = ctk.CTkLabel(self.bottom, text_color=GREY_TEXT, anchor="w")
        self.selection_hint.pack(fill="x", padx=16, pady=(4, 8))

        self.build_money_box(self.bottom)

    def build_money_box(self, parent):
        """Grüner Kasten für den ausgewählten Wunsch: Geld zurücklegen und einen Teil bezahlen."""
        self.money_box = ctk.CTkFrame(parent, fg_color=OK_BG, border_color=OK_BORDER, border_width=1)

        top = ctk.CTkFrame(self.money_box, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(8, 0))
        self.money_title = ctk.CTkLabel(top, text="", font=ctk.CTkFont(size=14, weight="bold"))
        self.money_title.pack(side="left")
        self.money_info = ctk.CTkLabel(top, text="", text_color=GREY_TEXT, font=ctk.CTkFont(size=13))
        self.money_info.pack(side="right")

        # Zeile 1: Zurücklegen
        row = ctk.CTkFrame(self.money_box, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(6, 0))
        ctk.CTkLabel(row, text="Zurücklegen", width=110, anchor="w", text_color=GREY_TEXT).pack(side="left")
        self.quick_buttons = []
        for amount in (5, 10, 20):
            button = ctk.CTkButton(row, text=f"+{amount}", width=48, height=32, fg_color=QUICK, text_color=TEXT,
                                   hover_color=QUICK_HOVER,
                                   command=lambda a=amount: self.on_reserve(a))
            button.pack(side="left", padx=(0, 6))
            self.quick_buttons.append((amount, button))
        self.reserve_entry = ctk.CTkEntry(row, placeholder_text="CHF", width=80, height=32)
        self.reserve_entry.pack(side="left", padx=(0, 6))
        self.reserve_entry.bind("<Return>", lambda event: self.on_reserve())
        ctk.CTkButton(row, text="Zurücklegen", height=32, width=110, command=self.on_reserve,
                      image=make_icon("lock"), compound="left", fg_color=OK_BUTTON,
                      hover_color=OK_BUTTON_HOVER).pack(side="left")
        self.release_button = ctk.CTkButton(row, text="Freigeben", height=32, width=90, command=self.on_release,
                                            fg_color="transparent", border_width=1, border_color=BORDER,
                                            text_color=TEXT, hover_color=HOVER)

        # Zeile 2: Teil bezahlen (z.B. Anzahlung) – geht auch ohne vorher zurückzulegen
        self.pay_row = ctk.CTkFrame(self.money_box, fg_color="transparent")
        self.pay_row.pack(fill="x", padx=12, pady=(6, 0))
        ctk.CTkLabel(self.pay_row, text="Teil bezahlen", width=110, anchor="w",
                     text_color=GREY_TEXT).pack(side="left")
        self.pay_entry = ctk.CTkEntry(self.pay_row, placeholder_text="CHF", width=80, height=32)
        self.pay_entry.pack(side="left", padx=(0, 6))
        self.pay_note_entry = ctk.CTkEntry(self.pay_row, placeholder_text="Wofür? z.B. Anzahlung", height=32)
        self.pay_note_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        for entry in (self.pay_entry, self.pay_note_entry):
            entry.bind("<Return>", lambda event: self.on_pay())
        ctk.CTkButton(self.pay_row, text="Bezahlen", height=32, width=90, command=self.on_pay).pack(side="left")
        self.finish_button = ctk.CTkButton(self.pay_row, text="Fertig – Rest frei", height=32, width=130,
                                           command=self.on_finish, fg_color="transparent", border_width=1,
                                           border_color=BORDER, text_color=TEXT, hover_color=HOVER)

        self.money_error_label = ctk.CTkLabel(self.money_box, text="", text_color=RED_TEXT, height=16,
                                              font=ctk.CTkFont(size=13), anchor="w", justify="left",
                                              wraplength=560)
        self.money_end = ctk.CTkFrame(self.money_box, fg_color="transparent", height=8)   # Abstand unten
        self.money_end.pack(fill="x")

    # ---------- Aufbau: Seitenleiste rechts ----------

    def build_sidebar(self, parent):
        """Zwei Tabs: Wunsch hinzufügen und Geld erfassen."""
        self.tabs = ctk.CTkTabview(parent, width=360, fg_color=PANEL, border_width=1, border_color=PANEL_BORDER)
        self.tabs.pack(fill="y", expand=True)
        # Kurze Namen, damit vier Tabs nebeneinander Platz haben
        add_tab = self.tabs.add("Wunsch")
        money_tab = self.tabs.add("Geld")
        budget_tab = self.tabs.add("Kategorien")
        loans_tab = self.tabs.add("Verliehen")

        # --- Tab 1: Wunsch hinzufügen (scrollbar, falls das Fenster niedrig ist) ---
        # feste Farbe statt "transparent", sonst haben die Beschriftungen im hellen Modus schwarze Kästen
        form = ctk.CTkScrollableFrame(add_tab, fg_color=PANEL)
        form.pack(fill="both", expand=True)
        self.name_entry = self.make_field(form, "Name", "z.B. Fahrradkorb")
        self.price_entry = self.make_field(form, "Preis (CHF)", "z.B. 24,90")
        self.estimated_check = ctk.CTkCheckBox(form, text="Preis ist nur geschätzt (ca.)",
                                               checkbox_width=20, checkbox_height=20)
        self.estimated_check.pack(anchor="w", padx=10, pady=(8, 0))

        ctk.CTkLabel(form, text="Priorität (1 = am wichtigsten)", text_color=GREY_TEXT).pack(anchor="w", padx=10, pady=(8, 2))
        self.priority_switch = ctk.CTkSegmentedButton(form, values=["1", "2", "3", "4", "5"])
        self.priority_switch.set("3")
        self.priority_switch.pack(fill="x", padx=10)

        self.note_entry = self.make_field(form, "Notiz (optional)", "z.B. rote Farbe")
        ctk.CTkLabel(form, text="Kategorie (optional)", text_color=GREY_TEXT).pack(anchor="w", padx=10, pady=(8, 2))
        self.item_category_combo = ctk.CTkComboBox(form, values=self.categories, height=36)
        self.item_category_combo.set("")
        self.item_category_combo.pack(fill="x", padx=10)
        self.link_entry = self.make_field(form, "Link zum Produkt (optional)", "https://…")

        # Geschenk: zwei Felder nebeneinander
        gift = ctk.CTkFrame(form, fg_color=GIFT_PANEL, corner_radius=8)
        gift.pack(fill="x", padx=6, pady=(12, 0))
        ctk.CTkLabel(gift, text=" Ist es ein Geschenk? (optional)", image=make_icon("gift", color=BLUE_TEXT, size=14),
                     compound="left", text_color=BLUE_TEXT).pack(anchor="w", padx=8, pady=(6, 0))
        gift_row = ctk.CTkFrame(gift, fg_color="transparent")
        gift_row.pack(fill="x", pady=(0, 8))
        for_box = ctk.CTkFrame(gift_row, fg_color="transparent")
        for_box.pack(side="left", fill="x", expand=True, anchor="n")
        due_box = ctk.CTkFrame(gift_row, fg_color="transparent")
        due_box.pack(side="left", fill="x", expand=True, anchor="n")
        self.for_entry = self.make_field(for_box, "Für wen?", "z.B. Mama", padx=(4, 2), wrap=150)
        self.due_entry = self.make_field(due_box, "Bis wann?", "TT.MM.JJJJ", padx=(2, 4), wrap=150)

        ctk.CTkButton(form, text="Hinzufügen", command=self.on_add_item, height=40,
                      image=make_icon("plus"), compound="left").pack(fill="x", padx=10, pady=(14, 2))
        ctk.CTkLabel(form, text="Tipp: Enter drücken geht auch", text_color=GREY_TEXT,
                     font=ctk.CTkFont(size=13)).pack(pady=(0, 6))

        # Enter in einem dieser Felder = Wunsch hinzufügen
        for entry in (self.name_entry, self.price_entry, self.note_entry, self.link_entry,
                      self.for_entry, self.due_entry):
            entry.bind("<Return>", lambda event: self.on_add_item())

        # --- Tab 2: Geld erfassen (auch scrollbar) ---
        money = ctk.CTkScrollableFrame(money_tab, fg_color=PANEL)
        money.pack(fill="both", expand=True)
        self.money_type = ctk.CTkSegmentedButton(money, values=["Einnahme", "Ausgabe"], command=self.on_money_type)
        self.money_type.set("Einnahme")
        self.money_type.pack(fill="x", padx=10, pady=(10, 0))

        # Kategorie: CTkComboBox = Liste zum Auswählen, man darf aber auch eine neue eintippen
        self.category_label = ctk.CTkLabel(money, text="Kategorie (optional)", text_color=GREY_TEXT)
        self.category_label.pack(anchor="w", padx=10, pady=(8, 2))
        self.category_combo = ctk.CTkComboBox(money, values=self.categories, height=36)
        self.category_combo.set("")
        self.category_combo.pack(fill="x", padx=10)
        ctk.CTkButton(money, text="Eigene Kategorien anlegen →", height=24, fg_color="transparent",
                      text_color=LINK, hover_color=HOVER, anchor="w", font=ctk.CTkFont(size=13, underline=True),
                      command=lambda: self.select_tab("Kategorien")).pack(anchor="w", padx=6)

        self.amount_entry = self.make_field(money, "Betrag (CHF)", "z.B. 20")
        self.money_date_entry = self.make_field(money, "Datum", "TT.MM.JJJJ")
        self.money_date_entry.insert(0, date.today().strftime("%d.%m.%Y"))   # heute ist schon eingetragen
        self.source_entry = self.make_field(money, "Quelle", "z.B. Taschengeld")
        self.money_note_entry = self.make_field(money, "Notiz (optional)", "z.B. weekly")

        ctk.CTkLabel(money, text="Wiederholen?", text_color=GREY_TEXT).pack(anchor="w", padx=10, pady=(10, 2))
        self.repeat_switch = ctk.CTkSegmentedButton(money, values=list(REPEAT), command=self.on_repeat)
        self.repeat_switch.set("Einmal")
        self.repeat_switch.pack(fill="x", padx=10)
        self.repeat_hint = ctk.CTkLabel(money, text="", text_color=GREY_TEXT, font=ctk.CTkFont(size=13),
                                        justify="left", wraplength=320, anchor="w")
        self.repeat_hint.pack(fill="x", padx=10)

        ctk.CTkButton(money, text="Eintragen", command=self.on_add_money, height=40,
                      image=make_icon("plus"), compound="left").pack(fill="x", padx=10, pady=(10, 10))

        for entry in (self.amount_entry, self.money_date_entry, self.source_entry, self.money_note_entry):
            entry.bind("<Return>", lambda event: self.on_add_money())

        ctk.CTkLabel(money, text="Wiederkehrend: Einnahmen und Abos",
                     font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=10, pady=(6, 0))
        self.subscription_label = ctk.CTkLabel(money, text="", anchor="w", justify="left", wraplength=280)
        self.subscription_label.pack(fill="x", padx=10, pady=(0, 4))
        self.recurring_box = ctk.CTkFrame(money, fg_color="transparent")
        self.recurring_box.pack(fill="x", padx=6)

        self.build_budget_tab(budget_tab)
        self.build_loans_tab(loans_tab)

    def build_loans_tab(self, tab):
        """Tab "Verliehen": wer mir Geld schuldet und wem ich Geld schulde."""
        loans = ctk.CTkScrollableFrame(tab, fg_color=PANEL)
        loans.pack(fill="both", expand=True)
        self.owed_label = ctk.CTkLabel(loans, text="", text_color=GREEN, anchor="w",
                                       font=ctk.CTkFont(size=16, weight="bold"))
        self.owed_label.pack(fill="x", padx=10, pady=(10, 0))
        self.owe_label = ctk.CTkLabel(loans, text="", text_color=ORANGE, anchor="w",
                                      font=ctk.CTkFont(size=16, weight="bold"))
        self.owe_label.pack(fill="x", padx=10)

        ctk.CTkLabel(loans, text="Neu eintragen", font=ctk.CTkFont(size=14, weight="bold")
                     ).pack(anchor="w", padx=10, pady=(14, 4))
        self.loan_kind = ctk.CTkSegmentedButton(loans, values=["Ich habe verliehen", "Ich habe geliehen"])
        self.loan_kind.set("Ich habe verliehen")
        self.loan_kind.pack(fill="x", padx=10)
        self.loan_person_entry = self.make_field(loans, "Wem? / Von wem?", "z.B. Luca")
        self.loan_amount_entry = self.make_field(loans, "Betrag (CHF)", "z.B. 20")
        self.loan_date_entry = self.make_field(loans, "Datum", "TT.MM.JJJJ")
        self.loan_date_entry.insert(0, date.today().strftime("%d.%m.%Y"))
        self.loan_note_entry = self.make_field(loans, "Wofür? (optional)", "z.B. Kino")
        for entry in (self.loan_person_entry, self.loan_amount_entry, self.loan_date_entry, self.loan_note_entry):
            entry.bind("<Return>", lambda event: self.on_lend())
        ctk.CTkButton(loans, text="Eintragen", height=40, image=make_icon("plus"), compound="left",
                      command=self.on_lend).pack(fill="x", padx=10, pady=(12, 0))

        ctk.CTkLabel(loans, text="Offen", font=ctk.CTkFont(size=14, weight="bold")
                     ).pack(anchor="w", padx=10, pady=(16, 4))
        self.loans_list = ctk.CTkFrame(loans, fg_color="transparent")
        self.loans_list.pack(fill="x", padx=6, pady=(0, 10))

    def build_budget_tab(self, tab):
        """Tab "Kategorien": eigene Kategorien anlegen/löschen und pro Kategorie ein Monatsbudget."""
        budget = ctk.CTkScrollableFrame(tab, fg_color=PANEL)
        budget.pack(fill="both", expand=True)
        self.budget_head = ctk.CTkLabel(budget, text="", text_color=GREY_TEXT, anchor="w")
        self.budget_head.pack(fill="x", padx=10, pady=(10, 0))
        self.budget_day = ctk.CTkLabel(budget, text="", anchor="w", font=ctk.CTkFont(size=24, weight="bold"))
        self.budget_day.pack(fill="x", padx=10)
        self.budget_day_caption = ctk.CTkLabel(budget, text="", text_color=GREY_TEXT, anchor="w", justify="left",
                                               wraplength=280, font=ctk.CTkFont(size=13))
        self.budget_day_caption.pack(fill="x", padx=10)

        # Neue Kategorie anlegen
        ctk.CTkLabel(budget, text="Neue Kategorie", font=ctk.CTkFont(size=14, weight="bold")
                     ).pack(anchor="w", padx=10, pady=(14, 0))
        self.new_category_entry = self.make_field(budget, "Name", "z.B. Töff-Benzin")
        self.new_category_entry.bind("<Return>", lambda event: self.on_add_category())
        ctk.CTkButton(budget, text="Kategorie hinzufügen", height=36, image=make_icon("plus"), compound="left",
                      command=self.on_add_category).pack(fill="x", padx=10, pady=(8, 0))

        # Budget festlegen
        ctk.CTkLabel(budget, text="Budget festlegen (pro Monat)",
                     font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=10, pady=(16, 0))
        ctk.CTkLabel(budget, text="Kategorie", text_color=GREY_TEXT).pack(anchor="w", padx=10, pady=(6, 2))
        self.budget_combo = ctk.CTkComboBox(budget, values=self.categories, height=36, state="readonly")
        self.budget_combo.set(self.categories[0] if self.categories else "")
        self.budget_combo.pack(fill="x", padx=10)
        self.budget_entry = self.make_field(budget, "Betrag pro Monat (CHF, 0 = kein Budget)", "z.B. 150")
        self.budget_entry.bind("<Return>", lambda event: self.on_set_budget())
        ctk.CTkButton(budget, text="Budget speichern", height=36, image=make_icon("check"), compound="left",
                      command=self.on_set_budget).pack(fill="x", padx=10, pady=(8, 0))

        # Alle Kategorien mit Budget-Stand
        ctk.CTkLabel(budget, text="Meine Kategorien", font=ctk.CTkFont(size=14, weight="bold")
                     ).pack(anchor="w", padx=10, pady=(16, 0))
        self.budget_list = ctk.CTkFrame(budget, fg_color="transparent")
        self.budget_list.pack(fill="x", padx=6, pady=(4, 10))

    def make_field(self, parent, label, placeholder, padx=10, wrap=280):
        """Beschriftung + Eingabefeld untereinander. Gibt das Eingabefeld zurück.

        Zu jedem Feld gibt es ein verstecktes rotes Fehler-Label (siehe show_field_error).
        """
        ctk.CTkLabel(parent, text=label, text_color=GREY_TEXT).pack(anchor="w", padx=padx, pady=(8, 2))
        entry = ctk.CTkEntry(parent, placeholder_text=placeholder, height=36)
        entry.pack(fill="x", padx=padx)

        # wraplength: lange Meldungen brechen um, statt die Seitenleiste breiter zu machen
        entry.error_label = ctk.CTkLabel(parent, text="", text_color=RED_TEXT, font=ctk.CTkFont(size=13),
                                         height=18, anchor="w", justify="left", wraplength=wrap)
        entry.error_padx = padx
        # Sobald man tippt, verschwindet der Fehler wieder (aber nicht beim Enter-Drücken selbst)
        entry.bind("<KeyRelease>", lambda event: event.keysym == "Return" or self.clear_field_error(entry), add="+")
        return entry

    # ---------- Fehler direkt am Feld ----------

    def show_field_error(self, entry, message):
        """Roter Rand am Feld und der Fehlertext direkt darunter."""
        entry.configure(border_color=RED, border_width=3)
        entry.error_label.configure(text="⚠ " + message)   # Symbol: nicht nur die rote Farbe
        entry.error_label.pack(anchor="w", padx=entry.error_padx, after=entry)

    def clear_field_error(self, entry):
        entry.configure(border_color=ctk.ThemeManager.theme["CTkEntry"]["border_color"], border_width=2)
        entry.error_label.pack_forget()

    def show_error_at(self, message, fields):
        """Zeigt den Fehler beim passenden Feld. fields: {"Anfang der Meldung": Eingabefeld}.

        Passt kein Feld, erscheint die Meldung unten als Hinweis.
        """
        for start, entry in fields.items():
            if message.startswith(start):
                self.show_field_error(entry, message)
                entry.focus()
                return
        self.show_toast(message, ok=False)

    def money_error(self, message, entry=None):
        """Fehler im grünen Kasten anzeigen (leer = Fehler weg)."""
        normal = ctk.ThemeManager.theme["CTkEntry"]["border_color"]
        for field in (self.reserve_entry, self.pay_entry):
            field.configure(border_color=RED if field is entry else normal, border_width=3 if field is entry else 2)
        self.money_error_label.configure(text=("⚠ " + message) if message else "")
        if message:
            self.money_error_label.pack(fill="x", padx=12, pady=(4, 0), before=self.money_end)
        else:
            self.money_error_label.pack_forget()

    # ---------- Meldung unten ("Toast") und Rückgängig ----------

    def snapshot(self):
        """Eine Kopie aller Daten – damit kann man später zurück."""
        return deepcopy(self.items), deepcopy(self.savings), deepcopy(self.recurring), deepcopy(self.loans)

    def done(self, before, message):
        """Nach jeder erfolgreichen Aktion: merken, speichern, neu anzeigen, Meldung zeigen."""
        self.undo_stack.append(before)
        del self.undo_stack[:-20]    # nur die letzten 20 Schritte behalten
        self.save_all()
        self.refresh()
        self.show_toast(message, ok=True, undo=True)

    def on_undo(self):
        """Macht die letzte Aktion rückgängig – mehrmals hintereinander geht auch."""
        if not self.undo_stack:
            self.show_toast("Nichts mehr rückgängig zu machen", ok=False)
            return
        self.items, self.savings, self.recurring, self.loans = self.undo_stack.pop()
        self.save_all()
        self.refresh()
        left = len(self.undo_stack)
        if left:
            self.show_toast(f"Rückgängig gemacht · noch {plural(left, 'Schritt', 'Schritte')} möglich",
                            ok=True, undo=True)
        else:
            self.show_toast("Rückgängig gemacht", ok=True)

    def show_toast(self, message, ok=True, undo=False):
        """Zeigt unten eine Meldung, die nach 6 Sekunden von selbst verschwindet."""
        self.hide_toast()
        self.toast = ctk.CTkFrame(self, fg_color=TOAST_BG, border_color=TOAST_BORDER, border_width=1,
                                  corner_radius=10)
        ctk.CTkLabel(self.toast, text="✓" if ok else "!", text_color="#6cc48a" if ok else "#f0a35a",
                     font=ctk.CTkFont(size=15, weight="bold")).pack(side="left", padx=(14, 6), pady=8)
        ctk.CTkLabel(self.toast, text=message, text_color="#dce4ee").pack(side="left", padx=(0, 14), pady=8)
        if undo:
            ctk.CTkButton(self.toast, text="Rückgängig", width=100, height=30, image=make_icon("undo", "#7cb7e8"),
                          compound="left", fg_color="transparent", border_width=1, border_color="#565b5e",
                          text_color="#7cb7e8", hover_color="#2b2b2b",
                          command=self.on_undo).pack(side="left", padx=(0, 10), pady=8)
        # place: genau in die Mitte unten, über alles andere
        self.toast.place(relx=0.5, rely=1.0, y=-24, anchor="s")
        self.toast.lift()
        self.toast_timer = self.after(6000, self.hide_toast)

    def hide_toast(self):
        if self.toast_timer is not None:
            self.after_cancel(self.toast_timer)
            self.toast_timer = None
        if self.toast is not None:
            self.toast.destroy()
            self.toast = None

    # ---------- Tastenkürzel ----------

    def bind_shortcuts(self):
        """Tastenkürzel fürs ganze Fenster."""
        shortcuts = {
            "n": self.key_new, "f": self.key_search, "k": self.on_buy, "r": self.key_reserve,
            "b": self.toggle_view, "l": self.toggle_theme, "z": self.on_undo, "h": self.toggle_hidden,
        }
        for letter, function in shortcuts.items():
            for key in (f"<Control-{letter}>", f"<Control-{letter.upper()}>"):
                self.bind(key, lambda event, f=function: f())
        self.bind("<Delete>", lambda event: None if self.typing() else self.key_delete())
        self.bind("<Escape>", lambda event: self.table.selection_remove())
        self.bind("<Down>", lambda event: self.move_selection(1))
        self.bind("<Up>", lambda event: self.move_selection(-1))

    def typing(self):
        """True, wenn gerade in ein Eingabefeld getippt wird."""
        return isinstance(self.focus_get(), tk.Entry)

    def key_new(self):
        self.show_view("Wünsche")
        self.select_tab("Wunsch")
        self.name_entry.focus()

    def select_tab(self, name):
        """Tab wechseln – aber nur, wenn er nicht schon offen ist.

        CTkTabview versteckt die anderen Tabs erst 100 ms später. Zweimal schnell hintereinander
        set() aufrufen (z.B. Strg+N gedrückt halten) kann sonst ALLE Tabs verstecken.
        """
        if self.tabs.get() != name:
            self.tabs.set(name)
            # Sicherheitsnetz: nach 150 ms den richtigen Tab nochmals zeigen
            self.after(150, lambda: self.tabs.set(self.tabs.get()))

    def key_search(self):
        if self.view == "Kassenbuch":
            self.ledger_view.search_entry.focus()
        else:
            self.search_entry.focus()

    def key_reserve(self):
        """Strg+R: ins Betragsfeld des grünen Kastens springen."""
        if self.money_box.winfo_ismapped():
            self.reserve_entry.focus()

    def key_delete(self):
        if self.view == "Kassenbuch":
            self.ledger_view.on_delete()
        else:
            self.on_delete()

    def move_selection(self, step):
        """Pfeiltasten: Auswahl in der Liste hoch/runter."""
        if self.typing() or self.view != "Wünsche":
            return
        rows = self.table.get_children()
        if not rows:
            return
        selection = self.table.selection()
        index = rows.index(selection[0]) + step if selection else 0
        index = max(0, min(len(rows) - 1, index))
        self.table.selection_set(rows[index])
        self.table.see(rows[index])

    # ---------- Anzeige aktualisieren ----------

    def refresh(self):
        """Zahlen, Liste und Buttons neu anzeigen – nach jeder Änderung aufrufen."""
        self.update_summary()
        self.update_due()
        self.update_table()
        self.update_buttons()
        self.update_recurring()
        self.update_budget()
        self.update_loans()
        self.ledger_view.fill()

    def update_summary(self):
        """Rechnet die Zahlen neu aus und zeigt sie an."""
        money = balance(self.savings)
        still_open = open_total(self.items)
        gap = missing(self.items, self.savings)

        self.balance_label.configure(text=f"{show_chf(money)} CHF")
        self.open_label.configure(text=f"{show_chf(still_open)} CHF")

        reserved = reserved_total(self.items)
        if reserved > 0:
            caption = f"davon {show_chf(reserved)} zurückgelegt · {show_chf(money - reserved)} frei"
        else:
            caption = "nichts zurückgelegt"
        owed_to_me, i_owe = loan_totals(self.loans)
        loans = []
        if owed_to_me:
            loans.append(f"↑ {show_chf(owed_to_me)} verliehen")
        if i_owe:
            loans.append(f"↓ {show_chf(i_owe)} Schulden")
        if loans:   # zweite Zeile, damit nichts abgeschnitten wird
            caption += "\n" + " · ".join(loans)
        self.balance_caption.configure(text=caption)

        # Unter "Offene Wünsche": Geschenke und geschätzte Preise
        open_items = [item for item in self.items if not item.bought]
        parts = []
        gifts = sum(item.remaining() for item in open_items if is_gift(item))
        if gifts:
            parts.append(f"davon Geschenke: {show_chf(gifts)}")
        estimated = sum(1 for item in open_items if item.estimated)
        if estimated:
            parts.append(f"{plural(estimated, 'Preis', 'Preise')} geschätzt")
        self.open_caption.configure(text=" · ".join(parts) if parts else "alle Preise genau")

        if gap > 0:
            self.missing_title.configure(text="Fehlt noch")
            self.missing_label.configure(text=f"{show_chf(gap)} CHF", text_color=ORANGE)
        else:
            self.missing_title.configure(text="Bleibt übrig")
            self.missing_label.configure(text=f"{show_chf(-gap)} CHF", text_color=GREEN)

        if still_open == 0:   # keine offenen Wünsche -> kein "100 % gespart" anzeigen
            self.progress.set(0)
            self.progress_label.configure(text="Noch keine offenen Wünsche")
        else:
            share = max(0.0, min(1.0, money / still_open))
            self.progress.set(share)
            self.progress_label.configure(text=f"{share * 100:.0f} % gespart")

    def update_due(self):
        """Kasten "Bald fällige Geschenke": nächste 30 Tage, rot ab 3 Tagen."""
        for line in self.due_lines:
            line.destroy()
        self.due_lines = []
        gifts = due_gifts(self.items)
        if not gifts:
            self.due_box.pack_forget()
            return
        for item, days_left in gifts[:3]:
            line = ctk.CTkFrame(self.due_box, fg_color="transparent")
            line.pack(fill="x", padx=12)
            ctk.CTkLabel(line, text=f"{item.name} für {item.for_whom}", height=20).pack(side="left")
            urgent = "⚠ " if days_left <= 3 else ""
            ctk.CTkLabel(line, text=f"{urgent}{days_text(days_left)} ({item.due.strftime('%d.%m.')})", height=20,
                         text_color=RED_TEXT if days_left <= 3 else ORANGE,
                         font=ctk.CTkFont(weight="bold" if days_left <= 3 else "normal")).pack(side="right")
            self.due_lines.append(line)
        self.due_lines[-1].pack_configure(pady=(0, 6))
        self.due_box.pack(fill="x", padx=16, pady=(0, 6), before=self.list_box)

    def visible_items(self):
        """Die Wünsche, die laut Umschalter, Suche und Sortierung angezeigt werden."""
        if self.filter == "Offen":
            items = [item for item in self.items if not item.bought]
        elif self.filter == "Geschenke":
            items = [item for item in self.items if not item.bought and is_gift(item)]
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
        """Baut die Liste neu auf."""
        self.table.set_sort(self.sort_key)
        rows = []
        for item in self.visible_items():
            status = item_status(item, self.savings, self.items)
            if HIDDEN["on"] and status.startswith("fehlt"):
                status = "fehlt ••••"
            if item.bought:
                kind, status = "bought", "✓ gekauft"
            elif status.startswith("✓"):
                kind = "ok"
            else:
                kind, status = "missing", "! " + status

            # Zwei Balken unter dem Wunsch: wie viel schon bezahlt und wie viel zurückgelegt ist
            bars = []
            if not item.bought and item.paid > 0:
                share = min(1.0, item.paid / item.price) if item.price > 0 else 0
                bars.append(("paid", share,
                             f"Bezahlt: {show_chf(item.paid)} von {show_chf(item.price)}"))
            if not item.bought and item.reserved > 0:
                rest = item.remaining()
                share = min(1.0, item.reserved / rest) if rest > 0 else 0
                bars.append(("saved", share,
                             f"Zurückgelegt: {show_chf(item.reserved)} von {show_chf(rest)}"))

            note = item.note
            if item.bought and bought_text(item):
                note = bought_text(item) + (f" · {item.note}" if item.note else "")

            rows.append({
                "iid": str(item.id),
                "priority": item.priority,
                "name": item.name,
                "gift": gift_text(item),
                "link": item.link,
                "category": item.category,
                "note": note,
                "bars": bars,
                "price": ("ca. " if item.estimated else "") + show_chf(item.price),
                "status": status,
                "status_kind": kind,
                "bought": item.bought,
            })
        self.table.set_rows(rows, self.empty_text())

    def empty_text(self):
        """Was in der leeren Liste steht."""
        if self.search_entry.get().strip():
            return "Nichts gefunden.\nVersuch es mit einem anderen Suchwort."
        if self.filter == "Geschenke":
            return "Keine offenen Geschenke.\nTrag rechts bei „Für wen?“ einen Namen ein."
        if self.filter == "Gekauft":
            return "Noch nichts gekauft."
        return "Keine offenen Wünsche.\nFüge rechts deinen ersten Wunsch hinzu."

    def selected_item(self):
        """Das ausgewählte Item oder None, wenn nichts ausgewählt ist."""
        selection = self.table.selection()
        if not selection:
            return None
        return self.find_item(int(selection[0]))

    def update_buttons(self):
        """Buttons und grüner Kasten passend zur ausgewählten Zeile."""
        item = self.selected_item()
        set_enabled(self.delete_button, item is not None)

        # Ist der ausgewählte Wunsch schon gekauft, wird aus "Kaufen" ein "Rückgängig"
        # Geschätzte Preise darf man immer versuchen zu kaufen – der echte Preis kommt erst im Fenster
        money = available_for(item, self.items, self.savings) if item else 0
        too_expensive = (item is not None and not item.bought and not item.estimated
                         and item.remaining() > money)
        if item and item.bought:
            self.buy_button.configure(text="Kauf rückgängig machen", image=self.icon_undo)
            set_enabled(self.buy_button, True)
        else:
            can_buy = item is not None and not too_expensive
            self.buy_button.configure(text="Als gekauft markieren",
                                      image=self.icon_check if can_buy else self.icon_check_off)
            set_enabled(self.buy_button, can_buy)

        if too_expensive:
            self.selection_hint.configure(
                text=f"⚠ Ausgewählt: {item.name}  ·  Zu wenig Geld – es fehlen noch {show_chf(item.remaining() - money)} CHF")
        elif item:
            self.selection_hint.configure(text=f"Ausgewählt: {item.name}  ·  Doppelklick zum Bearbeiten")
        else:
            self.selection_hint.configure(text="Zeile anklicken, um sie auszuwählen  ·  Doppelklick zum Bearbeiten")

        self.update_money_box(item)

    def update_money_box(self, item):
        """Den grünen Kasten nur zeigen, wenn ein offener Wunsch ausgewählt ist."""
        if item is None or item.bought:
            self.money_box.pack_forget()
            self.selection_hint.pack(fill="x", padx=16, pady=(4, 8), after=self.actions)
            return
        self.selection_hint.pack_forget()   # der Kasten nennt den Wunsch schon – spart Platz

        if self.reserve_item_id != item.id:   # anderer Wunsch -> alter Fehler und alte Eingaben weg
            self.reserve_item_id = item.id
            if not str(self.focus_get() or "").startswith(str(self.search_entry)):
                self.focus()                  # Cursor aus den Feldern nehmen -> Beispieltexte erscheinen
            self.money_error("")
            for entry in (self.reserve_entry, self.pay_entry, self.pay_note_entry):
                clear_entry(entry)

        free = free_money(self.items, self.savings)
        still_needed = round(item.remaining() - item.reserved, 2)
        self.money_title.configure(text=f"Geld für {item.name}")
        info = f"zurückgelegt: {show_chf(item.reserved)}"
        if item.paid > 0:
            info += f" · bezahlt: {show_chf(item.paid)}"
        self.money_info.configure(text=info + f" · frei: {show_chf(free)}")
        for amount, button in self.quick_buttons:
            ok = amount <= free + 0.001 and amount <= still_needed + 0.001
            set_enabled(button, ok)
        if item.reserved > 0:
            self.release_button.pack(side="left", padx=(6, 0))
        else:
            self.release_button.pack_forget()

        if item.paid > 0:
            self.finish_button.pack(side="left", padx=(6, 0))
        else:
            self.finish_button.pack_forget()

        if not self.money_box.winfo_ismapped():
            self.money_box.pack(fill="x", padx=16, pady=(10, 14), after=self.actions)

    def update_recurring(self):
        """Liste "Wiederkehrend: Einnahmen und Abos" im Tab Geld erfassen."""
        for child in self.recurring_box.winfo_children():
            child.destroy()
        monthly, yearly = subscription_costs(self.recurring)
        if monthly:
            self.subscription_label.configure(
                text=f"Deine Abos kosten {show_chf(monthly)} CHF pro Monat = {show_chf(yearly)} CHF pro Jahr")
        else:
            self.subscription_label.configure(text="")
        if not self.recurring:
            ctk.CTkLabel(self.recurring_box, text="Noch keine. Wähle oben „Jede Woche“ oder „Jeden Monat“.",
                         text_color=GREY_TEXT, font=ctk.CTkFont(size=13), wraplength=320,
                         justify="left").pack(anchor="w", padx=4)
            return
        for entry in self.recurring:
            row = ctk.CTkFrame(self.recurring_box, fg_color=ROW_ODD)
            row.pack(fill="x", pady=2)
            if entry.amount > 0:
                text, color = f"↑ +{show_chf(entry.amount)}", GREEN
            else:
                text, color = f"↓ {show_chf(entry.amount)}", ORANGE
            ctk.CTkLabel(row, text=text, text_color=color,
                         font=ctk.CTkFont(weight="bold")).pack(side="left", padx=(10, 6))
            ctk.CTkLabel(row, text=recurring_text(entry), font=ctk.CTkFont(size=13), wraplength=200,
                         justify="left", anchor="w").pack(side="left", fill="x", expand=True, pady=4)
            ctk.CTkButton(row, text="×", width=32, height=32, fg_color="transparent", hover_color=HOVER,
                          text_color=GREY_TEXT, command=lambda e=entry: self.on_delete_recurring(e)
                          ).pack(side="right", padx=4)

    def find_item(self, item_id):
        """Das Item mit dieser ID oder None."""
        for item in self.items:
            if item.id == item_id:
                return item
        return None

    # ---------- Aktionen (Buttons, Umschalter) ----------

    def on_filter(self, value):
        self.filter = value
        self.update_table()
        self.update_buttons()

    def on_search(self):
        self.update_table()
        self.update_buttons()

    def on_sort(self, key):
        self.sort_key = key
        self.update_table()
        self.update_buttons()

    def show_item_menu(self, event):
        """Rechtsklick auf einen Wunsch: kleines Menü mit den wichtigsten Aktionen."""
        item = self.selected_item()
        if item is None:
            return
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        menu = tk.Menu(self, tearoff=0, font=("Segoe UI", -int(14 * scale)), bg=now(PANEL), fg=now(TEXT),
                       activebackground=BLUE, activeforeground="#ffffff", disabledforeground=now(GREY_TEXT),
                       borderwidth=1)
        if item.bought:
            menu.add_command(label="↩  Kauf rückgängig machen", command=self.on_buy)
        else:
            can_buy = item.estimated or item.remaining() <= available_for(item, self.items, self.savings)
            menu.add_command(label="✓  Als gekauft markieren", command=self.on_buy,
                             state="normal" if can_buy else "disabled")
        menu.add_command(label="✎  Bearbeiten …", command=self.on_edit)
        if not item.bought:
            menu.add_command(label="     Geld zurücklegen …", command=lambda: self.focus_money_field(self.reserve_entry))
            menu.add_command(label="     Teil bezahlen …", command=lambda: self.focus_money_field(self.pay_entry))
        if item.link:
            menu.add_command(label="↗  Produkt im Browser öffnen", command=lambda: self.open_link(str(item.id)))
        menu.add_separator()
        menu.add_command(label="✕  Löschen", command=self.on_delete, foreground=now(RED_TEXT))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def focus_money_field(self, entry):
        """Cursor ins Feld im grünen Kasten setzen (aus dem Rechtsklick-Menü)."""
        self.update_idletasks()
        entry.focus()

    def open_link(self, iid):
        """Öffnet den Link eines Wunsches im Browser."""
        item = self.find_item(int(iid))
        if item is not None and item.link:
            webbrowser.open(item.link)

    def on_add_item(self):
        fields = {"Name": self.name_entry, "Preis": self.price_entry, "Datum": self.due_entry,
                  "Link": self.link_entry}
        for entry in fields.values():
            self.clear_field_error(entry)
        before = self.snapshot()
        try:
            add_item(self.items, self.name_entry.get(), self.price_entry.get(),
                     self.priority_switch.get(), self.note_entry.get(),
                     for_whom=self.for_entry.get(), estimated=self.estimated_check.get() == 1,
                     due=self.due_entry.get(), link=self.link_entry.get(),
                     category=self.item_category_combo.get())
        except ValueError as error:
            self.show_error_at(str(error), fields)
            return

        new_item = self.items[-1]
        for entry in (self.name_entry, self.price_entry, self.note_entry, self.link_entry,
                      self.for_entry, self.due_entry):
            clear_entry(entry)
        self.estimated_check.deselect()
        self.remember_category(new_item.category)
        self.item_category_combo.set("")
        self.priority_switch.set("3")
        if self.filter == "Gekauft" or (self.filter == "Geschenke" and not is_gift(new_item)):
            self.filter_switch.set("Offen")
            self.filter = "Offen"
        self.name_entry.focus()  # gleich den nächsten Wunsch eintippen
        self.done(before, f"{display_name(new_item)} hinzugefügt")

    def on_buy(self):
        """Kaufen – oder, wenn schon gekauft, den Kauf rückgängig machen."""
        item = self.selected_item()
        if item is None:
            return
        if item.bought:
            before = self.snapshot()
            if unmark_bought(self.items, self.savings, item.id):
                self.done(before, f"Kauf von {item.name} rückgängig gemacht")
            return
        if item.estimated:
            BuyDialog(self, item)     # zuerst nach dem echten Preis fragen
            return
        try:
            self.buy(item.id)
        except ValueError as error:   # zu wenig Geld
            self.show_toast(str(error), ok=False)

    def buy(self, item_id, real_price=None):
        """Kauft den Wunsch. Wirft ValueError, wenn das Geld nicht reicht oder der Preis falsch ist."""
        before = self.snapshot()
        if mark_bought(self.items, self.savings, item_id, real_price):
            item = self.find_item(item_id)
            self.done(before, f"{item.name} gekauft (−{show_chf(item.price)} CHF)")

    def save_all(self):
        save_items(self.items_file, self.items)
        save_savings(self.savings_file, self.savings)
        save_recurring(self.recurring_file, self.recurring)
        save_loans(self.loans_file, self.loans)

    def reload_data(self):
        """Alle Daten neu von der Festplatte laden (nach dem Wiederherstellen eines Backups)."""
        self.items = load_items(self.items_file)
        self.savings = load_savings(self.savings_file)
        self.recurring = load_recurring(self.recurring_file)
        self.loans = load_loans(self.loans_file)
        self.undo_stack = []
        self.table.selection_remove()
        self.refresh()

    def on_edit(self):
        """Öffnet ein kleines Fenster, um den ausgewählten Wunsch zu bearbeiten."""
        item = self.selected_item()
        if item is not None:
            EditDialog(self, item)

    def save_edit(self, item_id, name, price, priority, note, for_whom, estimated, due, link, category):
        """Wird vom Bearbeiten-Fenster aufgerufen. Wirft ValueError bei falscher Eingabe."""
        before = self.snapshot()
        edit_item(self.items, item_id, name, price, priority, note, for_whom, estimated, due, link, category)
        self.remember_category(category.strip())
        self.done(before, "Änderungen gespeichert")
        if self.table.exists(str(item_id)):
            self.table.selection_set(str(item_id))  # Zeile bleibt ausgewählt

    def on_delete(self):
        """Löscht ohne Nachfrage – dafür gibt es unten „Rückgängig“."""
        item = self.selected_item()
        if item is None:
            return
        before = self.snapshot()
        delete_item(self.items, item.id)
        self.done(before, f"{item.name} gelöscht")

    def on_money_type(self, value):
        """Einnahme/Ausgabe umgeschaltet: bei Ausgaben ist die Kategorie Pflicht (sonst "Sonstiges")."""
        if value == "Ausgabe":
            self.category_label.configure(text="Kategorie")
            if not self.category_combo.get().strip():
                self.category_combo.set("Sonstiges")
        else:
            self.category_label.configure(text="Kategorie (optional)")
            if self.category_combo.get() == "Sonstiges":
                self.category_combo.set("")
        self.on_repeat(self.repeat_switch.get())

    def remember_category(self, category):
        """Eine neu eingetippte Kategorie automatisch in "Meine Kategorien" aufnehmen."""
        if category and category.lower() not in (c.lower() for c in self.categories):
            add_category(self.categories, category)
            save_settings(self.settings_file, self.settings)

    def on_repeat(self, value):
        """Hinweis unter "Wiederholen?"."""
        what = "Abo: wird" if self.money_type.get() == "Ausgabe" else "Wird"
        texts = {"Einmal": "", "Jede Woche": f"{what} ab jetzt jede Woche am selben Wochentag eingetragen.",
                 "Jeden Monat": f"{what} ab jetzt jeden Monat am selben Tag eingetragen."}
        self.repeat_hint.configure(text=texts[value])

    def budget_warning(self, category):
        """Kurzer Hinweis, wenn das Budget dieser Kategorie fast aufgebraucht oder überzogen ist."""
        for row in budget_status(self.savings, self.budgets):
            if row["category"] == category:
                if row["state"] == "over":
                    return f" · ⚠ Budget {category} überzogen um {show_chf(-row['left'])} CHF"
                if row["state"] == "warn":
                    return f" · ⚠ Budget {category}: nur noch {show_chf(row['left'])} CHF"
        return ""

    def on_add_money(self):
        fields = {"Betrag": self.amount_entry, "So viel Geld": self.amount_entry, "Wiederholen": self.amount_entry,
                  "Quelle": self.source_entry, "Datum": self.money_date_entry}
        for entry in (self.amount_entry, self.source_entry, self.money_date_entry):
            self.clear_field_error(entry)
        every = REPEAT[self.repeat_switch.get()]
        before = self.snapshot()
        try:
            amount = to_number(self.amount_entry.get(), "Betrag")
            if amount <= 0:
                raise ValueError("Betrag muss grösser als 0 sein.")
            category = self.category_combo.get().strip()
            if self.money_type.get() == "Ausgabe":
                amount = -amount
                category = category or "Sonstiges"
            day = parse_day(self.money_date_entry.get())
            add_saving(self.savings, amount, self.source_entry.get(), self.money_note_entry.get(),
                       reserved=reserved_total(self.items), category=category, day=day)
            if every:
                add_recurring(self.recurring, amount, self.source_entry.get(), every, self.money_note_entry.get(),
                              start=day, category=category)
        except ValueError as error:
            self.show_error_at(str(error), fields)
            return

        for entry in (self.amount_entry, self.source_entry, self.money_note_entry):
            clear_entry(entry)
        if day != date.today():   # Datum wieder auf heute stellen
            clear_entry(self.money_date_entry)
            self.money_date_entry.insert(0, date.today().strftime("%d.%m.%Y"))
        self.repeat_switch.set("Einmal")
        self.on_repeat("Einmal")
        self.focus()
        sign = "+" if amount > 0 else ""
        message = f"{sign}{show_chf(amount)} CHF eingetragen"
        if day != date.today():
            message += f" (am {day.strftime('%d.%m.%Y')})"
        if every:
            message += f" · ab jetzt {EVERY[every]}"
        self.remember_category(category)
        if category:
            message += f" ({category})" + self.budget_warning(category)
        self.done(before, message)

    def on_delete_recurring(self, entry):
        before = self.snapshot()
        delete_recurring(self.recurring, entry.id)
        self.done(before, f"{entry.source} wird nicht mehr automatisch eingetragen")

    def on_reserve(self, amount=None):
        """+5/+10/+20 oder den Betrag aus dem Feld für den ausgewählten Wunsch zurücklegen."""
        item = self.selected_item()
        if item is None or item.bought:
            return
        if amount is None:
            amount = self.reserve_entry.get()
        before = self.snapshot()
        try:
            total = reserve(self.items, self.savings, item.id, amount)
        except ValueError as error:
            self.money_error(str(error), self.reserve_entry)
            return
        clear_entry(self.reserve_entry)
        self.money_error("")
        self.done(before, f"Zurückgelegt für {item.name}: jetzt {show_chf(total)} CHF")
        self.table.selection_set(str(item.id))

    def on_release(self):
        """Das zurückgelegte Geld des ausgewählten Wunsches wieder freigeben."""
        item = self.selected_item()
        if item is None:
            return
        before = self.snapshot()
        amount = release(self.items, item.id)
        self.done(before, f"{show_chf(amount)} CHF von {item.name} wieder frei")
        self.table.selection_set(str(item.id))

    def on_pay(self):
        """Einen Teil bezahlen (z.B. Anzahlung oder Fahrlektion) – zuerst aus dem Zurückgelegten."""
        item = self.selected_item()
        if item is None or item.bought:
            return
        before = self.snapshot()
        note = self.pay_note_entry.get()
        try:
            pay_part(self.items, self.savings, item.id, self.pay_entry.get(), note)
        except ValueError as error:
            self.money_error(str(error), self.pay_entry)
            return
        amount = item.paid - before[0][self.items.index(item)].paid   # wie viel gerade bezahlt wurde
        clear_entry(self.pay_entry)
        clear_entry(self.pay_note_entry)
        self.money_error("")
        what = f" ({note.strip()})" if note.strip() else ""
        self.done(before, f"−{show_chf(amount)} CHF für {item.name}{what} bezahlt · insgesamt bezahlt: {show_chf(item.paid)}")
        self.table.selection_set(str(item.id))

    def on_finish(self):
        """Wunsch ist erledigt: gilt als gekauft, der Rest wird frei."""
        item = self.selected_item()
        if item is None:
            return
        before = self.snapshot()
        freed = finish_item(self.items, item.id)
        self.done(before, f"{item.name} erledigt (bezahlt: {show_chf(item.price)}) · {show_chf(freed)} CHF wieder frei")

    def update_budget(self):
        """Tab "Kategorien" neu anzeigen: pro-Tag-Betrag und alle Kategorien mit ihrem Budget."""
        for child in self.budget_list.winfo_children():
            child.destroy()
        # Auswahllisten überall auf den neuesten Stand bringen
        for combo in (self.category_combo, self.budget_combo, self.ledger_view.set_combo, self.item_category_combo):
            combo.configure(values=self.categories)
        if self.budget_combo.get() not in self.categories:
            self.budget_combo.set(self.categories[0] if self.categories else "")

        today = date.today()
        self.budget_head.configure(text=f"{month_name(today)} · noch {plural(days_left_in_month(today), 'Tag', 'Tage')}")
        rows = {row["category"]: row for row in budget_status(self.savings, self.budgets)}
        if rows:
            self.budget_day.configure(text=f"{show_chf(daily_allowance(self.savings, self.budgets))} CHF pro Tag")
            self.budget_day_caption.configure(text="kannst du bis Ende Monat noch ausgeben (alle Budgets zusammen)")
        else:
            self.budget_day.configure(text="Noch kein Budget")
            self.budget_day_caption.configure(text="Lege unten fest, wie viel du pro Monat für eine Kategorie "
                                                   "ausgeben willst, z.B. Ausgang 150 CHF.")

        if not self.categories:
            ctk.CTkLabel(self.budget_list, text="Noch keine Kategorien. Lege oben eine an.",
                         text_color=GREY_TEXT).pack(anchor="w", padx=4)
        for name in self.categories:
            row = rows.get(name)
            box = ctk.CTkFrame(self.budget_list, fg_color=ROW_ODD)
            box.pack(fill="x", pady=3)
            top = ctk.CTkFrame(box, fg_color="transparent")
            top.pack(fill="x", padx=10, pady=6 if row is None else (6, 0))
            ctk.CTkLabel(top, text=name, font=ctk.CTkFont(size=14, weight="bold")).pack(side="left")
            delete = ctk.CTkButton(top, text="×", width=28, height=28, fg_color="transparent", hover_color=HOVER,
                                   text_color=GREY_TEXT, command=lambda c=name: self.on_remove_category(c))
            delete.pack(side="right")
            Tooltip(delete, f"Kategorie „{name}“ löschen")
            if row is None:
                ctk.CTkLabel(top, text="kein Budget", text_color=GREY_TEXT).pack(side="right", padx=6)
                continue
            ctk.CTkLabel(top, text=f"{show_chf(row['spent'])} von {show_chf(row['budget'])}").pack(side="right", padx=6)
            color = {"ok": BUDGET_OK, "warn": BUDGET_WARN, "over": BUDGET_OVER}[row["state"]]
            bar = ctk.CTkProgressBar(box, height=10, progress_color=color)
            bar.set(min(1.0, row["share"]))
            bar.pack(fill="x", padx=10, pady=(4, 0))
            # Symbol + Text, nicht nur die Farbe des Balkens
            if row["state"] == "over":
                text, text_color = f"! überzogen um {show_chf(-row['left'])} CHF", RED_TEXT
            elif row["state"] == "warn":
                text, text_color = f"⚠ fast aufgebraucht · noch {show_chf(row['left'])} CHF", ORANGE
            else:
                text, text_color = f"✓ noch {show_chf(row['left'])} CHF · {show_chf(row['per_day'])} pro Tag", GREEN
            ctk.CTkLabel(box, text=text, text_color=text_color, anchor="w",
                         font=ctk.CTkFont(size=13, weight="bold")).pack(fill="x", padx=10, pady=(2, 6))

    def on_add_category(self):
        self.clear_field_error(self.new_category_entry)
        try:
            name = add_category(self.categories, self.new_category_entry.get())
        except ValueError as error:
            self.show_field_error(self.new_category_entry, str(error))
            return
        save_settings(self.settings_file, self.settings)
        clear_entry(self.new_category_entry)
        self.update_budget()
        self.show_toast(f"Kategorie „{name}“ hinzugefügt")

    def on_remove_category(self, name):
        """Kategorie aus der Auswahl löschen (samt Budget). Alte Einträge behalten ihre Kategorie."""
        remove_category(self.categories, name)
        self.budgets.pop(name, None)
        save_settings(self.settings_file, self.settings)
        self.update_budget()
        self.show_toast(f"Kategorie „{name}“ gelöscht (alte Einträge behalten sie)")

    def on_set_budget(self):
        self.clear_field_error(self.budget_entry)
        category = self.budget_combo.get()
        try:
            set_budget(self.budgets, category, self.budget_entry.get())
        except ValueError as error:
            self.show_field_error(self.budget_entry, str(error))
            return
        save_settings(self.settings_file, self.settings)
        clear_entry(self.budget_entry)
        self.update_budget()
        if category in self.budgets:
            self.show_toast(f"Budget {category}: {show_chf(self.budgets[category])} CHF pro Monat")
        else:
            self.show_toast(f"Budget {category} gelöscht")

    def set_entry_category(self, index, category):
        """Kategorie eines Kassenbuch-Eintrags ändern (vom Kassenbuch aufgerufen)."""
        before = self.snapshot()
        set_saving_category(self.savings, index, category)
        self.remember_category(category.strip())
        self.done(before, f"Kategorie geändert: {category.strip()}")

    def update_loans(self):
        """Tab "Verliehen" neu anzeigen."""
        for child in self.loans_list.winfo_children():
            child.destroy()
        owed_to_me, i_owe = loan_totals(self.loans)
        self.owed_label.configure(text=f"↑ Dir schuldet man: {show_chf(owed_to_me)} CHF")
        self.owe_label.configure(text=f"↓ Du schuldest: {show_chf(i_owe)} CHF")

        open_loans = [loan for loan in self.loans if loan.open_amount() > 0]
        if not open_loans:
            ctk.CTkLabel(self.loans_list, text="Nichts offen – alles zurückbezahlt." if self.loans else
                         "Noch nichts eingetragen. Oben kannst du verliehenes oder geliehenes Geld eintragen.",
                         text_color=GREY_TEXT, wraplength=300, justify="left").pack(anchor="w", padx=4)
        for loan in sorted(open_loans, key=lambda loan: loan.date):
            lent = loan.kind == "lent"
            box = ctk.CTkFrame(self.loans_list, fg_color=ROW_ODD)
            box.pack(fill="x", pady=3)
            top = ctk.CTkFrame(box, fg_color="transparent")
            top.pack(fill="x", padx=10, pady=(6, 0))
            ctk.CTkLabel(top, text=loan.person, font=ctk.CTkFont(size=14, weight="bold")).pack(side="left")
            # Pfeil + Wort + Farbe: nicht nur die Farbe zeigt, wer wem schuldet
            text = (f"↑ schuldet dir {show_chf(loan.open_amount())}" if lent
                    else f"↓ du schuldest {show_chf(loan.open_amount())}")
            ctk.CTkLabel(top, text=text, text_color=GREEN if lent else ORANGE,
                         font=ctk.CTkFont(size=13, weight="bold")).pack(side="right")
            details = loan.date.strftime("%d.%m.%Y") + (f" · {loan.note}" if loan.note else "")
            if loan.repaid:
                details += f" · {show_chf(loan.repaid)} von {show_chf(loan.amount)} zurück"
            ctk.CTkLabel(box, text=details, text_color=GREY_TEXT, anchor="w",
                         font=ctk.CTkFont(size=13)).pack(fill="x", padx=10)
            row = ctk.CTkFrame(box, fg_color="transparent")
            row.pack(fill="x", padx=10, pady=(4, 8))
            amount_entry = ctk.CTkEntry(row, placeholder_text="CHF (leer = alles)", width=130, height=32)
            amount_entry.pack(side="left")
            button_text = "Zurückbekommen" if lent else "Zurückbezahlt"
            ctk.CTkButton(row, text=button_text, height=32,
                          command=lambda l=loan, e=amount_entry: self.on_repay(l, e)).pack(side="left", padx=(6, 0))
            amount_entry.bind("<Return>", lambda event, l=loan, e=amount_entry: self.on_repay(l, e))

    def on_lend(self):
        """Verliehenes oder geliehenes Geld eintragen."""
        fields = {"Person": self.loan_person_entry, "Betrag": self.loan_amount_entry, "Datum": self.loan_date_entry}
        for entry in fields.values():
            self.clear_field_error(entry)
        kind = "lent" if self.loan_kind.get() == "Ich habe verliehen" else "borrowed"
        before = self.snapshot()
        try:
            loan = lend_money(self.loans, self.savings, self.loan_person_entry.get(), self.loan_amount_entry.get(),
                              kind, self.loan_date_entry.get(), self.loan_note_entry.get(),
                              reserved=reserved_total(self.items))
        except ValueError as error:
            self.show_error_at(str(error), fields)
            return
        for entry in (self.loan_person_entry, self.loan_amount_entry, self.loan_note_entry):
            clear_entry(entry)
        clear_entry(self.loan_date_entry)
        self.loan_date_entry.insert(0, date.today().strftime("%d.%m.%Y"))
        self.focus()
        if kind == "lent":
            self.done(before, f"{show_chf(loan.amount)} CHF an {loan.person} verliehen")
        else:
            self.done(before, f"{show_chf(loan.amount)} CHF von {loan.person} geliehen")

    def on_repay(self, loan, entry):
        """Rückzahlung (ganz oder teilweise)."""
        before = self.snapshot()
        try:
            amount = repay_loan(self.loans, self.savings, loan.id, entry.get(), reserved=reserved_total(self.items))
        except ValueError as error:
            self.show_toast(str(error), ok=False)
            return
        loan = next(l for l in self.loans if l.id == loan.id)
        rest = loan.open_amount()
        what = (f"{show_chf(amount)} CHF von {loan.person} zurückbekommen" if loan.kind == "lent"
                else f"{show_chf(amount)} CHF an {loan.person} zurückbezahlt")
        self.done(before, what + (f" · noch {show_chf(rest)} offen" if rest else " · erledigt ✓"))

    def edit_entry(self, index, day, amount, source, note, category):
        """Kassenbuch-Eintrag ändern (vom Bearbeiten-Fenster). Gibt die neue Stelle zurück."""
        before = self.snapshot()
        new_index = edit_saving(self.items, self.savings, index, day, amount, source, note, category)
        self.remember_category(category.strip())
        self.done(before, "Eintrag geändert")
        return new_index

    def on_export(self):
        """Die angezeigten Kassenbuch-Einträge (und alle Wünsche) als Excel- oder CSV-Datei speichern."""
        path = filedialog.asksaveasfilename(
            parent=self, title="Exportieren", defaultextension=".xlsx",
            initialfile=f"Wishlist_{date.today().strftime('%Y-%m-%d')}.xlsx",
            filetypes=[("Excel-Datei", "*.xlsx"), ("CSV-Datei (für Excel)", "*.csv")])
        if not path:
            return   # Abbrechen gedrückt
        shown = [saving for index, saving in self.ledger_view.shown]
        try:
            if path.lower().endswith(".csv"):
                export_csv(path, shown)
            else:
                export_xlsx(path, shown, self.items)
        except PermissionError:
            self.show_toast("Speichern ging nicht – ist die Datei vielleicht in Excel offen?", ok=False)
            return
        except ImportError:
            self.show_toast("Für Excel fehlt das Paket openpyxl: pip install openpyxl", ok=False)
            return
        self.show_toast(f"Exportiert: {Path(path).name} ({plural(len(shown), 'Eintrag', 'Einträge')})")

    def delete_entry(self, index):
        """Löscht einen Kassenbuch-Eintrag. Wirft ValueError, wenn das nicht geht."""
        before = self.snapshot()
        saving = self.savings[index]
        changed = delete_saving(self.items, self.savings, index, self.loans)
        sign = "+" if saving.amount > 0 else ""
        what = source_label(saving)
        message = f"Eintrag {sign}{show_chf(saving.amount)} CHF ({what}) gelöscht"
        if changed:
            message += f" · {changed}"
        self.done(before, message)


class LedgerView(ctk.CTkFrame):
    """Das Kassenbuch: Diagramm oben, Filter und Suche, alle Einträge, Einträge löschen."""

    # (Schlüssel, Überschrift, Ausrichtung, Breite, darf breiter werden)
    COLUMNS = (("date", "Datum", "w", 100, False), ("kind", "Art", "w", 115, False),
               ("category", "Kategorie", "w", 130, False), ("source", "Quelle", "w", 160, True),
               ("note", "Notiz", "w", 200, True), ("amount", "Betrag (CHF)", "e", 130, False))

    def __init__(self, parent, app):
        super().__init__(parent, border_width=1)
        self.app = app
        self.chart_mode = "Balken"
        self.kind = "Alle"
        self.month = ""                 # "" = alle Monate, sonst z.B. "2026-12"
        self.month_keys = {"Alle Monate": ""}
        self.category = ""              # "" = alle Kategorien
        scale = ctk.ScalingTracker.get_widget_scaling(self)

        # --- Kopf: Titel + Diagramm-Art ---
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(12, 0))
        ctk.CTkLabel(top, text="Kassenbuch", font=ctk.CTkFont(size=17, weight="bold")).pack(side="left")
        self.chart_switch = ctk.CTkSegmentedButton(top, values=["Balken", "Kontostand", "Kategorien"],
                                                   command=self.on_chart_mode)
        self.chart_switch.set(self.chart_mode)
        self.chart_switch.pack(side="right")
        ctk.CTkButton(top, text="Exportieren …", height=30, width=120, command=app.on_export,
                      fg_color="transparent", border_width=1, border_color=BORDER, text_color=TEXT,
                      hover_color=HOVER).pack(side="right", padx=10)

        # --- Diagramm (normales tk.Canvas: darauf kann man Rechtecke, Linien und Text zeichnen) ---
        self.chart = tk.Canvas(self, height=int(170 * scale), highlightthickness=0)
        self.chart.pack(fill="x", padx=16, pady=(8, 0))
        self.chart.bind("<Configure>", lambda event: self.draw_chart())   # neu zeichnen, wenn sich die Grösse ändert

        # --- Filter und Suche ---
        filters = ctk.CTkFrame(self, fg_color="transparent")
        filters.pack(fill="x", padx=16, pady=(10, 0))
        kind_switch = ctk.CTkSegmentedButton(filters, values=["Alle", "Einnahmen", "Ausgaben"],
                                             command=self.on_kind)
        kind_switch.set(self.kind)
        kind_switch.pack(side="left")
        self.month_menu = ctk.CTkOptionMenu(filters, values=["Alle Monate"], command=self.on_month, width=150)
        self.month_menu.pack(side="left", padx=(10, 0))
        self.category_menu = ctk.CTkOptionMenu(filters, values=["Alle Kategorien"], command=self.on_category,
                                               width=160)
        self.category_menu.pack(side="left", padx=10)
        self.search_entry = ctk.CTkEntry(filters, placeholder_text="Suchen … z.B. Papa")
        self.search_entry.pack(side="left", fill="x", expand=True)
        self.search_entry.bind("<KeyRelease>", lambda event: self.fill_table())
        self.summary = ctk.CTkLabel(self, text="", text_color=GREY_TEXT, anchor="w")
        self.summary.pack(fill="x", padx=16, pady=(4, 0))

        # Die Leiste unten zuerst packen, damit die Tabelle den restlichen Platz bekommt
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", padx=16, pady=12)
        self.delete_button = ctk.CTkButton(
            bottom, text="Eintrag löschen", command=self.on_delete, height=40,
            image=make_icon("trash", color=RED_TEXT), compound="left",
            fg_color="transparent", border_width=1, border_color=RED_BORDER,
            text_color=RED_TEXT, hover_color=RED_HOVER,
        )
        self.delete_button.pack(side="left")
        self.edit_button = ctk.CTkButton(bottom, text="Bearbeiten …", height=40, width=120, command=self.on_edit,
                                         fg_color="transparent", border_width=1, border_color=BORDER,
                                         text_color=TEXT, hover_color=HOVER)
        self.edit_button.pack(side="left", padx=(8, 0))
        # Kategorie eines Eintrags nachträglich setzen (rechts in der unteren Leiste)
        self.set_button = ctk.CTkButton(bottom, text="Kategorie setzen", height=40, width=140,
                                        command=self.on_set_category)
        self.set_button.pack(side="right")
        self.set_combo = ctk.CTkComboBox(bottom, values=app.categories, height=40, width=170)
        self.set_combo.set("")
        self.set_combo.pack(side="right", padx=8)
        self.hint = ctk.CTkLabel(bottom, text="", text_color=GREY_TEXT, anchor="w", justify="left", wraplength=380)
        self.hint.pack(side="left", padx=12, fill="x", expand=True)

        box = ctk.CTkFrame(self, fg_color="transparent")
        box.pack(fill="both", expand=True, padx=16, pady=(4, 0))
        # Betrag ganz rechts (wie in einem echten Kassenbuch) – so klebt er nicht an der Quelle
        self.entries = ttk.Treeview(box, columns=("date", "kind", "category", "source", "note", "amount"),
                                    show="headings", selectmode="browse")
        for key, text, anchor, width, stretch in self.COLUMNS:
            self.entries.heading(key, text=text + ("  " if anchor == "e" else ""), anchor=anchor)
            self.entries.column(key, anchor=anchor, width=int(width * scale), stretch=stretch)
        scrollbar = ctk.CTkScrollbar(box, command=self.entries.yview)
        self.entries.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.entries.pack(side="left", fill="both", expand=True)
        self.entries.bind("<<TreeviewSelect>>", lambda event: self.update_button())
        self.entries.bind("<Double-Button-1>", lambda event: self.on_edit())
        self.shown = []   # die gerade angezeigten Einträge (für den Export)
        self.apply_theme()

    def apply_theme(self):
        """Farben, die nicht automatisch mitwechseln (Tabelle und Diagramm)."""
        # Getönter Hintergrund + Spalte "Art" mit Pfeil – nicht nur grüne/orange Schrift
        for number in (0, 1):
            self.entries.tag_configure(f"income{number}", background=now(INCOME_ROWS[number]), foreground=now(TEXT))
            self.entries.tag_configure(f"expense{number}", background=now(EXPENSE_ROWS[number]), foreground=now(TEXT))
        self.draw_chart()

    # ---------- Diagramm ----------

    def on_chart_mode(self, mode):
        self.chart_mode = mode
        self.draw_chart()

    def draw_chart(self):
        """Zeichnet die letzten 6 Monate: Balken (Einnahmen/Ausgaben) oder die Kontostand-Linie."""
        canvas = self.chart
        canvas.delete("all")
        canvas.configure(bg=now(self.cget("fg_color")))   # gleiche Farbe wie der Rahmen
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        width, height = canvas.winfo_width(), canvas.winfo_height()
        months = balance_by_month(self.app.savings, 6)
        if width < 50 or not months:
            return
        small = ("Segoe UI", -int(12 * scale))
        normal = ("Segoe UI", -int(13 * scale))
        top, bottom = int(40 * scale), int(22 * scale)     # Platz für Legende/Zahlen oben und Monate unten
        usable = height - top - bottom
        column = width / len(months)
        canvas.create_line(0, height - bottom, width, height - bottom, fill=now(BORDER))

        if self.chart_mode == "Kategorien":
            self.draw_donut(canvas, width, height, scale, small, normal)
        elif self.chart_mode == "Balken":
            # Legende oben links: Kästchen + Wort
            box = int(12 * scale)
            x = int(4 * scale)
            for color, text in ((INCOME_BAR, "+ Einnahmen"), (EXPENSE_BAR, "− Ausgaben")):
                canvas.create_rectangle(x, 4, x + box, 4 + box, fill=now(color), width=0)
                label = canvas.create_text(x + box + 6, 4 + box / 2, text=text, anchor="w", fill=now(TEXT), font=normal)
                x = canvas.bbox(label)[2] + int(18 * scale)

            biggest = max(max(m["income"], -m["expense"]) for m in months) or 1
            bar = min(int(26 * scale), column / 4)
            for i, m in enumerate(months):
                middle = column * i + column / 2
                for value, color, x, sign in ((m["income"], INCOME_BAR, middle - bar - 2, "+"),
                                              (-m["expense"], EXPENSE_BAR, middle + 2, "−")):
                    # Wurzel-Skala: die 4'000 von Papa machen die kleinen Monate sonst unsichtbar
                    bar_height = math.sqrt(value / biggest) * usable if value > 0 else 0
                    y = height - bottom - bar_height
                    canvas.create_rectangle(x, y, x + bar, height - bottom, fill=now(color), width=0)
                    if value > 0:
                        label = "•••" if HIDDEN["on"] else sign + f"{value:,.0f}".replace(",", "'")
                        canvas.create_text(x + bar / 2, y - 2, text=label,
                                           anchor="s", fill=now(TEXT), font=small)
                canvas.create_text(middle, height - bottom + 4, text=m["label"], anchor="n",
                                   fill=now(GREY_TEXT), font=normal)
        else:
            low = min(0, min(m["balance"] for m in months))
            high = max(m["balance"] for m in months) or 1
            points = []
            for i, m in enumerate(months):
                x = column * i + column / 2
                y = height - bottom - (m["balance"] - low) / (high - low) * usable
                points.append((x, y))
                canvas.create_text(x, height - bottom + 4, text=m["label"], anchor="n",
                                   fill=now(GREY_TEXT), font=normal)
                canvas.create_text(x, y - 6, text=show_chf(m["balance"]), anchor="s", fill=now(TEXT), font=small)
            canvas.create_line(*[value for point in points for value in point], fill=now(LINK),
                               width=max(2, int(3 * scale)))
            r = 4 * scale
            for x, y in points:
                canvas.create_oval(x - r, y - r, x + r, y + r, fill=now(LINK), width=0)

    def draw_donut(self, canvas, width, height, scale, small, normal):
        """Kreisdiagramm "Wohin geht mein Geld?" für den gewählten Monat (oder alles).

        Klick auf ein Stück oder auf die Legende = nur diese Kategorie in der Tabelle zeigen.
        """
        canvas.delete("all")
        background = now(self.cget("fg_color"))
        data = spending_by_category(self.app.savings, self.month)
        title = "Ausgaben " + (next(n for n, k in self.month_keys.items() if k == self.month)
                               if self.month else "gesamt")
        canvas.create_text(4, 4, text=title, anchor="nw", fill=now(TEXT),
                           font=("Segoe UI", -int(14 * scale), "bold"))
        if not data:
            canvas.create_text(width / 2, height / 2, text="Noch keine Ausgaben in diesem Zeitraum",
                               fill=now(GREY_TEXT), font=normal)
            return
        # Mehr als 7 Kategorien -> der Rest wird zu "Andere" zusammengefasst
        if len(data) > 7:
            data = data[:6] + [("Andere", sum(total for name, total in data[6:]))]
        total = sum(amount for name, amount in data)

        radius = (height - int(34 * scale)) / 2
        cx, cy = int(20 * scale) + radius, int(26 * scale) + radius
        start = 90                                   # oben beginnen, im Uhrzeigersinn
        line = int(20 * scale)
        legend_x = cx + radius + int(40 * scale)
        legend_y = cy - len(data) * line / 2
        for i, (name, amount) in enumerate(data):
            color = CATEGORY_COLORS[i % len(CATEGORY_COLORS)]
            extent = -360 * amount / total
            if abs(extent) >= 359.99:
                extent = -359.99                     # ein ganzer Kreis lässt sich als Bogen nicht zeichnen
            tag = f"cat{i}"
            selected = self.category == name
            canvas.create_arc(cx - radius, cy - radius, cx + radius, cy + radius, start=start, extent=extent,
                              fill=color, outline=now(TEXT) if selected else background,
                              width=3 if selected else 2, style="pieslice", tags=(tag,))
            start += extent
            # Legende: Kästchen, Name, Betrag und Prozent – so ist es auch ohne Farben lesbar
            y = legend_y + i * line
            canvas.create_rectangle(legend_x, y - 6 * scale, legend_x + 12 * scale, y + 6 * scale,
                                    fill=color, width=0, tags=(tag,))
            weight = "bold" if selected else "normal"
            canvas.create_text(legend_x + 20 * scale, y, text=name, anchor="w", fill=now(TEXT),
                               font=("Segoe UI", -int(13 * scale), weight), tags=(tag,))
            canvas.create_text(legend_x + 190 * scale, y, text=f"{show_chf(amount)}  ({amount / total * 100:.0f} %)",
                               anchor="w", fill=now(TEXT), font=("Segoe UI", -int(13 * scale), weight), tags=(tag,))
            canvas.tag_bind(tag, "<Button-1>", lambda event, n=name: self.set_category(n))
        # Loch in der Mitte (Donut) mit der Summe
        inner = radius * 0.55
        canvas.create_oval(cx - inner, cy - inner, cx + inner, cy + inner, fill=background, width=0)
        canvas.create_text(cx, cy, text=f"{show_chf(total)}\nCHF", fill=now(TEXT), justify="center",
                           font=("Segoe UI", -int(13 * scale), "bold"))
        canvas.create_text(legend_x, height - 4, text="Klick auf eine Kategorie = nur diese Einträge zeigen",
                           anchor="sw", fill=now(GREY_TEXT), font=small)

    # ---------- Filter und Tabelle ----------

    def on_kind(self, kind):
        self.kind = kind
        self.fill_table()

    def on_month(self, label):
        self.month = self.month_keys.get(label, "")
        self.draw_chart()       # das Kreisdiagramm zeigt den gewählten Monat
        self.fill_table()

    def on_category(self, label):
        self.category = "" if label == "Alle Kategorien" else label
        self.fill_table()

    def set_category(self, category):
        """Klick auf ein Stück im Kreisdiagramm: nur diese Kategorie anzeigen (nochmals klicken = alle)."""
        self.category = "" if self.category == category else category
        self.category_menu.set(self.category or "Alle Kategorien")
        self.draw_chart()
        self.fill_table()

    def fill(self):
        """Alles neu: Monatsauswahl, Diagramm, Tabelle (das Hauptfenster ruft das nach jeder Änderung auf)."""
        self.month_keys = {"Alle Monate": ""}
        for key, name in month_options(self.app.savings):
            self.month_keys[name] = key
        self.month_menu.configure(values=list(self.month_keys))
        if self.month not in self.month_keys.values():
            self.month = ""
        self.month_menu.set(next(name for name, key in self.month_keys.items() if key == self.month))
        categories = [name for name, total in spending_by_category(self.app.savings)]
        self.category_menu.configure(values=["Alle Kategorien"] + categories)
        if self.category and self.category not in categories:
            self.category = ""
        self.category_menu.set(self.category or "Alle Kategorien")
        self.draw_chart()
        self.fill_table()

    def fill_table(self):
        shown = filter_savings(self.app.savings, self.kind, self.month, self.search_entry.get(), self.category)
        self.shown = shown
        self.entries.delete(*self.entries.get_children())
        # iid = Stelle in der Liste app.savings – so wissen wir beim Löschen, welcher Eintrag gemeint ist
        for number, (index, saving) in enumerate(reversed(shown)):
            tags = (("income" if saving.amount > 0 else "expense") + str(number % 2),)
            kind = "↑ Einnahme" if saving.amount > 0 else "↓ Ausgabe"
            sign = "+" if saving.amount > 0 else ""
            source = source_label(saving) + ("  ↻" if saving.auto else "")
            self.entries.insert("", "end", iid=str(index), tags=tags, values=(
                saving.date.strftime("%d.%m.%Y"), kind, category_of(saving) if saving.amount < 0 else "",
                source, saving.note,
                sign + show_chf(saving.amount) + "  "))   # 2 Leerzeichen Abstand zum Rand

        income = sum(s.amount for i, s in shown if s.amount > 0)
        expense = sum(s.amount for i, s in shown if s.amount < 0)
        total = income + expense
        count = plural(len(shown), "Eintrag", "Einträge")
        self.summary.configure(text=f"{count} · Einnahmen +{show_chf(income)} · Ausgaben {show_chf(expense)} · "
                                    f"Saldo {'+' if total >= 0 else ''}{show_chf(total)}   (↻ = automatisch eingetragen)")
        self.update_button()

    def selected_index(self):
        selection = self.entries.selection()
        return int(selection[0]) if selection else None

    def update_button(self):
        index = self.selected_index()
        set_enabled(self.delete_button, index is not None)
        set_enabled(self.set_button, index is not None)
        set_enabled(self.edit_button, index is not None)
        if index is not None:   # die jetzige Kategorie des Eintrags vorschlagen
            self.set_combo.set(category_of(self.app.savings[index]))
        if index is None:
            self.hint.configure(text="Eintrag anklicken: löschen oder rechts die Kategorie ändern",
                                text_color=GREY_TEXT)
        elif self.app.savings[index].source == "bought":
            self.hint.configure(text="Kauf löschen = der Wunsch ist danach wieder offen", text_color=GREY_TEXT)
        elif self.app.savings[index].source == "paid":
            self.hint.configure(text="Teilzahlung löschen = beim Wunsch ist entsprechend weniger bezahlt",
                                text_color=GREY_TEXT)
        else:
            self.hint.configure(text="Entf = löschen  ·  Strg+Z = rückgängig", text_color=GREY_TEXT)

    def on_edit(self):
        """Doppelklick oder "Bearbeiten …": Fenster zum Ändern des Eintrags."""
        index = self.selected_index()
        if index is not None:
            EntryDialog(self.app, index)

    def select_index(self, index):
        """Eintrag in der Tabelle auswählen und sichtbar machen (z.B. nach dem Bearbeiten)."""
        if self.entries.exists(str(index)):
            self.entries.selection_set(str(index))
            self.entries.see(str(index))

    def on_set_category(self):
        index = self.selected_index()
        if index is None:
            return
        try:
            self.app.set_entry_category(index, self.set_combo.get())
        except ValueError as error:
            self.hint.configure(text="⚠ " + str(error), text_color=RED_TEXT)
            return
        if self.entries.exists(str(index)):      # Eintrag bleibt ausgewählt
            self.entries.selection_set(str(index))

    def on_delete(self):
        index = self.selected_index()
        if index is None:
            return
        try:
            self.app.delete_entry(index)
        except ValueError as error:
            self.hint.configure(text="⚠ " + str(error), text_color=RED_TEXT)


class Dialog(ctk.CTkToplevel):
    """Grundgerüst für die kleinen Fenster: bleibt vorne, sperrt das Hauptfenster, Esc schliesst."""

    def __init__(self, app, title, size):
        super().__init__(app)
        self.app = app
        self.title(title)
        self.geometry(size)
        self.resizable(False, False)
        self.transient(app)  # bleibt vor dem Hauptfenster
        self.bind("<Escape>", lambda event: self.destroy())
        # Erst wenn das Fenster sichtbar ist, kann es alle Klicks für sich beanspruchen
        self.after(150, self.make_modal)

    def make_modal(self):
        self.grab_set()   # Hauptfenster ist gesperrt, solange dieses Fenster offen ist
        self.focus()

    def add_buttons(self, ok_text, ok_command):
        """Unten: OK-Button und "Abbrechen"."""
        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.pack(fill="x", side="bottom", padx=10, pady=16)
        ctk.CTkButton(buttons, text=ok_text, command=ok_command, height=40,
                      image=make_icon("check"), compound="left").pack(side="left", expand=True, fill="x", padx=(0, 6))
        ctk.CTkButton(buttons, text="Abbrechen", command=self.destroy, height=40, text_color=TEXT,
                      fg_color=NEUTRAL, hover_color=NEUTRAL_HOVER).pack(side="left", expand=True, fill="x", padx=(6, 0))

    def info(self, text, bold=False):
        """Ein Text mit automatischem Zeilenumbruch."""
        ctk.CTkLabel(self, text=text, text_color=TEXT if bold else GREY_TEXT, justify="left", anchor="w",
                     wraplength=390, font=ctk.CTkFont(size=15 if bold else 13, weight="bold" if bold else "normal")
                     ).pack(fill="x", padx=12, pady=(14 if bold else 4, 0))


class BuyDialog(Dialog):
    """Fenster beim Kaufen eines Wunsches mit geschätztem Preis: Was hat er wirklich gekostet?"""

    def __init__(self, app, item):
        super().__init__(app, "Echten Preis eingeben", "420x320")
        self.item_id = item.id

        self.info(f"Wie viel hat {item.name} wirklich gekostet?", bold=True)
        extra = f"\nSchon in Teilen bezahlt: {show_chf(item.paid)} CHF" if item.paid > 0 else ""
        self.info(f"Geschätzt war: {price_text(item)} CHF{extra}\n"
                  f"Dafür bereit: {show_chf(available_for(item, app.items, app.savings))} CHF\n"
                  "Der echte Preis kommt ins Kassenbuch.")

        self.price_entry = app.make_field(self, "Echter Preis (CHF)", "")
        self.price_entry.insert(0, f"{item.price:.2f}")
        self.price_entry.bind("<Return>", lambda event: self.on_save())
        self.after(200, lambda: self.price_entry.select_range(0, "end"))

        self.add_buttons("Kauf bestätigen", self.on_save)

    def on_save(self):
        self.app.clear_field_error(self.price_entry)
        try:
            self.app.buy(self.item_id, self.price_entry.get())
        except ValueError as error:
            self.app.show_field_error(self.price_entry, str(error))
            return
        self.destroy()


class BackupDialog(Dialog):
    """Fenster mit allen Backups: jetzt sichern, Ordner öffnen, wiederherstellen."""

    def __init__(self, app):
        super().__init__(app, "Backups", "460x360")
        self.info("Automatisches Backup", bold=True)
        self.info("Bei jedem Start werden deine Daten in den Ordner backup kopiert. "
                  "Die letzten 10 Backups bleiben, ältere werden gelöscht.")
        self.last = ctk.CTkLabel(self, text="", anchor="w", text_color=TEXT)
        self.last.pack(fill="x", padx=12, pady=(10, 0))

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(8, 0))
        ctk.CTkButton(row, text="Jetzt sichern", height=36, command=self.on_backup).pack(side="left")
        ctk.CTkButton(row, text="Ordner öffnen", height=36, fg_color="transparent", border_width=1,
                      border_color=BORDER, text_color=TEXT, hover_color=HOVER,
                      command=self.on_open).pack(side="left", padx=8)

        ctk.CTkLabel(self, text="Wiederherstellen", text_color=GREY_TEXT, anchor="w").pack(fill="x", padx=12, pady=(16, 2))
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=12)
        self.choice = ctk.CTkOptionMenu(row, values=["–"], width=220)
        self.choice.pack(side="left")
        self.restore_button = ctk.CTkButton(row, text="Wiederherstellen", height=32, fg_color="transparent",
                                            border_width=1, border_color=RED_BORDER, text_color=RED_TEXT,
                                            hover_color=RED_HOVER, command=self.on_restore)
        self.restore_button.pack(side="left", padx=8)
        self.hint = ctk.CTkLabel(self, text="Dein jetziger Stand wird vorher selbst noch gesichert.",
                                 text_color=GREY_TEXT, font=ctk.CTkFont(size=13), anchor="w", wraplength=420,
                                 justify="left")
        self.hint.pack(fill="x", padx=12, pady=(6, 0))
        self.confirm = False
        self.fill()

    def fill(self):
        self.backups = {backup_time(folder).strftime("%d.%m.%Y %H:%M:%S"): folder
                        for folder in list_backups(self.app.data_dir)}
        if self.backups:
            names = list(self.backups)
            self.last.configure(text=f"Letztes Backup: {names[0]}  ·  {plural(len(names), 'Backup', 'Backups')}")
            self.choice.configure(values=names)
            self.choice.set(names[0])
            set_enabled(self.restore_button, True)
        else:
            self.last.configure(text="Noch kein Backup vorhanden.")
            set_enabled(self.restore_button, False)

    def on_backup(self):
        make_backup(self.app.data_dir)
        self.fill()
        self.app.update_header()
        self.app.show_toast("Backup gespeichert", ok=True)

    def on_open(self):
        folder = self.app.data_dir / "backup"
        folder.mkdir(exist_ok=True)
        try:
            open_folder(folder)
        except OSError:
            self.hint.configure(text=f"Ordner: {folder}")

    def on_restore(self):
        """Erster Klick fragt nach, zweiter Klick stellt wieder her."""
        folder = self.backups.get(self.choice.get())
        if folder is None:
            return
        if not self.confirm:
            self.confirm = True
            self.restore_button.configure(text="Wirklich? Nochmals klicken")
            self.hint.configure(text=f"Alle Daten werden auf den Stand vom {self.choice.get()} zurückgesetzt. "
                                     "Dein jetziger Stand wird vorher gesichert.", text_color=RED_TEXT)
            return
        restore_backup(folder, self.app.data_dir)
        self.app.reload_data()
        self.app.update_header()
        self.app.show_toast(f"Backup vom {self.choice.get()} wiederhergestellt", ok=True)
        self.destroy()


class EntryDialog(Dialog):
    """Fenster zum Bearbeiten eines Kassenbuch-Eintrags."""

    def __init__(self, app, index):
        super().__init__(app, "Eintrag bearbeiten", "400x640")
        self.index = index
        saving = app.savings[index]
        # Käufe und Teilzahlungen gehören zu einem Wunsch: Betrag und Quelle bleiben fest
        self.linked = saving.source in ("bought", "paid", "lent", "repaid", "borrowed", "payback")

        self.date_entry = app.make_field(self, "Datum", "TT.MM.JJJJ")
        self.date_entry.insert(0, saving.date.strftime("%d.%m.%Y"))
        ctk.CTkLabel(self, text="Art", text_color=GREY_TEXT).pack(anchor="w", padx=10, pady=(8, 2))
        self.type_switch = ctk.CTkSegmentedButton(self, values=["Einnahme", "Ausgabe"])
        self.type_switch.set("Einnahme" if saving.amount > 0 else "Ausgabe")
        self.type_switch.pack(fill="x", padx=10)
        self.amount_entry = app.make_field(self, "Betrag (CHF)", "")
        self.amount_entry.insert(0, f"{abs(saving.amount):.2f}")
        self.source_entry = app.make_field(self, "Quelle", "")
        self.source_entry.insert(0, source_label(saving))
        self.note_entry = app.make_field(self, "Notiz (optional)", "")
        self.note_entry.insert(0, saving.note)
        ctk.CTkLabel(self, text="Kategorie", text_color=GREY_TEXT).pack(anchor="w", padx=10, pady=(8, 2))
        self.category_combo = ctk.CTkComboBox(self, values=app.categories, height=36)
        self.category_combo.set(category_of(saving))
        self.category_combo.pack(fill="x", padx=10)

        if self.linked:
            for widget in (self.type_switch, self.amount_entry, self.source_entry):
                widget.configure(state="disabled")
            ctk.CTkLabel(self, text="Dieser Eintrag gehört zu einem Wunsch oder zu verliehenem Geld: Betrag "
                                    "und Quelle bleiben so. Ändern kannst du Datum, Notiz und Kategorie.",
                         text_color=GREY_TEXT, wraplength=370, justify="left", anchor="w",
                         font=ctk.CTkFont(size=13)).pack(fill="x", padx=10, pady=(10, 0))

        self.add_buttons("Speichern", self.on_save)
        for entry in (self.date_entry, self.amount_entry, self.source_entry, self.note_entry):
            entry.bind("<Return>", lambda event: self.on_save())

    def on_save(self):
        fields = {"Datum": self.date_entry, "Betrag": self.amount_entry, "Quelle": self.source_entry}
        for entry in fields.values():
            self.app.clear_field_error(entry)
        try:
            amount = 0.0
            if not self.linked:
                amount = to_number(self.amount_entry.get(), "Betrag")
                if amount <= 0:
                    raise ValueError("Betrag muss grösser als 0 sein.")
                if self.type_switch.get() == "Ausgabe":
                    amount = -amount
            new_index = self.app.edit_entry(self.index, self.date_entry.get(), amount, self.source_entry.get(),
                                            self.note_entry.get(), self.category_combo.get())
        except ValueError as error:
            for start, entry in fields.items():
                if str(error).startswith(start):
                    self.app.show_field_error(entry, str(error))
                    return
            self.app.show_field_error(self.amount_entry, str(error))
            return
        self.destroy()
        self.app.ledger_view.select_index(new_index)


class EditDialog(Dialog):
    """Kleines Fenster zum Bearbeiten eines Wunsches."""

    def __init__(self, app, item):
        super().__init__(app, "Wunsch bearbeiten", "400x790")
        self.item_id = item.id

        self.name_entry = app.make_field(self, "Name", "")
        self.name_entry.insert(0, item.name)
        self.price_entry = app.make_field(self, "Preis (CHF)", "")
        self.price_entry.insert(0, f"{item.price:.2f}")
        self.estimated_check = ctk.CTkCheckBox(self, text="Preis ist nur geschätzt (ca.)",
                                               checkbox_width=20, checkbox_height=20)
        if item.estimated:
            self.estimated_check.select()
        self.estimated_check.pack(anchor="w", padx=10, pady=(8, 0))

        ctk.CTkLabel(self, text="Priorität (1 = am wichtigsten)", text_color=GREY_TEXT).pack(anchor="w", padx=10, pady=(8, 2))
        self.priority_switch = ctk.CTkSegmentedButton(self, values=["1", "2", "3", "4", "5"])
        self.priority_switch.set(str(item.priority))
        self.priority_switch.pack(fill="x", padx=10)

        self.note_entry = app.make_field(self, "Notiz (optional)", "")
        self.note_entry.insert(0, item.note)
        self.link_entry = app.make_field(self, "Link zum Produkt (optional)", "https://…")
        self.link_entry.insert(0, item.link)
        ctk.CTkLabel(self, text="Kategorie (optional)", text_color=GREY_TEXT).pack(anchor="w", padx=10, pady=(8, 2))
        self.category_combo = ctk.CTkComboBox(self, values=app.categories, height=36)
        self.category_combo.set(item.category)
        self.category_combo.pack(fill="x", padx=10)
        self.for_entry = app.make_field(self, "Geschenk für wen? (leer = für mich)", "z.B. Mama")
        self.for_entry.insert(0, item.for_whom)
        self.due_entry = app.make_field(self, "Bis wann? (optional)", "TT.MM.JJJJ")
        if item.due:
            self.due_entry.insert(0, item.due.strftime("%d.%m.%Y"))

        self.add_buttons("Speichern", self.on_save)

        # Enter speichert (Esc schliesst – das macht schon Dialog)
        for entry in (self.name_entry, self.price_entry, self.note_entry, self.link_entry,
                      self.for_entry, self.due_entry):
            entry.bind("<Return>", lambda event: self.on_save())

    def on_save(self):
        fields = {"Name": self.name_entry, "Preis": self.price_entry, "Datum": self.due_entry,
                  "Link": self.link_entry}
        for entry in fields.values():
            self.app.clear_field_error(entry)
        try:
            self.app.save_edit(self.item_id, self.name_entry.get(), self.price_entry.get(),
                               self.priority_switch.get(), self.note_entry.get(),
                               self.for_entry.get(), self.estimated_check.get() == 1, self.due_entry.get(),
                               self.link_entry.get(), self.category_combo.get())
        except ValueError as error:
            for start, entry in fields.items():
                if str(error).startswith(start):
                    self.app.show_field_error(entry, str(error))
            return
        self.destroy()
