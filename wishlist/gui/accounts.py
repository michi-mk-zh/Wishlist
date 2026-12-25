"""Mehrere Konten: die Ansicht "Konten", die Konto-Auswahl in den Formularen und die Fenster dazu.

Mit nur einem Konto sieht die App aus wie früher: Die Konto-Auswahl ist dann überall versteckt.
"""

from datetime import date

import customtkinter as ctk

from ..logic import (
    account_names, account_overview, active_accounts, add_account, archive_account, find_account, has_many,
    KINDS, balance, reconcile, rename_account, reserved_total, restore_account, set_account_kind, to_number,
    transfer,
)
from .dialogs import Dialog
from .helpers import clear_entry, plural, set_enabled, show_chf
from .theme import (
    BORDER, CARD, GREEN, GREY_TEXT, HOVER, INFO_BG, INFO_BORDER, KIND_COLORS, NEUTRAL, NEUTRAL_HOVER,
    ORANGE, PANEL, RED_BORDER, RED_HOVER, RED_TEXT, TEXT,
)
from .widgets import make_icon, Tooltip


class AccountPicker(ctk.CTkFrame):
    """Beschriftung + Auswahl eines Kontos. Nur sichtbar, wenn es mehrere aktive Konten gibt.

    Auch versteckt weiss sie immer ein Konto (das einzige aktive) – darum kann man get() immer aufrufen.
    pack_args: wie sie eingeblendet wird, z.B. dict(fill="x", padx=10, after=anderes_widget).
    """

    def __init__(self, parent, label, pack_args, inline=False, command=None):
        super().__init__(parent, fg_color="transparent")
        self.pack_args = pack_args
        self.ids = {}            # Name -> id
        self.command = command
        ctk.CTkLabel(self, text=label, text_color=GREY_TEXT).pack(
            side="left" if inline else "top", anchor="w", padx=(0, 8) if inline else 0, pady=(0, 0 if inline else 2))
        self.menu = ctk.CTkOptionMenu(self, values=["–"], height=34, dynamic_resizing=False,
                                      width=200 if inline else 140, command=lambda value: self.changed())
        self.menu.pack(side="left" if inline else "top", fill="x" if not inline else None)

    def changed(self):
        if self.command:
            self.command()

    def set_accounts(self, accounts):
        """Neue Liste der Konten (nach jeder Änderung). Die bisherige Wahl bleibt, wenn es sie noch gibt."""
        active = active_accounts(accounts)
        self.ids = {account.name: account.id for account in active}
        self.menu.configure(values=list(self.ids))
        if self.menu.get() not in self.ids:
            self.menu.set(active[0].name)
        if has_many(accounts):
            if self.winfo_manager() != "pack":
                self.pack(**self.pack_args)
        else:
            self.pack_forget()

    def get(self):
        """Die id des gewählten Kontos."""
        return self.ids.get(self.menu.get(), next(iter(self.ids.values()), 1))

    def set_id(self, account_id):
        for name, number in self.ids.items():
            if number == account_id:
                self.menu.set(name)


class AccountsMixin:
    """Was die Konten im Hauptfenster brauchen. Teil von WishlistApp – self ist das Hauptfenster."""

    def multi(self):
        """True, wenn es mehrere aktive Konten gibt."""
        return has_many(self.accounts)

    def names(self):
        """{Konto-id: Name} – auch archivierte Konten."""
        return account_names(self.accounts)

    def name_of(self, account_id):
        return self.names().get(account_id, "?")

    def default_account(self):
        """Das erste aktive Konto."""
        return active_accounts(self.accounts)[0].id

    def on_add_account(self, name, kind, start):
        before = self.snapshot()
        was_single = not self.multi()
        account = add_account(self.accounts, self.savings, name, kind, start)
        message = f"Konto „{account.name}“ angelegt"
        if was_single:
            message += " · jetzt kannst du bei Geld, Wünschen und im Kassenbuch das Konto wählen"
        self.done(before, message)

    def on_transfer(self, from_id, to_id, amount, day, note, with_reserved=False):
        before = self.snapshot()
        moved_before = sum(item.reserved_on(to_id) for item in self.items)
        amount = transfer(self.accounts, self.items, self.savings, from_id, to_id, amount, day, note,
                          with_reserved)
        message = f"{show_chf(amount)} CHF von {self.name_of(from_id)} auf {self.name_of(to_id)} umgebucht"
        moved = round(sum(item.reserved_on(to_id) for item in self.items) - moved_before, 2)
        if moved > 0:
            message += f" · davon {show_chf(moved)} Zurückgelegtes mitgenommen"
        self.done(before, message)

    def on_reconcile(self, account_id, actual):
        """Kontostand abgleichen (siehe ReconcileDialog). Wirft ValueError bei falscher Eingabe."""
        before = self.snapshot()
        difference = reconcile(self.savings, account_id, actual)
        name = self.name_of(account_id)
        if difference == 0:
            self.show_toast(f"✓ {name} stimmt genau – nichts eingetragen")
            return
        sign = "+" if difference > 0 else "−"
        text = f"{name} abgeglichen: Korrektur {sign}{show_chf(abs(difference))} CHF · jetzt {show_chf(balance(self.savings, account_id))}"
        locked = reserved_total(self.items, account_id)
        if balance(self.savings, account_id) < locked - 0.005:   # weniger da als zurückgelegt
            text += f" · Achtung: {show_chf(locked)} sind dort zurückgelegt – gib etwas frei"
        self.done(before, text)

    def on_rename_account(self, account_id, name):
        before = self.snapshot()
        old = self.name_of(account_id)
        account = rename_account(self.accounts, account_id, name)
        self.done(before, f"„{old}“ heisst jetzt „{account.name}“")

    def on_account_kind(self, account_id, kind):
        account = find_account(self.accounts, account_id)
        if account.kind == kind:
            return
        before = self.snapshot()
        set_account_kind(self.accounts, account_id, kind)
        self.done(before, f"{account.name} ist jetzt: {KINDS[kind]}")

    def on_archive_account(self, account_id, target_id):
        before = self.snapshot()
        name = self.name_of(account_id)
        result = archive_account(self.accounts, self.items, self.savings, self.recurring, self.loans,
                                 account_id, target_id)
        message = f"„{name}“ archiviert"
        if result["moved"]:
            message += f" · {show_chf(result['moved'])} CHF auf {self.name_of(target_id)} umgebucht"
        if self.ledger_view.account == account_id:
            self.ledger_view.account = None
        self.done(before, message)

    def on_restore_account(self, account_id):
        before = self.snapshot()
        account = restore_account(self.accounts, account_id)
        self.done(before, f"„{account.name}“ ist wieder aktiv")

    def show_account_in_ledger(self, account_id):
        """ "Im Kassenbuch zeigen": Kassenbuch öffnen, nur dieses Konto."""
        self.ledger_view.account = account_id
        self.show_view("Kassenbuch")

    def update_account_pickers(self):
        """Alle Konto-Auswahlen auf den neuesten Stand bringen (nach jeder Änderung)."""
        for picker in self.account_pickers:
            picker.set_accounts(self.accounts)


class AccountsView(ctk.CTkFrame):
    """Die Ansicht "Konten": alle Konten mit Stand, Umbuchen, neues Konto, archivierte Konten."""

    def __init__(self, parent, app):
        super().__init__(parent, border_width=1)
        self.app = app

        # Rechts: Umbuchen und neues Konto (zuerst packen, damit es immer Platz hat)
        self.narrow = False   # schmales Fenster: rechte Spalte schmaler, Karten zweizeilig
        right = self.right = ctk.CTkScrollableFrame(self, width=340, fg_color=PANEL)
        right.pack(side="right", fill="y", padx=(0, 12), pady=12)
        self.build_transfer(right)
        self.build_new_account(right)

        left = ctk.CTkFrame(self, fg_color="transparent")
        left.pack(side="left", fill="both", expand=True, padx=16, pady=12)
        head = ctk.CTkFrame(left, fg_color="transparent")
        head.pack(fill="x")
        ctk.CTkLabel(head, text="Meine Konten", font=ctk.CTkFont(size=17, weight="bold")).pack(side="left")
        self.total_label = ctk.CTkLabel(head, text="", font=ctk.CTkFont(size=15, weight="bold"))
        self.total_label.pack(side="right")
        self.list = ctk.CTkScrollableFrame(left, fg_color="transparent")
        self.list.pack(fill="both", expand=True, pady=(8, 0))

    def set_narrow(self, narrow):
        """Schmales Fenster: rechte Spalte schmaler, Betrag und Knöpfe der Karten untereinander."""
        if narrow == self.narrow:
            return
        self.narrow = narrow
        self.right.configure(width=310 if narrow else 340)
        self.fill()

    # ---------- rechte Spalte ----------

    def title(self, parent, text):
        ctk.CTkLabel(parent, text=text, font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=10,
                                                                                      pady=(10, 0))

    def build_transfer(self, parent):
        self.title(parent, "⇄ Umbuchen")
        self.transfer_hint = ctk.CTkLabel(parent, text="", text_color=GREY_TEXT, wraplength=300, justify="left",
                                          anchor="w", font=ctk.CTkFont(size=13))
        self.transfer_hint.pack(fill="x", padx=10, pady=(2, 0))
        self.transfer_form = ctk.CTkFrame(parent, fg_color="transparent")
        self.transfer_form.pack(fill="x")
        form = self.transfer_form
        self.from_picker = AccountPicker(form, "Von", dict(fill="x", padx=10, pady=(8, 0)))
        self.to_picker = AccountPicker(form, "Nach", dict(fill="x", padx=10, pady=(8, 0)))
        count = len(form.winfo_children())
        self.transfer_amount = self.app.make_field(form, "Betrag (CHF)", "z.B. 100")
        amount_label = form.winfo_children()[count]   # die Beschriftung "Betrag (CHF)"
        self.transfer_date = self.app.make_field(form, "Datum", "TT.MM.JJJJ")
        self.transfer_date.insert(0, date.today().strftime("%d.%m.%Y"))
        self.transfer_note = self.app.make_field(form, "Notiz (optional)", "z.B. Bancomat")
        self.with_reserved = ctk.CTkCheckBox(form, text="Zurückgelegtes mitnehmen")
        self.with_reserved.pack(anchor="w", padx=10, pady=(10, 0))
        ctk.CTkLabel(form, text="Mit Häkchen darf auch Geld mit, das für Wünsche zurückgelegt ist – es bleibt "
                                "für dieselben Wünsche zurückgelegt, liegt dann aber auf dem neuen Konto.",
                     text_color=GREY_TEXT, wraplength=300, justify="left", anchor="w",
                     font=ctk.CTkFont(size=12)).pack(fill="x", padx=10, pady=(2, 0))
        for entry in (self.transfer_amount, self.transfer_date, self.transfer_note):
            entry.bind("<Return>", lambda event: self.do_transfer())
        ctk.CTkButton(form, text="⇄ Umbuchen", height=40, command=self.do_transfer).pack(fill="x", padx=10,
                                                                                       pady=(12, 4))
        # Die beiden Auswahlen stehen ganz oben im Formular, vor "Betrag"
        self.from_picker.pack_args["before"] = amount_label
        self.to_picker.pack_args["before"] = amount_label
        self.app.account_pickers += [self.from_picker, self.to_picker]

    def build_new_account(self, parent):
        self.title(parent, "+ Neues Konto")
        self.new_name = self.app.make_field(parent, "Name", "z.B. Sparkonto, Kässeli, Twint")
        ctk.CTkLabel(parent, text="Art", text_color=GREY_TEXT).pack(anchor="w", padx=10, pady=(8, 2))
        self.new_kind = ctk.CTkOptionMenu(parent, values=list(KINDS.values()), height=34)
        self.new_kind.pack(fill="x", padx=10)
        self.new_start = self.app.make_field(parent, "Startbetrag (CHF, optional)", "0.00")
        ctk.CTkLabel(parent, text="Startbetrag = Geld, das schon dort liegt und noch nicht in der App ist. "
                                  "Kommt das Geld von einem Konto in der App? Dann leer lassen und danach umbuchen.",
                     text_color=GREY_TEXT, wraplength=300, justify="left", anchor="w",
                     font=ctk.CTkFont(size=13)).pack(fill="x", padx=10, pady=(4, 0))
        for entry in (self.new_name, self.new_start):
            entry.bind("<Return>", lambda event: self.do_add())
        ctk.CTkButton(parent, text="Konto hinzufügen", height=40, image=make_icon("plus"), compound="left",
                      command=self.do_add).pack(fill="x", padx=10, pady=(12, 10))

    def do_transfer(self):
        fields = {"Betrag": self.transfer_amount, "Datum": self.transfer_date, "Konto": self.transfer_amount}
        for entry in (self.transfer_amount, self.transfer_date):
            self.app.clear_field_error(entry)
        try:
            self.app.on_transfer(self.from_picker.get(), self.to_picker.get(), self.transfer_amount.get(),
                                 self.transfer_date.get(), self.transfer_note.get(), bool(self.with_reserved.get()))
        except ValueError as error:
            self.app.show_error_at(str(error), fields)
            return
        clear_entry(self.transfer_amount)
        clear_entry(self.transfer_note)
        self.with_reserved.deselect()
        self.app.focus()

    def do_add(self):
        fields = {"Name": self.new_name, "Startbetrag": self.new_start, "Art": self.new_name}
        for entry in (self.new_name, self.new_start):
            self.app.clear_field_error(entry)
        kind = next(key for key, label in KINDS.items() if label == self.new_kind.get())
        try:
            self.app.on_add_account(self.new_name.get(), kind, self.new_start.get())
        except ValueError as error:
            self.app.show_error_at(str(error), fields)
            return
        clear_entry(self.new_name)
        clear_entry(self.new_start)
        self.app.focus()

    # ---------- Liste der Konten ----------

    def fill(self):
        """Alles neu anzeigen (das Hauptfenster ruft das nach jeder Änderung auf)."""
        app = self.app
        for child in self.list.winfo_children():
            child.destroy()
        rows = account_overview(app.accounts, app.items, app.savings)
        total = sum(row["balance"] for row in rows)
        self.total_label.configure(text=f"Zusammen: {show_chf(total)} CHF")
        single = len(rows) == 1
        for row in rows:
            self.account_card(row, single)

        archived = account_overview(app.accounts, app.items, app.savings, archived=True)
        if archived:
            ctk.CTkLabel(self.list, text="Archiviert", font=ctk.CTkFont(size=14, weight="bold"),
                         text_color=GREY_TEXT).pack(anchor="w", pady=(14, 2))
            for row in archived:
                line = ctk.CTkFrame(self.list, fg_color="transparent")
                line.pack(fill="x", pady=2)
                ctk.CTkLabel(line, text=f"{row['account'].name}  ·  {KINDS[row['account'].kind]}",
                             text_color=GREY_TEXT).pack(side="left")
                ctk.CTkButton(line, text="Wieder aktivieren", height=30, width=140, fg_color="transparent",
                              border_width=1, border_color=BORDER, text_color=TEXT, hover_color=HOVER,
                              command=lambda a=row["account"].id: app.on_restore_account(a)).pack(side="right")

        info = ctk.CTkFrame(self.list, fg_color=INFO_BG, border_color=INFO_BORDER, border_width=1)
        info.pack(fill="x", pady=(16, 4))
        text = ("So kommst du zu einem weiteren Konto:\n"
                "1. Rechts „Neues Konto“: Name und Art wählen.\n"
                "2. Liegt dort schon Geld (z.B. altes Sparkonto)? Startbetrag eintragen.\n"
                "3. Willst du Geld aus der App hinschieben? Startbetrag leer lassen, dann „Umbuchen“.\n"
                "Das Total bleibt gleich – nur die Verteilung ändert sich.")
        if single:
            text += "\n\nMit nur einem Konto sieht die App aus wie bisher: keine Konto-Auswahl."
        ctk.CTkLabel(info, text=text, justify="left", anchor="w", wraplength=300 if self.narrow else 560).pack(
            fill="x", padx=14, pady=10)

        many = has_many(app.accounts)
        if many:
            self.transfer_hint.configure(text="Geld zwischen deinen Konten verschieben, z.B. am Bancomat "
                                              "abheben. Zählt nicht als Einnahme oder Ausgabe.")
            if self.transfer_form.winfo_manager() != "pack":
                self.transfer_form.pack(fill="x", after=self.transfer_hint)
        else:
            self.transfer_hint.configure(text="Umbuchen geht ab 2 Konten. Leg unten ein zweites Konto an.")
            self.transfer_form.pack_forget()
        # "Nach" soll nicht dasselbe Konto wie "Von" vorschlagen
        if many and self.from_picker.get() == self.to_picker.get():
            other = next(a.id for a in active_accounts(app.accounts) if a.id != self.from_picker.get())
            self.to_picker.set_id(other)

    def account_card(self, row, single):
        app = self.app
        account = row["account"]
        card = ctk.CTkFrame(self.list, fg_color=CARD, corner_radius=10)
        card.pack(fill="x", pady=5)
        ctk.CTkFrame(card, width=8, height=10, fg_color=KIND_COLORS[account.kind], corner_radius=4).pack(
            side="left", fill="y", padx=(8, 0), pady=8)
        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(side="left", fill="both", expand=True, padx=12, pady=8)

        top = ctk.CTkFrame(body, fg_color="transparent")
        top.pack(fill="x")
        ctk.CTkLabel(top, text=account.name, font=ctk.CTkFont(size=16, weight="bold")).pack(side="left")
        ctk.CTkLabel(top, text=f"  {KINDS[account.kind]}", text_color=GREY_TEXT).pack(side="left")
        amount = ctk.CTkLabel(body if self.narrow else top, text=f"{show_chf(row['balance'])} CHF",
                              text_color=RED_TEXT if row["balance"] < 0 else TEXT,
                              font=ctk.CTkFont(size=20, weight="bold"))
        amount.pack(anchor="w") if self.narrow else amount.pack(side="right")   # schmal: eigene Zeile
        if row["balance"] < 0:
            detail = "⚠ im Minus – buch Geld hierher um oder trag eine Einnahme ein"
        elif row["reserved"]:
            detail = (f"davon {show_chf(row['reserved'])} für Wünsche zurückgelegt · "
                      f"{show_chf(row['free'])} frei")
        else:
            detail = "nichts zurückgelegt"
        ctk.CTkLabel(body, text=detail, text_color=GREY_TEXT, anchor="w", justify="left",
                     wraplength=290 if self.narrow else 0).pack(fill="x")

        buttons = ctk.CTkFrame(body, fg_color="transparent")
        buttons.pack(fill="x", pady=(6, 0))
        more = buttons   # schmal: Art und Archivieren in einer zweiten Zeile
        if self.narrow:
            more = ctk.CTkFrame(body, fg_color="transparent")
            more.pack(fill="x", pady=(6, 0))
        small = dict(height=30, text_color=TEXT, fg_color=NEUTRAL, hover_color=NEUTRAL_HOVER,
                     font=ctk.CTkFont(size=13))
        if not single:
            ctk.CTkButton(buttons, text="Kassenbuch" if self.narrow else "Im Kassenbuch zeigen",
                          width=96 if self.narrow else 150,
                          command=lambda: app.show_account_in_ledger(account.id), **small).pack(side="left")
        ctk.CTkButton(buttons, text="Umbenennen …", width=110,
                      command=lambda: RenameDialog(app, account), **small).pack(side="left", padx=6)
        # Abgleichen: stimmt der Stand mit der Bank-App / dem Portemonnaie überein?
        check = ctk.CTkButton(buttons, text="Abgleichen …", width=104,
                              command=lambda: ReconcileDialog(app, account), **small)
        check.pack(side="left")
        Tooltip(check, "Stimmt der Stand nicht mit der Bank-App oder dem Portemonnaie überein? "
                       "Hier eingeben, was wirklich da ist – die App trägt den Unterschied als Korrektur ein.")
        kind_menu = ctk.CTkOptionMenu(more, values=list(KINDS.values()), height=30, width=170,
                                      command=lambda label: app.on_account_kind(
                                          account.id, next(k for k, v in KINDS.items() if v == label)))
        kind_menu.set(KINDS[account.kind])
        kind_menu.pack(side="left")
        archive = ctk.CTkButton(more, text="Archivieren …", width=120, fg_color="transparent", border_width=1,
                                border_color=RED_BORDER, text_color=RED_TEXT, hover_color=RED_HOVER, height=30,
                                font=ctk.CTkFont(size=13), command=lambda: ArchiveDialog(app, account))
        archive.pack(side="right")
        set_enabled(archive, not single)


class ReconcileDialog(Dialog):
    """Kontostand abgleichen: eingeben, was wirklich auf dem Konto ist – der Unterschied wird eingetragen."""

    def __init__(self, app, account):
        super().__init__(app, f"{account.name} abgleichen", "420x340")
        self.account_id = account.id
        self.now = balance(app.savings, account.id)
        self.info(f"In der App: {show_chf(self.now)} CHF", bold=True)
        self.info("Schau in der Bank-App (oder im Portemonnaie), wie viel wirklich da ist, und gib es hier ein.")
        self.actual_entry = app.make_field(self, "Wirklich auf dem Konto (CHF)", "z.B. 6'095.20")
        self.actual_entry.bind("<KeyRelease>", lambda event: self.show_difference(), add="+")
        self.actual_entry.bind("<Return>", lambda event: self.on_save())
        self.difference = ctk.CTkLabel(self, text="", anchor="w", justify="left", wraplength=390,
                                       font=ctk.CTkFont(size=14, weight="bold"))
        self.difference.pack(fill="x", padx=12, pady=(8, 0))
        self.after(200, self.actual_entry.focus)
        self.add_buttons("Abgleichen", self.on_save)

    def show_difference(self):
        """Gleich beim Tippen zeigen, was eingetragen würde."""
        try:
            actual = to_number(self.actual_entry.get(), "Betrag")
        except ValueError:
            self.difference.configure(text="")
            return
        diff = round(actual - self.now, 2)
        if abs(diff) < 0.005:
            self.difference.configure(text="✓ Stimmt genau – nichts einzutragen.", text_color=GREEN)
        elif diff > 0:
            self.difference.configure(text=f"Es ist {show_chf(diff)} CHF mehr da → Korrektur +{show_chf(diff)}",
                                      text_color=GREEN)
        else:
            self.difference.configure(text=f"Es fehlen {show_chf(-diff)} CHF → Korrektur −{show_chf(-diff)}",
                                      text_color=ORANGE)

    def on_save(self):
        self.app.clear_field_error(self.actual_entry)
        try:
            self.app.on_reconcile(self.account_id, self.actual_entry.get())
        except ValueError as error:
            self.app.show_field_error(self.actual_entry, str(error))
            return
        self.destroy()


class RenameDialog(Dialog):
    """Konto umbenennen."""

    def __init__(self, app, account):
        super().__init__(app, "Konto umbenennen", "380x230")
        self.account_id = account.id
        self.name_entry = app.make_field(self, "Neuer Name", "")
        self.name_entry.insert(0, account.name)
        self.name_entry.bind("<Return>", lambda event: self.on_save())
        self.after(200, lambda: (self.name_entry.focus(), self.name_entry.select_range(0, "end")))
        self.add_buttons("Speichern", self.on_save)

    def on_save(self):
        self.app.clear_field_error(self.name_entry)
        try:
            self.app.on_rename_account(self.account_id, self.name_entry.get())
        except ValueError as error:
            self.app.show_field_error(self.name_entry, str(error))
            return
        self.destroy()


class ArchiveDialog(Dialog):
    """Konto archivieren: zuerst sagen, was passiert, und fragen, wohin der Rest kommt."""

    def __init__(self, app, account):
        super().__init__(app, "Konto archivieren", "440x420")
        self.account_id = account.id

        money = next(row for row in account_overview(app.accounts, app.items, app.savings)
                     if row["account"].id == account.id)
        wishes = [item for item in app.items if item.reserved_on(account.id) and not item.bought]
        recurring = [entry for entry in app.recurring if entry.account == account.id]
        lines = [f"„{account.name}“ verschwindet aus der Auswahl. Die alten Einträge bleiben im Kassenbuch "
                 "und gehören weiter zu diesem Konto. Du kannst es später wieder aktivieren."]
        if money["balance"] > 0:
            lines.append(f"• Die {show_chf(money['balance'])} CHF, die noch darauf sind, werden umgebucht.")
        if wishes:
            lines.append(f"• Zurückgelegtes für {plural(len(wishes), 'Wunsch', 'Wünsche')} geht mit.")
        if recurring:
            lines.append(f"• {plural(len(recurring), 'wiederkehrender Eintrag läuft', 'wiederkehrende Einträge laufen')}"
                         " ab jetzt über das neue Konto.")
        ctk.CTkLabel(self, text="\n".join(lines), justify="left", anchor="w", wraplength=400,
                     text_color=TEXT).pack(fill="x", padx=14, pady=(14, 0))
        self.picker = AccountPicker(self, "Rest und Wiederkehrendes auf:", dict(fill="x", padx=14, pady=(14, 0)))
        self.picker.set_accounts([a for a in app.accounts if a.id != account.id])
        self.picker.pack(fill="x", padx=14, pady=(14, 0))   # immer zeigen, auch wenn nur ein Ziel bleibt
        self.error = ctk.CTkLabel(self, text="", text_color=RED_TEXT, wraplength=400, justify="left")
        self.error.pack(fill="x", padx=14, pady=(8, 0))
        self.add_buttons("Archivieren", self.on_save)

    def on_save(self):
        try:
            self.app.on_archive_account(self.account_id, self.picker.get())
        except ValueError as error:
            self.error.configure(text="⚠ " + str(error))
            return
        self.destroy()
