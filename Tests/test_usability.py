"""Tests für die Verbesserungen nach dem Durchsehen (Papierkorb, Minus-Konten, Umbuchen mit Zurückgelegtem …)."""
from datetime import date

import pytest

from wishlist.logic import (
    add_saving,
    balance,
    delete_item,
    delete_forever,
    delete_saving,
    edit_saving,
    empty_old_trash,
    negative_accounts,
    needs_transfer,
    restore_item,
    transfer,
)
from wishlist.models import Account, Item, Saving
from wishlist.storage import load_items, save_items


DAY = date(2026, 12, 10)


def two_accounts():
    """Kasse (1) mit 2000, Sparkonto (2) mit 3000."""
    accounts = [Account(1, "Kasse", "bar"), Account(2, "Sparkonto", "spar")]
    savings = [Saving(date(2026, 12, 1), 2000.0, "start", account=1),
               Saving(date(2026, 12, 1), 3000.0, "start", account=2)]
    return accounts, savings


def lessons(**reserves):
    return Item(id=1, name="Fahrlektionen", price=4000.0, priority=1, bought=False, reserves=reserves)


# ---------- Papierkorb ----------

def test_delete_moves_wish_to_trash_and_frees_money():
    items, trash = [Item(1, "Helm", 400.0, 1, False, reserved=100)], []
    delete_item(items, 1, trash, today=DAY)
    assert items == [] and trash[0].name == "Helm"
    assert trash[0].deleted_on == DAY and trash[0].reserved == 0


def test_restore_from_trash_gets_new_id_if_needed():
    items = [Item(1, "Neu", 10.0, 1, False)]
    trash = [Item(1, "Helm", 400.0, 1, False, deleted_on=DAY)]
    item = restore_item(items, trash, 1)
    assert item.id == 2 and item.deleted_on is None and trash == [] and len(items) == 2


def test_trash_is_emptied_after_30_days_and_can_be_emptied_by_hand():
    trash = [Item(1, "Alt", 1.0, 1, False, deleted_on=date(2026, 11, 1)),
             Item(2, "Neu", 1.0, 1, False, deleted_on=date(2026, 12, 20))]
    assert empty_old_trash(trash, today=date(2026, 12, 22)) == 1
    assert [item.name for item in trash] == ["Neu"]
    delete_forever(trash, 2)
    assert trash == []


def test_trash_file_keeps_the_date(tmp_path):
    save_items(tmp_path / "trash.csv", [Item(1, "Helm", 400.0, 1, False, deleted_on=DAY)])
    assert load_items(tmp_path / "trash.csv")[0].deleted_on == DAY


# ---------- Konto im Minus (z.B. durch ein Abo) ----------

def test_negative_accounts_are_found():
    accounts, savings = two_accounts()
    savings.append(Saving(DAY, -2012.9, "Netflix", auto=True, account=1))
    assert [(a.name, money) for a, money in negative_accounts(accounts, savings)] == [("Kasse", -12.9)]


def test_account_in_minus_does_not_block_other_actions():
    accounts, savings = two_accounts()
    savings.append(Saving(DAY, -2012.9, "Netflix", auto=True, account=1))     # Kasse jetzt −12.90
    add_saving(savings, -50, "Kino", account=2, day=DAY)
    index = next(i for i, s in enumerate(savings) if s.source == "Kino")
    delete_saving([], savings, index)                                          # geht trotz Kasse im Minus
    edit_saving([], savings, 1, date(2026, 12, 1), 2900, "start")              # Sparkonto-Start ändern geht
    assert round(balance(savings, 1), 2) == -12.9 and balance(savings, 2) == 2900


def test_account_in_minus_cannot_get_worse():
    accounts, savings = two_accounts()
    savings.append(Saving(DAY, -2012.9, "Netflix", auto=True, account=1))
    savings.append(Saving(DAY, 30, "Grosi", account=1))
    index = len(savings) - 1
    with pytest.raises(ValueError, match="Kasse"):
        delete_saving([], savings, index, names={1: "Kasse"})                  # würde noch tiefer ins Minus


# ---------- Umbuchen mit Zurückgelegtem ----------

def test_transfer_with_reserved_moves_the_reservation_along():
    accounts, savings = two_accounts()
    items = [lessons(**{})]
    items[0].set_reserve(1, 2000)                                              # alles auf Kasse zurückgelegt
    with pytest.raises(ValueError, match="Zurückgelegtes mitnehmen"):
        transfer(accounts, items, savings, 1, 2, "2000")
    transfer(accounts, items, savings, 1, 2, "2000", day=DAY, with_reserved=True)
    assert (balance(savings, 1), balance(savings, 2)) == (0, 5000)
    assert items[0].reserves == {2: 2000}


def test_transfer_with_reserved_takes_free_money_first():
    accounts, savings = two_accounts()
    items = [lessons()]
    items[0].set_reserve(2, 2500)                                              # Sparkonto: 500 frei
    transfer(accounts, items, savings, 2, 1, "800", day=DAY, with_reserved=True)
    assert items[0].reserves == {2: 2200, 1: 300}                              # nur 300 Zurückgelegtes wandert


# ---------- Startbetrag ändern ----------

def test_start_amount_can_be_changed_but_stays_a_start_amount():
    accounts, savings = two_accounts()
    index = edit_saving([], savings, 0, date(2026, 12, 1), 2500, "irgendwas")
    assert (savings[index].amount, savings[index].source) == (2500, "start")
    with pytest.raises(ValueError, match="grösser als 0"):
        edit_saving([], savings, 0, date(2026, 12, 1), -5, "start")


# ---------- leistbar, aber umbuchen nötig ----------

def test_needs_transfer_when_no_account_has_the_rest_alone():
    accounts, savings = two_accounts()                                         # 2000 + 3000 = 5000
    item = lessons()
    assert needs_transfer(item, [item], savings, [1, 2])                       # 4000 auf keinem Konto allein
    item.set_reserve(1, 1500)                                                  # Rest 2500: Sparkonto hat 3000
    assert not needs_transfer(item, [item], savings, [1, 2])
    assert not needs_transfer(lessons(), [lessons()], savings, [1])            # ein Konto: nie
