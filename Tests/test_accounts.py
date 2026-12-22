"""Tests für mehrere Konten (v1.1): anlegen, umbuchen, archivieren, Wünsche und alte Daten."""
from datetime import date

import pytest

from wishlist.logic import (
    account_label,
    account_overview,
    account_problem,
    add_account,
    add_recurring,
    add_saving,
    apply_recurring,
    archive_account,
    available_for,
    balance,
    balance_by_month,
    delete_saving,
    edit_saving,
    filter_savings,
    has_many,
    lend_money,
    mark_bought,
    month_overview,
    pay_part,
    release,
    rename_account,
    repay_loan,
    reserve,
    restore_account,
    spending_by_category,
    transfer,
)
from wishlist.models import Account, Item, Saving
from wishlist.storage import load_accounts, load_items, load_savings, save_accounts, save_items, save_savings


DAY = date(2026, 12, 10)


def three_accounts():
    """Bankkonto (1) mit 1000, Sparkonto (2) mit 500, Bargeld (3) mit 50."""
    accounts = [Account(1, "Bankkonto", "bank"), Account(2, "Sparkonto", "spar"), Account(3, "Bargeld", "bar")]
    savings = [Saving(date(2026, 12, 1), 1000.0, "Lohn", account=1),
               Saving(date(2026, 12, 1), 500.0, "start", account=2),
               Saving(date(2026, 12, 1), 50.0, "Grosi", account=3)]
    return accounts, savings


def helmet(**reserves):
    """Helm für 400 CHF. helmet(spar=100) = 100 auf dem Sparkonto zurückgelegt."""
    ids = {"bank": 1, "spar": 2, "bar": 3}
    return Item(id=1, name="Helm", price=400.0, priority=1, bought=False,
                reserves={ids[name]: amount for name, amount in reserves.items()})


# ---------- Alte Daten ----------

def test_without_accounts_file_there_is_one_account(tmp_path):
    accounts = load_accounts(tmp_path / "accounts.csv")
    assert [(a.id, a.name, a.kind) for a in accounts] == [(1, "Mein Konto", "bank")]


def test_old_savings_belong_to_account_1(tmp_path):
    path = tmp_path / "savings.csv"
    path.write_text("date,amount,source,note,auto\n2026-12-01,20.00,Taschengeld,,no\n", encoding="utf-8")
    assert load_savings(path)[0].account == 1


def test_old_reserved_money_lies_on_account_1(tmp_path):
    path = tmp_path / "items.csv"
    path.write_text("id,item,price,priority,bought,note,for,reserved\n1,Helm,400,1,no,,,50\n", encoding="utf-8")
    assert load_items(path)[0].reserves == {1: 50.0}


def test_first_v11_format_with_reserve_account_is_read(tmp_path):
    path = tmp_path / "items.csv"
    path.write_text("id,item,price,priority,bought,note,for,reserved,reserve_account\n1,Helm,400,1,no,,,50,2\n",
                    encoding="utf-8")
    assert load_items(path)[0].reserves == {2: 50.0}


def test_reserves_on_several_accounts_are_saved(tmp_path):
    item = helmet(bank=150, spar=100)
    assert item.reserved == 250
    save_items(tmp_path / "items.csv", [item])
    loaded = load_items(tmp_path / "items.csv")[0]
    assert loaded.reserves == {1: 150, 2: 100} and loaded.reserved == 250


def test_accounts_and_account_column_are_saved(tmp_path):
    accounts, savings = three_accounts()
    accounts[2].archived = True
    save_accounts(tmp_path / "accounts.csv", accounts)
    save_savings(tmp_path / "savings.csv", savings)
    assert load_accounts(tmp_path / "accounts.csv") == accounts
    assert [s.account for s in load_savings(tmp_path / "savings.csv")] == [1, 2, 3]


# ---------- Konten anlegen und ändern ----------

def test_add_account_with_start_amount():
    accounts, savings = three_accounts()
    account = add_account(accounts, savings, "  Twint ", "andere", "25,50", day=DAY)
    assert (account.id, account.name, account.kind) == (4, "Twint", "andere")
    assert balance(savings, 4) == 25.5
    assert savings[-1].source == "start"


def test_add_account_without_start_amount_adds_no_entry():
    accounts, savings = three_accounts()
    add_account(accounts, savings, "Kässeli", "bar")
    assert len(savings) == 3


@pytest.mark.parametrize("name, start, message", [
    ("", "", "Name darf nicht leer sein"),
    ("bankkonto", "", "Name: Ein Konto"),       # gibt es schon (Gross/klein egal)
    ("Neu", "-5", "Startbetrag darf nicht negativ"),
])
def test_add_account_checks_input(name, start, message):
    accounts, savings = three_accounts()
    with pytest.raises(ValueError, match=message):
        add_account(accounts, savings, name, "bank", start)


def test_rename_account_and_name_must_stay_unique():
    accounts, savings = three_accounts()
    rename_account(accounts, 3, "Portemonnaie")
    assert accounts[2].name == "Portemonnaie"
    with pytest.raises(ValueError, match="gibt es schon"):
        rename_account(accounts, 3, "Sparkonto")


def test_has_many_counts_only_active_accounts():
    accounts, savings = three_accounts()
    assert has_many(accounts)
    accounts[1].archived = accounts[2].archived = True
    assert not has_many(accounts)


# ---------- Geld pro Konto ----------

def test_spending_is_checked_per_account():
    accounts, savings = three_accounts()
    with pytest.raises(ValueError, match="nicht da"):
        add_saving(savings, -60, "Kino", account=3)      # Bargeld hat nur 50
    add_saving(savings, -60, "Kino", account=1, day=DAY)
    assert balance(savings, 1) == 940


def test_overview_per_account():
    accounts, savings = three_accounts()
    items = [helmet(spar=100)]
    rows = account_overview(accounts, items, savings)
    assert [(r["account"].name, r["balance"], r["reserved"], r["free"]) for r in rows] == [
        ("Bankkonto", 1000, 0, 1000), ("Sparkonto", 500, 100, 400), ("Bargeld", 50, 0, 50)]


# ---------- Umbuchen ----------

def test_transfer_moves_money_and_total_stays_the_same():
    accounts, savings = three_accounts()
    transfer(accounts, [], savings, 1, 3, "100", day=DAY, note="Bancomat")
    assert (balance(savings, 1), balance(savings, 3), balance(savings)) == (900, 150, 1550)
    out, into = [s for s in savings if s.source == "transfer"]
    assert out.ref == into.ref == "transfer:1"
    assert account_label(savings, out, {1: "Bankkonto", 3: "Bargeld"}) == "Bankkonto → Bargeld"


@pytest.mark.parametrize("from_id, to_id, amount, message", [
    (1, 1, "10", "verschiedene Konten"),
    (3, 1, "60", "nur 50.00 CHF frei"),
    (1, 2, "0", "grösser als 0"),
])
def test_transfer_checks_input(from_id, to_id, amount, message):
    accounts, savings = three_accounts()
    with pytest.raises(ValueError, match=message):
        transfer(accounts, [], savings, from_id, to_id, amount)


def test_transfer_cannot_take_reserved_money():
    accounts, savings = three_accounts()
    items = [helmet(spar=400)]                                       # Sparkonto: 500, davon 400 zurückgelegt
    with pytest.raises(ValueError, match="zurückgelegt"):
        transfer(accounts, items, savings, 2, 1, "150")


def test_transfer_is_no_income_or_expense():
    accounts, savings = three_accounts()
    transfer(accounts, [], savings, 1, 2, "300", day=DAY)
    december = balance_by_month(savings, 1)[0]
    assert (december["income"], december["expense"], december["balance"]) == (1050, 0, 1550)
    assert spending_by_category(savings) == []
    assert month_overview(savings, "2026-12")["count"] == 2   # Lohn und Grosi, ohne Start/Umbuchung


def test_ledger_shows_transfer_once_for_all_accounts():
    accounts, savings = three_accounts()
    transfer(accounts, [], savings, 1, 3, "100", day=DAY)
    assert len(filter_savings(savings)) == 4                        # 3 Einträge + 1 Umbuchung
    assert [s.amount for i, s in filter_savings(savings, account=3)] == [50, 100]
    assert len(filter_savings(savings, kind="Einnahmen")) == 2       # Umbuchung + Start nicht dabei


def test_deleting_a_transfer_removes_both_halves():
    accounts, savings = three_accounts()
    transfer(accounts, [], savings, 1, 3, "100", day=DAY)
    index = next(i for i, s in enumerate(savings) if s.source == "transfer")
    delete_saving([], savings, index)
    assert len(savings) == 3 and balance(savings, 3) == 50


def test_cannot_delete_transfer_if_money_is_already_spent():
    accounts, savings = three_accounts()
    transfer(accounts, [], savings, 1, 3, "100", day=DAY)
    add_saving(savings, -120, "Kino", account=3, day=DAY)            # braucht das umgebuchte Geld
    index = next(i for i, s in enumerate(savings) if s.source == "transfer")
    with pytest.raises(ValueError, match="Bargeld"):
        delete_saving([], savings, index, names={1: "Bankkonto", 3: "Bargeld"})


def test_edit_entry_can_move_it_to_another_account():
    accounts, savings = three_accounts()
    index = edit_saving([], savings, 2, DAY, 50, "Grosi", account=1)
    assert savings[index].account == 1 and balance(savings, 3) == 0


def test_edit_entry_keeps_every_account_positive():
    accounts, savings = three_accounts()
    add_saving(savings, -40, "Kino", account=3, day=DAY)
    index = next(i for i, s in enumerate(savings) if s.source == "Grosi")
    with pytest.raises(ValueError, match="Konto 3"):
        edit_saving([], savings, index, DAY, 50, "Grosi", account=1)  # dann wäre Bargeld bei −40


# ---------- Wünsche ----------

def test_reserve_on_several_accounts_for_one_wish():
    accounts, savings = three_accounts()
    items = [helmet()]
    reserve(items, savings, 1, 100, account=2)
    reserve(items, savings, 1, 50, account=3)
    reserve(items, savings, 1, 20, account=2)
    assert items[0].reserves == {2: 120, 3: 50} and items[0].reserved == 170
    with pytest.raises(ValueError, match="Mehr als der Preis"):
        reserve(items, savings, 1, 300, account=1)                   # zusammen wären es 470 > 400
    assert release(items, 1, account=3) == 50 and items[0].reserves == {2: 120}
    release(items, 1)
    assert items[0].reserves == {} and items[0].reserved == 0


def test_reserve_checks_the_chosen_account():
    accounts, savings = three_accounts()
    with pytest.raises(ValueError, match="Frei sind nur 50.00"):
        reserve([helmet()], savings, 1, 60, account=3)


def test_buy_pays_reserved_parts_and_rest_from_chosen_account():
    accounts, savings = three_accounts()
    items = [helmet(spar=200, bar=50)]
    with pytest.raises(ValueError, match="fehlen noch 150.00"):
        mark_bought(items, savings, 1, account=3)                   # Rest 150, auf Bargeld ist nichts mehr frei
    mark_bought(items, savings, 1, account=1)
    paid = {s.account: s.amount for s in savings if s.source == "bought"}
    assert paid == {1: -150, 2: -200, 3: -50}                        # eine Zeile pro Konto
    assert balance(savings) == 1150 and items[0].reserves == {}


def test_buy_with_everything_reserved_on_two_accounts():
    accounts, savings = three_accounts()
    items = [helmet(bank=200, spar=200)]
    mark_bought(items, savings, 1, account=3)                        # nichts mehr nötig von Bargeld
    assert (balance(savings, 1), balance(savings, 2), balance(savings, 3)) == (800, 300, 50)


def test_undo_and_delete_remove_all_parts_of_a_purchase():
    from wishlist.logic import unmark_bought
    accounts, savings = three_accounts()
    items = [helmet(bank=200, spar=200)]
    mark_bought(items, savings, 1, account=1)
    unmark_bought(items, savings, 1)
    assert len(savings) == 3 and not items[0].bought
    mark_bought(items, savings, 1, account=1)
    index = next(i for i, s in enumerate(savings) if s.source == "bought")
    delete_saving(items, savings, index)
    assert len(savings) == 3 and not items[0].bought


def test_available_for_counts_reserved_only_on_its_account():
    accounts, savings = three_accounts()
    items = [helmet(spar=300)]
    assert available_for(items[0], items, savings, 2) == 500
    assert available_for(items[0], items, savings, 1) == 1000
    assert available_for(items[0], items, savings) == 1550          # alle Konten zusammen


def test_pay_part_uses_reserve_only_on_same_account():
    accounts, savings = three_accounts()
    items = [helmet(spar=100)]
    pay_part(items, savings, 1, 80, account=1)
    assert items[0].reserved == 100                                  # Sparkonto-Geld bleibt zurückgelegt
    pay_part(items, savings, 1, 80, account=2)
    assert items[0].reserved == 20 and balance(savings, 2) == 420


# ---------- Wiederkehrend und verliehen ----------

def test_recurring_goes_to_its_account():
    recurring, savings = [], []
    add_recurring(recurring, 500, "Lohn", "month", start=date(2026, 11, 25), account=2)
    apply_recurring(recurring, savings, today=date(2026, 12, 25))
    assert [(s.amount, s.account) for s in savings] == [(500, 2)]


def test_loan_and_repayment_use_the_account():
    accounts, savings = three_accounts()
    loans = []
    with pytest.raises(ValueError, match="nicht frei"):
        lend_money(loans, savings, "Luca", 80, "lent", DAY, account=3)
    loan = lend_money(loans, savings, "Luca", 30, "lent", DAY, account=3)
    repay_loan(loans, savings, loan.id, "", DAY)
    assert balance(savings, 3) == 50 and savings[-1].account == 3


# ---------- Archivieren ----------

def test_archive_moves_money_wishes_and_recurring():
    accounts, savings = three_accounts()
    items = [helmet(spar=100, bank=50)]
    recurring = []
    add_recurring(recurring, 50, "Zins", "month", account=2)
    result = archive_account(accounts, items, savings, recurring, [], 2, 1, day=DAY)
    assert result == {"moved": 500, "wishes": 1, "recurring": 1}
    assert accounts[1].archived
    assert (balance(savings, 2), balance(savings, 1), balance(savings)) == (0, 1500, 1550)
    assert items[0].reserves == {1: 150} and recurring[0].account == 1
    assert account_problem(items, savings) is None


def test_last_account_cannot_be_archived():
    accounts = [Account(1, "Mein Konto"), Account(2, "Alt", archived=True)]
    with pytest.raises(ValueError):
        archive_account(accounts, [], [], [], [], 1, 2)


def test_archived_account_can_be_restored_and_not_used_before():
    accounts, savings = three_accounts()
    archive_account(accounts, [], savings, [], [], 3, 1, day=DAY)
    with pytest.raises(ValueError, match="Archivierte"):
        transfer(accounts, [], savings, 1, 3, "10")
    restore_account(accounts, 3)
    transfer(accounts, [], savings, 1, 3, "10", day=DAY)
    assert balance(savings, 3) == 10
