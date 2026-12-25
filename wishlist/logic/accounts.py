"""Mehrere Konten: anlegen, umbenennen, umbuchen, archivieren.

Jeder Kassenbuch-Eintrag gehört zu genau einem Konto (Saving.account = id des Kontos).
Der Stand eines Kontos ist einfach die Summe seiner Einträge.
Eine Umbuchung besteht aus zwei Einträgen mit derselben ref ("transfer:3"):
minus auf dem einen Konto, plus auf dem anderen – zusammen also 0.
"""

from datetime import date

from ..models import Account, Saving
from .checks import check_text, chf, parse_day, to_number
from .ledger import transfer_partner
from .money import balance, insert_saving, reserved_total


KINDS = {"bank": "Bankkonto", "spar": "Sparkonto", "bar": "Bargeld", "andere": "Andere (z.B. Twint)"}


def active_accounts(accounts):
    """Alle Konten, die nicht archiviert sind (in der Reihenfolge, wie man sie angelegt hat)."""
    return [account for account in accounts if not account.archived]


def find_account(accounts, account_id):
    for account in accounts:
        if account.id == account_id:
            return account
    raise ValueError("Dieses Konto gibt es nicht.")


def account_names(accounts):
    """{id: Name} – für Meldungen und Anzeigen."""
    return {account.id: account.name for account in accounts}


def has_many(accounts):
    """True, wenn es mehr als ein aktives Konto gibt (sonst sieht die App aus wie früher)."""
    return len(active_accounts(accounts)) > 1


def account_overview(accounts, items, savings, archived=False):
    """Pro Konto: Stand, zurückgelegt und frei. Liste von Dictionaries.

    archived=True: die archivierten Konten statt der aktiven.
    """
    result = []
    for account in accounts:
        if account.archived != archived:
            continue
        money = round(balance(savings, account.id), 2)
        reserved = round(reserved_total(items, account.id), 2)
        result.append({"account": account, "balance": money, "reserved": reserved,
                       "free": round(money - reserved, 2)})
    return result


def check_name(accounts, name, skip_id=None):
    """Name prüfen: nicht leer und nicht doppelt (Gross/klein egal, archivierte Konten zählen auch)."""
    name = check_text(name, "Name")
    for account in accounts:
        if account.id != skip_id and account.name.strip().lower() == name.lower():
            raise ValueError(f"Name: Ein Konto „{name}“ gibt es schon.")
    return name


def check_kind(kind):
    if kind not in KINDS:
        raise ValueError("Art: Bitte Bankkonto, Sparkonto, Bargeld oder Andere wählen.")
    return kind


def add_account(accounts, savings, name, kind="bank", start="", day=None):
    """Legt ein neues Konto an. Gibt es zurück.

    start: Geld, das schon dort liegt (leer oder 0 = nichts). Es kommt als "Startbetrag" ins Kassenbuch –
    das zählt zum Kontostand, aber nicht als Einnahme.
    """
    name = check_name(accounts, name)
    kind = check_kind(kind)
    amount = to_number(start, "Startbetrag") if str(start).strip() else 0.0
    if amount < 0:
        raise ValueError("Startbetrag darf nicht negativ sein.")
    day = day if isinstance(day, date) else (parse_day(day) if day else date.today())
    account = Account(id=max((a.id for a in accounts), default=0) + 1, name=name, kind=kind)
    accounts.append(account)
    if amount > 0:
        insert_saving(savings, Saving(day, amount, "start", "", account=account.id))
    return account


def rename_account(accounts, account_id, name):
    account = find_account(accounts, account_id)
    account.name = check_name(accounts, name, skip_id=account_id)
    return account


def set_account_kind(accounts, account_id, kind):
    account = find_account(accounts, account_id)
    account.kind = check_kind(kind)
    return account


def next_transfer_ref(savings):
    numbers = [int(s.ref.split(":")[1]) for s in savings if s.ref.startswith("transfer:")]
    return f"transfer:{max(numbers, default=0) + 1}"


def reconcile(savings, account, actual, day=None):
    """Kontostand abgleichen: `actual` ist, was wirklich auf dem Konto ist (Bank-App, Portemonnaie …).

    Den Unterschied trägt die App als "Korrektur" ein (zählt nicht als Einnahme/Ausgabe in der Statistik).
    Gibt den Unterschied zurück (+ = es war mehr da, − = weniger) – 0.0, wenn es schon stimmt.
    Wirft einen ValueError bei ungültiger Eingabe oder negativem Betrag.
    """
    actual = to_number(actual, "Kontostand")
    if actual < 0:
        raise ValueError("Kontostand: Ein Konto kann nicht im Minus sein.")
    difference = round(actual - balance(savings, account), 2)
    if abs(difference) < 0.005:
        return 0.0
    note = f"Abgleich: wirklich {chf(actual)} CHF"
    insert_saving(savings, Saving(day or date.today(), difference, "correction", note, account=account))
    return difference


def transfer(accounts, items, savings, from_id, to_id, amount, day=None, note="", with_reserved=False):
    """Geld von einem Konto auf ein anderes verschieben (z.B. Bancomat: Bank -> Bargeld).

    Zählt nicht als Einnahme oder Ausgabe; das Total bleibt gleich. Gibt den Betrag zurück.
    Normal kann man nur verschieben, was auf dem Konto frei ist (nicht für Wünsche zurückgelegt).
    with_reserved=True: Zurückgelegtes darf mit – es bleibt für dieselben Wünsche zurückgelegt,
    liegt danach aber auf dem neuen Konto (zuerst wird das freie Geld genommen).
    """
    source = find_account(accounts, from_id)
    target = find_account(accounts, to_id)
    if source.archived or target.archived:
        raise ValueError("Konto: Archivierte Konten kann man nicht verwenden.")
    if from_id == to_id:
        raise ValueError("Konto: Von und Nach müssen verschiedene Konten sein.")
    amount = to_number(amount, "Betrag")
    if amount <= 0:
        raise ValueError("Betrag muss grösser als 0 sein.")
    money = round(balance(savings, from_id), 2)
    reserved = round(reserved_total(items, from_id), 2)
    free = round(money - reserved, 2)
    if with_reserved:
        if amount > money:
            raise ValueError(f"Betrag: Auf „{source.name}“ sind nur {chf(money)} CHF.")
    elif amount > free:
        extra = (f" ({chf(reserved)} CHF sind dort für Wünsche zurückgelegt – setz das Häkchen "
                 "„Zurückgelegtes mitnehmen“)") if reserved else ""
        raise ValueError(f"Betrag: Auf „{source.name}“ sind nur {chf(free)} CHF frei{extra}.")
    move = round(max(0.0, amount - max(free, 0.0)), 2)   # so viel Zurückgelegtes muss mitwandern
    for item in items:
        if move <= 0:
            break
        if item.bought or not item.reserved_on(from_id):
            continue
        take = min(move, item.reserved_on(from_id))
        item.set_reserve(from_id, item.reserved_on(from_id) - take)
        item.set_reserve(to_id, item.reserved_on(to_id) + take)
        move = round(move - take, 2)
    day = day if isinstance(day, date) else (parse_day(day) if day else date.today())
    ref = next_transfer_ref(savings)
    note = str(note).strip()
    insert_saving(savings, Saving(day, -amount, "transfer", note, account=from_id, ref=ref))
    insert_saving(savings, Saving(day, amount, "transfer", note, account=to_id, ref=ref))
    return amount


def archive_account(accounts, items, savings, recurring, loans, account_id, target_id, day=None):
    """Konto archivieren: Es verschwindet aus der Auswahl, die alten Einträge bleiben ihm zugeordnet.

    Was noch auf dem Konto ist, wird auf target_id umgebucht – auch das Zurückgelegte, die Wünsche
    behalten es also. Wiederkehrendes und offene Rückzahlungen laufen ab jetzt über target_id.
    Gibt ein Dictionary zurück: moved (Betrag), wishes, recurring (Anzahl, die umgestellt wurden).
    """
    account = find_account(accounts, account_id)
    target = find_account(accounts, target_id)
    if account.archived:
        raise ValueError("Dieses Konto ist schon archiviert.")
    if target.archived or target_id == account_id:
        raise ValueError("Konto: Bitte ein anderes, aktives Konto für den Rest wählen.")
    if len(active_accounts(accounts)) < 2:
        raise ValueError("Das letzte Konto kann man nicht archivieren.")
    day = day if isinstance(day, date) else date.today()
    moved = round(balance(savings, account_id), 2)
    if moved > 0:
        ref = next_transfer_ref(savings)
        note = f"{account.name} archiviert"
        insert_saving(savings, Saving(day, -moved, "transfer", note, account=account_id, ref=ref))
        insert_saving(savings, Saving(day, moved, "transfer", note, account=target_id, ref=ref))
    wishes = 0
    for item in items:
        if item.reserved_on(account_id) and not item.bought:
            amount = item.reserved_on(account_id)
            item.set_reserve(account_id, 0)
            item.set_reserve(target_id, item.reserved_on(target_id) + amount)
            wishes += 1
    changed = 0
    for entry in recurring:
        if entry.account == account_id:
            entry.account = target_id
            changed += 1
    for loan in loans:
        if loan.account == account_id:
            loan.account = target_id
    account.archived = True
    return {"moved": moved, "wishes": wishes, "recurring": changed}


def restore_account(accounts, account_id):
    """Archiviertes Konto wieder aktiv machen (es ist dann leer – Geld kann man hin umbuchen)."""
    account = find_account(accounts, account_id)
    account.archived = False
    return account


def account_label(savings, saving, names):
    """Was in der Spalte "Konto" steht: der Name – bei einer Umbuchung "Bankkonto → Bargeld"."""
    partner = transfer_partner(savings, saving)
    if partner is None:
        return names.get(saving.account, "?")
    source, target = (saving, partner) if saving.amount < 0 else (partner, saving)
    return f"{names.get(source.account, '?')} → {names.get(target.account, '?')}"


def negative_accounts(accounts, savings):
    """Aktive Konten im Minus (z.B. weil ein Abo abgebucht wurde): Liste von (Konto, Stand)."""
    result = []
    for account in active_accounts(accounts):
        money = round(balance(savings, account.id), 2)
        if money < 0:
            result.append((account, money))
    return result
