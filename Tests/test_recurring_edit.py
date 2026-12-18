"""Tests: wiederkehrende Einträge ändern, pausieren und stoppen."""

from datetime import date

import pytest

from wishlist.logic import (
    apply_recurring, delete_recurring, edit_recurring, recurring_text, set_paused, subscription_costs,
)
from wishlist.models import Recurring, Saving
from wishlist.storage import load_recurring, save_recurring

TODAY = date(2026, 12, 18)


def make():
    return [Recurring(1, 20.0, "Taschengeld", "week", date(2026, 12, 20)),
            Recurring(2, -25.0, "Salt", "month", date(2027, 1, 5))]


def test_edit_changes_amount_and_rhythm():
    recurring = make()
    entry = edit_recurring(recurring, 1, "30", "Lohn", "month", "25.01.2027", "Lehre", "Lohn", today=TODAY)
    assert (entry.amount, entry.source, entry.every, entry.next) == (30.0, "Lohn", "month", date(2027, 1, 25))
    assert entry.note == "Lehre" and entry.category == "Lohn"


@pytest.mark.parametrize("amount, day, start", [
    ("0", "25.01.2027", "Betrag"),
    ("abc", "25.01.2027", "Betrag"),
    ("30", "", "Datum"),
    ("30", "18.12.2026", "Datum"),     # heute: würde sofort eingetragen
    ("30", "1.1.2020", "Datum"),
])
def test_edit_rejects_bad_input(amount, day, start):
    recurring = make()
    with pytest.raises(ValueError) as error:
        edit_recurring(recurring, 1, amount, "Lohn", "week", day, today=TODAY)
    assert str(error.value).startswith(start)
    assert recurring[0].amount == 20.0      # nichts geändert


def test_edit_unknown_id():
    with pytest.raises(ValueError):
        edit_recurring(make(), 99, "5", "x", "week", "1.1.2027", today=TODAY)


def test_paused_is_not_applied_and_not_counted():
    recurring = make()
    set_paused(recurring, 2, True)
    savings = []
    added = apply_recurring(recurring, savings, today=date(2027, 3, 1))
    assert all(saving.source == "Taschengeld" for saving in added)
    assert subscription_costs(recurring) == (0.0, 0.0)
    assert "pausiert" in recurring_text(recurring[1])


def test_resume_skips_paused_time():
    recurring = make()
    set_paused(recurring, 1, True)
    entry = set_paused(recurring, 1, False, today=date(2027, 2, 1))
    assert entry.next == date(2027, 2, 7)           # erste Woche ab heute, nichts nachgetragen
    savings = []
    assert apply_recurring(recurring[:1], savings, today=date(2027, 2, 1)) == []


def test_stop_keeps_old_entries():
    recurring = make()
    savings = [Saving(date(2026, 12, 13), 20.0, "Taschengeld", auto=True)]
    delete_recurring(recurring, 1)
    assert [entry.id for entry in recurring] == [2]
    assert len(savings) == 1


def test_paused_is_saved(tmp_path):
    path = tmp_path / "recurring.csv"
    recurring = make()
    set_paused(recurring, 2, True)
    save_recurring(path, recurring)
    assert [entry.paused for entry in load_recurring(path)] == [False, True]


def test_old_file_without_paused_column(tmp_path):
    path = tmp_path / "recurring.csv"
    path.write_text("id,amount,source,every,next,note,category\n1,20.00,TG,week,2026-12-20,,\n", encoding="utf-8")
    assert load_recurring(path)[0].paused is False
