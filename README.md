# Wishlist

Eine kleine Desktop-App für Windows, mit der ich meine Wünsche sammle und sehe, wie viel Geld mir noch fehlt.
Ich habe sie als Lernprojekt in Python gebaut.

![Screenshot der Wishlist-App](docs/screenshot.png)

## Funktionen

- **Wünsche verwalten:** hinzufügen, bearbeiten (Doppelklick), löschen, mit Priorität 1–5 und Notiz
- **Übersicht:** Kontostand, Summe der offenen Wünsche und wie viel noch fehlt, dazu ein Fortschrittsbalken
- **Kassenbuch:** Einnahmen und Ausgaben erfassen, alle Einträge auf einen Blick
- **Kaufen:** Ein Wunsch wird als gekauft markiert und der Preis automatisch als Ausgabe eingetragen
- **Rückgängig:** Ein versehentlicher Kauf lässt sich mit einem Klick zurücknehmen
- **Kein Minus:** Der Kontostand kann nie negativ werden
- **Filtern, Sortieren, Suchen:** Offen / Gekauft / Alle, Klick auf die Spaltenüberschrift, Suchfeld für Name und Notiz
- **Prüfung der Eingaben:** verständliche Fehlermeldungen statt Absturz (z.B. bei leerem Namen oder „abc“ als Preis)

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

Die Daten werden in zwei CSV-Dateien gespeichert, im Ordner `.wishlist` im Benutzerverzeichnis
(unter Windows z.B. `C:\Users\<name>\.wishlist`):

| Datei | Inhalt |
| --- | --- |
| `items.csv` | die Wünsche: id, Name, Preis, Priorität, gekauft, Notiz |
| `savings.csv` | das Kassenbuch: Datum, Betrag (+ Einnahme / − Ausgabe), Quelle, Notiz |

Beim allerersten Start werden die Beispieldaten aus dem Projektordner `data/` dorthin kopiert.
Danach arbeitet die App nur noch mit dem Ordner `.wishlist`.

## Tests

```bash
pytest
```

Es gibt 29 Tests für die Logik (Rechnen, Kaufen, Rückgängig, Prüfen der Eingaben) und für das Speichern und Laden.

## Wishlist.exe bauen

```bash
pip install -r requirements.txt
pyinstaller --noconfirm --onefile --windowed --name Wishlist --icon assets/wishlist.ico --add-data "assets/wishlist.ico:assets" main.py
```

Danach liegt die App in `dist\Wishlist.exe`.
Windows Defender warnt beim ersten Start eventuell vor einem „unbekannten Herausgeber“ – das ist bei selbst gebauten Programmen normal.

## Projektstruktur

```text
Wishlist/
├── wishlist/          App-Code (Paket)
│   ├── models.py      Datenklassen Item und Saving
│   ├── storage.py     CSV laden und speichern, Datenordner anlegen
│   ├── logic.py       Rechnen, Prüfen, Kaufen, Rückgängig, Suchen
│   └── app.py         Oberfläche mit CustomTkinter
├── Tests/             Tests mit pytest
├── data/              Beispieldaten für den ersten Start
├── assets/            App-Icon
├── docs/              Screenshot für dieses README
├── main.py            Startpunkt
└── requirements.txt   benötigte Pakete
```

Der Code ist in Schichten aufgeteilt: Die Oberfläche (`app.py`) ruft nur die Logik auf,
die Logik arbeitet nur mit Listen, und nur `storage.py` kennt die Dateien.
So lässt sich die Logik ohne Fenster testen.

## Technik

- Python 3
- [CustomTkinter](https://customtkinter.tomschimansky.com/) für die Oberfläche, `ttk.Treeview` für die Tabellen
- `csv`, `dataclasses`, `pathlib`, `datetime` aus der Standardbibliothek
- [pytest](https://docs.pytest.org/) für die Tests
- [PyInstaller](https://pyinstaller.org/) für die `.exe`

## Geplant

- Geld für einen bestimmten Wunsch zurücklegen
- „Jetzt leistbar!“-Meldung beim Start
- Geschenke-Modus (für wen, bis wann)
- Tastenkürzel
- Verbesserte Oberfläche: Rückmeldung nach jeder Aktion, Status-Spalte „leistbar / fehlt X“, Fehler direkt am Feld, Schweizer Zahlenformat, Kassenbuch als eigene Ansicht
