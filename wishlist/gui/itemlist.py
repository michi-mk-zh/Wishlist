"""Die Wunschliste als eigene "Tabelle" aus CustomTkinter-Bausteinen.

Warum nicht ttk.Treeview? Eine Treeview-Zeile kann nur eine Textzeile pro Zelle in einer Farbe.
Hier ist jede Zeile ein kleiner Frame – darum passen auch die graue Notiz unter dem Namen,
das Geschenk-Abzeichen und der grüne Spar-Balken hinein.

Die Methoden heissen absichtlich wie bei der Treeview (selection, selection_set, see, exists …),
damit app.py fast gleich bleiben konnte.
"""
import tkinter as tk

import customtkinter as ctk

from .theme import (BADGE, BAR_TRACK, BLUE_TEXT, BOUGHT_TEXT, GIFT_BG, GREEN, GREY_TEXT, HEADER, HEADER_HOVER, LINK,
                    PAID_BAR, PANEL, ROW_EVEN, ROW_ODD, ROW_SELECTED, STATUS_BOUGHT, STATUS_MISSING, STATUS_OK, TEXT)

STATUS_COLORS = {"ok": STATUS_OK, "missing": STATUS_MISSING, "bought": STATUS_BOUGHT}

# Spalten: (Schlüssel, Überschrift, Breite in Pixeln, Ausrichtung). Breite None = nimmt den Rest.
COLUMNS = [
    ("priority", "Prio", 60, "center"),
    ("name", "Wunsch", None, "w"),
    ("price", "Preis (CHF)", 120, "e"),
    ("status", "Status", 150, "e"),
]
# Enge Liste (weniger als TIGHT_WIDTH breit): Preis und Status stehen untereinander in einer Spalte
TIGHT_COLUMNS = [
    ("priority", "Prio", 52, "center"),
    ("name", "Wunsch", None, "w"),
    ("price", "Preis · Status", 140, "e"),
]
TIGHT_WIDTH = 660


def shorten(text, limit):
    """Zu lange Texte mit … kürzen (z.B. lange Namen im Geschenk-Abzeichen)."""
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


class ItemList(ctk.CTkFrame):
    """Liste mit Kopfzeile (Klick = sortieren) und einer Zeile pro Wunsch."""

    def __init__(self, parent, on_sort, on_select, on_double, on_link, gift_icon, link_icon, on_menu=None):
        super().__init__(parent, fg_color="transparent")
        self.on_sort = on_sort          # wird mit "priority", "name" oder "price" aufgerufen
        self.on_select = on_select      # wird nach jeder Auswahl-Änderung aufgerufen
        self.on_double = on_double      # Doppelklick auf eine Zeile
        self.on_link = on_link          # Klick auf "Produkt ↗" (bekommt die iid)
        self.on_menu = on_menu          # Rechtsklick auf eine Zeile (bekommt das Ereignis)
        self.gift_icon = gift_icon
        self.link_icon = link_icon
        self.rows = {}                  # iid -> Zeilen-Frame
        self.order = []                 # iids in der angezeigten Reihenfolge
        self.selected = None
        self.sort_key = "priority"
        self.compact = False            # True = niedrigere Zeilen (bei niedrigem Fenster, siehe layout.py)
        self.tight = False              # True = enge Liste: Preis und Status in einer Spalte
        self.last_rows = None           # die zuletzt gezeigten Zeilen (zum Neu-Bauen bei anderer Breite)

        # --- Kopfzeile ---
        self.header = ctk.CTkFrame(self, fg_color=HEADER, corner_radius=6)
        # rechts Platz lassen, so breit wie der Scrollbalken der Zeilen darunter
        self.header.pack(fill="x", padx=(0, 22))
        self.setup_columns(self.header)
        self.header_buttons = {}
        for column, (key, title, width, anchor) in enumerate(COLUMNS):
            sortable = key != "status"
            # width=10: der Button darf schmal sein – die Spalte bestimmt die Breite
            button = ctk.CTkButton(
                self.header, text=title, anchor=anchor, width=10, height=32, fg_color="transparent",
                hover_color=HEADER_HOVER if sortable else HEADER, text_color=TEXT,
                font=ctk.CTkFont(size=14, weight="bold"),
                command=(lambda k=key: self.on_sort(k)) if sortable else None,
            )
            button.grid(row=0, column=column, sticky="ew", padx=(4, 12) if key == "status" else 4)
            self.header_buttons[key] = (button, title)

        # --- Zeilen (scrollbar) ---
        # feste Farbe statt "transparent": sonst bekommen Texte darin beim Umschalten hell/dunkel
        # manchmal einen falschen (schwarzen) Hintergrund
        self.body = ctk.CTkScrollableFrame(self, fg_color=PANEL, corner_radius=0)
        self.body.pack(fill="both", expand=True, pady=(4, 0))
        self.empty_label = ctk.CTkLabel(self.body, text="", text_color=GREY_TEXT, justify="center")
        # Breite geändert -> enge oder normale Spalten?
        tk.Misc.bind(self, "<Configure>", self.on_resize, "+")   # tk.Misc: den Rahmen selbst, nicht seine Leinwand

    def on_resize(self, event):
        if event.widget is not self:
            return
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        tight = event.width / scale < TIGHT_WIDTH
        if tight != self.tight:
            self.tight = tight
            self.after_idle(self.relayout)

    def relayout(self):
        """Spalten umstellen (normal <-> eng) und die Zeilen neu bauen."""
        for column in range(len(COLUMNS)):   # alte Spalten-Einstellungen weg
            self.header.grid_columnconfigure(column, minsize=0, weight=0)
        self.setup_columns(self.header)
        status, title = self.header_buttons["status"]
        if self.tight:
            status.grid_remove()
            self.header_buttons["price"][0].configure(text="Preis · Status")
            self.header_buttons["price"] = (self.header_buttons["price"][0], "Preis · Status")
        else:
            status.grid()
            self.header_buttons["price"] = (self.header_buttons["price"][0], "Preis (CHF)")
        self.set_sort(self.sort_key)
        if self.last_rows is not None:
            self.set_rows(*self.last_rows)

    def setup_columns(self, frame):
        """Gleiche Spaltenbreiten in Kopfzeile und Zeilen, damit alles schön untereinander steht."""
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        for column, (key, title, width, anchor) in enumerate(TIGHT_COLUMNS if self.tight else COLUMNS):
            if width is None:
                frame.grid_columnconfigure(column, weight=1)
            else:
                # grid rechnet in echten Pixeln -> mal die Windows-Skalierung
                frame.grid_columnconfigure(column, minsize=int(width * scale), weight=0)

    # ---------- Inhalt ----------

    def set_sort(self, key):
        """Zeigt den Pfeil ▾ bei der Spalte, nach der sortiert wird."""
        self.sort_key = key
        for column_key, (button, title) in self.header_buttons.items():
            button.configure(text=title + (" ▾" if column_key == key else ""))

    def set_rows(self, rows, empty_text):
        """Baut alle Zeilen neu. rows: Liste von Dictionaries (siehe make_row)."""
        self.last_rows = (rows, empty_text)
        for row in self.rows.values():
            row.destroy()
        for header in getattr(self, "group_headers", []):
            header.destroy()
        self.group_headers = []
        self.rows = {}
        self.order = []

        if not rows:
            self.empty_label.configure(text=empty_text)
            self.empty_label.pack(pady=40)
        else:
            self.empty_label.pack_forget()

        number = 0
        for data in rows:
            if data.get("group"):            # Überschrift einer Gruppe (Ansicht "Gruppiert")
                self.group_headers.append(self.make_group_header(data))
                number = 0
                continue
            frame = self.make_row(data, ROW_ODD if number % 2 else ROW_EVEN)
            self.rows[data["iid"]] = frame
            self.order.append(data["iid"])
            number += 1

        if self.selected not in self.rows:
            self.selected = None
        self.paint()
        # Nach oben scrollen – ausser eine Zeile ist ausgewählt, dann bleibt sie sichtbar
        if self.selected:
            self.see(self.selected)
        else:
            self.body._parent_canvas.yview_moveto(0)

    def make_group_header(self, data):
        """Überschrift einer Gruppe: ▾/▸ Name, rechts Summe und Anzahl. Klick klappt zu/auf."""
        header = ctk.CTkFrame(self.body, fg_color=HEADER, corner_radius=6)
        header.pack(fill="x", pady=(4, 1) if self.compact else (8, 2))
        arrow = "▸" if data["collapsed"] else "▾"
        ctk.CTkLabel(header, text=f"{arrow}  {data['title']}", anchor="w", height=30,
                     font=ctk.CTkFont(size=14, weight="bold")).pack(side="left", padx=10)
        ctk.CTkLabel(header, text=data["summary"], anchor="e", height=30, text_color=GREY_TEXT,
                     font=ctk.CTkFont(size=13)).pack(side="right", padx=12)
        self.bind_all_children(header, "<Button-1>", lambda event: data["toggle"]())
        header.configure(cursor="hand2")
        return header

    def make_row(self, data, color):
        """Eine Zeile: Prio-Kästchen | Name (+ Geschenk, Notiz, Spar-Balken) | Preis | Status."""
        row = ctk.CTkFrame(self.body, fg_color=color, corner_radius=6)
        row.pack(fill="x", pady=1)
        row.base_color = color
        self.setup_columns(row)
        text_color = BOUGHT_TEXT if data["bought"] else TEXT
        compact = self.compact   # kompakt: weniger Rand, Notiz und Balken in derselben Zeile

        ctk.CTkLabel(row, text=str(data["priority"]), width=30, height=26, corner_radius=6,
                     fg_color=BADGE, text_color=text_color,
                     font=ctk.CTkFont(size=13, weight="bold")).grid(row=0, column=0, pady=4 if compact else 8)

        # Mittlere Spalte: mehrere Dinge untereinander
        middle = ctk.CTkFrame(row, fg_color="transparent")
        middle.grid(row=0, column=1, sticky="w", padx=8, pady=3 if compact else 6)
        top = ctk.CTkFrame(middle, fg_color="transparent")
        top.pack(anchor="w")
        ctk.CTkLabel(top, text=data["name"], text_color=text_color, height=22,
                     font=ctk.CTkFont(size=15)).pack(side="left")
        if data["category"]:   # Kategorie als graues Kästchen neben dem Namen
            ctk.CTkLabel(top, text=f" {data['category']} ", fg_color=BADGE, text_color=TEXT, corner_radius=8,
                         height=22, font=ctk.CTkFont(size=12)).pack(side="left", padx=(8, 0))
        if data["gift"]:
            ctk.CTkLabel(top, text=" " + shorten(data["gift"], 16 if self.tight else 24), image=self.gift_icon, compound="left",
                         fg_color=GIFT_BG, text_color=BLUE_TEXT, corner_radius=8, height=22,
                         font=ctk.CTkFont(size=13)).pack(side="left", padx=(8, 0))
        link = None
        if data["link"]:
            link = ctk.CTkLabel(top, text=" Produkt", image=self.link_icon, compound="left", text_color=LINK,
                                height=22, cursor="hand2", font=ctk.CTkFont(size=13, underline=True))
            link.pack(side="left", padx=(8, 0))
        line = None   # kompakt: Notiz und Balken teilen sich eine Zeile
        if data["note"]:
            if compact and data["bars"] and len(data["note"]) <= 16:   # kurze Notiz: passt daneben
                line = ctk.CTkFrame(middle, fg_color="transparent")
                line.pack(anchor="w", pady=(2, 0))
                ctk.CTkLabel(line, text=data["note"], text_color=GREY_TEXT, height=18,
                             font=ctk.CTkFont(size=13)).pack(side="left", padx=(0, 12))
            else:
                ctk.CTkLabel(middle, text=data["note"], text_color=GREY_TEXT, height=18,
                             font=ctk.CTkFont(size=13)).pack(anchor="w")
        if data["bars"]:   # ein Balken: blau = bezahlt, grün = zurückgelegt
            paid, saved, text = data["bars"]
            bar_row = line
            if bar_row is None:
                bar_row = ctk.CTkFrame(middle, fg_color="transparent")
                bar_row.pack(anchor="w", pady=(2 if compact else 4, 0))
            track = ctk.CTkFrame(bar_row, width=110 if compact else 160, height=8, corner_radius=4,
                                 fg_color=BAR_TRACK)
            track.pack(side="left")
            track.pack_propagate(False)
            if paid > 0:
                ctk.CTkFrame(track, height=8, corner_radius=4, fg_color=PAID_BAR).place(
                    relx=0, rely=0, relwidth=paid, relheight=1)
            if saved > 0:
                ctk.CTkFrame(track, height=8, corner_radius=4, fg_color=GREEN).place(
                    relx=paid, rely=0, relwidth=saved, relheight=1)
            ctk.CTkLabel(bar_row, text=text, text_color=GREY_TEXT, height=16, anchor="w",
                         font=ctk.CTkFont(size=12)).pack(side="left", padx=(8, 0))

        background, color = STATUS_COLORS[data["status_kind"]]
        if self.tight:   # eng: Preis oben, Status-Pille darunter – beides in der rechten Spalte
            right = ctk.CTkFrame(row, fg_color="transparent")
            right.grid(row=0, column=2, sticky="e", padx=(4, 10), pady=4)
            ctk.CTkLabel(right, text=data["price"], text_color=text_color, anchor="e", height=22,
                         font=ctk.CTkFont(size=15)).pack(anchor="e")
            ctk.CTkLabel(right, text=f"  {data['status']}  ", fg_color=background, text_color=color,
                         corner_radius=10, height=22, font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="e")
        else:
            ctk.CTkLabel(row, text=data["price"], text_color=text_color, anchor="e",
                         font=ctk.CTkFont(size=15)).grid(row=0, column=2, sticky="e", padx=4)
            # Status als "Pille" mit Hintergrund, Symbol und Wort – nicht nur farbige Schrift
            ctk.CTkLabel(row, text=f"  {data['status']}  ", fg_color=background, text_color=color,
                         corner_radius=10, height=26, font=ctk.CTkFont(size=14, weight="bold")).grid(
                row=0, column=3, sticky="e", padx=(4, 10))

        # Klick irgendwo in der Zeile = auswählen, Doppelklick = bearbeiten
        self.bind_all_children(row, "<Button-1>", lambda event, iid=data["iid"]: self.selection_set(iid))
        self.bind_all_children(row, "<Double-Button-1>", lambda event, iid=data["iid"]: self.double(iid))
        self.bind_all_children(row, "<Button-3>", lambda event, iid=data["iid"]: self.right_click(iid, event))
        if link is not None:   # Klick auf "Produkt" öffnet zusätzlich den Link im Browser
            self.bind_all_children(link, "<Button-1>", lambda event, iid=data["iid"]: self.on_link(iid))
        return row

    def bind_all_children(self, widget, sequence, function):
        """Bindet ein Ereignis an das Widget und an alles darin (auch die inneren tk-Teile).

        tk.Misc.bind statt widget.bind: so wird jedes echte tk-Widget genau einmal gebunden,
        und ein Doppelklick löst die Funktion nicht doppelt aus.
        """
        tk.Misc.bind(widget, sequence, function, "+")
        tk.Misc.configure(widget, cursor="hand2")   # Hand-Zeiger: zeigt, dass man klicken kann
        # tk.Misc.winfo_children statt widget.winfo_children(): CTkFrame lässt bei winfo_children()
        # seine eigene Zeichenfläche (Canvas) weg – genau die ist aber der Hintergrund der Zeile.
        # Ohne sie würde ein Klick auf eine leere Stelle der Zeile nichts machen.
        for child in tk.Misc.winfo_children(widget):
            self.bind_all_children(child, sequence, function)

    def right_click(self, iid, event):
        """Rechtsklick: Zeile auswählen und das Menü öffnen."""
        self.selection_set(iid)
        if self.on_menu is not None:
            self.on_menu(event)

    def double(self, iid):
        self.selection_set(iid)
        self.on_double()

    # ---------- Auswahl (Namen wie bei ttk.Treeview) ----------

    def paint(self):
        """Ausgewählte Zeile blau, alle anderen in ihrer Zebra-Farbe."""
        for iid, row in self.rows.items():
            row.configure(fg_color=ROW_SELECTED if iid == self.selected else row.base_color)

    def selection(self):
        return (self.selected,) if self.selected else ()

    def selection_set(self, iid):
        self.selected = iid if iid in self.rows else None
        self.paint()
        self.on_select()

    def selection_remove(self, *args):
        self.selected = None
        self.paint()
        self.on_select()

    def get_children(self):
        return tuple(self.order)

    def exists(self, iid):
        return iid in self.rows

    def see(self, iid):
        """Scrollt so, dass die Zeile sichtbar ist."""
        if iid not in self.rows:
            return
        self.update_idletasks()
        canvas = self.body._parent_canvas  # die Leinwand, die CTkScrollableFrame zum Scrollen benutzt
        total = max(self.body.winfo_height(), 1)
        row = self.rows[iid]
        top, bottom = row.winfo_y() / total, (row.winfo_y() + row.winfo_height()) / total
        visible_top, visible_bottom = canvas.yview()
        if top < visible_top:
            canvas.yview_moveto(top)
        elif bottom > visible_bottom:
            canvas.yview_moveto(bottom - (visible_bottom - visible_top))
