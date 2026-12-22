"""Wunschliste in der Mitte und das Feld "Geld zurücklegen" darunter."""

import webbrowser
import tkinter as tk

import customtkinter as ctk

from ..logic import (
    available_for, bought_text, delete_item, edit_item, finish_item, free_money, gift_text, is_gift,
    item_status, mark_bought, pay_part, release, reserve, search_items, sort_items, unmark_bought,
    active_accounts, delete_forever, needs_transfer, restore_item,
)
from .accounts import AccountPicker
from .dialogs import BuyDialog, DeleteDialog, EditDialog, TrashDialog
from .helpers import clear_entry, HIDDEN, set_enabled, show_chf
from .itemlist import ItemList
from .theme import (
    BLUE, BLUE_TEXT, BORDER, DUE_BG, DUE_BORDER, GREY_TEXT, HOVER, LINK, now, OK_BG, OK_BORDER, OK_BUTTON,
    OK_BUTTON_HOVER, ORANGE, PANEL, QUICK, QUICK_HOVER, RED_BORDER, RED_HOVER, RED_TEXT, TEXT,
)
from .widgets import make_icon


class WishesMixin:
    """Wunschliste in der Mitte und das Feld "Geld zurücklegen" darunter.

    Teil von WishlistApp (siehe app.py) – darum ist self hier das Hauptfenster.
    """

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
        self.trash_button = ctk.CTkButton(self.actions, text="Papierkorb", command=lambda: TrashDialog(self),
                                          height=40, fg_color="transparent", border_width=1, border_color=BORDER,
                                          text_color=TEXT, hover_color=HOVER)
        self.trash_button.pack(side="right")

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
        # Konto für Zurücklegen und Bezahlen – nur sichtbar, wenn es mehrere Konten gibt
        self.wish_account = AccountPicker(self.money_box, "Konto", dict(fill="x", padx=12, pady=(6, 0), after=top),
                                          inline=True, command=lambda: self.update_money_box(self.selected_item()))
        self.account_pickers.append(self.wish_account)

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
        self.release_all_button = ctk.CTkButton(row, text="Alles freigeben", height=32, width=110,
                                                command=lambda: self.on_release(everything=True),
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
        self.active_ids = [account.id for account in active_accounts(self.accounts)]
        self.trash_button.configure(text=f"Papierkorb ({len(self.trash)})" if self.trash else "Papierkorb")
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
            # Kaufen geht immer: im Fenster gibt man den echten Preis ein (kann tiefer sein als der Listenpreis)
            can_buy = item is not None
            self.buy_button.configure(text="Als gekauft markieren",
                                      image=self.icon_check if can_buy else self.icon_check_off)
            set_enabled(self.buy_button, can_buy)

        if too_expensive:
            self.selection_hint.configure(
                text=f"⚠ Ausgewählt: {item.name}  ·  Zum Listenpreis fehlen noch {show_chf(item.remaining() - money)} CHF")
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
            if item.reserves:                 # Konto mit dem meisten Zurückgelegten vorschlagen
                self.wish_account.set_id(max(item.reserves, key=item.reserves.get))

        many = self.multi()
        account = self.wish_account.get()
        free = free_money(self.items, self.savings, account)
        still_needed = round(item.remaining() - item.reserved, 2)
        self.money_title.configure(text=f"Geld für {item.name}")
        info = f"zurückgelegt: {show_chf(item.reserved)}"
        if many and item.reserves:   # z.B. "(Kasse 2'000.00 · Sparkonto 2'000.00)"
            info += " (" + " · ".join(f"{self.name_of(number)} {show_chf(amount)}"
                                      for number, amount in item.reserves.items()) + ")"
        if item.paid > 0:
            info += f" · bezahlt: {show_chf(item.paid)}"
        self.money_info.configure(text=info + (f" · frei auf {self.name_of(account)}: " if many else " · frei: ")
                                  + show_chf(free))
        # Hinweis, wenn man von einem Konto bezahlt, auf dem nichts zurückgelegt ist
        if many and item.reserved > 0 and not item.reserved_on(account) and not self.money_error_shown():
            where = ", ".join(self.name_of(number) for number in item.reserves)
            self.money_hint(f"Hinweis: Das Zurückgelegte liegt auf {where}. „Teil bezahlen“ von "
                            f"{self.name_of(account)} nimmt nur freies Geld von dort.")
        elif not self.money_error_shown():
            self.money_hint("")
        for amount, button in self.quick_buttons:
            ok = amount <= free + 0.001 and amount <= still_needed + 0.001
            set_enabled(button, ok)
        # "Alles freigeben": bei mehreren Konten, wenn auf mehr als einem Konto etwas liegt
        if many and len(item.reserves) > 1:
            self.release_all_button.pack(side="left", padx=(6, 0))
        else:
            self.release_all_button.pack_forget()
        # Freigeben: bei mehreren Konten nur das gewählte Konto, sonst alles
        if many and item.reserved_on(account) > 0:
            self.release_button.configure(text="Freigeben", width=90)   # gilt für das Konto oben
            self.release_button.pack(side="left", padx=(6, 0))
        elif not many and item.reserved > 0:
            self.release_button.configure(text="Freigeben")
            self.release_button.pack(side="left", padx=(6, 0))
        else:
            self.release_button.pack_forget()

        if item.paid > 0:
            self.finish_button.pack(side="left", padx=(6, 0))
        else:
            self.finish_button.pack_forget()

        if not self.money_box.winfo_ismapped():
            self.money_box.pack(fill="x", padx=16, pady=(10, 14), after=self.actions)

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
        if mark_bought(self.items, self.savings, item_id, real_price, account):
            item = self.find_item(item_id)
            where = f" von {self.name_of(account)}" if self.multi() else ""
            self.done(before, f"{item.name} gekauft (−{show_chf(item.price)} CHF{where})")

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
        """Das zurückgelegte Geld wieder freigeben (bei mehreren Konten: nur vom gewählten Konto)."""
        item = self.selected_item()
        if item is None:
            return
        before = self.snapshot()
        amount = release(self.items, item.id,
                         self.wish_account.get() if self.multi() and not everything else None)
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
