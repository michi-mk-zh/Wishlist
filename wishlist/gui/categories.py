"""Tab "Kategorien": eigene Kategorien und Budget pro Kategorie."""

from datetime import date

import customtkinter as ctk

from ..logic import (
    add_category, budget_status, daily_allowance, days_left_in_month, month_name, remove_category,
    set_budget,
)
from ..storage import save_settings
from .helpers import clear_entry, plural, show_chf
from .theme import (
    BUDGET_OK, BUDGET_OVER, BUDGET_WARN, GREEN, GREY_TEXT, HOVER, ORANGE, PANEL, RED_TEXT, ROW_ODD,
)
from .widgets import make_icon, Tooltip


class CategoriesMixin:
    """Tab "Kategorien": eigene Kategorien und Budget pro Kategorie.

    Teil von WishlistApp (siehe app.py) – darum ist self hier das Hauptfenster.
    """

    def build_budget_tab(self, tab):
        """Tab "Kategorien": eigene Kategorien anlegen/löschen und pro Kategorie ein Monatsbudget."""
        budget = ctk.CTkScrollableFrame(tab, fg_color=PANEL)
        budget.pack(fill="both", expand=True)
        self.budget_head = ctk.CTkLabel(budget, text="", text_color=GREY_TEXT, anchor="w")
        self.budget_head.pack(fill="x", padx=10, pady=(10, 0))
        self.budget_day = ctk.CTkLabel(budget, text="", anchor="w", font=ctk.CTkFont(size=24, weight="bold"))
        self.budget_day.pack(fill="x", padx=10)
        self.budget_day_caption = ctk.CTkLabel(budget, text="", text_color=GREY_TEXT, anchor="w", justify="left",
                                               wraplength=280, font=ctk.CTkFont(size=13))
        self.budget_day_caption.pack(fill="x", padx=10)

        # Neue Kategorie anlegen
        ctk.CTkLabel(budget, text="Neue Kategorie", font=ctk.CTkFont(size=14, weight="bold")
                     ).pack(anchor="w", padx=10, pady=(14, 0))
        self.new_category_entry = self.make_field(budget, "Name", "z.B. Töff-Benzin")
        self.new_category_entry.bind("<Return>", lambda event: self.on_add_category())
        ctk.CTkButton(budget, text="Kategorie hinzufügen", height=36, image=make_icon("plus"), compound="left",
                      command=self.on_add_category).pack(fill="x", padx=10, pady=(8, 0))

        # Budget festlegen
        ctk.CTkLabel(budget, text="Budget festlegen (pro Monat)",
                     font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=10, pady=(16, 0))
        ctk.CTkLabel(budget, text="Kategorie", text_color=GREY_TEXT).pack(anchor="w", padx=10, pady=(6, 2))
        self.budget_combo = ctk.CTkComboBox(budget, values=self.categories, height=36, state="readonly")
        self.budget_combo.set(self.categories[0] if self.categories else "")
        self.budget_combo.pack(fill="x", padx=10)
        self.budget_entry = self.make_field(budget, "Betrag pro Monat (CHF, 0 = kein Budget)", "z.B. 150")
        self.budget_entry.bind("<Return>", lambda event: self.on_set_budget())
        ctk.CTkButton(budget, text="Budget speichern", height=36, image=make_icon("check"), compound="left",
                      command=self.on_set_budget).pack(fill="x", padx=10, pady=(8, 0))

        # Alle Kategorien mit Budget-Stand
        ctk.CTkLabel(budget, text="Meine Kategorien", font=ctk.CTkFont(size=14, weight="bold")
                     ).pack(anchor="w", padx=10, pady=(16, 0))
        self.budget_list = ctk.CTkFrame(budget, fg_color="transparent")
        self.budget_list.pack(fill="x", padx=6, pady=(4, 10))

    def update_budget(self):
        """Tab "Kategorien" neu anzeigen: pro-Tag-Betrag und alle Kategorien mit ihrem Budget."""
        for child in self.budget_list.winfo_children():
            child.destroy()
        # Auswahllisten überall auf den neuesten Stand bringen
        for combo in (self.category_combo, self.budget_combo, self.ledger_view.set_combo, self.item_category_combo):
            combo.configure(values=self.categories)
        if self.budget_combo.get() not in self.categories:
            self.budget_combo.set(self.categories[0] if self.categories else "")

        today = date.today()
        self.budget_head.configure(text=f"{month_name(today)} · noch {plural(days_left_in_month(today), 'Tag', 'Tage')}")
        rows = {row["category"]: row for row in budget_status(self.savings, self.budgets)}
        if rows:
            self.budget_day.configure(text=f"{show_chf(daily_allowance(self.savings, self.budgets))} CHF pro Tag")
            self.budget_day_caption.configure(text="kannst du bis Ende Monat noch ausgeben (alle Budgets zusammen)")
        else:
            self.budget_day.configure(text="Noch kein Budget")
            self.budget_day_caption.configure(text="Lege unten fest, wie viel du pro Monat für eine Kategorie "
                                                   "ausgeben willst, z.B. Ausgang 150 CHF.")

        if not self.categories:
            ctk.CTkLabel(self.budget_list, text="Noch keine Kategorien. Lege oben eine an.",
                         text_color=GREY_TEXT).pack(anchor="w", padx=4)
        for name in self.categories:
            row = rows.get(name)
            box = ctk.CTkFrame(self.budget_list, fg_color=ROW_ODD)
            box.pack(fill="x", pady=3)
            top = ctk.CTkFrame(box, fg_color="transparent")
            top.pack(fill="x", padx=10, pady=6 if row is None else (6, 0))
            ctk.CTkLabel(top, text=name, font=ctk.CTkFont(size=14, weight="bold")).pack(side="left")
            delete = ctk.CTkButton(top, text="×", width=28, height=28, fg_color="transparent", hover_color=HOVER,
                                   text_color=GREY_TEXT, command=lambda c=name: self.on_remove_category(c))
            delete.pack(side="right")
            Tooltip(delete, f"Kategorie „{name}“ löschen")
            if row is None:
                ctk.CTkLabel(top, text="kein Budget", text_color=GREY_TEXT).pack(side="right", padx=6)
                continue
            ctk.CTkLabel(top, text=f"{show_chf(row['spent'])} von {show_chf(row['budget'])}").pack(side="right", padx=6)
            color = {"ok": BUDGET_OK, "warn": BUDGET_WARN, "over": BUDGET_OVER}[row["state"]]
            bar = ctk.CTkProgressBar(box, height=10, progress_color=color)
            bar.set(min(1.0, row["share"]))
            bar.pack(fill="x", padx=10, pady=(4, 0))
            # Symbol + Text, nicht nur die Farbe des Balkens
            if row["state"] == "over":
                text, text_color = f"! überzogen um {show_chf(-row['left'])} CHF", RED_TEXT
            elif row["state"] == "warn":
                text, text_color = f"⚠ fast aufgebraucht · noch {show_chf(row['left'])} CHF", ORANGE
            else:
                text, text_color = f"✓ noch {show_chf(row['left'])} CHF · {show_chf(row['per_day'])} pro Tag", GREEN
            ctk.CTkLabel(box, text=text, text_color=text_color, anchor="w",
                         font=ctk.CTkFont(size=13, weight="bold")).pack(fill="x", padx=10, pady=(2, 6))

    def on_add_category(self):
        self.clear_field_error(self.new_category_entry)
        try:
            name = add_category(self.categories, self.new_category_entry.get())
        except ValueError as error:
            self.show_field_error(self.new_category_entry, str(error))
            return
        save_settings(self.settings_file, self.settings)
        clear_entry(self.new_category_entry)
        self.update_budget()
        self.show_toast(f"Kategorie „{name}“ hinzugefügt")

    def on_remove_category(self, name):
        """Kategorie aus der Auswahl löschen (samt Budget). Alte Einträge behalten ihre Kategorie."""
        remove_category(self.categories, name)
        self.budgets.pop(name, None)
        save_settings(self.settings_file, self.settings)
        self.update_budget()
        self.show_toast(f"Kategorie „{name}“ gelöscht (alte Einträge behalten sie)")

    def on_set_budget(self):
        self.clear_field_error(self.budget_entry)
        category = self.budget_combo.get()
        try:
            set_budget(self.budgets, category, self.budget_entry.get())
        except ValueError as error:
            self.show_field_error(self.budget_entry, str(error))
            return
        save_settings(self.settings_file, self.settings)
        clear_entry(self.budget_entry)
        self.update_budget()
        if category in self.budgets:
            self.show_toast(f"Budget {category}: {show_chf(self.budgets[category])} CHF pro Monat")
        else:
            self.show_toast(f"Budget {category} gelöscht")
