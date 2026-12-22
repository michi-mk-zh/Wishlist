"""Geld verliehen / geliehen und Rückzahlungen."""

from datetime import date

from ..models import Loan, Saving
from .checks import to_number, check_text, parse_day, chf
from .money import INTERNAL_SOURCES, account_problem, balance, reserved_total, check_free_money, insert_saving


# Spezielle Quellen im Kassenbuch – das sind keine normalen Einnahmen/Ausgaben
LOAN_SOURCES = {"lent": "Verliehen", "repaid": "Zurückbekommen", "borrowed": "Geliehen", "payback": "Zurückbezahlt"}


LOAN_CATEGORY = {"lent": "Verliehen", "repaid": "Verliehen", "borrowed": "Geliehen", "payback": "Geliehen"}


def source_label(saving):
    """Lesbarer Name für spezielle Quellen im Kassenbuch (z.B. "bought" -> "Kauf")."""
    return {"bought": "Kauf", "paid": "Teilzahlung", **LOAN_SOURCES, **INTERNAL_SOURCES}.get(saving.source,
                                                                                             saving.source)


def lend_money(loans, savings, person, amount, kind, day=None, note="", reserved=0.0, account=1):
    """Trägt verliehenes ("lent") oder geliehenes ("borrowed") Geld ein. Gibt den neuen Eintrag zurück.

    Das Geld geht wirklich weg bzw. kommt dazu – darum gibt es auch einen Eintrag im Kassenbuch.
    account: über welches Konto; reserved: was auf diesem Konto für Wünsche zurückgelegt ist.
    """
    person = check_text(person, "Person")
    amount = to_number(amount, "Betrag")
    if amount <= 0:
        raise ValueError("Betrag muss grösser als 0 sein.")
    if kind not in ("lent", "borrowed"):
        raise ValueError("kind muss 'lent' oder 'borrowed' sein.")
    day = day if isinstance(day, date) else (parse_day(day) if day else date.today())
    if kind == "lent":
        check_free_money(savings, amount, reserved, account)
    loan = Loan(id=max((loan.id for loan in loans), default=0) + 1, person=person, amount=amount, kind=kind,
                date=day, note=str(note).strip(), account=account)
    loans.append(loan)
    text = person + (f" – {loan.note}" if loan.note else "")
    insert_saving(savings, Saving(day, -amount if kind == "lent" else amount, kind, text,
                                  category=LOAN_CATEGORY[kind], ref=f"loan:{loan.id}", account=account))
    return loan


def repay_loan(loans, savings, loan_id, amount="", day=None, reserved=0.0, account=None):
    """Rückzahlung eintragen. amount leer = alles, was noch offen ist. Gibt den Betrag zurück.

    Bei "lent" bekomme ich Geld zurück (Einnahme), bei "borrowed" zahle ich zurück (Ausgabe).
    account: welches Konto (leer = das Konto, über das das Geld damals ging).
    """
    for loan in loans:
        if loan.id == loan_id:
            open_amount = loan.open_amount()
            amount = open_amount if str(amount).strip() == "" else to_number(amount, "Betrag")
            if amount <= 0:
                raise ValueError("Betrag muss grösser als 0 sein.")
            if amount > open_amount:
                raise ValueError(f"Betrag: Es sind nur noch {chf(open_amount)} CHF offen.")
            account = account or loan.account
            if loan.kind == "borrowed":
                check_free_money(savings, amount, reserved, account)
            day = day if isinstance(day, date) else (parse_day(day) if day else date.today())
            source = "repaid" if loan.kind == "lent" else "payback"
            insert_saving(savings, Saving(day, amount if loan.kind == "lent" else -amount, source, loan.person,
                                          category=LOAN_CATEGORY[source], ref=f"loan:{loan.id}",
                                          account=account))
            loan.repaid = round(loan.repaid + amount, 2)
            return amount
    raise ValueError("Diesen Eintrag gibt es nicht.")


def loan_of(loans, saving):
    """Der Eintrag in "Verliehen", zu dem eine Kassenbuch-Zeile gehört (oder None)."""
    if not saving.ref.startswith("loan:"):
        return None
    loan_id = int(saving.ref.split(":")[1])
    return next((loan for loan in loans if loan.id == loan_id), None)


def delete_loan(items, savings, loans, loan, names=None):
    """Löscht verliehenes/geliehenes Geld samt allen Kassenbuch-Zeilen dazu (auch Rückzahlungen)."""
    ref = f"loan:{loan.id}"
    linked = [saving for saving in savings if saving.ref == ref]
    money_after = round(balance(savings) - sum(saving.amount for saving in linked), 2)
    if money_after < 0:
        raise ValueError(f"Geht nicht: Der Kontostand wäre danach {chf(money_after)} CHF.")
    if money_after < round(reserved_total(items), 2):
        raise ValueError("Geht nicht: Dann wäre weniger Geld da, als für Wünsche zurückgelegt ist.")
    problem = account_problem(items, [saving for saving in savings if saving.ref != ref], names, before=savings)
    if problem:
        raise ValueError("Geht nicht: " + problem)
    savings[:] = [saving for saving in savings if saving.ref != ref]   # [:] ändert die Liste selbst
    loans.remove(loan)
    extra = len(linked) - 1
    return f"Eintrag „{loan.person}“ gelöscht" + (f" (samt {extra} Rückzahlung{'en' if extra > 1 else ''})"
                                                    if extra else "")


def loan_totals(loans):
    """(was man mir noch schuldet, was ich noch schulde) – nur offene Beträge."""
    owed_to_me = sum(loan.open_amount() for loan in loans if loan.kind == "lent")
    i_owe = sum(loan.open_amount() for loan in loans if loan.kind == "borrowed")
    return round(owed_to_me, 2), round(i_owe, 2)
