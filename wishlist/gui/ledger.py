"""Was die Kassenbuch-Ansicht im Hauptfenster auslöst (bearbeiten, löschen, exportieren)."""

import math
import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import filedialog, ttk

import customtkinter as ctk

from ..export import export_csv, export_xlsx
from ..logic import (
    account_label, add_months, balance, balance_by_month, category_of, chart_window, delete_saving, edit_saving,
    filter_savings, is_internal, month_options, month_overview, month_name, only_account, set_saving_category,
    source_label, spending_by_category, transfer_partner,
)
from .dialogs import EntryDialog
from .helpers import HIDDEN, plural, set_enabled, show_chf
from .theme import (
    BLUE_TEXT, ROW_EVEN, ROW_ODD, BORDER, CATEGORY_COLORS, EXPENSE_BAR, EXPENSE_ROWS, GREY_TEXT, HOVER, INCOME_BAR, INCOME_ROWS, LINK,
    now, RED_BORDER, RED_HOVER, RED_TEXT, TEXT,
)
from .widgets import make_icon


class LedgerActionsMixin:
    """Was die Kassenbuch-Ansicht im Hauptfenster auslöst (bearbeiten, löschen, exportieren).

    Teil von WishlistApp (siehe app.py) – darum ist self hier das Hauptfenster.
    """

    def set_entry_category(self, index, category):
        """Kategorie eines Kassenbuch-Eintrags ändern (vom Kassenbuch aufgerufen)."""
        before = self.snapshot()
        set_saving_category(self.savings, index, category)
        self.remember_category(category.strip())
        self.done(before, f"Kategorie geändert: {category.strip()}")

    def edit_entry(self, index, day, amount, source, note, category, account=None):
        """Kassenbuch-Eintrag ändern (vom Bearbeiten-Fenster). Gibt die neue Stelle zurück."""
        before = self.snapshot()
        new_index = edit_saving(self.items, self.savings, index, day, amount, source, note, category,
                                account=account, names=self.names())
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
        indexes = {index for index, saving in self.ledger_view.shown}
        if self.ledger_view.account is None:   # bei allen Konten: von Umbuchungen beide Hälften (Summe stimmt)
            for index, saving in self.ledger_view.shown:
                partner = transfer_partner(self.savings, saving)
                if partner is not None:
                    indexes.add(self.savings.index(partner))
        shown = [self.savings[index] for index in sorted(indexes)]
        try:
            if path.lower().endswith(".csv"):
                export_csv(path, shown, self.names())
            else:
                export_xlsx(path, shown, self.items, self.names())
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
        changed = delete_saving(self.items, self.savings, index, self.loans, self.names())
        sign = "+" if saving.amount > 0 else ""
        what = source_label(saving)
        message = f"Eintrag {sign}{show_chf(saving.amount)} CHF ({what}) gelöscht"
        if changed:
            message += f" · {changed}"
        self.done(before, message)


class LedgerView(ctk.CTkFrame):
    """Das Kassenbuch: Diagramm oben, Filter und Suche, alle Einträge, Einträge löschen."""

    # (Schlüssel, Überschrift, Ausrichtung, Breite, darf breiter werden)
    RANGES = {"6 Monate": 6, "12 Monate": 12, "Alles": None}

    COLUMNS = (("date", "Datum", "w", 100, False), ("account", "Konto", "w", 190, False),
               ("kind", "Art", "w", 115, False),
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
        self.account = None             # None = alle Konten, sonst die id eines Kontos
        self.account_keys = {"Alle Konten": None}
        self.range = "6 Monate"         # Zeitraum der Diagramme "Balken" und "Kontostand"
        self.chart_months = []          # die gerade gezeichneten Monate (für den Klick auf einen Balken)
        self.chart_end = ""             # letzter Monat im Diagramm ("" = neuester); mit ◀ / ▶ blättern
        scale = ctk.ScalingTracker.get_widget_scaling(self)

        # --- Kopf: Titel + Diagramm-Art ---
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(12, 0))
        ctk.CTkLabel(top, text="Kassenbuch", font=ctk.CTkFont(size=17, weight="bold")).pack(side="left")
        self.range_switch = ctk.CTkSegmentedButton(top, values=list(self.RANGES), command=self.on_range)
        self.range_switch.set(self.range)
        self.range_switch.pack(side="left", padx=(16, 0))
        self.chart_switch = ctk.CTkSegmentedButton(top, values=["Balken", "Kontostand", "Kategorien"],
                                                   command=self.on_chart_mode)
        self.chart_switch.set(self.chart_mode)
        self.chart_switch.pack(side="right")
        ctk.CTkButton(top, text="Exportieren …", height=30, width=120, command=app.on_export,
                      fg_color="transparent", border_width=1, border_color=BORDER, text_color=TEXT,
                      hover_color=HOVER).pack(side="right", padx=10)

        # --- Blättern: ältere / neuere Monate im Diagramm ---
        nav = ctk.CTkFrame(self, fg_color="transparent")
        nav.pack(fill="x", padx=16, pady=(8, 0))
        button = dict(height=30, width=96, fg_color="transparent", border_width=1, border_color=BORDER,
                      text_color=TEXT, hover_color=HOVER)
        self.back_button = ctk.CTkButton(nav, text="◀ Früher", command=lambda: self.move_window(-1), **button)
        self.back_button.pack(side="left")
        self.window_label = ctk.CTkLabel(nav, text="", width=210, font=ctk.CTkFont(size=14, weight="bold"))
        self.window_label.pack(side="left", padx=8)
        self.forward_button = ctk.CTkButton(nav, text="Später ▶", command=lambda: self.move_window(1), **button)
        self.forward_button.pack(side="left")
        self.chart_hint = ctk.CTkLabel(nav, text="Klick auf einen Monat = nur diesen Monat zeigen",
                                       text_color=GREY_TEXT, font=ctk.CTkFont(size=13))
        self.chart_hint.pack(side="right")

        # --- Diagramm (normales tk.Canvas: darauf kann man Rechtecke, Linien und Text zeichnen) ---
        self.chart = tk.Canvas(self, height=int(170 * scale), highlightthickness=0)
        self.chart.pack(fill="x", padx=16, pady=(8, 0))
        self.chart.bind("<Configure>", lambda event: self.draw_chart())   # neu zeichnen, wenn sich die Grösse ändert
        self.chart.bind("<Button-1>", self.on_chart_click)                # Klick auf einen Monat = Filter
        self.chart.bind("<Motion>", self.on_chart_motion)

        # --- Monatsübersicht: eine Zeile mit dem Wichtigsten zum gewählten Monat (oder zur ganzen Zeit) ---
        self.overview = ctk.CTkLabel(self, text="", anchor="w", justify="left", wraplength=int(1000 * scale),
                                     font=ctk.CTkFont(size=14))
        self.overview.pack(fill="x", padx=16, pady=(8, 0))

        # --- Filter und Suche ---
        filters = ctk.CTkFrame(self, fg_color="transparent")
        filters.pack(fill="x", padx=16, pady=(10, 0))
        kind_switch = ctk.CTkSegmentedButton(filters, values=["Alle", "Einnahmen", "Ausgaben"],
                                             command=self.on_kind)
        kind_switch.set(self.kind)
        kind_switch.pack(side="left")
        # Konto-Filter: nur sichtbar, wenn es mehr als ein Konto gibt (auch archivierte zählen)
        self.account_menu = ctk.CTkOptionMenu(filters, values=["Alle Konten"], command=self.on_account, width=150)
        self.account_after = kind_switch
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
        self.entries = ttk.Treeview(box, columns=("date", "account", "kind", "category", "source", "note", "amount"),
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
            # Umbuchungen und Startbeträge: neutral (keine echte Einnahme/Ausgabe), blaue Schrift
            self.entries.tag_configure(f"internal{number}", background=now((ROW_EVEN, ROW_ODD)[number]),
                                       foreground=now(BLUE_TEXT))
        self.draw_chart()

    # ---------- Diagramm ----------

    def on_chart_mode(self, mode):
        self.chart_mode = mode
        self.chart.configure(cursor="")
        # Beim Kreisdiagramm gilt der Monatsfilter, nicht der Zeitraum
        self.range_switch.configure(state="disabled" if mode == "Kategorien" else "normal")
        self.draw_chart()

    def draw_chart(self):
        """Zeichnet Balken (Einnahmen/Ausgaben) oder die Kontostand-Linie für den gewählten Zeitraum.

        Der im Filter gewählte Monat ist hinterlegt und kräftig, die anderen Monate sind blasser.
        """
        canvas = self.chart
        canvas.delete("all")
        background = now(self.cget("fg_color"))
        canvas.configure(bg=background)   # gleiche Farbe wie der Rahmen
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        width, height = canvas.winfo_width(), canvas.winfo_height()
        count = self.RANGES[self.range]
        savings = only_account(self.app.savings, self.account)
        self.chart_end, can_back, can_forward = chart_window(savings, count, self.chart_end)
        months = balance_by_month(savings, count, self.chart_end)
        self.chart_months = months
        self.update_navigation(months, can_back, can_forward)
        if width < 50 or not months:
            return
        small = ("Segoe UI", -int(12 * scale))
        normal = ("Segoe UI", -int(13 * scale))
        bold = ("Segoe UI", -int(13 * scale), "bold")
        top, bottom = int(40 * scale), int(22 * scale)     # Platz für Legende/Zahlen oben und Monate unten
        usable = height - top - bottom
        column = width / len(months)
        # Bei vielen Monaten nur jede n-te Beschriftung, sonst überlappen sie
        step = max(1, math.ceil(int(48 * scale) / column))
        # Zahlen über den Balken nur, wenn genug Platz ist (sonst nur beim gewählten Monat)
        with_values = column >= (100 if self.chart_mode == "Balken" else 70) * scale
        many_years = months[0]["year"] != months[-1]["year"]

        if self.chart_mode == "Kategorien":
            self.draw_donut(canvas, width, height, scale, small, normal)
            return

        # Gewählter Monat: hinterlegte Spalte
        selected = next((i for i, m in enumerate(months) if m["key"] == self.month), None)
        if selected is not None:
            canvas.create_rectangle(column * selected + 2, top - int(14 * scale), column * (selected + 1) - 2,
                                    height, fill=now(HOVER), width=0)
        canvas.create_line(0, height - bottom, width, height - bottom, fill=now(BORDER))

        def color_for(color, i):
            """Andere Monate blasser, wenn ein Monat gewählt ist."""
            return now(color) if selected is None or i == selected else self.fade(color, background)

        for i, m in enumerate(months):
            if i % step == 0 or i == selected:
                label = m["label"]
                if many_years and (m["label"] == "Jan" or i == 0):
                    label += f" {m['year'] % 100:02d}"        # z.B. "Jan 27", damit man das Jahr sieht
                canvas.create_text(column * i + column / 2, height - bottom + 4, text=label, anchor="n",
                                   fill=now(TEXT) if i == selected else now(GREY_TEXT),
                                   font=bold if i == selected else normal)

        if self.chart_mode == "Balken":
            # Legende oben links: Kästchen + Wort
            box = int(12 * scale)
            x = int(4 * scale)
            for color, text in ((INCOME_BAR, "+ Einnahmen"), (EXPENSE_BAR, "− Ausgaben")):
                canvas.create_rectangle(x, 4, x + box, 4 + box, fill=now(color), width=0)
                label = canvas.create_text(x + box + 6, 4 + box / 2, text=text, anchor="w", fill=now(TEXT), font=normal)
                x = canvas.bbox(label)[2] + int(18 * scale)

            biggest = max(max(m["income"], -m["expense"]) for m in months) or 1
            bar = max(2, min(int(26 * scale), column / 4))
            for i, m in enumerate(months):
                middle = column * i + column / 2
                for value, color, x, sign in ((m["income"], INCOME_BAR, middle - bar - 1, "+"),
                                              (-m["expense"], EXPENSE_BAR, middle + 1, "−")):
                    # Wurzel-Skala: die 4'000 von Papa machen die kleinen Monate sonst unsichtbar
                    bar_height = math.sqrt(value / biggest) * usable if value > 0 else 0
                    y = height - bottom - bar_height
                    canvas.create_rectangle(x, y, x + bar, height - bottom, fill=color_for(color, i), width=0)
                    if value > 0 and (with_values or i == selected):
                        label = "•••" if HIDDEN["on"] else sign + f"{value:,.0f}".replace(",", "'")
                        canvas.create_text(x + bar / 2, y - 2, text=label, anchor="s", fill=now(TEXT),
                                           font=bold if i == selected else small)
        else:
            low = min(0, min(m["balance"] for m in months))
            high = max(m["balance"] for m in months) or 1
            points = []
            for i, m in enumerate(months):
                x = column * i + column / 2
                y = height - bottom - (m["balance"] - low) / (high - low or 1) * usable
                points.append((x, y))
                if with_values or i == selected or i == len(months) - 1:
                    canvas.create_text(x, y - 6, text=show_chf(m["balance"]), anchor="s", fill=now(TEXT),
                                       font=bold if i == selected else small)
            if len(points) > 1:
                canvas.create_line(*[value for point in points for value in point], fill=now(LINK),
                                   width=max(2, int(3 * scale)))
            for i, (x, y) in enumerate(points):
                r = (6 if i == selected else 4) * scale
                canvas.create_oval(x - r, y - r, x + r, y + r, fill=now(LINK), width=0)

    def update_navigation(self, months, can_back, can_forward):
        """Knöpfe ◀ / ▶ und der Text "Mai – Oktober 2026" über dem Diagramm."""
        donut = self.chart_mode == "Kategorien"
        set_enabled(self.back_button, can_back and not donut)
        set_enabled(self.forward_button, can_forward and not donut)
        if donut:
            text = "Kreis: " + (month_name_of(self.month) if self.month else "gesamte Zeit")
        elif not months:
            text = ""
        else:
            first, last = months[0], months[-1]
            start = month_name_of(first["key"])
            if first["year"] == last["year"]:
                start = start.split()[0]          # "Juli – Dezember 2026" statt "Juli 2026 – Dezember 2026"
            text = f"{start} – {month_name_of(last['key'])}"
        self.window_label.configure(text=text)
        self.chart_hint.configure(text="Klick auf ein Stück = nur diese Kategorie" if donut
                                  else "Klick auf einen Monat = nur diesen Monat zeigen")

    def move_window(self, direction):
        """◀ Früher / Später ▶: um einen ganzen Zeitraum (6 oder 12 Monate) blättern."""
        count = self.RANGES[self.range]
        if count is None:
            return
        end = self.chart_end or chart_window(only_account(self.app.savings, self.account), count)[0]
        self.chart_end = add_months(end, direction * count)
        self.draw_chart()

    def show_month_in_chart(self):
        """Ist der gewählte Monat gerade nicht im Diagramm, dorthin springen (er steht dann in der Mitte)."""
        count = self.RANGES[self.range]
        if self.month and count and self.month not in [m["key"] for m in self.chart_months]:
            self.chart_end = add_months(self.month, count // 2)

    def fade(self, color, background):
        """Mischt eine Farbe mit dem Hintergrund (35 % Farbe) – für die nicht gewählten Monate."""
        (r1, g1, b1), (r2, g2, b2) = self.chart.winfo_rgb(now(color)), self.chart.winfo_rgb(background)
        mix = lambda a, b: int((a * 0.35 + b * 0.65) / 257)
        return f"#{mix(r1, r2):02x}{mix(g1, g2):02x}{mix(b1, b2):02x}"

    def month_at(self, x):
        """Welcher Monat liegt an dieser x-Position im Diagramm? (Schlüssel wie "2026-12" oder None)"""
        if self.chart_mode == "Kategorien" or not self.chart_months:
            return None
        index = int(x / (self.chart.winfo_width() / len(self.chart_months)))
        return self.chart_months[index]["key"] if 0 <= index < len(self.chart_months) else None

    def on_chart_click(self, event):
        key = self.month_at(event.x)
        if key:
            self.select_month(key)

    def on_chart_motion(self, event):
        """Hand-Cursor über den Monaten: man sieht, dass man klicken kann."""
        if self.chart_mode != "Kategorien":
            self.chart.configure(cursor="hand2" if self.month_at(event.x) else "")

    def select_month(self, key):
        """Monat im Filter setzen (nochmals denselben anklicken = wieder alle Monate)."""
        self.month = "" if self.month == key else key
        if self.month and self.month not in self.month_keys.values():
            self.month = ""        # Monat ohne Einträge: es gibt nichts zu zeigen
            self.app.show_toast("In diesem Monat gibt es keine Einträge.", ok=False)
        self.month_menu.set(next(name for name, k in self.month_keys.items() if k == self.month))
        self.draw_chart()
        self.fill_table()

    def on_range(self, label):
        self.range = label
        self.chart_end = ""          # neuer Zeitraum: wieder bei den neuesten Monaten beginnen
        self.draw_chart()            # zeichnen, damit chart_months stimmt …
        if self.month:
            self.show_month_in_chart()   # … und falls der gewählte Monat fehlt: hinspringen
            self.draw_chart()

    def draw_donut(self, canvas, width, height, scale, small, normal):
        """Kreisdiagramm "Wohin geht mein Geld?" für den gewählten Monat (oder alles).

        Klick auf ein Stück oder auf die Legende = nur diese Kategorie in der Tabelle zeigen.
        """
        canvas.delete("all")
        background = now(self.cget("fg_color"))
        data = spending_by_category(only_account(self.app.savings, self.account), self.month)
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

    def on_account(self, label):
        self.account = self.account_keys.get(label)
        self.chart_end = ""
        self.draw_chart()
        self.fill_table()

    def on_month(self, label):
        self.month = self.month_keys.get(label, "")
        self.show_month_in_chart()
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

    def fill_accounts(self):
        """Konto-Filter und Spalte "Konto" nur zeigen, wenn es mehr als ein Konto gibt."""
        accounts = self.app.accounts
        self.account_keys = {"Alle Konten": None}
        for account in accounts:
            label = account.name + (" (archiviert)" if account.archived else "")
            self.account_keys[label] = account.id
        if self.account not in self.account_keys.values():
            self.account = None
        self.account_menu.configure(values=list(self.account_keys))
        self.account_menu.set(next(label for label, key in self.account_keys.items() if key == self.account))
        columns = [key for key, *rest in self.COLUMNS]
        if len(accounts) > 1:
            if self.account_menu.winfo_manager() != "pack":
                self.account_menu.pack(side="left", padx=(10, 0), after=self.account_after)
            self.entries.configure(displaycolumns=columns)
        else:
            self.account_menu.pack_forget()
            self.entries.configure(displaycolumns=[key for key in columns if key != "account"])

    def fill(self):
        """Alles neu: Monatsauswahl, Diagramm, Tabelle (das Hauptfenster ruft das nach jeder Änderung auf)."""
        self.fill_accounts()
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
        app = self.app
        shown = filter_savings(app.savings, self.kind, self.month, self.search_entry.get(), self.category,
                               self.account)
        self.shown = shown
        names = app.names()
        self.entries.delete(*self.entries.get_children())
        # iid = Stelle in der Liste app.savings – so wissen wir beim Löschen, welcher Eintrag gemeint ist
        for number, (index, saving) in enumerate(reversed(shown)):
            sign = "+" if saving.amount > 0 else ""
            amount = sign + show_chf(saving.amount)
            if is_internal(saving):
                tags = ("internal" + str(number % 2),)
                kind = "⇄ Umbuchung" if saving.source == "transfer" else "• Startbetrag"
                if saving.source == "transfer" and self.account is None:
                    amount = "⇄ " + show_chf(abs(saving.amount))   # bei allen Konten ohne Vorzeichen
            else:
                tags = (("income" if saving.amount > 0 else "expense") + str(number % 2),)
                kind = "↑ Einnahme" if saving.amount > 0 else "↓ Ausgabe"
            source = source_label(saving) + ("  ↻" if saving.auto else "")
            account = account_label(app.savings, saving, names) if self.account is None else names.get(
                saving.account, "?")
            self.entries.insert("", "end", iid=str(index), tags=tags, values=(
                saving.date.strftime("%d.%m.%Y"), account, kind,
                category_of(saving) if saving.amount < 0 else "", source, saving.note,
                amount + "  "))   # 2 Leerzeichen Abstand zum Rand

        real = [s for i, s in shown if not is_internal(s)]
        income = sum(s.amount for s in real if s.amount > 0)
        expense = sum(s.amount for s in real if s.amount < 0)
        total = income + expense
        count = plural(len(shown), "Eintrag", "Einträge")
        text = (f"Angezeigt: {count} · Einnahmen +{show_chf(income)} · Ausgaben "
                f"{show_chf(expense)} · Saldo {'+' if total >= 0 else ''}{show_chf(total)}")
        if self.account is not None:
            text += f" · Stand {names.get(self.account, '?')}: {show_chf(balance(app.savings, self.account))} CHF"
        self.summary.configure(text=text + "   (↻ = automatisch eingetragen)")
        self.update_overview()
        self.update_button()

    def update_overview(self):
        """Zeile "Dezember 2026: Einnahmen … · Ausgaben … · Gespart … · Grösste Ausgabe …"."""
        if not self.app.savings:
            self.overview.configure(text="")
            return
        info = month_overview(self.app.savings, self.month, self.account)
        saved = info["saved"]
        parts = [f"Einnahmen +{show_chf(info['income'])}", f"Ausgaben {show_chf(info['expense'])}",
                 ("Gespart +" if saved >= 0 else "Mehr ausgegeben als eingenommen: ") + show_chf(abs(saved))]
        if info["top"]:
            parts.append(f"Grösste Ausgabe: {info['top'][0]} {show_chf(info['top'][1])}")
        if info["previous"] and not HIDDEN["on"]:
            difference = info["expense"] - info["previous"]["expense"]   # beide negativ
            month = info["previous"]["name"].split()[0]
            if abs(difference) >= 0.01:
                more = difference < 0
                parts.append(f"{show_chf(abs(difference))} {'mehr' if more else 'weniger'} ausgegeben als im {month}")
        if not self.month and info["months"] > 1:
            parts.append(f"Ø pro Monat gespart: {show_chf(saved / info['months'])}")
        self.overview.configure(text=f"{info['name']}:   " + "  ·  ".join(parts))

    def selected_index(self):
        selection = self.entries.selection()
        return int(selection[0]) if selection else None

    def update_button(self):
        index = self.selected_index()
        set_enabled(self.delete_button, index is not None)
        internal = index is not None and is_internal(self.app.savings[index])
        set_enabled(self.set_button, index is not None and not internal)
        set_enabled(self.edit_button, index is not None)
        if index is not None:   # die jetzige Kategorie des Eintrags vorschlagen
            self.set_combo.set(category_of(self.app.savings[index]))
        if index is None:
            self.hint.configure(text="Eintrag anklicken: löschen oder rechts die Kategorie ändern",
                                text_color=GREY_TEXT)
        elif self.app.savings[index].source == "transfer":
            self.hint.configure(text="Umbuchung löschen = beide Hälften weg, das Geld ist wieder auf dem alten Konto",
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


def month_name_of(key):
    """ "2026-10" -> "Oktober 2026"."""
    year, month = (int(part) for part in key.split("-"))
    return month_name(date(year, month, 1))
