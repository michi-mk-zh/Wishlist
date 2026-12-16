"""Kassenbuch und Wünsche als CSV- oder Excel-Datei speichern."""
import csv

from .logic import category_of

HEADER = ["Datum", "Art", "Kategorie", "Quelle", "Notiz", "Betrag (CHF)"]


def source_text(saving):
    """Lesbare Quelle: "bought" -> "Kauf", "paid" -> "Teilzahlung"."""
    return {"bought": "Kauf", "paid": "Teilzahlung"}.get(saving.source, saving.source)


def saving_row(saving):
    """Eine Zeile fürs Exportieren (Betrag als Zahl, nicht als Text)."""
    return [
        saving.date.strftime("%d.%m.%Y"),
        "Einnahme" if saving.amount > 0 else "Ausgabe",
        category_of(saving),
        source_text(saving),
        saving.note,
        round(saving.amount, 2),
    ]


def export_csv(path, savings):
    """Speichert die Einträge als CSV-Datei, die Excel direkt richtig öffnet.

    - Trennzeichen ";" – das erwartet Excel in der Schweiz und in Deutschland
    - "utf-8-sig": mit unsichtbarer Markierung am Anfang, damit Excel ä, ö, ü richtig anzeigt
    """
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(HEADER)
        for saving in savings:
            row = saving_row(saving)
            row[-1] = f"{row[-1]:.2f}"
            writer.writerow(row)


def export_xlsx(path, savings, items):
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
        sheet.append(saving_row(saving))
    total_row = len(savings) + 2
    sheet.cell(row=total_row, column=5, value="Summe")
    # Eine echte Excel-Formel: rechnet weiter, wenn man in Excel etwas ändert
    sheet.cell(row=total_row, column=6, value=f"=SUM(F2:F{total_row - 1})" if savings else 0)
    format_sheet(sheet, [12, 11, 16, 22, 30, 14], money_column=6, bold_rows=(1, total_row))

    wishes = workbook.create_sheet("Wünsche")
    wishes.append(["Prio", "Wunsch", "Kategorie", "Preis (CHF)", "geschätzt", "Bezahlt", "Zurückgelegt",
                   "Für wen", "Status", "Notiz", "Link"])
    for item in sorted(items, key=lambda item: (item.bought, item.priority)):
        wishes.append([item.priority, item.name, item.category, item.price, "ca." if item.estimated else "",
                       item.paid, item.reserved, item.for_whom, "gekauft" if item.bought else "offen",
                       item.note, item.link])
    format_sheet(wishes, [6, 24, 14, 12, 10, 12, 13, 12, 10, 26, 30], money_column=(4, 6, 7), bold_rows=(1,))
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
