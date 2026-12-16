"""Tests für sicheres Speichern, kaputte Dateien und verliehenes/geliehenes Geld."""
from datetime import date, datetime

import pytest

from wishlist.logic import (
    balance,
    delete_saving,
    edit_saving,
    lend_money,
    loan_totals,
    repay_loan,
    spending_by_category,
)
from wishlist.models import Loan, Saving
from wishlist.storage import (
    DataError,
    check_data,
    load_items,
    load_loans,
    make_backup,
    newest_good_backup,
    save_items,
    save_loans,
)


def make_money():
    return [Saving(date(2026, 12, 1), 200.0, "Lohn")]


# ---------- Sicheres Speichern ----------

def test_save_leaves_no_temp_file(tmp_path):
    save_items(tmp_path / "items.csv", [])
    assert (tmp_path / "items.csv").exists()
    assert not (tmp_path / "items.csv.tmp").exists()


def test_broken_file_gives_clear_error(tmp_path):
    path = tmp_path / "items.csv"
    path.write_text("id,item,price,priority,bought\n1,Helm,viel,1,no\n", encoding="utf-8")
    with pytest.raises(DataError) as error:
        load_items(path)
    assert "Zeile 2" in str(error.value)


def test_check_data_and_newest_good_backup(tmp_path):
    good = "id,item,price,priority,bought\n1,Helm,40,1,no\n"
    (tmp_path / "items.csv").write_text(good, encoding="utf-8")
    make_backup(tmp_path, now=datetime(2026, 12, 16, 9, 0))           # gutes Backup
    (tmp_path / "items.csv").write_text("id,item\nkaputt\n", encoding="utf-8")
    make_backup(tmp_path, now=datetime(2026, 12, 16, 10, 0))          # neueres, aber kaputt
    assert check_data(tmp_path) is not None
    assert newest_good_backup(tmp_path).name == "2026-12-16_09-00-00"


# ---------- Geld verliehen / geliehen ----------

def test_lend_money_takes_money_and_is_not_spending():
    loans, savings = [], make_money()
    lend_money(loans, savings, " Luca ", "50", "lent", note="Kino")
    assert loans[0].person == "Luca"
    assert balance(savings) == 150
    assert savings[-1].source == "lent" and savings[-1].ref == "loan:1"
    assert spending_by_category(savings) == []                         # zählt nicht als Ausgabe
    assert loan_totals(loans) == (50, 0)


def test_lend_not_more_than_free_money():
    with pytest.raises(ValueError):
        lend_money([], make_money(), "Luca", 150, "lent", reserved=100)


def test_repay_partly_and_rest():
    loans, savings = [], make_money()
    lend_money(loans, savings, "Luca", 50, "lent")
    assert repay_loan(loans, savings, 1, "20") == 20
    assert loans[0].open_amount() == 30
    assert repay_loan(loans, savings, 1) == 30                         # leer = alles Offene
    assert balance(savings) == 200
    with pytest.raises(ValueError):
        repay_loan(loans, savings, 1, 5)                               # nichts mehr offen


def test_borrowed_money_comes_in_and_paying_back_goes_out():
    loans, savings = [], make_money()
    lend_money(loans, savings, "Papa", 100, "borrowed")
    assert balance(savings) == 300
    assert loan_totals(loans) == (0, 100)
    repay_loan(loans, savings, 1, 100)
    assert balance(savings) == 200
    assert savings[-1].source == "payback"


def test_delete_repayment_opens_loan_again():
    loans, savings = [], make_money()
    lend_money(loans, savings, "Luca", 50, "lent")
    repay_loan(loans, savings, 1, 20)
    delete_saving([], savings, len(savings) - 1, loans)
    assert loans[0].open_amount() == 50


def test_delete_lent_entry_removes_loan_and_repayments():
    loans, savings = [], make_money()
    lend_money(loans, savings, "Luca", 50, "lent")
    repay_loan(loans, savings, 1, 20)
    message = delete_saving([], savings, 1, loans)
    assert loans == []
    assert [s.source for s in savings] == ["Lohn"]
    assert "Rückzahlung" in message


def test_edit_loan_entry_keeps_amount():
    loans, savings = [], make_money()
    lend_money(loans, savings, "Luca", 50, "lent")
    edit_saving([], savings, 1, "05.12.2026", "-999", "x", "neu", "Verliehen")
    assert savings[1].amount == -50 and savings[1].source == "lent"


def test_save_and_load_loans(tmp_path):
    loans = [Loan(id=1, person="Luca", amount=50.0, kind="lent", date=date(2026, 12, 3), note="Kino", repaid=20.0)]
    save_loans(tmp_path / "loans.csv", loans)
    assert load_loans(tmp_path / "loans.csv") == loans
