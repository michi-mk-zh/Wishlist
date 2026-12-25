"""Das Hauptfenster der Wishlist-App.

Die Teile des Fensters stehen in eigenen Dateien (wishes.py, sidebar.py, categories.py,
loans.py, ledger.py, accounts.py, dialogs.py). WishlistApp setzt sie hier zusammen."""

import json
import sys
import threading
import time
import urllib.request
import webbrowser
import tkinter as tk
from copy import deepcopy
from pathlib import Path
from tkinter import ttk

import customtkinter as ctk

from .. import __version__
from ..logic import (
    DOWNLOAD_URL, RELEASES_URL, is_newer,
    active_accounts, apply_recurring, balance, days_text, DEFAULT_CATEGORIES, due_gifts, empty_old_trash, is_gift,
    loan_totals, missing, negative_accounts, now_affordable, open_total, reserved_total,
)
from ..storage import (
    backup_time, list_backups, load_accounts, load_items, load_loans, load_recurring, load_savings,
    load_settings, save_accounts, save_items, save_loans, save_recurring, save_savings, save_settings,
)
from .accounts import AccountsMixin, AccountsView
from .categories import CategoriesMixin
from .dialogs import BackupDialog, InfoDialog, TrashDialog
from .helpers import HIDDEN, plural, resource_path, show_chf
from .ledger import LedgerActionsMixin, LedgerView
from .loans import LoansMixin
from .sidebar import SidebarMixin
from .theme import (
    apply_ctk_theme, BADGE, BLUE, BLUE_TEXT, BORDER, CARD, DISABLED_TEXT, DUE_BG, DUE_BORDER, GREEN,
    GREY_TEXT, HOVER, INFO_BG, INFO_BORDER, INFO_BUTTON_BORDER, is_dark, LINK, now, OK_BG, OK_BORDER,
    OK_TITLE, ORANGE, PANEL, PANEL_BORDER, RED_BORDER, RED_HOVER, RED_TEXT, ROW_EVEN, TEXT, TOAST_BG, TOAST_BORDER,
)
from .widgets import make_icon, Tooltip
from .wishes import WishesMixin
from .layout import LayoutMixin


HELP_TEXT = (
    "So funktioniert die Wishlist\n\n"
    "1. Geld eintragen\n"
    "   Rechts im Tab „Geld“: Einnahme oder Ausgabe. Zuerst am besten\n"
    "   einmal, wie viel du jetzt schon hast (z.B. „Startbetrag“).\n"
    "   Lohn oder Abos: „Jede Woche“ / „Jeden Monat“ wählen.\n\n"
    "2. Wünsche eintragen\n"
    "   Tab „Wunsch“: Name, Preis, Priorität (1 = am wichtigsten).\n"
    "   Geschenk? Bei „Für wen?“ einen Namen eintragen.\n\n"
    "3. Geld zurücklegen\n"
    "   Wunsch anklicken → rechts „Zurücklegen“ (+5, +10, +20 oder Betrag).\n"
    "   Das Geld bleibt im Kontostand, ist aber für den Wunsch reserviert.\n\n"
    "4. Kaufen\n"
    "   Wunsch anklicken → „Kaufen …“ → echten Preis eintragen.\n"
    "   Die Ausgabe kommt automatisch ins Kassenbuch.\n\n"
    "5. Mehrere Konten (optional)\n"
    "   Oben „Konten“: z.B. Sparkonto oder Bargeld anlegen, Geld umbuchen.\n\n"
    "6. Kassenbuch\n"
    "   Oben „Kassenbuch“: alle Einträge, Diagramme, Filter und Export.\n\n"
    "Tipps: Esc hebt die Auswahl auf · Strg+Z macht rückgängig ·\n"
    "Gelöschte Wünsche sind 30 Tage im Papierkorb (⚙ Einstellungen).\n"
    "Deine Daten liegen in deinem Benutzerordner unter .wishlist"
)

SHORTCUTS = (
    "Tastenkürzel  (dieses Fenster: F1)\n\n"
    "Ansicht\n"
    "   Strg+1 · Strg+2 · Strg+3  –  Wünsche · Kassenbuch · Konten\n"
    "   Strg+B  –  Wünsche ↔ Kassenbuch\n"
    "   Strg+L  –  hell ↔ dunkel\n"
    "   Strg+H  –  Beträge verstecken / zeigen\n\n"
    "Wünsche\n"
    "   Strg+N  –  neuer Wunsch\n"
    "   Strg+F  –  suchen\n"
    "   ↑ / ↓  –  Zeile wählen\n"
    "   Strg+K  –  kaufen\n"
    "   Strg+R  –  Geld zurücklegen\n"
    "   Entf  –  löschen (kommt in den Papierkorb)\n"
    "   Rechtsklick auf einen Wunsch  –  Menü\n\n"
    "Überall\n"
    "   Strg+Z  –  rückgängig (mehrmals möglich)\n"
    "   Enter  –  Formular abschicken\n"
    "   Esc  –  Auswahl aufheben / Fenster schliessen"
)


class WishlistApp(LayoutMixin, WishesMixin, SidebarMixin, CategoriesMixin, LoansMixin, LedgerActionsMixin, AccountsMixin,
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
        self.update_version = None   # neuere Version auf GitHub (z.B. "1.2"), sonst None
        self.toast = None            # die Meldung unten
        self.toast_timer = None
        self.reserve_item_id = None

        # Fenster einrichten
        self.title("Wishlist")
        # Nie grösser als der Bildschirm (bei 125–150 % Windows-Zoom ist er für die App kleiner)
        screen_w, screen_h = self.winfo_screenwidth(), self.winfo_screenheight()
        try:
            scale = ctk.ScalingTracker.get_window_scaling(self) or 1
        except Exception:
            scale = 1
        screen_w, screen_h = int(screen_w / scale), int(screen_h / scale)   # in "App-Punkten"
        width, height = min(1150, screen_w - 40), min(860, screen_h - 90)   # Platz für die Taskleiste
        self.geometry(f"{width}x{height}+{max(0, (screen_w - width) // 2)}+{max(0, (screen_h - height) // 3)}")
        icon = resource_path("assets/wishlist.ico")
        if sys.platform == "win32" and icon.exists():
            self.iconbitmap(str(icon))  # eigenes Icon oben links im Fenster und in der Taskleiste
        self.minsize(min(760, width), min(540, height))   # kleiner geht auch (siehe layout.py)

        self.icon_check = make_icon("check")
        self.icon_check_off = make_icon("check", color=DISABLED_TEXT)
        self.icon_undo = make_icon("undo", color=LINK)
        self.icon_sun = make_icon("sun", color=GREY_TEXT, size=18)
        self.icon_moon = make_icon("moon", color=GREY_TEXT, size=18)
        self.setup_table_style()

        self.build_header()
        self.build_settings_menu()
        self.build_notices()
        self.build_summary()
        self.build_main_area()
        self.build_list(self.left_frame)
        self.build_sidebar(self.side_box)
        self.ledger_view = LedgerView(self.content, self)
        self.accounts_view = AccountsView(self.content, self)
        self.bind_shortcuts()

        self.refresh()
        self.check_for_update()
        # Grösse geändert -> passt die Ansicht noch? (normal / niedrig / schmal, siehe layout.py)
        self.bind("<Configure>", lambda event: self.after_idle(self.update_layout) if event.widget is self else None)

    def window_height(self):
        """Höhe des Fensters in "App-Punkten" (ohne Windows-Zoom)."""
        return self.winfo_height() / (ctk.ScalingTracker.get_window_scaling(self) or 1)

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
        """Ganz oben: Titel links; rechts Auge, Wünsche | Kassenbuch | Konten und ⚙ Einstellungen."""
        header = self.header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(14, 0))
        ctk.CTkLabel(header, text=" Wishlist", image=make_icon("gift", color=LINK, size=22),
                     compound="left", font=ctk.CTkFont(size=22, weight="bold")).pack(side="left")

        # Seltener gebrauchte Sachen (Backup, hell/dunkel, Kategorien, Papierkorb, Tasten) stecken im Menü
        self.settings_button = ctk.CTkButton(header, text="Einstellungen", height=34, fg_color="transparent",
                                             border_width=1, border_color=BORDER, text_color=TEXT,
                                             hover_color=HOVER, image=make_icon("gear", color=GREY_TEXT, size=18),
                                             compound="left", command=self.open_settings)
        self.settings_button.pack(side="right")
        Tooltip(self.settings_button, "Einstellungen: Backup, hell/dunkel, Kategorien, Papierkorb, Hilfe …")
        self.view_switch = ctk.CTkSegmentedButton(header, values=["Wünsche", "Kassenbuch", "Konten"],
                                                  command=self.show_view, height=34)
        self.view_switch.set(self.view)
        self.view_switch.pack(side="right", padx=10)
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
        """Auge-Symbol passend zum Zustand (Backup und hell/dunkel stehen im Menü)."""
        self.eye_button.configure(image=self.icon_eye_off if HIDDEN["on"] else self.icon_eye)

    def backup_text(self):
        backups = list_backups(self.data_dir)
        if backups:
            return f"Backup … (letztes: {backup_time(backups[0]).strftime('%d.%m. %H:%M')})"
        return "Backup … (noch keins)"

    def build_settings_menu(self):
        """Menü unter ⚙ Einstellungen EINMAL bauen (beim Start) – danach nur noch zeigen/verstecken.

        Ein neues Fenster bei jedem Klick zu bauen dauert unter Windows spürbar lange.
        Es ist ein Fenster ohne Rahmen mit grossen Knöpfen in den App-Farben (hell/dunkel wechselt von selbst).
        """
        menu = self.settings_menu = ctk.CTkToplevel(self)
        menu.withdraw()
        menu.overrideredirect(True)          # ohne Titelleiste, wie ein Menü
        box = ctk.CTkFrame(menu, fg_color=PANEL, border_width=1, border_color=BORDER, corner_radius=8)
        box.pack(fill="both", expand=True)
        self.menu_icons = {name: make_icon(name, color=GREY_TEXT, size=18)
                           for name in ("shield", "sun", "moon", "plus", "trash", "check", "gift")}

        def item(icon, command):
            button = ctk.CTkButton(box, text="", anchor="w", height=42, width=330, corner_radius=6,
                                   fg_color="transparent", hover_color=HOVER, text_color=TEXT,
                                   image=self.menu_icons[icon], compound="left", font=ctk.CTkFont(size=15),
                                   command=lambda: (self.close_settings(), command()))
            button.pack(fill="x", padx=6, pady=1)
            return button

        def line():
            ctk.CTkFrame(box, height=1, fg_color=BORDER).pack(fill="x", padx=10, pady=4)

        ctk.CTkFrame(box, height=4, fg_color="transparent").pack()
        self.menu_backup = item("shield", lambda: BackupDialog(self))
        self.menu_theme = item("sun", self.toggle_theme)
        line()
        item("plus", self.show_categories).configure(text="  Kategorien und Budgets …")
        self.menu_trash = item("trash", lambda: TrashDialog(self))
        line()
        item("check", self.show_shortcuts).configure(text="  Tastenkürzel …  (F1)")
        item("gift", lambda: InfoDialog(self, "So funktioniert's", HELP_TEXT, font_size=14)).configure(
            text="  So funktioniert's …")
        about = item("shield", lambda: webbrowser.open(DOWNLOAD_URL))
        about.configure(text=f"  Version {__version__} · auf GitHub …")
        ctk.CTkFrame(box, height=4, fg_color="transparent").pack()
        menu.bind("<Escape>", lambda event: self.close_settings())
        menu.bind("<FocusOut>", lambda event: self.after(150, self.close_settings_if_unfocused))
        self.settings_open = False
        self.settings_click = None
        self.settings_closed_at = 0.0

    def open_settings(self):
        """Knopf ⚙: Menü zeigen – oder schliessen, wenn es offen ist.

        Beim Klick auf ⚙ verliert das offene Menü zuerst den Fokus und schliesst sich selbst.
        Damit derselbe Klick es nicht gleich wieder öffnet: kurz nach dem Schliessen nichts tun.
        """
        if self.settings_open:
            self.close_settings()
            return
        if time.monotonic() - self.settings_closed_at < 0.5:
            return
        # nur die Texte, die sich ändern können, neu setzen
        self.menu_backup.configure(text="  " + self.backup_text())
        dark = is_dark()
        self.menu_theme.configure(text="  Helles Design" if dark else "  Dunkles Design",
                                  image=self.menu_icons["sun" if dark else "moon"])
        count = f" ({len(self.trash)})" if self.trash else ""
        self.menu_trash.configure(text=f"  Papierkorb{count} …")
        menu = self.settings_menu
        menu.update_idletasks()
        # rechts unter dem Knopf ausrichten
        x = self.settings_button.winfo_rootx() + self.settings_button.winfo_width() - menu.winfo_reqwidth()
        y = self.settings_button.winfo_rooty() + self.settings_button.winfo_height() + 4
        menu.geometry(f"+{max(0, x)}+{y}")
        menu.deiconify()
        menu.lift()
        menu.focus_force()
        self.settings_open = True
        # Klick irgendwo anders im Hauptfenster -> Menü zu
        self.settings_click = self.bind("<Button-1>", self.click_outside_settings, add="+")

    def click_outside_settings(self, event):
        if not self.settings_open:
            return
        if str(event.widget).startswith(str(self.settings_button)):
            return   # Klick auf den Knopf selbst schliesst über open_settings
        self.close_settings()

    def close_settings_if_unfocused(self):
        if self.settings_open and not str(self.focus_get() or "").startswith(str(self.settings_menu)):
            self.close_settings()

    def close_settings(self):
        if self.settings_click:
            self.unbind("<Button-1>", self.settings_click)
            self.settings_click = None
        if self.settings_open:
            self.settings_open = False
            self.settings_closed_at = time.monotonic()
            self.settings_menu.withdraw()

    def build_notices(self):
        """Eine Zeile mit kleinen Chips statt grosser Kästen: leistbar, Konto im Minus, eingetragen, Geschenke.

        Klick auf einen Chip zeigt darunter die Details. Die Chips werden bei jeder Änderung neu gemacht.
        """
        self.notice_bar = ctk.CTkFrame(self, fg_color="transparent")
        self.notice_chips = ctk.CTkFrame(self.notice_bar, fg_color="transparent")
        self.notice_chips.pack(fill="x")
        # Die Details schweben ÜBER dem Inhalt (place), statt alles nach unten zu schieben
        self.notice_detail = ctk.CTkFrame(self, fg_color=CARD, corner_radius=8, border_width=1,
                                          border_color=PANEL_BORDER)
        self.notice_detail_label = ctk.CTkLabel(self.notice_detail, text="", justify="left", anchor="w",
                                                wraplength=1000)
        self.notice_detail_label.pack(side="left", fill="x", expand=True, padx=14, pady=8)
        ctk.CTkButton(self.notice_detail, text="×", width=32, height=32, fg_color="transparent",
                      hover_color=HOVER, text_color=GREY_TEXT,
                      command=lambda: self.show_notice(None)).pack(side="right", padx=6)
        self.notice_open = None   # welcher Chip gerade aufgeklappt ist
        self.notices = {}

    def update_notices(self):
        """Chips neu: was gerade wichtig ist."""
        notices = {}   # Schlüssel -> (Text auf dem Chip, Details, Art)
        names = now_affordable(self.items, self.savings)
        if names:
            text = "Du hast genug Geld für: " + ", ".join(names[:8]) + (
                f" und {len(names) - 8} weitere" if len(names) > 8 else "")
            notices["ok"] = (f"✓ {len(names)} leistbar", text, "ok")
        minus = negative_accounts(self.accounts, self.savings)
        if minus:
            text = " · ".join(f"{account.name}: {show_chf(money)} CHF" for account, money in minus)
            text += ("\nBuch unter „Konten“ Geld um oder stell beim Abo (Tab Geld) ein anderes Konto ein."
                     if self.multi() else "\nTrag Geld ein, damit der Kontostand wieder stimmt.")
            label = f"⚠ {minus[0][0].name} im Minus" if len(minus) == 1 else f"⚠ {len(minus)} Konten im Minus"
            notices["minus"] = (label, text, "bad")
        if self.auto_added:
            groups = {}
            for saving in self.auto_added:
                key = (saving.source, saving.amount)
                groups[key] = groups.get(key, 0) + 1
            text = "Seit dem letzten Start automatisch eingetragen: " + ", ".join(
                f"{count} × {'+' if amount > 0 else ''}{show_chf(amount)} {source}"
                for (source, amount), count in groups.items())
            notices["auto"] = (f"↻ {len(self.auto_added)} automatisch eingetragen", text, "info")
        if self.update_version:
            notices["update"] = (f"⬆ Neue Version {self.update_version}",
                                 f"Version {self.update_version} ist auf GitHub erschienen (du hast {__version__}). "
                                 "Klick auf den Chip öffnet die Download-Seite.", "info")
        if not self.items and not self.savings:   # ganz neue, leere App
            notices["help"] = ("Neu hier? So funktioniert's", "", "info")
        gifts = due_gifts(self.items)
        if gifts:
            item, days_left = gifts[0]
            label = f"Geschenk: {item.for_whom} {days_text(days_left)}"
            if len(gifts) > 1:
                label += f" (+{len(gifts) - 1})"
            text = "Bald fällige Geschenke: " + " · ".join(
                f"{gift.name} für {gift.for_whom} – {days_text(days)} ({gift.due.strftime('%d.%m.')})"
                for gift, days in gifts)
            notices["gift"] = (label, text, "bad" if days_left <= 3 else "warn")
        self.notices = notices

        for child in self.notice_chips.winfo_children():
            child.destroy()
        colors = {"ok": (OK_BG, OK_TITLE, OK_BORDER), "bad": (RED_HOVER, RED_TEXT, RED_BORDER),
                  "info": (INFO_BG, BLUE_TEXT, INFO_BORDER), "warn": (DUE_BG, ORANGE, DUE_BORDER)}
        for key, (label, text, kind) in notices.items():
            background, color, border = colors[kind]
            ctk.CTkButton(self.notice_chips, text=label, height=30, corner_radius=15, fg_color=background,
                          text_color=color, border_width=1, border_color=border, hover_color=border,
                          font=ctk.CTkFont(size=13, weight="bold"),
                          command=lambda k=key: self.click_notice(k)).pack(
                side="left", padx=(0, 8))
        if bool(notices) != (self.notice_bar.winfo_manager() == "pack"):
            self.place_notice_bar()   # oben unter dem Titel – oder bei niedrigem Fenster in der Titelzeile
        self.show_notice(self.notice_open if self.notice_open in notices else None)

    def click_notice(self, key):
        """Klick auf einen Chip: Details zeigen – bei "Neu hier?" die Anleitung, bei "Neue Version" GitHub."""
        if key == "help":
            InfoDialog(self, "So funktioniert's", HELP_TEXT, font_size=14)
        elif key == "update":
            webbrowser.open(DOWNLOAD_URL)
        else:
            self.show_notice(None if self.notice_open == key else key)

    def check_for_update(self):
        """Im Hintergrund bei GitHub fragen, ob es ein neueres Release gibt (ohne Internet: nichts)."""
        def ask():
            try:
                request = urllib.request.Request(RELEASES_URL, headers={"User-Agent": "Wishlist-App"})
                with urllib.request.urlopen(request, timeout=5) as answer:
                    tag = json.load(answer).get("tag_name", "")
                if is_newer(tag, __version__):
                    self.found_version = tag.lstrip("vV")
            except Exception:   # kein Internet, GitHub nicht erreichbar … -> einfach nichts anzeigen
                pass
        self.found_version = None
        threading.Thread(target=ask, daemon=True).start()
        self.after(6000, self.show_update_if_found)

    def show_update_if_found(self):
        """Tkinter darf man nur aus dem Hauptprogramm ändern – darum hier (nicht im Hintergrund) den Chip zeigen."""
        if self.found_version and self.found_version != self.update_version:
            self.update_version = self.found_version
            self.update_notices()

    def show_notice(self, key):
        """Details zu einem Chip zeigen (None = zuklappen)."""
        self.notice_open = key
        if key is None:
            self.notice_detail.place_forget()
            return
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        # unter der Zeile mit den Chips, so breit wie das Fenster (Chips in der Titelzeile: unter dem Titel)
        below = self.header_frame if self.notice_bar.winfo_manager() == "pack" and \
            self.notice_bar.pack_info().get("in") == self.header_frame else self.notice_bar
        width = max(300, below.winfo_width() / scale - 90)
        self.notice_detail_label.configure(text=self.notices[key][1], wraplength=width)
        self.notice_detail.place(in_=below, relx=0, rely=1, y=6, relwidth=1)
        self.notice_detail.lift()

    def show_categories(self):
        """Fenster "Kategorien und Budgets" zeigen (es wird nur versteckt, nie zerstört)."""
        self.categories_window.deiconify()
        self.categories_window.lift()
        self.categories_window.focus()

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
        self.missing_caption = self.last_box_caption
        # Kleine Zeilen in den Karten umbrechen statt abschneiden (die Karten werden mit dem Fenster schmaler)
        self.top_frame.bind("<Configure>", lambda event: self.wrap_captions(event.width))

        # Fortschrittsbalken: wie viel Prozent der offenen Wünsche schon gespart sind
        progress_row = self.progress_row = ctk.CTkFrame(self, fg_color="transparent")
        progress_row.pack(fill="x", padx=20, pady=(12, 0))
        self.progress = ctk.CTkProgressBar(progress_row, height=12)
        self.progress.pack(side="left", fill="x", expand=True)
        self.progress_label = ctk.CTkLabel(progress_row, text_color=GREY_TEXT)
        self.progress_label.pack(side="left", padx=(12, 0))
        self.build_slim_summary()   # die schmale Zeile für niedrige Fenster (erst einmal versteckt)

    def wrap_captions(self, width):
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        wrap = max(140, int(width / scale / 3 - 50))
        for label in (self.balance_caption, self.open_caption, self.missing_caption):
            if label.cget("wraplength") != wrap:
                label.configure(wraplength=wrap)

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

        # Rechts: Eingabe und Details. Bei schmalem Fenster ist das die "Schublade" (siehe layout.py)
        self.right_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.right_frame.pack(side="right", fill="y")
        self.build_drawer_bar(self.right_frame)
        self.side_box = ctk.CTkFrame(self.right_frame, fg_color="transparent")
        self.side_box.pack(fill="both", expand=True)

        self.left_frame = ctk.CTkFrame(self.main_frame, border_width=1)
        self.left_frame.pack(side="left", fill="both", expand=True, padx=(0, 16))

    def show_view(self, view):
        """Umschalter oben rechts: Wünsche, Kassenbuch oder Konten anzeigen."""
        self.view = view
        self.view_switch.set(view)
        for frame in (self.main_frame, self.ledger_view, self.accounts_view):
            frame.pack_forget()
        self.update_layout()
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
        ctk.CTkLabel(self.toast, text=message, text_color="#dce4ee", justify="left",
                     wraplength=520).pack(side="left", padx=(0, 14), pady=8)   # lange Meldungen umbrechen
        if undo:
            ctk.CTkButton(self.toast, text="Rückgängig", width=100, height=30, image=make_icon("undo", "#7cb7e8"),
                          compound="left", fg_color="transparent", border_width=1, border_color="#565b5e",
                          text_color="#7cb7e8", hover_color="#2b2b2b",
                          command=self.on_undo).pack(side="left", padx=(0, 10), pady=8)
        # place: unten in der Liste (bei Wünschen) bzw. unten in der Mitte – nie über den Eingabefeldern rechts
        area = self.left_frame if self.view == "Wünsche" else self.content
        self.toast.place(in_=area, relx=0.5, rely=1.0, y=-8, anchor="s")
        self.toast.lift()
        self.toast_timer = self.after(6000, self.hide_toast)

    def hide_toast(self):
        if self.toast_timer is not None:
            self.after_cancel(self.toast_timer)
            self.toast_timer = None
        if self.toast is not None:
            self.toast.destroy()
            self.toast = None

    def show_shortcuts(self):
        """F1: Übersicht aller Tastenkürzel."""
        self.close_settings()
        InfoDialog(self, "Tastenkürzel", SHORTCUTS, font_size=14)

    def bind_shortcuts(self):
        """Tastenkürzel fürs ganze Fenster."""
        shortcuts = {
            "n": self.key_new, "f": self.key_search, "k": self.on_buy, "r": self.key_reserve,
            "b": self.toggle_view, "l": self.toggle_theme, "z": self.on_undo, "h": self.toggle_hidden,
        }
        for letter, function in shortcuts.items():
            for key in (f"<Control-{letter}>", f"<Control-{letter.upper()}>"):
                self.bind(key, lambda event, f=function: f())
        for number, view in enumerate(("Wünsche", "Kassenbuch", "Konten"), start=1):   # Strg+1 / 2 / 3
            self.bind(f"<Control-Key-{number}>", lambda event, v=view: self.show_view(v))
        self.bind("<F1>", lambda event: self.show_shortcuts())
        self.bind("<Delete>", lambda event: None if self.typing() else self.key_delete())
        self.bind("<Escape>", lambda event: self.on_escape())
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
        if self.table.selection():   # Details rechts schliessen, damit die Tabs zu sehen sind
            self.table.selection_remove()
        if self.narrow:              # schmales Fenster: Schublade mit der Eingabe öffnen
            self.open_drawer("input")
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
        self.update_notices()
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
        self.update_slim_summary([f"Kontostand: {caption}", "Offene Wünsche: " + self.open_caption.cget("text"),
                                  self.missing_title.cget("text") + " = Offene Wünsche − Kontostand"])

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
