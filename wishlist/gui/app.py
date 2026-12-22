"""Das Hauptfenster der Wishlist-App.

Die Teile des Fensters stehen in eigenen Dateien (wishes.py, sidebar.py, categories.py,
loans.py, ledger.py, accounts.py, dialogs.py). WishlistApp setzt sie hier zusammen."""

import sys
import tkinter as tk
from copy import deepcopy
from pathlib import Path
from tkinter import ttk

import customtkinter as ctk

from ..logic import (
    active_accounts, apply_recurring, balance, days_text, DEFAULT_CATEGORIES, due_gifts, empty_old_trash, is_gift,
    loan_totals, missing, negative_accounts, now_affordable, open_total, reserved_total,
)
from ..storage import (
    backup_time, list_backups, load_accounts, load_items, load_loans, load_recurring, load_savings,
    load_settings, save_accounts, save_items, save_loans, save_recurring, save_savings, save_settings,
)
from .accounts import AccountsMixin, AccountsView
from .categories import CategoriesMixin
from .dialogs import BackupDialog
from .helpers import HIDDEN, plural, resource_path, show_chf
from .ledger import LedgerActionsMixin, LedgerView
from .loans import LoansMixin
from .sidebar import SidebarMixin
from .theme import (
    apply_ctk_theme, BADGE, BLUE, BLUE_TEXT, BORDER, DISABLED_TEXT, GREEN, GREY_TEXT, HOVER, INFO_BG,
    INFO_BORDER, INFO_BUTTON_BORDER, is_dark, LINK, now, OK_BG, OK_BORDER, OK_TITLE, ORANGE, QUICK,
    RED_BORDER, RED_HOVER, RED_TEXT, ROW_EVEN, TEXT, TOAST_BG, TOAST_BORDER, WELCOME_BG,
)
from .widgets import make_icon, Tooltip
from .wishes import WishesMixin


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


class WishlistApp(WishesMixin, SidebarMixin, CategoriesMixin, LoansMixin, LedgerActionsMixin, AccountsMixin,
                  ctk.CTk):
    """Das Hauptfenster der Wunschliste."""

    def __init__(self, items_file, savings_file):
        # Alle Dateien liegen im selben Ordner wie items.csv
        self.items_file = Path(items_file)
        self.savings_file = Path(savings_file)
        self.data_dir = self.items_file.parent
        self.recurring_file = self.data_dir / "recurring.csv"
        self.loans_file = self.data_dir / "loans.csv"
        self.accounts_file = self.data_dir / "accounts.csv"
        self.trash_file = self.data_dir / "trash.csv"
        self.settings_file = self.data_dir / "settings.json"

        self.settings = load_settings(self.settings_file)
        apply_ctk_theme()                                              # eigene, gut lesbare Grundfarben
        ctk.set_appearance_mode(self.settings.get("theme", "dark"))   # hell oder dunkel – wie zuletzt
        super().__init__()

        self.items = load_items(self.items_file)
        self.savings = load_savings(self.savings_file)
        self.recurring = load_recurring(self.recurring_file)
        self.loans = load_loans(self.loans_file)          # verliehenes und geliehenes Geld
        self.accounts = load_accounts(self.accounts_file)  # Bankkonto, Bargeld, … (ohne Datei: "Mein Konto")
        if not self.accounts_file.exists():
            save_accounts(self.accounts_file, self.accounts)   # Umstellung auf v1.1: Datei einmal anlegen
        self.account_pickers = []    # alle Konto-Auswahlen (werden nach jeder Änderung aufgefrischt)
        self.trash = load_items(self.trash_file)          # Papierkorb: gelöschte Wünsche (30 Tage)
        if empty_old_trash(self.trash):
            save_items(self.trash_file, self.trash)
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
        self.view = "Wünsche"        # "Wünsche", "Kassenbuch" oder "Konten"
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
        self.build_minus_notice()
        self.build_auto_notice()
        self.build_summary()
        self.build_main_area()
        self.build_list(self.left_frame)
        self.build_sidebar(self.right_frame)
        self.ledger_view = LedgerView(self.content, self)
        self.accounts_view = AccountsView(self.content, self)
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

    def build_header(self):
        """Ganz oben: Titel links; rechts Backup, hell/dunkel, Tasten und Wünsche | Kassenbuch."""
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(14, 0))
        ctk.CTkLabel(header, text=" Wishlist", image=make_icon("gift", color=LINK, size=22),
                     compound="left", font=ctk.CTkFont(size=22, weight="bold")).pack(side="left")

        self.view_switch = ctk.CTkSegmentedButton(header, values=["Wünsche", "Kassenbuch", "Konten"],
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

    def build_minus_notice(self):
        """Roter Hinweis beim Start: ein Konto ist im Minus (meist wegen eines automatischen Abos)."""
        minus = negative_accounts(self.accounts, self.savings)
        if not minus:
            return
        text = " · ".join(f"{account.name}: {show_chf(money)} CHF" for account, money in minus)
        text += ("\nBuch unter „Konten“ Geld um oder stell beim Abo (Tab Geld) ein anderes Konto ein."
                 if self.multi() else "\nTrag Geld ein, damit der Kontostand wieder stimmt.")
        box = ctk.CTkFrame(self, fg_color=RED_HOVER, border_color=RED_BORDER, border_width=1)
        box.pack(fill="x", padx=20, pady=(10, 0))
        ctk.CTkLabel(box, text="⚠ Konto im Minus:", text_color=RED_TEXT,
                     font=ctk.CTkFont(size=14, weight="bold")).pack(side="left", padx=(16, 10), pady=8)
        ctk.CTkLabel(box, text=text, justify="left").pack(side="left", pady=8)
        ctk.CTkButton(box, text="×", width=32, height=32, fg_color="transparent", hover_color=RED_BORDER,
                      text_color=RED_TEXT, command=box.destroy).place(relx=1.0, x=-8, rely=0.5, anchor="e")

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
        """Umschalter oben rechts: Wünsche, Kassenbuch oder Konten anzeigen."""
        self.view = view
        self.view_switch.set(view)
        for frame in (self.main_frame, self.ledger_view, self.accounts_view):
            frame.pack_forget()
        if view == "Kassenbuch":
            self.ledger_view.pack(fill="both", expand=True)
            self.ledger_view.fill()
        elif view == "Konten":
            self.accounts_view.pack(fill="both", expand=True)
            self.accounts_view.fill()
        else:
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

    def snapshot(self):
        """Eine Kopie aller Daten – damit kann man später zurück."""
        return (deepcopy(self.items), deepcopy(self.savings), deepcopy(self.recurring), deepcopy(self.loans),
                deepcopy(self.accounts), deepcopy(self.trash))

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
        self.items, self.savings, self.recurring, self.loans, self.accounts, self.trash = self.undo_stack.pop()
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
        """Strg+F: ins Suchfeld der aktuellen Ansicht (bei "Konten": ins Betragsfeld fürs Umbuchen)."""
        if self.view == "Kassenbuch":
            self.ledger_view.search_entry.focus()
        elif self.view == "Konten":
            target = self.accounts_view.transfer_amount if self.multi() else self.accounts_view.new_name
            target.focus()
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

    def refresh(self):
        """Zahlen, Liste und Buttons neu anzeigen – nach jeder Änderung aufrufen."""
        self.update_account_pickers()
        self.update_summary()
        self.update_due()
        self.update_table()
        self.update_buttons()
        self.update_recurring()
        self.update_budget()
        self.update_loans()
        self.ledger_view.fill()
        if self.view == "Konten":
            self.accounts_view.fill()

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
        if self.multi():   # mehrere Konten: Stand pro Konto, z.B. "Sparkonto 6'120.45 · Kasse 2'000.00"
            loans.insert(0, " · ".join(f"{account.name} {show_chf(balance(self.savings, account.id))}"
                                       for account in active_accounts(self.accounts)))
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

    def save_all(self):
        save_items(self.items_file, self.items)
        save_savings(self.savings_file, self.savings)
        save_recurring(self.recurring_file, self.recurring)
        save_loans(self.loans_file, self.loans)
        save_accounts(self.accounts_file, self.accounts)
        save_items(self.trash_file, self.trash)

    def reload_data(self):
        """Alle Daten neu von der Festplatte laden (nach dem Wiederherstellen eines Backups)."""
        self.items = load_items(self.items_file)
        self.savings = load_savings(self.savings_file)
        self.recurring = load_recurring(self.recurring_file)
        self.loans = load_loans(self.loans_file)
        self.accounts = load_accounts(self.accounts_file)
        self.trash = load_items(self.trash_file)
        self.undo_stack = []
        self.table.selection_remove()
        self.refresh()
