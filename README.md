# Wishlist

Eine Desktop-App für Windows, mit der ich meine Wünsche sammle, Geld dafür zurücklege und sehe, wie viel mir noch fehlt.
Ich habe sie als Lernprojekt in Python gebaut.

![Screenshot der Wishlist-App](docs/screenshot.png)

## Funktionen

### Wünsche
- **Verwalten:** hinzufügen, bearbeiten (Doppelklick), löschen – mit Priorität 1–5, Notiz und Link zum Produkt
- **Status pro Wunsch:** „✓ leistbar“ oder „fehlt X“, die Notiz steht grau unter dem Namen
- **Geschätzter Preis:** „ca. 3'000.00“ – beim Kaufen fragt die App nach dem echten Preis
- **Gekauft am:** gekaufte Wünsche zeigen das Kaufdatum
- **Geschenke:** „Für wen?“ und „Bis wann?“, eigener Filter und ein Kasten „Bald fällige Geschenke“ (rot ab 3 Tagen)
- **Filtern, Sortieren, Suchen:** Offen / Geschenke / Gekauft / Alle, Klick auf die Spaltenüberschrift, Suchfeld

### Geld
- **Übersicht:** Kontostand, offene Wünsche, was noch fehlt, Fortschrittsbalken
- **Geld zurücklegen:** Geld für einen bestimmten Wunsch sperren (+5 / +10 / +20 oder Betrag), grüner Balken pro Wunsch
- **Teil bezahlen:** in Teilen bezahlen, z.B. eine Anzahlung oder jede Fahrlektion einzeln – zuerst aus dem Zurückgelegten, sonst aus dem freien Geld; am Schluss „Fertig – Rest frei“
- **Wiederkehrende Einnahmen und Abos:** z.B. jede Woche Taschengeld oder jeden Monat das Handy-Abo – wird beim Start automatisch nachgetragen; dazu „Deine Abos kosten X CHF pro Monat = Y CHF pro Jahr“. Jeder Eintrag lässt sich **ändern** (z.B. mehr Lohn ab Februar), **pausieren** und wieder starten (ohne Nachtragen) oder **stoppen**
- **Statistik im Kassenbuch:** Zeitraum wählbar (6 Monate · 12 Monate · Alles) mit „◀ Früher / Später ▶“ zum Blättern, gewählter Monat wird hervorgehoben, Klick auf einen Monat im Diagramm filtert die Tabelle, darüber eine Monatsübersicht (Einnahmen, Ausgaben, gespart, grösste Ausgabe, Vergleich mit dem Vormonat)
- **Kategorien:** jede Ausgabe bekommt eine Kategorie (Essen, Ausgang, Kleider, Töff … oder eine eigene)
- **Budget pro Kategorie:** z.B. Ausgang 150 CHF pro Monat, mit Balken, Warnung ab 80 % und „noch X CHF pro Tag“ bis Ende Monat
- **Geld verliehen/geliehen:** wer dir etwas schuldet und wem du etwas schuldest, mit (Teil-)Rückzahlungen – zählt nicht als Ausgabe
- **Kein Minus:** Der Kontostand kann nie negativ werden, zurückgelegtes Geld kann man nicht aus Versehen ausgeben
- **„Jetzt leistbar!“:** beim Start ein Hinweis, was man sich schon leisten kann

### Mehrere Konten (neu in v1.1)
- **So viele Konten, wie du willst:** z.B. Bankkonto, Sparkonto, Bargeld, Twint – Name frei wählbar, jederzeit umbenennen
- **Mit nur einem Konto sieht die App aus wie vorher** – die Konto-Auswahl erscheint erst ab dem zweiten Konto
- **Ansicht „Konten“:** Stand pro Konto, was dort zurückgelegt ist, neues Konto mit Startbetrag
- **Umbuchen:** Geld zwischen den eigenen Konten verschieben (z.B. Bancomat) – zählt nicht als Einnahme oder Ausgabe
- **Konto wählen** beim Geld erfassen, bei Wiederkehrendem, beim Verleihen und beim Kaufen eines Wunsches
- **Zurücklegen von mehreren Konten:** z.B. 2'000 auf Kasse + 2'000 auf dem Sparkonto für denselben Wunsch
- **Kaufen fragt immer nach dem echten Preis** (ausgefüllt mit dem Listenpreis) und bei mehreren Konten, von welchem zuerst bezahlt wird
- **Umbuchen mit „Zurückgelegtes mitnehmen“:** Geld samt Reservierung auf ein anderes Konto schieben
- **Status „umbuchen nötig“:** das Geld reicht zusammen, aber kein Konto allein
- **Kein Konto kann ins Minus**
- **Archivieren statt löschen:** Restgeld, Zurückgelegtes und Wiederkehrendes gehen auf ein anderes Konto, die alten Einträge bleiben
- **Kassenbuch:** Spalte „Konto“ und Filter nach Konto, auch für die Diagramme; der Export hat eine Spalte „Konto“
- **Alte Daten:** beim ersten Start von v1.1 kommt alles automatisch auf das Konto „Mein Konto“
- **Warnung beim Start**, wenn ein Konto im Minus ist (z.B. durch ein automatisches Abo)

### Neue Aufteilung (neu in v1.1)
- **Details rechts:** Wunsch anklicken → rechts stehen Preis, Bezahlt, Zurückgelegtes pro Konto, Zurücklegen, Teil bezahlen und Kaufen / Bearbeiten / Löschen (Esc oder × schliesst)
- **Hinweise als Chips** oben (leistbar, Konto im Minus, automatisch eingetragen, bald fällige Geschenke) – Klick zeigt die Details
- **⚙ Einstellungen:** Backup, hell/dunkel, Kategorien und Budgets, Papierkorb, Tastenkürzel
- **Ein Balken pro Wunsch:** blau = bezahlt, grün = zurückgelegt
- **„Gruppiert“:** Wünsche nach Kategorie mit Summe, Gruppen auf- und zuklappbar
- **Konten-Karten im Kassenbuch:** Stand pro Konto, Klick filtert
- **Export:** beim Export eines Kontos steht sein Name im Dateinamen; im Blatt „Wünsche“ das Zurückgelegte pro Konto
- **„So funktioniert's“** im Menü ⚙ (beim allerersten Start auch als Chip)
- **„Neue Version verfügbar“:** die App fragt beim Start bei GitHub nach (ohne Internet passiert nichts)
- **Teilbetrag freigeben:** Betrag ins Feld bei „Zurücklegen“ tippen, dann „Freigeben“ = nur so viel (leer = alles)
- **Kontostand abgleichen:** in „Konten“ → „Abgleichen …“ eingeben, was wirklich da ist; der Unterschied wird
  als „Korrektur“ eingetragen (zählt nicht als Einnahme/Ausgabe)
- **Beträge** auch als `1'000`, `1000.-` oder `50 CHF`
- **Tastenkürzel:** Strg+1/2/3 = Wünsche/Kassenbuch/Konten, F1 = Übersicht aller Kürzel
- **Nach dem Kaufen** sagt die Meldung genau, von welchem Konto wie viel bezahlt wurde und was wieder frei ist
- **Kleine Fenster:** die Ansicht passt sich an (siehe `wishlist/gui/layout.py`)
  - *niedrig:* die drei Karten oben werden zu einer schmalen Zeile (Details beim „i“), Wunsch-Zeilen kompakter
  - *schmal:* die Liste nimmt die ganze Breite ein; „+ Wunsch“ / „+ Geld“ oder ein Klick auf einen Wunsch
    öffnen die Eingabe bzw. die Details als Schublade rechts (Esc oder „Schliessen“ macht sie zu).
    Ist genug Platz, steht die Schublade neben der Liste, sonst darüber
  - *enge Liste:* Preis und Status stehen untereinander, damit der Name Platz hat
  - Chips („5 leistbar“ …) wandern bei niedrigem Fenster in die Titelzeile, wenn sie dort Platz haben
  - „Hinzufügen“ und „Eintragen“ stehen immer unten fest; Hinweise oben schweben über dem Inhalt
  - Kassenbuch: Diagramm ein-/ausklappbar (klappt sich bei zu wenig Platz selbst ein), bei schmalem Fenster
    die Filter hinter „Filter ▾“ (mit Anzahl aktiver Filter)
- Meldungen erscheinen unten in der Liste und verdecken keine Eingabefelder

### Sicher löschen (neu in v1.1)
- **Nachfrage vor dem Löschen** eines Wunsches (auch bei der Taste Entf)
- **Papierkorb:** gelöschte Wünsche bleiben 30 Tage und lassen sich wiederherstellen

### Kassenbuch
- **Diagramm:** Einnahmen und Ausgaben der letzten 6 Monate als Balken, der Kontostand als Linie oder „Wohin geht mein Geld?“ als Balken pro Kategorie mit Anteil und Budget (Klick auf eine Kategorie zeigt die Einträge dazu)
- **Filter und Suche:** Einnahmen / Ausgaben, nach Monat, nach Kategorie, Suchfeld (z.B. „Papa“), mit Summe der angezeigten Einträge
- **Einträge bearbeiten** (Doppelklick: Datum, Betrag, Quelle, Notiz, Kategorie) und **löschen** – bei Käufen und Teilzahlungen wird der Wunsch automatisch angepasst
- **Datum frei wählbar** beim Eintragen (z.B. das Kino von gestern nachtragen)
- **Exportieren** als Excel-Datei (Blätter „Kassenbuch“ und „Wünsche“) oder als CSV

![Kassenbuch mit Diagramm](docs/screenshot-kassenbuch.png)

### Bedienung
- **Rückgängig:** Nach jeder Aktion erscheint unten eine Meldung mit „Rückgängig“ (oder Strg+Z) – bis zu 20 Schritte zurück
- **Rechtsklick auf einen Wunsch:** Menü mit Kaufen, Bearbeiten, Zurücklegen, Teil bezahlen, Produkt öffnen, Löschen
- **Beträge verstecken:** Auge-Knopf oben (oder Strg+H) ersetzt alle Beträge durch ••••
- **Fehler direkt am Feld:** roter Rand und Text statt Popup
- **Tastenkürzel:** Strg+N, Strg+F, Strg+K, Strg+R, Strg+B, Strg+L, Entf, ↑/↓, Enter, Esc (Knopf „Tasten“ zeigt alle)
- **Hell und dunkel:** Knopf oben rechts, die Wahl wird gespeichert
- **Automatisches Backup:** bei jedem Start, die letzten 10 bleiben, Wiederherstellen mit zwei Klicks
- **Sicheres Speichern:** Dateien werden zuerst in eine Zwischendatei geschrieben und erst dann ersetzt – nie halb geschrieben. Ist eine Datei doch kaputt, bietet die App beim Start das letzte funktionierende Backup an
- **Schweizer Zahlenformat** (1'250.00) und passt sich der Windows-Skalierung an (150 % / 200 %)

## Starten

### Als Programm

Die fertige `Wishlist.exe` per Doppelklick starten (siehe [Wishlist.exe bauen](#wishlistexe-bauen)).

### Aus dem Code

Voraussetzung: Python 3.10 oder neuer.

```bash
git clone https://github.com/michi-mk-zh/Wishlist.git
cd Wishlist
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## Wo die Daten liegen

Alles liegt im Ordner `.wishlist` im Benutzerverzeichnis (unter Windows z.B. `C:\Users\<name>\.wishlist`):

| Datei | Inhalt |
| --- | --- |
| `items.csv` | die Wünsche: Name, Preis, Priorität, gekauft (am), Notiz, für wen, bis wann, Link, zurückgelegt, bezahlt, geschätzt |
| `savings.csv` | das Kassenbuch: Datum, Betrag (+ Einnahme / − Ausgabe), Quelle, Notiz, Kategorie, automatisch eingetragen, Konto |
| `recurring.csv` | Wiederkehrendes: Betrag (+ Einnahme / − Abo), Quelle, jede Woche / jeden Monat, nächstes Datum, Kategorie, pausiert |
| `loans.csv` | verliehenes und geliehenes Geld: Person, Betrag, Datum, schon zurückbezahlt, Konto |
| `accounts.csv` | die Konten: Name, Art (Bank, Spar, Bargeld, Andere), archiviert |
| `trash.csv` | der Papierkorb: gelöschte Wünsche mit Datum (nach 30 Tagen weg) |
| `settings.json` | Einstellungen (hell oder dunkel) und die Budgets pro Kategorie |
| `backup/` | die letzten 10 Backups, ein Ordner pro Start |

Beim allerersten Start werden die Beispieldaten aus dem Projektordner `data/` dorthin kopiert.
Ältere CSV-Dateien ohne die neuen Spalten funktionieren weiterhin.

## Tests

```bash
pytest
```

197 Tests für die Logik (Rechnen, Kaufen, Rückgängig, Zurücklegen, Teilzahlungen, Geschenke,
Wiederkehrendes und Abos, Kategorien, Budgets, Kassenbuch-Filter und -Bearbeiten, mehrere Konten und Umbuchen)
und für Speichern, Laden, Backups und Export.

## Wishlist.exe bauen

```bash
pip install -r requirements.txt
pyinstaller --noconfirm Wishlist.spec
```

Danach liegt die App im Ordner `dist\Wishlist\` (darin `Wishlist.exe` starten).
Als Ordner startet sie viel schneller als eine einzelne Datei. Fürs Weitergeben den ganzen Ordner
als ZIP verpacken (Rechtsklick → Senden an → ZIP-komprimierter Ordner).
Windows Defender warnt beim ersten Start eventuell vor einem „unbekannten Herausgeber“ – das ist bei selbst gebauten Programmen normal.

## Projektstruktur

```text
Wishlist/
├── wishlist/              App-Code (Paket)
│   ├── models.py          Datenklassen Item, Saving, Recurring, Loan und Account
│   ├── storage.py         CSV/JSON sicher laden und speichern, Datenordner, Backups
│   ├── export.py          Export als CSV und Excel
│   ├── logic/             Rechnen und Prüfen – ohne Oberfläche, darum gut testbar
│   │   ├── checks.py      Eingaben prüfen, Beträge formatieren
│   │   ├── money.py       Kontostand, zurückgelegt, frei
│   │   ├── wishes.py      Wünsche: hinzufügen, kaufen, zurücklegen, Teil bezahlen
│   │   ├── gifts.py       Geschenke und Fälligkeiten
│   │   ├── loans.py       Geld verliehen / geliehen
│   │   ├── categories.py  Kategorien und Budget
│   │   ├── recurring.py   Wiederkehrende Einnahmen und Abos
│   │   ├── ledger.py      Kassenbuch: erfassen, bearbeiten, löschen, filtern
│   │   └── accounts.py    Konten: anlegen, umbuchen, archivieren
│   └── gui/               Oberfläche (CustomTkinter)
│       ├── app.py         Hauptfenster: setzt die Teile zusammen (Kopfzeile, Karten, Rückgängig, Tasten)
│       ├── wishes.py      Wunschliste und "Geld zurücklegen"
│       ├── layout.py      Ansicht für kleine Fenster (schmale Zeile, Schublade)
│       ├── sidebar.py     Tabs "Wunsch" und "Geld"
│       ├── categories.py  Tab "Kategorien"
│       ├── loans.py       Tab "Verliehen"
│       ├── ledger.py      Kassenbuch mit Diagramm, Filtern und Tabelle
│       ├── accounts.py    Ansicht "Konten" und die Konto-Auswahl
│       ├── dialogs.py     kleine Fenster (Kaufen, Backups, Bearbeiten)
│       ├── itemlist.py    die Zeilen der Wunschliste
│       ├── helpers.py     kleine Hilfsfunktionen
│       ├── widgets.py     gezeichnete Symbole und Tooltips
│       └── theme.py       alle Farben für hell und dunkel
├── Tests/             Tests mit pytest
├── data/              Beispieldaten für den ersten Start
├── assets/            App-Icon
├── docs/              Screenshots für dieses README
├── main.py            Startpunkt (Datenordner vorbereiten, Backup, App starten)
└── requirements.txt   benötigte Pakete
```

Der Code ist in Schichten aufgeteilt: Die Oberfläche ruft nur die Logik auf,
die Logik arbeitet nur mit Listen, und nur `storage.py` kennt die Dateien.
So lässt sich die Logik ohne Fenster testen.

## Technik

- Python 3
- [CustomTkinter](https://customtkinter.tomschimansky.com/) für die Oberfläche, `ttk.Treeview` für das Kassenbuch, `tk.Canvas` für das Diagramm
- [Pillow](https://python-pillow.org/) für die gezeichneten Symbole
- `csv`, `json`, `dataclasses`, `pathlib`, `datetime`, `shutil`, `webbrowser` aus der Standardbibliothek
- [pytest](https://docs.pytest.org/) für die Tests
- [openpyxl](https://openpyxl.readthedocs.io/) für den Excel-Export
- [PyInstaller](https://pyinstaller.org/) für die `.exe`

## Ideen für später

- „Bis wann kann ich mir das leisten?“ – Datum aus dem durchschnittlichen Sparen pro Monat
- Export als CSV/PDF
- Version fürs Handy (Web-App)
