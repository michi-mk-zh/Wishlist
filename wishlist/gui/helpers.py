"""Kleine Hilfsfunktionen für die Oberfläche (Beträge anzeigen, Knöpfe, Felder, Ordner öffnen)."""

import os
import subprocess
import sys
from pathlib import Path

from ..logic import chf
from .theme import DISABLED_BG, DISABLED_BORDER


def resource_path(relative):
    """Pfad zu einer mitgelieferten Datei (z.B. dem Icon).

    In der fertigen Wishlist.exe packt PyInstaller die Dateien in einen temporären Ordner
    (sys._MEIPASS). Beim normalen Starten mit Python ist es der Projektordner.
    """
    base = getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2])
    return Path(base) / relative


# Beträge verstecken (Auge-Knopf): wird von WishlistApp.toggle_hidden umgeschaltet
HIDDEN = {"on": False}


def show_chf(amount):
    """Betrag im Schweizer Format – oder "••••", wenn die Beträge versteckt sind."""
    return "••••" if HIDDEN["on"] else chf(amount)


def plural(count, one, many):
    """plural(1, "Preis", "Preise") -> "1 Preis", plural(2, …) -> "2 Preise"."""
    return f"{count} {one if count == 1 else many}"


def set_enabled(button, enabled):
    """Knopf ein- oder ausschalten.

    Ausgeschaltet bekommt er einen hellgrauen Hintergrund mit dunkelgrauer Schrift – so ist er gut
    lesbar, sieht aber klar "aus" aus (statt blauer Knopf mit kaum sichtbarer grauer Schrift).
    """
    if not hasattr(button, "normal_colors"):   # beim ersten Mal die normalen Farben merken
        button.normal_colors = {"fg_color": button.cget("fg_color"), "border_color": button.cget("border_color")}
    if enabled:
        button.configure(state="normal", **button.normal_colors)
    else:
        button.configure(state="disabled", fg_color=DISABLED_BG, border_color=DISABLED_BORDER)


def clear_entry(entry):
    """Feld leeren – und den grauen Beispieltext (z.B. "Betrag") sofort wieder zeigen.

    CTkEntry zeigt den Beispieltext nach delete() erst wieder, wenn man einmal hinein- und
    wieder hinausgeklickt hat. Darum setzen wir ihn hier selbst neu – ausser man tippt gerade
    in diesem Feld (dann soll dort der Cursor stehen, nicht der Beispieltext).
    """
    if entry.get():                       # get() ist "", wenn nur der Beispieltext drinsteht
        entry.delete(0, "end")
    try:
        focused = str(entry.focus_get() or "")
    except KeyError:                      # kommt bei tkinter selten vor, z.B. bei offenen Menüs
        focused = ""
    if not focused.startswith(str(entry)):
        entry.configure(placeholder_text=entry.cget("placeholder_text"))


def open_folder(folder):
    """Öffnet einen Ordner im Explorer (Windows) bzw. Finder/Dateimanager."""
    if sys.platform == "win32":
        os.startfile(folder)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(folder)])
    else:
        subprocess.Popen(["xdg-open", str(folder)])
