"""Ansicht für kleine Fenster.

Je nach Grösse des Fensters (in "App-Punkten", also ohne Windows-Zoom) ändert sich die Ansicht:

- niedrig (weniger als LOW_HEIGHT hoch): die drei grossen Karten oben werden zu einer schmalen Zeile,
  und die Wünsche bekommen niedrigere Zeilen – so sieht man mehr Wünsche auf einmal.
- schmal (weniger als NARROW_WIDTH breit): die Liste nimmt die ganze Breite ein. Die Eingabe
  (Wunsch / Geld / Verliehen) und die Details eines Wunsches gehen als "Schublade" rechts auf –
  mit den Knöpfen "+ Wunsch" und "+ Geld" oder durch Klick auf einen Wunsch.
  Ist genug Platz, schiebt die Schublade die Liste zur Seite (die Liste wird schmaler, Preis und
  Status stehen dann untereinander). Nur bei ganz schmalem Fenster liegt sie über der Liste.
- Die Kopfzeile der Liste ordnet sich nach ihrer Breite: eine Zeile, eine Zeile ohne Titel oder zwei Zeilen.

Teil von WishlistApp (siehe app.py) – darum ist self hier das Hauptfenster.
"""
import customtkinter as ctk

from .theme import BORDER, GREY_TEXT, HOVER, INFO_BUTTON_BORDER, PANEL, PANEL_BORDER, TEXT
from .widgets import make_icon, Tooltip

LOW_HEIGHT = 820      # darunter: schmale Zahlen-Zeile statt drei Karten, kompaktere Wunsch-Zeilen
NARROW_WIDTH = 1080   # darunter: Eingabe und Details als Schublade rechts
DRAWER_WIDTH = 380    # so breit ist die Schublade (mit Abstand)
MIN_LIST = 480        # so breit muss die Liste neben der Schublade mindestens bleiben, sonst liegt sie darüber

# Breiten (App-Punkte) der Teile in der Kopfzeile der Liste
HEADER_PARTS = {"title": 145, "search": 174, "group": 114, "filter": 232, "new": 224}


class LayoutMixin:
    """Schaltet zwischen der normalen, der niedrigen und der schmalen Ansicht um."""

    # ---------- Bauen ----------

    def build_slim_summary(self):
        """Die schmale Zeile: Kontostand · Offen · Fehlt noch · Balken (statt drei grosser Karten)."""
        row = self.slim_row = ctk.CTkFrame(self, border_width=1)

        def part(title):
            box = ctk.CTkFrame(row, fg_color="transparent")
            box.pack(side="left", padx=(16, 6), pady=8)
            title_label = ctk.CTkLabel(box, text=title, text_color=GREY_TEXT, font=ctk.CTkFont(size=13))
            title_label.pack(side="left")
            value = ctk.CTkLabel(box, text="", font=ctk.CTkFont(size=17, weight="bold"))
            value.pack(side="left", padx=(6, 0))
            return title_label, value

        _, self.slim_balance = part("Kontostand")
        _, self.slim_open = part("Offen")
        self.slim_missing_title, self.slim_missing = part("Fehlt noch")
        # "i": hier stehen die kleinen Zeilen der grossen Karten (zurückgelegt, Konten, Geschenke …)
        self.slim_info = ctk.CTkButton(row, text="i", width=26, height=26, corner_radius=13, fg_color="transparent",
                                       border_width=1, border_color=INFO_BUTTON_BORDER, text_color=TEXT,
                                       hover_color=HOVER, font=ctk.CTkFont(size=14, weight="bold"))
        self.slim_info.pack(side="left", padx=(4, 0))
        self.slim_tip = Tooltip(self.slim_info, "")
        self.slim_percent = ctk.CTkLabel(row, text="", text_color=GREY_TEXT)
        self.slim_percent.pack(side="right", padx=(8, 16))
        self.slim_progress = ctk.CTkProgressBar(row, width=120, height=10)
        self.slim_progress.pack(side="right")

    def build_drawer_bar(self, parent):
        """Leiste oben in der Schublade: Titel und "Schliessen" (nur bei schmalem Fenster sichtbar)."""
        bar = self.drawer_bar = ctk.CTkFrame(parent, fg_color=PANEL, border_width=1, border_color=PANEL_BORDER)
        self.drawer_title = ctk.CTkLabel(bar, text="Eintragen", font=ctk.CTkFont(size=15, weight="bold"))
        self.drawer_title.pack(side="left", padx=14, pady=6)
        ctk.CTkButton(bar, text="Schliessen  ✕", width=110, height=30, fg_color="transparent", border_width=1,
                      border_color=BORDER, text_color=TEXT, hover_color=HOVER,
                      command=self.close_drawer).pack(side="right", padx=8, pady=6)
        self.drawer_open = False
        self.drawer_reason = None   # "input" (Knopf + Wunsch / + Geld) oder "details" (Wunsch angeklickt)
        self.drawer_pushed = False  # True = neben der Liste (schiebt sie zur Seite), False = darüber
        self.header_mode = None

    def build_new_buttons(self, parent):
        """Die Knöpfe "+ Wunsch" und "+ Geld" in der Kopfzeile der Liste (nur bei schmalem Fenster)."""
        box = self.new_buttons = ctk.CTkFrame(parent, fg_color="transparent")
        style = dict(height=32, width=100, image=make_icon("plus"), compound="left")
        button = ctk.CTkButton(box, text="Wunsch", command=lambda: self.open_input("Wunsch"), **style)
        button.pack(side="left")
        Tooltip(button, "Neuen Wunsch eintragen (Strg+N)")
        button = ctk.CTkButton(box, text="Geld", command=lambda: self.open_input("Geld"), **style)
        button.pack(side="left", padx=(8, 0))
        Tooltip(button, "Einnahme oder Ausgabe eintragen")

    # ---------- Umschalten ----------

    def update_layout(self):
        """Nach jeder Grössenänderung: passt die Ansicht noch? (Macht nur etwas, wenn sich etwas ändert.)"""
        if self.winfo_width() <= 1:
            return
        scale = ctk.ScalingTracker.get_window_scaling(self) or 1
        width, height = self.winfo_width() / scale, self.winfo_height() / scale
        # Im Kassenbuch und in den Konten: keine Karten oben – die Konten-Karten zeigen den Stand schon
        state = (self.view != "Wünsche", height < LOW_HEIGHT, width < NARROW_WIDTH)
        old = getattr(self, "layout_state", None)
        if state == old:
            if self.narrow and self.drawer_open:   # Schublade daneben oder darüber? (Breite kann sich ändern)
                self.after_idle(self.show_drawer)
            if state[1]:                           # niedrig: haben die Chips noch Platz in der Titelzeile?
                self.after_idle(lambda: self.place_notice_bar(force=False))
            return
        self.layout_state = state
        hide_top, low, narrow = state

        for frame in (self.top_frame, self.progress_row, self.slim_row):
            frame.pack_forget()
        if not hide_top:
            if low:
                self.slim_row.pack(fill="x", padx=20, pady=(12, 0), before=self.content)
            else:
                self.top_frame.pack(fill="x", padx=20, pady=(14, 0), before=self.content)
                self.progress_row.pack(fill="x", padx=20, pady=(12, 0), before=self.content)

        if old is None or old[1] != low:
            self.table.compact = low
            self.update_table()
            self.ledger_view.set_low(low)
            self.place_notice_bar()
        if old is None or old[2] != narrow:
            self.set_narrow(narrow)
        self.ledger_view.draw_chart()

    @property
    def narrow(self):
        state = getattr(self, "layout_state", None)
        return bool(state and state[2])

    def set_narrow(self, narrow):
        """Schmales Fenster: Liste über die ganze Breite, Eingabe als Schublade – oder wieder normal."""
        # Kopf: "Einstellungen" nur noch als Zahnrad
        self.settings_button.configure(text="" if narrow else "Einstellungen", width=44 if narrow else 140)
        if narrow:
            self.slim_progress.pack_forget()
        elif self.slim_progress.winfo_manager() != "pack":
            self.slim_progress.pack(side="right", before=self.slim_percent)
        if narrow:
            self.right_frame.pack_forget()
            self.left_frame.pack_configure(padx=0)
            self.drawer_pushed = False
            self.right_frame.configure(fg_color=self.cget("fg_color"))   # deckt die Liste darunter ab
            if self.drawer_open or self.table.selection():
                self.open_drawer("details" if self.table.selection() else "input")
        else:
            self.right_frame.place_forget()
            self.drawer_bar.pack_forget()
            self.right_frame.configure(fg_color="transparent")
            self.right_frame.pack(side="right", fill="y", before=self.left_frame)
            self.left_frame.pack_configure(padx=(0, 16))
            self.drawer_pushed = False
        self.arrange_list_header()
        self.ledger_view.set_narrow(narrow)
        if hasattr(self.accounts_view, "set_narrow"):
            self.accounts_view.set_narrow(narrow)

    def arrange_list_header(self):
        """Kopfzeile der Wunschliste je nach Breite: eine Zeile (mit oder ohne Titel) oder zwei Zeilen.

        Die Knöpfe "+ Wunsch" / "+ Geld" gibt es nur bei schmalem Fenster und solange keine Schublade
        neben der Liste steht (dann ist die Eingabe ja schon offen).
        """
        header = self.list_header
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        width = header.winfo_width() / scale if header.winfo_width() > 1 else 2000
        show_new = self.narrow and not self.drawer_pushed
        need = sum(HEADER_PARTS[key] for key in ("search", "group", "filter")) + (HEADER_PARTS["new"] if show_new else 0)
        if width >= need + HEADER_PARTS["title"]:
            mode = "one"
        elif width >= need:
            mode = "one-no-title"
        else:
            mode = "two"
        if (mode, show_new) == self.header_mode:
            return
        self.header_mode = (mode, show_new)

        for widget in (self.list_title, self.search_entry, self.group_switch, self.filter_switch, self.new_buttons):
            widget.grid_remove()
        if mode != "one-no-title":
            self.list_title.grid(row=0, column=0, sticky="w", columnspan=1, padx=0, pady=0)
        one = dict(columnspan=1, pady=0)   # immer alle Angaben setzen: grid merkt sich sonst alte Werte
        if mode == "two":   # oben Titel, Suche, Knöpfe – unten Gruppiert und der Filter
            self.search_entry.grid(row=0, column=2, padx=(12, 0), sticky="e", **one)
            if show_new:
                self.new_buttons.grid(row=0, column=3, columnspan=2, padx=(12, 0), sticky="e", pady=0)
            self.group_switch.grid(row=1, column=0, columnspan=1, padx=0, sticky="w", pady=(8, 0))
            self.filter_switch.grid(row=1, column=1, columnspan=4, padx=0, sticky="e", pady=(8, 0))
        else:
            self.search_entry.grid(row=0, column=1, padx=(0, 12), sticky="e", **one)
            self.group_switch.grid(row=0, column=2, padx=(0, 12), sticky="e", **one)
            self.filter_switch.grid(row=0, column=3, padx=0, sticky="e", **one)
            if show_new:
                self.new_buttons.grid(row=0, column=4, padx=(12, 0), sticky="e", **one)

    # ---------- Schublade ----------

    def open_input(self, tab):
        """Knopf "+ Wunsch" / "+ Geld": Schublade mit dem passenden Tab öffnen."""
        self.select_tab(tab)
        self.open_drawer("input")
        (self.name_entry if tab == "Wunsch" else self.amount_entry).focus()

    def open_drawer(self, reason):
        """Schublade rechts zeigen (nur bei schmalem Fenster – sonst steht alles sowieso rechts)."""
        self.drawer_reason = reason
        if not self.narrow:
            return
        # Leiste "Eingabe · Schliessen" nur bei der Eingabe – die Details haben schon ihr eigenes ×
        if reason == "details":
            self.drawer_bar.pack_forget()
        elif self.drawer_bar.winfo_manager() != "pack":
            self.drawer_bar.pack(fill="x", pady=(0, 6), before=self.side_box)
        self.drawer_open = True
        self.show_drawer()

    def show_drawer(self):
        """Schublade neben die Liste (wenn genug Platz) oder darüber legen."""
        if not (self.narrow and self.drawer_open):
            return
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        push = self.main_frame.winfo_width() / scale - DRAWER_WIDTH >= MIN_LIST
        if push:
            if self.right_frame.winfo_manager() != "pack":
                self.right_frame.place_forget()
                self.right_frame.pack(side="right", fill="y", before=self.left_frame)
                self.left_frame.pack_configure(padx=(0, 16))
        elif self.right_frame.winfo_manager() != "place":
            self.right_frame.pack_forget()
            self.left_frame.pack_configure(padx=0)
            self.right_frame.place(in_=self.main_frame, relx=1, rely=0, relheight=1, anchor="ne")
            self.right_frame.lift()
        if push != self.drawer_pushed:
            self.drawer_pushed = push
            self.arrange_list_header()

    def close_drawer(self):
        """Schublade zu (und ein ausgewählter Wunsch wird abgewählt)."""
        self.drawer_open = False
        self.drawer_reason = None
        if self.narrow:
            if self.right_frame.winfo_manager() == "place":
                self.right_frame.place_forget()
            elif self.right_frame.winfo_manager() == "pack":
                self.right_frame.pack_forget()
                self.left_frame.pack_configure(padx=0)
            if self.drawer_pushed:
                self.drawer_pushed = False
                self.arrange_list_header()
        if self.table.selection():
            self.table.selection_remove()

    def on_escape(self):
        """Esc: zuerst die Auswahl aufheben – ist dann nur noch die Eingabe offen, die Schublade schliessen."""
        if self.table.selection():
            self.table.selection_remove()
        elif self.narrow and self.drawer_open:
            self.close_drawer()

    # ---------- Hinweis-Chips ----------

    def place_notice_bar(self, force=True):
        """Chips normal unter dem Titel – bei niedrigem Fenster in der Titelzeile (spart eine Zeile),
        aber nur, wenn sie dort ganz Platz haben."""
        if not getattr(self, "notices", None):
            self.notice_bar.pack_forget()
            self.notice_in_header = None
            return
        low = bool(getattr(self, "layout_state", None) and self.layout_state[1])
        in_header = False
        if low:
            self.update_idletasks()
            others = sum(child.winfo_reqwidth() for child in self.header_frame.pack_slaves()
                         if child is not self.notice_bar)
            free = self.header_frame.winfo_width() - others - 40 * ctk.ScalingTracker.get_widget_scaling(self)
            in_header = self.notice_chips.winfo_reqwidth() <= free
        if not force and in_header == getattr(self, "notice_in_header", None):
            return
        self.notice_in_header = in_header
        self.notice_bar.pack_forget()
        if in_header:
            self.notice_bar.pack(in_=self.header_frame, side="left", padx=(16, 0))
        else:
            self.notice_bar.pack(in_=self, fill="x", padx=20, pady=(10, 0), after=self.header_frame)
        if self.notice_open:
            self.show_notice(self.notice_open)

    # ---------- Zahlen in der schmalen Zeile ----------

    def update_slim_summary(self, captions):
        """Gleiche Zahlen wie in den grossen Karten; die kleinen Zeilen stehen beim "i"."""
        self.slim_balance.configure(text=self.balance_label.cget("text"))
        self.slim_open.configure(text=self.open_label.cget("text"))
        self.slim_missing_title.configure(text=self.missing_title.cget("text"))
        self.slim_missing.configure(text=self.missing_label.cget("text"),
                                    text_color=self.missing_label.cget("text_color"))
        self.slim_progress.set(self.progress.get())
        self.slim_percent.configure(text=self.progress_label.cget("text"))
        self.slim_tip.text = "\n\n".join(captions)
