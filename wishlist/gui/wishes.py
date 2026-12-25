"""Wunschliste in der Mitte und das Feld "Geld zurücklegen" darunter."""

import webbrowser
import tkinter as tk

import customtkinter as ctk

from ..storage import save_settings
from ..logic import (
    available_for, bought_text, delete_item, edit_item, finish_item, free_money, gift_text, is_gift,
    item_status, mark_bought, pay_part, release, release_part, reserve, search_items, sort_items, unmark_bought,
    active_accounts, delete_forever, needs_transfer, restore_item,
    group_items,
)
from .accounts import AccountPicker
from .dialogs import BuyDialog, DeleteDialog, EditDialog
from .helpers import clear_entry, HIDDEN, plural, set_enabled, show_chf
from .itemlist import ItemList
from .theme import (
    BLUE, BLUE_TEXT, BORDER, CARD, GREEN, GREY_TEXT, HOVER, LINK, now, OK_BUTTON, OK_BUTTON_HOVER, PANEL,
    PANEL_BORDER, QUICK, QUICK_HOVER, RED_BORDER, RED_HOVER, RED_TEXT, TEXT,
)
from .widgets import make_icon, Tooltip


class WishesMixin:
    """Wunschliste in der Mitte und das Feld "Geld zurücklegen" darunter.

    Teil von WishlistApp (siehe app.py) – darum ist self hier das Hauptfenster.
    """

    def build_list(self, parent):
        """Kopfzeile, bald fällige Geschenke, Liste, Buttons und der Kasten fürs Zurücklegen/Bezahlen."""
        # Kopfzeile als Raster: normal eine Zeile, bei schmalem Fenster zwei (siehe layout.py)
        header = ctk.CTkFrame(parent, fg_color="transparent")
        header.pack(fill="x", padx=16, pady=(12, 6))
        self.list_header = header
        header.grid_columnconfigure(0, weight=1)   # Spalte 0 nimmt den Rest -> alles andere steht rechts
        self.list_title = ctk.CTkLabel(header, text="Meine Wünsche", font=ctk.CTkFont(size=17, weight="bold"))
        self.filter_switch = ctk.CTkSegmentedButton(
            header, values=["Offen", "Geschenke", "Gekauft", "Alle"], command=self.on_filter
        )
        self.filter_switch.set(self.filter)

        # "Gruppiert": Wünsche nach Kategorie, mit Überschrift und Summe (Wahl wird gespeichert)
        self.group_switch = ctk.CTkSwitch(header, text="Gruppiert", command=self.on_group, switch_width=36)
        if self.settings.get("grouped"):
            self.group_switch.select()

        # Suchfeld: bei jedem Tastendruck wird die Liste neu gefiltert
        self.search_entry = ctk.CTkEntry(header, placeholder_text="Suchen …", width=160)
        self.search_entry.bind("<KeyRelease>", lambda event: self.on_search())
        self.build_new_buttons(header)   # "+ Wunsch" / "+ Geld" – nur bei schmalem Fenster sichtbar
        self.header_mode = None
        self.arrange_list_header()
        header.bind("<Configure>", lambda event: self.after_idle(self.arrange_list_header))

        # Unten: kurzer Hinweis zur Auswahl. ZUERST unten festmachen (side="bottom"), damit er Platz hat.
        self.bottom = ctk.CTkFrame(parent, fg_color="transparent")
        self.bottom.pack(side="bottom", fill="x", padx=2, pady=(0, 2))   # Rand des Rahmens frei lassen
        self.selection_hint = ctk.CTkLabel(self.bottom, text_color=GREY_TEXT, anchor="w")
        self.selection_hint.pack(fill="x", padx=16, pady=(6, 10))

        # Die Liste selbst – sie hat jetzt die ganze Höhe (die Details stehen rechts)
        self.list_box = ctk.CTkFrame(parent, fg_color="transparent")
        self.list_box.pack(fill="both", expand=True, padx=16)
        self.table = ItemList(self.list_box, on_sort=self.on_sort, on_select=self.update_buttons,
                              on_double=self.on_edit, on_link=self.open_link, on_menu=self.show_item_menu,
                              gift_icon=make_icon("gift", color=BLUE_TEXT, size=14),
                              link_icon=make_icon("link", color=LINK, size=12))
        self.table.pack(fill="both", expand=True)

        self.build_detail_panel(self.side_box)

    def build_detail_panel(self, parent):
        """Rechte Seite, wenn ein Wunsch ausgewählt ist: alles zu diesem Wunsch an einem Ort.

        Oben Name und Zahlen, dann Konto, Zurücklegen, Teil bezahlen und unten Kaufen / Bearbeiten / Löschen.
        Ist nichts ausgewählt, stehen dort wieder die Tabs zum Erfassen (siehe update_money_box).
        """
        self.detail_panel = ctk.CTkFrame(parent, width=360, fg_color=PANEL, border_width=1,
                                         border_color=PANEL_BORDER)
        body = self.detail_body = ctk.CTkScrollableFrame(self.detail_panel, width=330, fg_color=PANEL)
        body.pack(fill="both", expand=True, padx=2, pady=2)

        # Kopf: Name, Kategorie/Geschenk, × zum Schliessen
        head = ctk.CTkFrame(body, fg_color="transparent")
        head.pack(fill="x", padx=8, pady=(8, 0))
        ctk.CTkButton(head, text="×", width=36, height=36, fg_color="transparent", border_width=1,
                      border_color=BORDER, text_color=GREY_TEXT, hover_color=HOVER,
                      command=self.table.selection_remove).pack(side="right", anchor="n")
        Tooltip(head.winfo_children()[0], "Schliessen (Esc) – zurück zu „Wunsch / Geld / Verliehen“")
        ctk.CTkLabel(head, text="Details", text_color=GREY_TEXT, anchor="w",
                     font=ctk.CTkFont(size=12)).pack(fill="x")
        self.detail_name = ctk.CTkLabel(head, text="", anchor="w", justify="left", wraplength=270,
                                        font=ctk.CTkFont(size=19, weight="bold"))
        self.detail_name.pack(fill="x")
        self.detail_meta = ctk.CTkLabel(head, text="", anchor="w", justify="left", wraplength=270,
                                        text_color=GREY_TEXT, font=ctk.CTkFont(size=13))
        self.detail_meta.pack(fill="x")

        # Zahlen in einer Karte
        card = ctk.CTkFrame(body, fg_color=CARD, corner_radius=8)
        card.pack(fill="x", padx=8, pady=(10, 0))
        self.detail_values = {}
        for key, label in (("price", "Preis"), ("paid", "Bezahlt"), ("reserved", "Zurückgelegt")):
            line = ctk.CTkFrame(card, fg_color="transparent")
            line.pack(fill="x", padx=12, pady=(6 if key == "price" else 0, 0))
            ctk.CTkLabel(line, text=label, height=24).pack(side="left")
            value = ctk.CTkLabel(line, text="", height=24, text_color=GREEN if key == "reserved" else TEXT,
                                 font=ctk.CTkFont(weight="bold" if key == "price" else "normal"))
            value.pack(side="right")
            self.detail_values[key] = value
        self.detail_parts = ctk.CTkFrame(card, fg_color="transparent")   # Zurückgelegtes pro Konto
        self.detail_parts.pack(fill="x", padx=12)
        ctk.CTkFrame(card, height=1, fg_color=BORDER).pack(fill="x", padx=12, pady=(6, 0))
        line = ctk.CTkFrame(card, fg_color="transparent")
        line.pack(fill="x", padx=12, pady=(2, 8))
        self.detail_needed_label = ctk.CTkLabel(line, text="Noch nötig", height=24)
        self.detail_needed_label.pack(side="left")
        self.detail_values["needed"] = ctk.CTkLabel(line, text="", height=24, font=ctk.CTkFont(weight="bold"))
        self.detail_values["needed"].pack(side="right")

        # Geld: Konto, Zurücklegen, Teil bezahlen (nur bei offenen Wünschen)
        self.money_box = ctk.CTkFrame(body, fg_color="transparent")
        self.money_box.pack(fill="x", padx=8)
        reserve_label = ctk.CTkLabel(self.money_box, text="Zurücklegen", text_color=GREY_TEXT, anchor="w")
        self.wish_account = AccountPicker(self.money_box, "Konto (für Zurücklegen und Bezahlen)",
                                          dict(fill="x", pady=(10, 0), before=reserve_label),
                                          command=lambda: self.update_money_box(self.selected_item()))
        self.account_pickers.append(self.wish_account)
        reserve_label.pack(fill="x", pady=(10, 2))
        row = ctk.CTkFrame(self.money_box, fg_color="transparent")
        row.pack(fill="x")
        self.quick_buttons = []
        for amount in (5, 10, 20):
            button = ctk.CTkButton(row, text=f"+{amount}", width=46, height=34, fg_color=QUICK, text_color=TEXT,
                                   hover_color=QUICK_HOVER, command=lambda a=amount: self.on_reserve(a))
            button.pack(side="left", padx=(0, 6))
            self.quick_buttons.append((amount, button))
        self.reserve_entry = ctk.CTkEntry(row, placeholder_text="CHF", height=34)
        self.reserve_entry.pack(side="left", fill="x", expand=True)
        self.reserve_entry.bind("<Return>", lambda event: self.on_reserve())
        row = ctk.CTkFrame(self.money_box, fg_color="transparent")
        row.pack(fill="x", pady=(6, 0))
        ctk.CTkButton(row, text="Zurücklegen", height=34, command=self.on_reserve,
                      image=make_icon("lock"), compound="left", fg_color=OK_BUTTON,
                      hover_color=OK_BUTTON_HOVER).pack(side="left", fill="x", expand=True)
        self.release_button = ctk.CTkButton(row, text="Freigeben", height=34, width=90, command=self.on_release,
                                            fg_color="transparent", border_width=1, border_color=BORDER,
                                            text_color=TEXT, hover_color=HOVER)
        Tooltip(self.release_button, "Betrag im Feld oben = nur so viel freigeben (z.B. 200).\n"
                                     "Feld leer = alles freigeben (bei mehreren Konten: vom gewählten Konto).")
        self.release_all_button = ctk.CTkButton(row, text="Alles frei", height=34, width=80,
                                                command=lambda: self.on_release(everything=True),
                                                fg_color="transparent", border_width=1, border_color=BORDER,
                                                text_color=TEXT, hover_color=HOVER)

        ctk.CTkLabel(self.money_box, text="Teil bezahlen", text_color=GREY_TEXT, anchor="w").pack(
            fill="x", pady=(12, 2))
        self.pay_row = ctk.CTkFrame(self.money_box, fg_color="transparent")
        self.pay_row.pack(fill="x")
        self.pay_entry = ctk.CTkEntry(self.pay_row, placeholder_text="CHF", width=80, height=34)
        self.pay_entry.pack(side="left", padx=(0, 6))
        self.pay_note_entry = ctk.CTkEntry(self.pay_row, placeholder_text="Wofür? z.B. Anzahlung", height=34)
        self.pay_note_entry.pack(side="left", fill="x", expand=True)
        for entry in (self.pay_entry, self.pay_note_entry):
            entry.bind("<Return>", lambda event: self.on_pay())
        row = ctk.CTkFrame(self.money_box, fg_color="transparent")
        row.pack(fill="x", pady=(6, 0))
        ctk.CTkButton(row, text="Bezahlen", height=34, command=self.on_pay).pack(side="left", fill="x", expand=True)
        self.finish_button = ctk.CTkButton(row, text="Fertig – Rest frei", height=34, width=130,
                                           command=self.on_finish, fg_color="transparent", border_width=1,
                                           border_color=BORDER, text_color=TEXT, hover_color=HOVER)

        self.money_error_label = ctk.CTkLabel(self.money_box, text="", text_color=RED_TEXT,
                                              font=ctk.CTkFont(size=13), anchor="w", justify="left",
                                              wraplength=320)
        self.money_end = ctk.CTkFrame(self.money_box, fg_color="transparent", height=4)
        self.money_end.pack(fill="x")

        # Unten: Kaufen, Bearbeiten, Löschen
        ctk.CTkFrame(body, height=1, fg_color=BORDER).pack(fill="x", padx=8, pady=(14, 10))
        actions = ctk.CTkFrame(body, fg_color="transparent")
        actions.pack(fill="x", padx=8, pady=(0, 8))
        actions.grid_columnconfigure((0, 1, 2), weight=1, uniform="actions")
        self.buy_button = ctk.CTkButton(actions, text="Kaufen …", command=self.on_buy, height=40,
                                        image=self.icon_check, compound="left")
        self.buy_button.grid(row=0, column=0, sticky="ew", padx=(0, 4))
        ctk.CTkButton(actions, text="Bearbeiten", command=self.on_edit, height=40, fg_color="transparent",
                      border_width=1, border_color=BORDER, text_color=TEXT,
                      hover_color=HOVER).grid(row=0, column=1, sticky="ew", padx=4)
        self.delete_button = ctk.CTkButton(
            actions, text="Löschen", command=self.on_delete, height=40,
            fg_color="transparent", border_width=1, border_color=RED_BORDER,
            text_color=RED_TEXT, hover_color=RED_HOVER,
        )
        self.delete_button.grid(row=0, column=2, sticky="ew", padx=(4, 0))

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

    def on_group(self):
        self.settings["grouped"] = bool(self.group_switch.get())
        save_settings(self.settings_file, self.settings)
        self.update_table()

    def toggle_group(self, name):
        """Gruppe zu- oder aufklappen (wird gespeichert)."""
        collapsed = self.settings.setdefault("collapsed_groups", [])
        if name in collapsed:
            collapsed.remove(name)
        else:
            collapsed.append(name)
        save_settings(self.settings_file, self.settings)
        self.update_table()

    def update_table(self):
        """Baut die Liste neu auf."""
        self.table.set_sort(self.sort_key)
        self.active_ids = [account.id for account in active_accounts(self.accounts)]
        rows = []
        for item in self.visible_items():
            status = item_status(item, self.savings, self.items)
            if status == "✓ leistbar" and needs_transfer(item, self.items, self.savings, self.active_ids):
                status = "✓ umbuchen nötig"   # Geld reicht zusammen, aber kein Konto allein
            if HIDDEN["on"] and status.startswith("fehlt"):
                status = "fehlt ••••"
            if item.bought:
                kind, status = "bought", "✓ gekauft"
            elif status.startswith("✓"):
                kind = "ok"
            else:
                kind, status = "missing", "! " + status

            # EIN Balken unter dem Wunsch: blau = schon bezahlt, grün = zurückgelegt (vom ganzen Preis)
            bars = None
            if not item.bought and (item.paid > 0 or item.reserved > 0) and item.price > 0:
                paid = min(1.0, item.paid / item.price)
                saved = min(1.0 - paid, item.reserved / item.price)
                # kurz, damit es nicht abgeschnitten wird – die Aufteilung steht rechts in den Details
                bars = (paid, saved, f"{show_chf(item.paid + item.reserved)} von {show_chf(item.price)}")

            note = item.note
            if item.bought and bought_text(item):
                note = bought_text(item) + (f" · {item.note}" if item.note else "")

            rows.append({
                "category_group": item.category.strip() or "Ohne Kategorie",
                "iid": str(item.id),
                "priority": item.priority,
                "name": item.name,
                # in der Liste kurz (ohne Jahr), damit das Abzeichen nicht abgeschnitten wird – voll in den Details
                "gift": (f"{item.for_whom} · {item.due:%d.%m.}" if is_gift(item) and item.due
                         else item.for_whom if is_gift(item) else ""),
                "link": item.link,
                # Kategorie "Geschenke" + Geschenk-Abzeichen wäre doppelt -> nur das Abzeichen
                "category": "" if is_gift(item) and item.category.strip().lower() == "geschenke" else item.category,
                "note": note,
                "bars": bars,
                "price": ("ca. " if item.estimated else "") + show_chf(item.price),
                "status": status,
                "status_kind": kind,
                "bought": item.bought,
            })
        if self.settings.get("grouped") and rows:
            rows = self.grouped_rows(rows)
        self.table.set_rows(rows, self.empty_text())

    def grouped_rows(self, rows):
        """Überschriften einfügen: eine pro Kategorie, mit Summe. Zugeklappte Gruppen ohne ihre Zeilen."""
        visible = {str(item.id): item for item in self.visible_items()}
        collapsed = self.settings.get("collapsed_groups", [])
        result = []
        for name, members in group_items([visible[row["iid"]] for row in rows]):
            total = sum(item.remaining() if not item.bought else item.price for item in members)
            count = plural(len(members), "Wunsch", "Wünsche")
            money = "••••" if HIDDEN["on"] else show_chf(total)
            result.append({"group": True, "title": name, "summary": f"{money}   ({count})",
                           "collapsed": name in collapsed, "toggle": lambda n=name: self.toggle_group(n)})
            if name not in collapsed:
                ids = {str(item.id) for item in members}
                result += [row for row in rows if row["iid"] in ids]
        return result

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
        """Rechte Seite und Hinweis passend zur ausgewählten Zeile."""
        item = self.selected_item()
        money = available_for(item, self.items, self.savings) if item else 0
        if item is not None and not item.bought and item.remaining() > money:
            self.selection_hint.configure(
                text=f"⚠ Ausgewählt: {item.name}  ·  Zum Listenpreis fehlen noch "
                     f"{show_chf(item.remaining() - money)} CHF")
        elif item:
            self.selection_hint.configure(text=f"Ausgewählt: {item.name}  ·  Esc = Auswahl aufheben")
        else:
            self.selection_hint.configure(text="Wunsch anklicken → rechts stehen die Details  ·  "
                                               "Doppelklick = bearbeiten")
        self.update_money_box(item)

    def update_money_box(self, item):
        """Details rechts zeigen (wenn ein Wunsch ausgewählt ist), sonst die Tabs zum Erfassen."""
        if item is None:
            self.reserve_item_id = None
            self.detail_panel.pack_forget()
            if self.tabs.winfo_manager() != "pack":
                self.tabs.pack(fill="y", expand=True)
            if self.drawer_reason == "details":   # schmales Fenster: Schublade mit den Details zu
                self.close_drawer()
            return
        if self.drawer_reason != "details" or not self.drawer_open:
            self.open_drawer("details")
        if self.detail_panel.winfo_manager() != "pack":
            self.tabs.pack_forget()
            self.detail_panel.pack(fill="y", expand=True)

        if self.reserve_item_id != item.id:   # anderer Wunsch -> alter Fehler und alte Eingaben weg
            self.reserve_item_id = item.id
            self.detail_body._parent_canvas.yview_moveto(0)   # nach oben: Name und × sind zu sehen
            if not str(self.focus_get() or "").startswith(str(self.search_entry)):
                self.focus()                  # Cursor aus den Feldern nehmen -> Beispieltexte erscheinen
            self.money_error("")
            for entry in (self.reserve_entry, self.pay_entry, self.pay_note_entry):
                clear_entry(entry)
            if item.reserves:                 # Konto mit dem meisten Zurückgelegten vorschlagen
                self.wish_account.set_id(max(item.reserves, key=item.reserves.get))

        many = self.multi()
        # Kopf und Zahlen
        self.detail_name.configure(text=item.name)
        meta = [item.category] if item.category else []
        if is_gift(item):
            meta.append(gift_text(item))
        if item.estimated:
            meta.append("Preis geschätzt")
        if item.note:
            meta.append(item.note)
        if item.bought:
            meta.insert(0, bought_text(item) or "gekauft")
        self.detail_meta.configure(text="  ·  ".join(meta))
        self.detail_values["price"].configure(text=("ca. " if item.estimated else "") + show_chf(item.price) + " CHF")
        self.detail_values["paid"].configure(text=show_chf(item.paid))
        self.detail_values["reserved"].configure(text=show_chf(item.reserved))
        for child in self.detail_parts.winfo_children():
            child.destroy()
        if many:
            for number, amount in item.reserves.items():
                line = ctk.CTkFrame(self.detail_parts, fg_color="transparent")
                line.pack(fill="x")
                ctk.CTkLabel(line, text=f"   · {self.name_of(number)}", text_color=GREY_TEXT, height=20,
                             font=ctk.CTkFont(size=13)).pack(side="left")
                ctk.CTkLabel(line, text=show_chf(amount), text_color=GREY_TEXT, height=20,
                             font=ctk.CTkFont(size=13)).pack(side="right")
        needed = round(item.remaining() - item.reserved, 2)
        self.detail_values["needed"].configure(text="–" if item.bought else show_chf(max(0, needed)))

        # Kaufen / Rückgängig
        if item.bought:
            self.buy_button.configure(text="Rückgängig", image=self.icon_undo)
            self.money_box.pack_forget()
            return
        self.buy_button.configure(text="Kaufen …", image=self.icon_check)
        if self.money_box.winfo_manager() != "pack":
            self.money_box.pack(fill="x", padx=8, after=self.detail_parts.master)

        account = self.wish_account.get()
        free = free_money(self.items, self.savings, account)
        self.wish_account.menu.configure(values=list(self.wish_account.ids))
        # Hinweis, wenn man von einem Konto bezahlt, auf dem nichts zurückgelegt ist
        if many and item.reserved > 0 and not item.reserved_on(account) and not self.money_error_shown():
            where = ", ".join(self.name_of(number) for number in item.reserves)
            self.money_hint(f"Hinweis: Das Zurückgelegte liegt auf {where}. „Teil bezahlen“ von "
                            f"{self.name_of(account)} nimmt nur freies Geld von dort "
                            f"(frei: {show_chf(free)}).")
        elif not self.money_error_shown():
            self.money_hint(f"Frei auf {self.name_of(account)}: {show_chf(free)} CHF" if many
                            else f"Frei: {show_chf(free)} CHF")
        for amount, button in self.quick_buttons:
            set_enabled(button, amount <= free + 0.001 and amount <= needed + 0.001)
        # "Alles frei": bei mehreren Konten, wenn auf mehr als einem Konto etwas liegt
        if many and len(item.reserves) > 1:
            self.release_all_button.pack(side="left", padx=(6, 0))
        else:
            self.release_all_button.pack_forget()
        # Freigeben: bei mehreren Konten nur das gewählte Konto, sonst alles
        if (many and item.reserved_on(account) > 0) or (not many and item.reserved > 0):
            self.release_button.pack(side="left", padx=(6, 0), before=self.release_all_button
                                     if self.release_all_button.winfo_manager() else None)
        else:
            self.release_button.pack_forget()
        if item.paid > 0:
            self.finish_button.pack(side="left", padx=(6, 0))
        else:
            self.finish_button.pack_forget()

    def find_item(self, item_id):
        """Das Item mit dieser ID oder None."""
        for item in self.items:
            if item.id == item_id:
                return item
        return None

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
            menu.add_command(label="✓  Als gekauft markieren …", command=self.on_buy)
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
        BuyDialog(self, item)         # immer nach dem echten Preis fragen (und bei mehreren Konten nach dem Konto)

    def buy(self, item_id, real_price=None, account=None):
        """Kauft den Wunsch. Wirft ValueError, wenn das Geld nicht reicht oder der Preis falsch ist."""
        before = self.snapshot()
        account = account or self.default_account()
        reserved_before = self.find_item(item_id).reserved
        if mark_bought(self.items, self.savings, item_id, real_price, account):
            item = self.find_item(item_id)
            self.done(before, self.buy_message(item, reserved_before))

    def buy_message(self, item, reserved_before):
        """Genau sagen, was beim Kaufen passiert ist: von welchem Konto wie viel, und was wieder frei wurde.

        z.B. "Motorrad gekauft für 3'000.00 CHF · 2'000.00 von Kasse · 1'000.00 von Sparkonto · 200.00 wieder frei"
        """
        parts = [saving for saving in self.savings if saving.ref == f"buy:{item.id}"]
        text = f"{item.name} gekauft für {show_chf(item.price)} CHF"
        if self.multi():
            text += "".join(f" · {show_chf(-saving.amount)} von {self.name_of(saving.account)}" for saving in parts)
        from_reserve = min(reserved_before, sum(-saving.amount for saving in parts))
        if from_reserve > 0 and not self.multi():
            text += f" · davon {show_chf(from_reserve)} aus dem Zurückgelegten"
        freed = round(reserved_before - from_reserve, 2)
        if freed > 0.005:
            text += f" · {show_chf(freed)} wieder frei"
        return text

    def on_edit(self):
        """Öffnet ein kleines Fenster, um den ausgewählten Wunsch zu bearbeiten."""
        item = self.selected_item()
        if item is not None:
            EditDialog(self, item)

    def save_edit(self, item_id, name, price, priority, note, for_whom, estimated, due, link, category):
        """Wird vom Bearbeiten-Fenster aufgerufen. Wirft ValueError bei falscher Eingabe."""
        before = self.snapshot()
        old = dict(self.find_item(item_id).reserves)
        edit_item(self.items, item_id, name, price, priority, note, for_whom, estimated, due, link, category)
        self.remember_category(category.strip())
        # Wurde der Wunsch billiger, kann Zurückgelegtes frei geworden sein – das sagen wir
        new = self.find_item(item_id).reserves
        freed = {number: round(amount - new.get(number, 0), 2) for number, amount in old.items()
                 if amount - new.get(number, 0) > 0.004}
        message = "Änderungen gespeichert"
        if freed:
            parts = " · ".join(f"{show_chf(amount)}" + (f" ({self.name_of(number)})" if self.multi() else "")
                               for number, amount in freed.items())
            message += f" · wieder frei: {parts}"
        self.done(before, message)
        if self.table.exists(str(item_id)):
            self.table.selection_set(str(item_id))  # Zeile bleibt ausgewählt

    def on_delete(self):
        """Fragt zuerst nach (auch bei der Taste Entf) – der Wunsch kommt dann in den Papierkorb."""
        item = self.selected_item()
        if item is None:
            return
        DeleteDialog(self, item)

    def delete_wish(self, item_id):
        before = self.snapshot()
        item = self.find_item(item_id)
        delete_item(self.items, item_id, self.trash)
        self.done(before, f"{item.name} in den Papierkorb gelegt")

    def restore_wish(self, item_id):
        before = self.snapshot()
        item = restore_item(self.items, self.trash, item_id)
        self.done(before, f"{item.name} wiederhergestellt")

    def delete_wish_forever(self, item_id):
        before = self.snapshot()
        delete_forever(self.trash, item_id)
        self.done(before, "Endgültig gelöscht")

    def on_reserve(self, amount=None):
        """+5/+10/+20 oder den Betrag aus dem Feld für den ausgewählten Wunsch zurücklegen."""
        item = self.selected_item()
        if item is None or item.bought:
            return
        if amount is None:
            amount = self.reserve_entry.get()
        before = self.snapshot()
        try:
            total = reserve(self.items, self.savings, item.id, amount, self.wish_account.get())
        except ValueError as error:
            self.money_error(self.explain_account(str(error)), self.reserve_entry)
            return
        clear_entry(self.reserve_entry)
        self.money_error("")
        where = f" (davon {show_chf(item.reserved_on(self.wish_account.get()))} auf " \
                f"{self.name_of(self.wish_account.get())})" if self.multi() else ""
        self.done(before, f"Zurückgelegt für {item.name}: jetzt {show_chf(total)} CHF{where}")
        self.table.selection_set(str(item.id))

    def explain_account(self, message):
        """Bei mehreren Konten sagen, auf welchem Konto zu wenig frei ist – und was man tun kann."""
        if self.multi() and message.startswith(("So viel Geld", "Betrag: So viel Geld", "Dafür reicht")):
            message = message.rstrip(".") + f" (auf {self.name_of(self.wish_account.get())}). " \
                      "Wähle ein anderes Konto oder buche unter „Konten“ um."
        return message

    def on_release(self, everything=False):
        """Zurückgelegtes Geld wieder freigeben (bei mehreren Konten: vom gewählten Konto).

        Steht ein Betrag im Feld, wird nur so viel freigegeben (z.B. 200 von 500) – sonst alles.
        """
        item = self.selected_item()
        if item is None:
            return
        before = self.snapshot()
        account = self.wish_account.get() if self.multi() and not everything else None
        typed = self.reserve_entry.get().strip()
        if typed and not everything:
            try:
                amount = release_part(self.items, item.id, typed, account)
            except ValueError as error:
                self.money_error(str(error), self.reserve_entry)
                return
            clear_entry(self.reserve_entry)
            self.money_error("")
        else:
            amount = release(self.items, item.id, account)
        rest = f" · noch zurückgelegt: {show_chf(item.reserved)}" if item.reserved > 0 else ""
        self.done(before, f"{show_chf(amount)} CHF von {item.name} wieder frei{rest}")
        self.table.selection_set(str(item.id))

    def on_pay(self):
        """Einen Teil bezahlen (z.B. Anzahlung oder Fahrlektion) – zuerst aus dem Zurückgelegten."""
        item = self.selected_item()
        if item is None or item.bought:
            return
        before = self.snapshot()
        note = self.pay_note_entry.get()
        try:
            pay_part(self.items, self.savings, item.id, self.pay_entry.get(), note, self.wish_account.get())
        except ValueError as error:
            self.money_error(self.explain_account(str(error)), self.pay_entry)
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
