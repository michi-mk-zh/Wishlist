"""Die kleinen Fenster: Kaufen, Backups, Kassenbuch-Eintrag und Wunsch bearbeiten."""

from datetime import date

import customtkinter as ctk

from ..logic import (
    TRASH_DAYS, active_accounts, category_of, free_money, is_linked, price_text, source_label, to_number,
)
from ..storage import backup_time, list_backups, make_backup, restore_backup
from .helpers import open_folder, plural, set_enabled, show_chf
from .theme import (
    BORDER, CARD, GREY_TEXT, HOVER, NEUTRAL, NEUTRAL_HOVER, RED_BORDER, RED_HOVER, RED_TEXT, TEXT,
)
from .widgets import make_icon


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
    """Fenster beim Kaufen: Was hat es wirklich gekostet? Bei mehreren Konten: von welchem Konto zuerst?

    Der echte Preis ist schon mit dem Listenpreis ausgefüllt – kostet es gleich viel, einfach Enter drücken.
    Das Zurückgelegte wird mitbenutzt: zuerst das vom gewählten Konto, dann das von den anderen Konten,
    und was dann noch fehlt, kommt vom gewählten Konto.
    """

    def __init__(self, app, item):
        many = app.multi()
        accounts = active_accounts(app.accounts)
        height = 330 + (50 if item.paid > 0 else 0) + (70 + 40 * len(accounts) if many else 0)
        super().__init__(app, "Kaufen", f"470x{height}")
        self.item_id = item.id

        self.info(f"Wie viel hat {item.name} wirklich gekostet?", bold=True)
        lines = [f"Preis in der Liste: {price_text(item)} CHF"]
        if item.paid > 0:
            lines.append(f"Schon in Teilen bezahlt: {show_chf(item.paid)} CHF (wird abgezogen)")
        if item.reserved > 0:
            parts = " · ".join(f"{app.name_of(number)} {show_chf(amount)}" for number, amount in item.reserves.items())
            lines.append(f"Zurückgelegt: {parts if many else show_chf(item.reserved)} CHF")
        lines.append("Der echte Preis kommt ins Kassenbuch. Ist er tiefer, wird der Rest wieder frei.")
        self.info("\n".join(lines))

        self.price_entry = app.make_field(self, "Echter Preis (CHF)", "")
        self.price_entry.insert(0, f"{item.price:.2f}")
        self.price_entry.bind("<Return>", lambda event: self.on_save())
        self.after(200, lambda: (self.price_entry.focus(), self.price_entry.select_range(0, "end")))

        # Konto: von welchem zuerst bezahlt wird (sein Zurückgelegtes zuerst, und ein Rest von dort)
        start = next((number for number in item.reserves if number in [a.id for a in accounts]), accounts[0].id)
        self.account = ctk.IntVar(value=start)
        if many:
            self.info("Zuerst bezahlen von:")
            for account in accounts:
                free = round(free_money(app.items, app.savings, account.id), 2)
                own = item.reserved_on(account.id)
                note = (f"zurückgelegt {show_chf(own)} · " if own else "") + f"frei {show_chf(free)}"
                ctk.CTkRadioButton(self, text=f"{account.name}   ({note})", variable=self.account,
                                   value=account.id).pack(anchor="w", padx=16, pady=(8, 0))
        self.add_buttons("Kauf bestätigen", self.on_save)

    def on_save(self):
        self.app.clear_field_error(self.price_entry)
        try:
            self.app.buy(self.item_id, self.price_entry.get(), self.account.get())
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
        super().__init__(app, "Eintrag bearbeiten", "400x710" if app.multi() else "400x640")
        self.index = index
        saving = app.savings[index]
        # Käufe, Teilzahlungen, Verliehenes und Umbuchungen gehören zu etwas: Betrag und Quelle bleiben fest
        self.linked = is_linked(saving) and saving.source != "start"   # Startbetrag: Betrag änderbar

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
        self.account_picker = account_picker(self, app, saving.account)
        # Konto fest: bei verknüpften Einträgen und bei Einträgen eines archivierten Kontos
        self.account_locked = self.linked or saving.account not in [a.id for a in active_accounts(app.accounts)]
        if self.account_locked:
            self.account_picker.menu.configure(state="disabled", values=[app.name_of(saving.account)])
            self.account_picker.menu.set(app.name_of(saving.account))

        if saving.source == "start":   # Startbetrag: nur Betrag (und Datum/Notiz) änderbar
            for widget in (self.type_switch, self.source_entry):
                widget.configure(state="disabled")
            ctk.CTkLabel(self, text="Startbetrag: Du kannst den Betrag korrigieren. Art und Konto bleiben so.",
                         text_color=GREY_TEXT, wraplength=370, justify="left", anchor="w",
                         font=ctk.CTkFont(size=13)).pack(fill="x", padx=10, pady=(10, 0))
        if self.linked and saving.source != "start":
            for widget in (self.type_switch, self.amount_entry, self.source_entry):
                widget.configure(state="disabled")
            ctk.CTkLabel(self, text="Dieser Eintrag gehört zu einem Wunsch, zu verliehenem Geld oder zu einer "
                                    "Umbuchung: Betrag, Quelle und Konto bleiben so. Ändern kannst du Datum, "
                                    "Notiz und Kategorie.",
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
                                            self.note_entry.get(), self.category_combo.get(),
                                            None if self.account_locked else self.account_picker.get())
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
    """Fenster zum Bearbeiten eines Wunsches.

    Aufbau: oben der Name des Wunsches, darunter drei Kästchen (Wunsch · Geschenk · Link) mit den Feldern
    in zwei Spalten. "Speichern" und "Abbrechen" stehen fest unten – ist der Bildschirm zu klein,
    scrollt nur der Bereich mit den Feldern.
    """

    WIDTH, HEIGHT = 600, 790

    def __init__(self, app, item):
        scale = ctk.ScalingTracker.get_window_scaling(app) or 1
        height = int(min(self.HEIGHT, app.winfo_screenheight() / scale - 100))   # nie höher als der Bildschirm
        super().__init__(app, "Wunsch bearbeiten", f"{self.WIDTH}x{height}")
        self.item_id = item.id

        # Knöpfe zuerst einpacken: dann bekommen sie immer ihren Platz (unten), der Rest scrollt
        self.add_buttons("Speichern", self.on_save)

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(14, 4))
        ctk.CTkLabel(head, text=item.name, font=ctk.CTkFont(size=19, weight="bold"), anchor="w").pack(fill="x")
        ctk.CTkLabel(head, text="Enter = speichern · Esc = abbrechen", text_color=GREY_TEXT, anchor="w",
                     font=ctk.CTkFont(size=13)).pack(fill="x")

        body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=6)

        # --- Wunsch ---
        box = self.section(body, "Wunsch")
        self.name_entry = app.make_field(box, "Name", "", padx=12)
        self.name_entry.insert(0, item.name)
        left, right = self.two_columns(box)
        self.price_entry = app.make_field(left, "Preis (CHF)", "z.B. 24.90", padx=0, wrap=240)
        self.price_entry.insert(0, f"{item.price:.2f}")
        self.estimated_check = ctk.CTkCheckBox(left, text="nur geschätzt (ca.)", checkbox_width=20, checkbox_height=20)
        if item.estimated:
            self.estimated_check.select()
        self.estimated_check.pack(anchor="w", pady=(6, 0))
        ctk.CTkLabel(right, text="Priorität (1 = am wichtigsten)", text_color=GREY_TEXT).pack(anchor="w", pady=(8, 2))
        self.priority_switch = ctk.CTkSegmentedButton(right, values=["1", "2", "3", "4", "5"], height=36)
        self.priority_switch.set(str(item.priority))
        self.priority_switch.pack(fill="x")
        left, right = self.two_columns(box, bottom=12)
        ctk.CTkLabel(left, text="Kategorie (optional)", text_color=GREY_TEXT).pack(anchor="w", pady=(8, 2))
        self.category_combo = ctk.CTkComboBox(left, values=app.categories, height=36)
        self.category_combo.set(item.category)
        self.category_combo.pack(fill="x")
        self.note_entry = app.make_field(right, "Notiz (optional)", "z.B. rote Farbe", padx=0, wrap=240)
        self.note_entry.insert(0, item.note)

        # --- Geschenk ---
        box = self.section(body, "Geschenk (optional)")
        left, right = self.two_columns(box)
        self.for_entry = app.make_field(left, "Für wen?", "leer = für mich", padx=0, wrap=240)
        self.for_entry.insert(0, item.for_whom)
        self.due_entry = app.make_field(right, "Bis wann?", "TT.MM.JJJJ", padx=0, wrap=240)
        if item.due:
            self.due_entry.insert(0, item.due.strftime("%d.%m.%Y"))
        ctk.CTkLabel(box, text="Mit Datum erinnert dich die App rechtzeitig (Chip oben).", text_color=GREY_TEXT,
                     font=ctk.CTkFont(size=13), anchor="w").pack(fill="x", padx=12, pady=(6, 12))

        # --- Link ---
        box = self.section(body, "Link zum Produkt (optional)")
        self.link_entry = app.make_field(box, "Adresse", "https://…", padx=12)
        self.link_entry.insert(0, item.link)
        ctk.CTkFrame(box, height=12, fg_color="transparent").pack()

        # Enter speichert (Esc schliesst – das macht schon Dialog)
        for entry in (self.name_entry, self.price_entry, self.note_entry, self.link_entry,
                      self.for_entry, self.due_entry):
            entry.bind("<Return>", lambda event: self.on_save())
        self.after(200, lambda: (self.name_entry.focus(), self.name_entry.icursor("end")))

    @staticmethod
    def section(parent, title):
        """Ein Kästchen mit Überschrift; gibt den Rahmen für die Felder zurück."""
        box = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=10)
        box.pack(fill="x", padx=4, pady=(8, 2))
        ctk.CTkLabel(box, text=title, font=ctk.CTkFont(size=15, weight="bold"), anchor="w").pack(
            fill="x", padx=12, pady=(10, 0))
        return box

    @staticmethod
    def two_columns(parent, bottom=0):
        """Zwei gleich breite Spalten nebeneinander; gibt (links, rechts) zurück."""
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(0, bottom))
        row.grid_columnconfigure((0, 1), weight=1, uniform="half")
        left = ctk.CTkFrame(row, fg_color="transparent")
        left.grid(row=0, column=0, sticky="new", padx=(0, 8))
        right = ctk.CTkFrame(row, fg_color="transparent")
        right.grid(row=0, column=1, sticky="new", padx=(8, 0))
        return left, right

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


class RecurringDialog(Dialog):
    """Fenster zum Ändern einer wiederkehrenden Einnahme oder Ausgabe (z.B. mehr Lohn, neuer Abo-Preis)."""

    def __init__(self, app, entry):
        super().__init__(app, "Wiederkehrend ändern", "400x730" if app.multi() else "400x660")
        self.entry_id = entry.id
        self.info("Gilt ab dem nächsten Mal. Was schon im Kassenbuch steht, bleibt so.")

        ctk.CTkLabel(self, text="Art", text_color=GREY_TEXT).pack(anchor="w", padx=10, pady=(8, 2))
        self.type_switch = ctk.CTkSegmentedButton(self, values=["Einnahme", "Ausgabe"])
        self.type_switch.set("Einnahme" if entry.amount > 0 else "Ausgabe")
        self.type_switch.pack(fill="x", padx=10)
        self.amount_entry = app.make_field(self, "Betrag (CHF)", "z.B. 25")
        self.amount_entry.insert(0, f"{abs(entry.amount):.2f}")
        self.source_entry = app.make_field(self, "Quelle", "z.B. Lohn")
        self.source_entry.insert(0, entry.source)
        ctk.CTkLabel(self, text="Wie oft?", text_color=GREY_TEXT).pack(anchor="w", padx=10, pady=(8, 2))
        self.every_switch = ctk.CTkSegmentedButton(self, values=["Jede Woche", "Jeden Monat"])
        self.every_switch.set("Jede Woche" if entry.every == "week" else "Jeden Monat")
        self.every_switch.pack(fill="x", padx=10)
        self.next_entry = app.make_field(self, "Nächstes Mal am", "TT.MM.JJJJ")
        self.next_entry.insert(0, entry.next.strftime("%d.%m.%Y"))
        self.note_entry = app.make_field(self, "Notiz (optional)", "")
        self.note_entry.insert(0, entry.note)
        ctk.CTkLabel(self, text="Kategorie", text_color=GREY_TEXT).pack(anchor="w", padx=10, pady=(8, 2))
        self.category_combo = ctk.CTkComboBox(self, values=app.categories, height=36)
        self.category_combo.set(entry.category)
        self.category_combo.pack(fill="x", padx=10)
        self.account_picker = account_picker(self, app, entry.account)

        self.add_buttons("Speichern", self.on_save)
        for field in (self.amount_entry, self.source_entry, self.next_entry, self.note_entry):
            field.bind("<Return>", lambda event: self.on_save())

    def on_save(self):
        fields = {"Betrag": self.amount_entry, "Quelle": self.source_entry, "Datum": self.next_entry}
        for field in fields.values():
            self.app.clear_field_error(field)
        try:
            amount = to_number(self.amount_entry.get(), "Betrag")
            if amount <= 0:
                raise ValueError("Betrag muss grösser als 0 sein.")
            if self.type_switch.get() == "Ausgabe":
                amount = -amount
            every = "week" if self.every_switch.get() == "Jede Woche" else "month"
            self.app.save_recurring_edit(self.entry_id, amount, self.source_entry.get(), every,
                                         self.next_entry.get(), self.note_entry.get(), self.category_combo.get(),
                                         self.account_picker.get())
        except ValueError as error:
            for start, field in fields.items():
                if str(error).startswith(start):
                    self.app.show_field_error(field, str(error))
                    return
            self.app.show_field_error(self.amount_entry, str(error))
            return
        self.destroy()


def account_picker(window, app, account_id):
    """Konto-Auswahl in einem Fenster (nur sichtbar bei mehreren Konten). Zeigt account_id an."""
    from .accounts import AccountPicker   # hier importieren: accounts.py braucht selbst dialogs.py
    picker = AccountPicker(window, "Konto", dict(fill="x", padx=10, pady=(8, 0)))
    picker.set_accounts(app.accounts)
    picker.set_id(account_id)
    return picker


class DeleteDialog(Dialog):
    """Nachfrage vor dem Löschen eines Wunsches. Er kommt in den Papierkorb (30 Tage)."""

    def __init__(self, app, item):
        super().__init__(app, "Wunsch löschen", "420x250")
        self.item_id = item.id
        self.info(f"„{item.name}“ löschen?", bold=True)
        text = f"Der Wunsch kommt in den Papierkorb. Dort kannst du ihn {TRASH_DAYS} Tage lang wiederherstellen."
        if item.reserved > 0 and not item.bought:
            text += f"\n\nDie {show_chf(item.reserved)} CHF, die dafür zurückgelegt sind, werden wieder frei."
        self.info(text)
        self.add_buttons("Löschen", self.on_save)
        self.bind("<Return>", lambda event: self.on_save())

    def on_save(self):
        self.app.delete_wish(self.item_id)
        self.destroy()


class TrashDialog(Dialog):
    """Papierkorb: gelöschte Wünsche wiederherstellen oder endgültig löschen."""

    def __init__(self, app):
        super().__init__(app, "Papierkorb", "520x480")
        self.info(f"Gelöschte Wünsche bleiben {TRASH_DAYS} Tage hier, dann sind sie weg.", bold=False)
        self.list = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.list.pack(fill="both", expand=True, padx=10, pady=(6, 0))
        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.pack(fill="x", side="bottom", padx=10, pady=14)
        ctk.CTkButton(buttons, text="Schliessen", command=self.destroy, height=40, text_color=TEXT,
                      fg_color=NEUTRAL, hover_color=NEUTRAL_HOVER).pack(side="right")
        self.fill()

    def fill(self):
        for child in self.list.winfo_children():
            child.destroy()
        trash = sorted(self.app.trash, key=lambda item: item.deleted_on or date.min, reverse=True)
        if not trash:
            ctk.CTkLabel(self.list, text="Der Papierkorb ist leer.", text_color=GREY_TEXT).pack(pady=20)
        for item in trash:
            row = ctk.CTkFrame(self.list, fg_color=CARD)
            row.pack(fill="x", pady=3)
            when = item.deleted_on.strftime("%d.%m.%Y") if item.deleted_on else "?"
            ctk.CTkLabel(row, text=f"{item.name}  ·  {price_text(item)} CHF\ngelöscht am {when}", justify="left",
                         anchor="w").pack(side="left", padx=10, pady=6, fill="x", expand=True)
            ctk.CTkButton(row, text="Endgültig löschen", width=130, height=30, fg_color="transparent",
                          border_width=1, border_color=RED_BORDER, text_color=RED_TEXT, hover_color=RED_HOVER,
                          command=lambda i=item.id: self.forever(i)).pack(side="right", padx=(4, 8))
            ctk.CTkButton(row, text="Wiederherstellen", width=130, height=30,
                          command=lambda i=item.id: self.restore(i)).pack(side="right")

    def restore(self, item_id):
        self.app.restore_wish(item_id)
        self.fill()

    def forever(self, item_id):
        self.app.delete_wish_forever(item_id)
        self.fill()


class ChooseAccountDialog(Dialog):
    """Ein Konto auswählen (z.B. wohin eine Rückzahlung kommt). on_ok(konto_id) wird aufgerufen."""

    def __init__(self, app, title, question, default, on_ok):
        accounts = active_accounts(app.accounts)
        super().__init__(app, title, f"420x{190 + 40 * len(accounts)}")
        self.on_ok = on_ok
        self.info(question, bold=True)
        self.account = ctk.IntVar(value=default if default in [a.id for a in accounts] else accounts[0].id)
        for account in accounts:
            ctk.CTkRadioButton(self, text=account.name, variable=self.account, value=account.id).pack(
                anchor="w", padx=16, pady=(8, 0))
        self.error = ctk.CTkLabel(self, text="", text_color=RED_TEXT, wraplength=380, justify="left", anchor="w")
        self.error.pack(fill="x", padx=12, pady=(6, 0))
        self.add_buttons("OK", self.on_save)
        self.bind("<Return>", lambda event: self.on_save())

    def on_save(self):
        try:
            self.on_ok(self.account.get())
        except ValueError as error:
            self.error.configure(text="⚠ " + str(error))
            return
        self.destroy()


class InfoDialog(Dialog):
    """Ein Fenster mit einem Text und "Schliessen" (z.B. die Tastenkürzel)."""

    def __init__(self, app, title, text, font_size=13):
        lines = text.count("\n") + 1
        wide = font_size > 13
        height = min(140 + int(font_size * 1.7) * lines, int(app.winfo_screenheight() * 0.85))
        super().__init__(app, title, f"{620 if wide else 400}x{height}")
        box = ctk.CTkScrollableFrame(self, fg_color="transparent")
        box.pack(fill="both", expand=True, padx=6, pady=(8, 0))
        ctk.CTkLabel(box, text=text, justify="left", anchor="w", text_color=TEXT,
                     font=ctk.CTkFont(family="Segoe UI" if wide else "Consolas", size=font_size)).pack(
            fill="x", padx=10, pady=(6, 0))
        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.pack(fill="x", side="bottom", padx=10, pady=14)
        ctk.CTkButton(buttons, text="Schliessen", command=self.destroy, height=40).pack(fill="x")
