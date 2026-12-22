"""Tab "Verliehen": wer mir Geld schuldet und wem ich Geld schulde."""

from datetime import date

import customtkinter as ctk

from ..logic import lend_money, loan_totals, repay_loan, reserved_total
from .accounts import AccountPicker
from .dialogs import ChooseAccountDialog
from .helpers import clear_entry, show_chf
from .theme import GREEN, GREY_TEXT, ORANGE, PANEL, ROW_ODD
from .widgets import make_icon


class LoansMixin:
    """Tab "Verliehen": wer mir Geld schuldet und wem ich Geld schulde.

    Teil von WishlistApp (siehe app.py) – darum ist self hier das Hauptfenster.
    """

    def build_loans_tab(self, tab):
        """Tab "Verliehen": wer mir Geld schuldet und wem ich Geld schulde."""
        loans = ctk.CTkScrollableFrame(tab, fg_color=PANEL)
        loans.pack(fill="both", expand=True)
        self.owed_label = ctk.CTkLabel(loans, text="", text_color=GREEN, anchor="w",
                                       font=ctk.CTkFont(size=16, weight="bold"))
        self.owed_label.pack(fill="x", padx=10, pady=(10, 0))
        self.owe_label = ctk.CTkLabel(loans, text="", text_color=ORANGE, anchor="w",
                                      font=ctk.CTkFont(size=16, weight="bold"))
        self.owe_label.pack(fill="x", padx=10)

        ctk.CTkLabel(loans, text="Neu eintragen", font=ctk.CTkFont(size=14, weight="bold")
                     ).pack(anchor="w", padx=10, pady=(14, 4))
        self.loan_kind = ctk.CTkSegmentedButton(loans, values=["Ich habe verliehen", "Ich habe geliehen"])
        self.loan_kind.set("Ich habe verliehen")
        self.loan_kind.pack(fill="x", padx=10)
        self.loan_account = AccountPicker(loans, "Über welches Konto?", dict(fill="x", padx=10, pady=(8, 0),
                                                                             after=self.loan_kind))
        self.account_pickers.append(self.loan_account)
        self.loan_person_entry = self.make_field(loans, "Wem? / Von wem?", "z.B. Luca")
        self.loan_amount_entry = self.make_field(loans, "Betrag (CHF)", "z.B. 20")
        self.loan_date_entry = self.make_field(loans, "Datum", "TT.MM.JJJJ")
        self.loan_date_entry.insert(0, date.today().strftime("%d.%m.%Y"))
        self.loan_note_entry = self.make_field(loans, "Wofür? (optional)", "z.B. Kino")
        for entry in (self.loan_person_entry, self.loan_amount_entry, self.loan_date_entry, self.loan_note_entry):
            entry.bind("<Return>", lambda event: self.on_lend())
        ctk.CTkButton(loans, text="Eintragen", height=40, image=make_icon("plus"), compound="left",
                      command=self.on_lend).pack(fill="x", padx=10, pady=(12, 0))

        ctk.CTkLabel(loans, text="Offen", font=ctk.CTkFont(size=14, weight="bold")
                     ).pack(anchor="w", padx=10, pady=(16, 4))
        self.loans_list = ctk.CTkFrame(loans, fg_color="transparent")
        self.loans_list.pack(fill="x", padx=6, pady=(0, 10))

    def update_loans(self):
        """Tab "Verliehen" neu anzeigen."""
        for child in self.loans_list.winfo_children():
            child.destroy()
        owed_to_me, i_owe = loan_totals(self.loans)
        self.owed_label.configure(text=f"↑ Dir schuldet man: {show_chf(owed_to_me)} CHF")
        self.owe_label.configure(text=f"↓ Du schuldest: {show_chf(i_owe)} CHF")

        open_loans = [loan for loan in self.loans if loan.open_amount() > 0]
        if not open_loans:
            ctk.CTkLabel(self.loans_list, text="Nichts offen – alles zurückbezahlt." if self.loans else
                         "Noch nichts eingetragen. Oben kannst du verliehenes oder geliehenes Geld eintragen.",
                         text_color=GREY_TEXT, wraplength=300, justify="left").pack(anchor="w", padx=4)
        for loan in sorted(open_loans, key=lambda loan: loan.date):
            lent = loan.kind == "lent"
            box = ctk.CTkFrame(self.loans_list, fg_color=ROW_ODD)
            box.pack(fill="x", pady=3)
            top = ctk.CTkFrame(box, fg_color="transparent")
            top.pack(fill="x", padx=10, pady=(6, 0))
            ctk.CTkLabel(top, text=loan.person, font=ctk.CTkFont(size=14, weight="bold")).pack(side="left")
            # Pfeil + Wort + Farbe: nicht nur die Farbe zeigt, wer wem schuldet
            text = (f"↑ schuldet dir {show_chf(loan.open_amount())}" if lent
                    else f"↓ du schuldest {show_chf(loan.open_amount())}")
            ctk.CTkLabel(top, text=text, text_color=GREEN if lent else ORANGE,
                         font=ctk.CTkFont(size=13, weight="bold")).pack(side="right")
            details = loan.date.strftime("%d.%m.%Y") + (f" · {loan.note}" if loan.note else "")
            if self.multi():
                details += f" · {self.name_of(loan.account)}"
            if loan.repaid:
                details += f" · {show_chf(loan.repaid)} von {show_chf(loan.amount)} zurück"
            ctk.CTkLabel(box, text=details, text_color=GREY_TEXT, anchor="w",
                         font=ctk.CTkFont(size=13)).pack(fill="x", padx=10)
            row = ctk.CTkFrame(box, fg_color="transparent")
            row.pack(fill="x", padx=10, pady=(4, 8))
            amount_entry = ctk.CTkEntry(row, placeholder_text="CHF (leer = alles)", width=130, height=32)
            amount_entry.pack(side="left")
            button_text = "Zurückbekommen" if lent else "Zurückbezahlt"
            ctk.CTkButton(row, text=button_text, height=32,
                          command=lambda l=loan, e=amount_entry: self.on_repay(l, e)).pack(side="left", padx=(6, 0))
            amount_entry.bind("<Return>", lambda event, l=loan, e=amount_entry: self.on_repay(l, e))

    def on_lend(self):
        """Verliehenes oder geliehenes Geld eintragen."""
        fields = {"Person": self.loan_person_entry, "Betrag": self.loan_amount_entry, "Datum": self.loan_date_entry}
        for entry in fields.values():
            self.clear_field_error(entry)
        kind = "lent" if self.loan_kind.get() == "Ich habe verliehen" else "borrowed"
        before = self.snapshot()
        account = self.loan_account.get()
        try:
            loan = lend_money(self.loans, self.savings, self.loan_person_entry.get(), self.loan_amount_entry.get(),
                              kind, self.loan_date_entry.get(), self.loan_note_entry.get(),
                              reserved=reserved_total(self.items, account), account=account)
        except ValueError as error:
            self.show_error_at(str(error), fields)
            return
        for entry in (self.loan_person_entry, self.loan_amount_entry, self.loan_note_entry):
            clear_entry(entry)
        clear_entry(self.loan_date_entry)
        self.loan_date_entry.insert(0, date.today().strftime("%d.%m.%Y"))
        self.focus()
        if kind == "lent":
            self.done(before, f"{show_chf(loan.amount)} CHF an {loan.person} verliehen")
        else:
            self.done(before, f"{show_chf(loan.amount)} CHF von {loan.person} geliehen")

    def on_repay(self, loan, entry, account=None):
        """Rückzahlung (ganz oder teilweise). Bei mehreren Konten wird zuerst gefragt: welches Konto?"""
        if account is None and self.multi():
            text = entry.get()
            question = ("Auf welches Konto kommt das Geld?" if loan.kind == "lent"
                        else "Von welchem Konto zahlst du zurück?")
            ChooseAccountDialog(self, "Rückzahlung", question, loan.account,
                                lambda chosen: self.repay_on(loan, entry, text, chosen))
            return
        try:
            self.repay_on(loan, entry, entry.get(), account or loan.account)
        except ValueError as error:
            self.show_toast(str(error), ok=False)

    def repay_on(self, loan, entry, text, account):
        """Die Rückzahlung wirklich eintragen. Wirft ValueError (das Fenster zeigt ihn an)."""
        before = self.snapshot()
        amount = repay_loan(self.loans, self.savings, loan.id, text,
                            reserved=reserved_total(self.items, account), account=account)
        loan = next(l for l in self.loans if l.id == loan.id)
        rest = loan.open_amount()
        what = (f"{show_chf(amount)} CHF von {loan.person} zurückbekommen" if loan.kind == "lent"
                else f"{show_chf(amount)} CHF an {loan.person} zurückbezahlt")
        where = f" ({self.name_of(account)})" if self.multi() else ""
        self.done(before, what + where + (f" · noch {show_chf(rest)} offen" if rest else " · erledigt ✓"))
