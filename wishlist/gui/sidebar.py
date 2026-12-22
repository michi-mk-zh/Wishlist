"""Seitenleiste: Tabs "Wunsch" und "Geld" (Formulare, wiederkehrende Einträge)."""

from datetime import date

import customtkinter as ctk

from ..logic import (
    add_category, add_item, add_recurring, add_saving, budget_status, delete_recurring, display_name,
    edit_recurring, EVERY, is_gift, parse_day, recurring_text, reserved_total, set_paused, subscription_costs,
    to_number,
)
from ..storage import save_settings
from .accounts import AccountPicker
from .dialogs import RecurringDialog
from .helpers import clear_entry, show_chf
from .theme import (
    BLUE_TEXT, GIFT_PANEL, GREEN, GREY_TEXT, HOVER, LINK, NEUTRAL, NEUTRAL_HOVER, ORANGE, PANEL, PANEL_BORDER,
    RED, RED_TEXT, ROW_ODD, TEXT,
)
from .widgets import make_icon


REPEAT = {"Einmal": None, "Jede Woche": "week", "Jeden Monat": "month"}


class SidebarMixin:
    """Seitenleiste: Tabs "Wunsch" und "Geld" (Formulare, wiederkehrende Einträge).

    Teil von WishlistApp (siehe app.py) – darum ist self hier das Hauptfenster.
    """

    def build_sidebar(self, parent):
        """Rechte Seite: drei Tabs (Wunsch, Geld, Verliehen) – oder die Details des ausgewählten Wunsches.

        "Kategorien und Budgets" ist ein eigenes Fenster (Menü ⚙ Einstellungen).
        """
        self.tabs = ctk.CTkTabview(parent, width=360, fg_color=PANEL, border_width=1, border_color=PANEL_BORDER)
        self.tabs.pack(fill="y", expand=True)
        add_tab = self.tabs.add("Wunsch")
        money_tab = self.tabs.add("Geld")
        loans_tab = self.tabs.add("Verliehen")

        # Kategorien-Fenster: einmal bauen und nur verstecken/zeigen (die Felder bleiben so erhalten)
        self.categories_window = ctk.CTkToplevel(self)
        self.categories_window.withdraw()
        self.categories_window.title("Kategorien und Budgets")
        self.categories_window.geometry("400x640")
        self.categories_window.transient(self)
        self.categories_window.protocol("WM_DELETE_WINDOW", self.categories_window.withdraw)
        self.categories_window.bind("<Escape>", lambda event: self.categories_window.withdraw())
        budget_tab = ctk.CTkFrame(self.categories_window, fg_color=PANEL)
        budget_tab.pack(fill="both", expand=True)

        # --- Tab 1: Wunsch hinzufügen (scrollbar, falls das Fenster niedrig ist) ---
        # feste Farbe statt "transparent", sonst haben die Beschriftungen im hellen Modus schwarze Kästen
        # Der Knopf "Hinzufügen" steht unten fest (nicht im Scrollbereich) – so ist er immer zu sehen
        add_bar = ctk.CTkFrame(add_tab, fg_color=PANEL)
        add_bar.pack(side="bottom", fill="x")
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

        ctk.CTkFrame(form, height=6, fg_color="transparent").pack()   # etwas Luft unten im Formular
        ctk.CTkButton(add_bar, text="Hinzufügen", command=self.on_add_item, height=40,
                      image=make_icon("plus"), compound="left").pack(fill="x", padx=10, pady=(8, 2))
        ctk.CTkLabel(add_bar, text="Tipp: Enter drücken geht auch", text_color=GREY_TEXT,
                     font=ctk.CTkFont(size=13)).pack(pady=(0, 4))

        # Enter in einem dieser Felder = Wunsch hinzufügen
        for entry in (self.name_entry, self.price_entry, self.note_entry, self.link_entry,
                      self.for_entry, self.due_entry):
            entry.bind("<Return>", lambda event: self.on_add_item())

        # --- Tab 2: Geld erfassen (auch scrollbar) ---
        money_bar = ctk.CTkFrame(money_tab, fg_color=PANEL)   # "Eintragen" steht unten fest
        money_bar.pack(side="bottom", fill="x")
        money = ctk.CTkScrollableFrame(money_tab, fg_color=PANEL)
        money.pack(fill="both", expand=True)
        self.money_type = ctk.CTkSegmentedButton(money, values=["Einnahme", "Ausgabe"], command=self.on_money_type)
        self.money_type.set("Einnahme")
        self.money_type.pack(fill="x", padx=10, pady=(10, 0))
        # Konto wählen – nur sichtbar, wenn es mehrere Konten gibt
        self.money_account = AccountPicker(money, "Konto", dict(fill="x", padx=10, pady=(8, 0),
                                                               after=self.money_type))
        self.account_pickers.append(self.money_account)

        # Kategorie: CTkComboBox = Liste zum Auswählen, man darf aber auch eine neue eintippen
        self.category_label = ctk.CTkLabel(money, text="Kategorie (optional)", text_color=GREY_TEXT)
        self.category_label.pack(anchor="w", padx=10, pady=(8, 2))
        self.category_combo = ctk.CTkComboBox(money, values=self.categories, height=36)
        self.category_combo.set("")
        self.category_combo.pack(fill="x", padx=10)
        ctk.CTkButton(money, text="Eigene Kategorien anlegen →", height=24, fg_color="transparent",
                      text_color=LINK, hover_color=HOVER, anchor="w", font=ctk.CTkFont(size=13, underline=True),
                      command=self.show_categories).pack(anchor="w", padx=6)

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

        ctk.CTkButton(money_bar, text="Eintragen", command=self.on_add_money, height=40,
                      image=make_icon("plus"), compound="left").pack(fill="x", padx=10, pady=(8, 6))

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
        self.money_error_label.configure(text=("⚠ " + message) if message else "", text_color=RED_TEXT)
        if message:
            self.money_error_label.pack(fill="x", padx=12, pady=(4, 0), before=self.money_end)
        else:
            self.money_error_label.pack_forget()

    def money_hint(self, message):
        """Grauer Hinweis im grünen Kasten (an derselben Stelle wie Fehler, aber nicht rot)."""
        self.money_error_label.configure(text=message, text_color=GREY_TEXT)
        if message:
            self.money_error_label.pack(fill="x", padx=12, pady=(4, 0), before=self.money_end)
        else:
            self.money_error_label.pack_forget()

    def money_error_shown(self):
        """True, wenn gerade ein (roter) Fehler im grünen Kasten steht."""
        return self.money_error_label.cget("text").startswith("⚠")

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
            box = ctk.CTkFrame(self.recurring_box, fg_color=ROW_ODD)
            box.pack(fill="x", pady=3)
            row = ctk.CTkFrame(box, fg_color="transparent")
            row.pack(fill="x", padx=10, pady=(6, 0))
            if entry.paused:
                text, color = f"‖ {show_chf(entry.amount)}", GREY_TEXT   # pausiert: grau
            elif entry.amount > 0:
                text, color = f"↑ +{show_chf(entry.amount)}", GREEN
            else:
                text, color = f"↓ {show_chf(entry.amount)}", ORANGE
            ctk.CTkLabel(row, text=text, text_color=color,
                         font=ctk.CTkFont(weight="bold")).pack(side="left", padx=(0, 8))
            text = recurring_text(entry) + (f" · {self.name_of(entry.account)}" if self.multi() else "")
            ctk.CTkLabel(row, text=text, font=ctk.CTkFont(size=13), wraplength=220,
                         text_color=GREY_TEXT if entry.paused else TEXT,
                         justify="left", anchor="w").pack(side="left", fill="x", expand=True)
            # Beschriftete Knöpfe statt Symbolen: man sieht sofort, was passiert
            buttons = ctk.CTkFrame(box, fg_color="transparent")
            buttons.pack(fill="x", padx=10, pady=(4, 8))
            small = dict(height=30, width=90, text_color=TEXT, fg_color=NEUTRAL, hover_color=NEUTRAL_HOVER,
                         font=ctk.CTkFont(size=13))
            ctk.CTkButton(buttons, text="Ändern …", command=lambda e=entry: RecurringDialog(self, e),
                          **small).pack(side="left")
            ctk.CTkButton(buttons, text="Weiter" if entry.paused else "Pausieren",
                          command=lambda e=entry: self.on_pause_recurring(e), **small).pack(side="left", padx=6)
            ctk.CTkButton(buttons, text="Stoppen", command=lambda e=entry: self.on_delete_recurring(e),
                          **small).pack(side="left")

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
            account = self.money_account.get()
            add_saving(self.savings, amount, self.source_entry.get(), self.money_note_entry.get(),
                       reserved=reserved_total(self.items, account), category=category, day=day, account=account)
            if every:
                add_recurring(self.recurring, amount, self.source_entry.get(), every, self.money_note_entry.get(),
                              start=day, category=category, account=account)
        except ValueError as error:
            message = str(error)
            if self.multi() and message.startswith("So viel Geld"):
                message += f" (auf {self.money_account.menu.get()})"
            self.show_error_at(message, fields)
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
        if self.multi():
            message += f" auf {self.name_of(account)}"
        if day != date.today():
            message += f" (am {day.strftime('%d.%m.%Y')})"
        if every:
            message += f" · ab jetzt {EVERY[every]}"
        self.remember_category(category)
        if category:
            message += f" ({category})" + self.budget_warning(category)
        self.done(before, message)

    def on_delete_recurring(self, entry):
        """Stoppen = ganz entfernen. Was schon im Kassenbuch steht, bleibt."""
        before = self.snapshot()
        delete_recurring(self.recurring, entry.id)
        self.done(before, f"{entry.source} gestoppt – wird nicht mehr eingetragen")

    def on_pause_recurring(self, entry):
        """Pausieren oder weitermachen (beim Weitermachen wird nichts nachgetragen)."""
        before = self.snapshot()
        entry = set_paused(self.recurring, entry.id, not entry.paused)
        if entry.paused:
            self.done(before, f"{entry.source} pausiert")
        else:
            self.done(before, f"{entry.source} läuft wieder · nächste: {entry.next.strftime('%d.%m.%Y')}")

    def save_recurring_edit(self, entry_id, amount, source, every, next_day, note, category, account=None):
        """Wird vom Fenster "Wiederkehrend ändern" aufgerufen. Fehler gehen als ValueError zurück."""
        before = self.snapshot()
        entry = edit_recurring(self.recurring, entry_id, amount, source, every, next_day, note, category,
                               account=account)
        self.done(before, f"{entry.source} geändert · ab {entry.next.strftime('%d.%m.%Y')}: "
                          f"{show_chf(entry.amount)} CHF {EVERY[entry.every]}")
