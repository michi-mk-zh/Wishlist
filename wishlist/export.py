"""Kassenbuch und Wünsche als CSV- oder Excel-Datei speichern."""
import csv

from .logic import category_of, is_internal, source_label

HEADER = ["Datum", "Konto", "Art", "Kategorie", "Quelle", "Notiz", "Betrag (CHF)"]


def source_text(saving):
    """Lesbare Quelle: "bought" -> "Kauf", "paid" -> "Teilzahlung", "lent" -> "Verliehen" …"""
    return source_label(saving)


def kind_text(saving):
    if is_internal(saving):
        return source_label(saving)          # "Umbuchung" oder "Startbetrag"
    return "Einnahme" if saving.amount > 0 else "Ausgabe"


def saving_row(saving, names=None):
    """Eine Zeile fürs Exportieren (Betrag als Zahl, nicht als Text). names: {Konto-id: Name}."""
    return [
        saving.date.strftime("%d.%m.%Y"),
        (names or {}).get(saving.account, "Mein Konto"),
        kind_text(saving),
        category_of(saving),
        source_text(saving),
        saving.note,
        round(saving.amount, 2),
    ]


def export_csv(path, savings, names=None):
    """Speichert die Einträge als CSV-Datei, die Excel direkt richtig öffnet.

    - Trennzeichen ";" – das erwartet Excel in der Schweiz und in Deutschland
    - "utf-8-sig": mit unsichtbarer Markierung am Anfang, damit Excel ä, ö, ü richtig anzeigt
    """
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(HEADER)
        for saving in savings:
            row = saving_row(saving, names)
            row[-1] = f"{row[-1]:.2f}"
            writer.writerow(row)


def reserves_text(item, names=None):
    """Wo das Zurückgelegte liegt, z.B. "Kasse 1500.00 · Sparkonto 500.00" (leer, wenn nichts)."""
    return " · ".join(f"{(names or {}).get(account, 'Mein Konto')} {amount:.2f}"
                      for account, amount in item.reserves.items())


def export_file_name(day, account_name=None, extension="xlsx"):
    """Vorschlag für den Dateinamen: Wishlist_2026-12-22.xlsx oder Wishlist_Kasse_2026-12-22.xlsx.

    Zeichen, die Windows in Dateinamen nicht mag (\\ / : * ? " < > |), werden zu "-".
    """
    name = "Wishlist"
    if account_name:
        safe = "".join("-" if char in '\\/:*?"<>|' else char for char in account_name.strip())
        name += "_" + safe.replace(" ", "-")
    return f"{name}_{day.isoformat()}.{extension}"


def export_xlsx(path, savings, items, names=None):
    """Speichert eine Excel-Datei mit zwei Blättern: "Kassenbuch" und "Wünsche".

    Braucht das Paket openpyxl (steht in requirements.txt).
    """
    from openpyxl import Workbook
    from openpyxl.styles import Font

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Kassenbuch"
    sheet.append(HEADER)
    for saving in savings:
        sheet.append(saving_row(saving, names))
    total_row = len(savings) + 2
    sheet.cell(row=total_row, column=6, value="Summe")
    # Eine echte Excel-Formel: rechnet weiter, wenn man in Excel etwas ändert
    sheet.cell(row=total_row, column=7, value=f"=SUM(G2:G{total_row - 1})" if savings else 0)
    format_sheet(sheet, [12, 16, 12, 16, 22, 30, 14], money_column=7, bold_rows=(1, total_row))

    wishes = workbook.create_sheet("Wünsche")
    wishes.append(["Prio", "Wunsch", "Kategorie", "Preis (CHF)", "geschätzt", "Bezahlt", "Zurückgelegt",
                   "Zurückgelegt auf", "Für wen", "Status", "Notiz", "Link"])
    for item in sorted(items, key=lambda item: (item.bought, item.priority)):
        wishes.append([item.priority, item.name, item.category, item.price, "ca." if item.estimated else "",
                       item.paid, item.reserved, reserves_text(item, names), item.for_whom,
                       "gekauft" if item.bought else "offen", item.note, item.link])
    format_sheet(wishes, [6, 24, 14, 12, 10, 12, 13, 30, 12, 10, 26, 30], money_column=(4, 6, 7),
                 bold_rows=(1,))
    for row in wishes.iter_rows(min_row=1, max_row=1):
        for cell in row:
            cell.font = Font(bold=True)
    workbook.save(path)


def format_sheet(sheet, widths, money_column, bold_rows):
    """Spaltenbreiten, fette Überschrift und Zahlenformat 1'234.50."""
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter

    for number, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(number)].width = width
    for row in bold_rows:
        for cell in sheet[row]:
            cell.font = Font(bold=True)
    columns = money_column if isinstance(money_column, tuple) else (money_column,)
    for column in columns:
        for (cell,) in sheet.iter_rows(min_row=2, min_col=column, max_col=column):
            cell.number_format = "#,##0.00"
    sheet.freeze_panes = "A2"   # Überschrift bleibt beim Scrollen stehen
