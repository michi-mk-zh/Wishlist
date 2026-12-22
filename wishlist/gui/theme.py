"""Alle Farben der App an einem Ort.

Jede Farbe ist ein Paar (hell, dunkel). CustomTkinter-Widgets verstehen solche Paare direkt
und wechseln beim Umschalten (ctk.set_appearance_mode) automatisch die Farbe.
Normale tk-Widgets (Tabelle, Diagramm) können das nicht – dort hilft die Funktion now().
"""
import customtkinter as ctk

BLUE = "#1f6aa5"                         # Hauptfarbe (Buttons) – in beiden Modi gleich
# Hell: dunkle Schrift auf Weiss, mindestens 7:1 Kontrast für Text (gut lesbar auch bei schlechten Augen)
TEXT = ("#111827", "#dce4ee")
GREY_TEXT = ("#4b5563", "#a3adb8")
BOUGHT_TEXT = ("#5f6b78", "#8b949e")
GREEN = ("#1e7a43", "#6cc48a")
ORANGE = ("#a8570c", "#f0a35a")
RED = ("#c0392b", "#e0605a")              # roter Rand bei Fehlern
RED_TEXT = ("#b42318", "#ff9a94")
RED_BORDER = ("#d4746f", "#c0504d")
RED_HOVER = ("#f8e1df", "#4a2321")
BLUE_TEXT = ("#1d5f96", "#9cc7f0")
LINK = ("#1d5f96", "#7cb7e8")

BORDER = ("#6b7480", "#565b5e")           # Rand von hellen/transparenten Buttons
WINDOW = ("#e5e8ec", "gray14")            # Hintergrund des Fensters
PANEL = ("#ffffff", "gray17")             # Kästen und Listen (hell: weiss auf grauem Fenster)
PANEL_BORDER = ("#c4cad1", "gray17")      # feiner Rand um die Kästen (nur hell sichtbar)
INFO_BUTTON_BORDER = ("#6b7480", "#6b7075")
HOVER = ("#e3e6ea", "#3a3a3a")
NEUTRAL = ("#e3e6ea", "#3a3a3a")          # graue Buttons (z.B. "Abbrechen")
NEUTRAL_HOVER = ("#d5d9de", "#474747")

ROW_EVEN = ("#ffffff", "#2b2b2b")         # Zebra-Zeilen
ROW_ODD = ("#f1f3f5", "#323232")
ROW_SELECTED = ("#cfe2f3", BLUE)          # ausgewählte Zeile
HEADER = ("#dde1e6", "#3a3a3a")           # Kopfzeile der Liste/Tabelle
HEADER_HOVER = ("#cdd3da", "#474747")
BADGE = ("#dde1e6", "#3f4347")            # Prio-Kästchen
CARD = ("#f1f3f5", "#333333")

GIFT_BG = ("#e3eefa", "#24344a")          # Geschenk-Abzeichen
GIFT_PANEL = ("#eaf1f9", "#262f3a")       # Geschenk-Kasten im Formular
OK_BG = ("#eef7f1", "#1f2a22")            # grüner Kasten (Zurücklegen, Backup)
OK_BORDER = ("#9fd3b1", "#2f6b46")
OK_TITLE = ("#1e7a43", "#9fe0b3")
OK_BUTTON = ("#2f7d4f", "#2f6b46")
OK_BUTTON_HOVER = ("#276a42", "#3a8257")
QUICK = ("#dcefe3", "#2f3b33")            # +5 / +10 / +20
QUICK_HOVER = ("#c8e6d3", "#3c4d41")
WELCOME_BG = ("#e6f4ea", "#1e3a2a")       # "Jetzt leistbar!"
DUE_BG = ("#fbf1e4", "#3a2d1e")           # "Bald fällige Geschenke"
DUE_BORDER = ("#e5c08f", "#6b4f2a")
INFO_BG = ("#eaf2fb", "#1e2a38")          # blauer Hinweis (wiederkehrende Einnahmen)
INFO_BORDER = ("#b5cfe9", "#2e4a6b")
TOAST_BG = "#0f0f0f"                      # Meldung unten: in beiden Modi dunkel

# Ausgeschaltete Knöpfe: hellgrau mit dunkelgrauer Schrift (statt dunkel mit grauer Schrift)
DISABLED_BG = ("#e5e8ec", "gray25")
DISABLED_BORDER = ("#b8bec5", "gray35")
DISABLED_TEXT = ("#4b5563", "#9e9e9e")

# Status als "Pille": farbiger Hintergrund + Symbol + Wort – nicht nur die Schriftfarbe
# (wichtig bei Rot-Grün-Schwäche). Jeweils (Hintergrund, Schrift).
STATUS_OK = (("#dcf2e3", "#1f3a2a"), ("#14532d", "#9fe0b3"))
STATUS_MISSING = (("#fde5cf", "#3d2c1a"), ("#7c2d12", "#f5b77a"))
STATUS_BOUGHT = (("#e5e8ec", "#333333"), ("#374151", "#a3adb8"))

# Kassenbuch: Zeilen mit leicht getöntem Hintergrund (2 Töne für das Zebra-Muster)
INCOME_ROWS = (("#e6f5ea", "#1f2d24"), ("#d6eedd", "#243329"))
EXPENSE_ROWS = (("#fdf0e3", "#33291f"), ("#f9e3cd", "#3a2f23"))
# Diagramm: Blau und Orange können auch Menschen mit Rot-Grün-Schwäche gut unterscheiden
INCOME_BAR = ("#1f6aa5", "#5aa0dd")
EXPENSE_BAR = ("#d9822b", "#f0a35a")
TOAST_BORDER = "#444444"


# Farben für die Kategorien im Diagramm ("Okabe-Ito": gut unterscheidbar, auch bei Farbschwäche)
CATEGORY_COLORS = ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00", "#F0E442", "#999999"]
# Hintergrund des Fortschrittsbalkens unter einem Wunsch
BAR_TRACK = ("#d9dde2", "#4a4d50")
# Konten: Farbe pro Art (Streifen links an der Karte, Punkt in Auswahlen)
KIND_COLORS = {"bank": "#4a90c8", "spar": "#9b7fd1", "bar": "#d99a3d", "andere": "#3fae9f"}
# Balken unter einem Wunsch: "Bezahlt" (blau) und "Zurückgelegt" (grün)
PAID_BAR = ("#1f6aa5", "#5aa0dd")
PAID_TEXT = ("#1d5f96", "#9cc7f0")

# Budget-Balken: normal / fast aufgebraucht / überzogen
BUDGET_OK = ("#1f6aa5", "#3b8ed0")
BUDGET_WARN = ("#c26a10", "#f0a35a")
BUDGET_OVER = ("#c0392b", "#e0605a")


def apply_ctk_theme():
    """Ändert die Grundfarben von CustomTkinter, BEVOR Widgets gebaut werden.

    Im hellen Standard-Look von CustomTkinter sind z.B. hellblaue Knöpfe mit fast weisser Schrift
    und graue Umschalter mit weisser Schrift – zu wenig Kontrast. Darum hier eigene Farben.
    """
    theme = ctk.ThemeManager.theme
    theme["CTk"]["fg_color"] = list(WINDOW)
    theme["CTkFrame"]["fg_color"] = list(PANEL)
    theme["CTkFrame"]["top_fg_color"] = ["#f3f5f7", "gray20"]
    theme["CTkFrame"]["border_color"] = list(PANEL_BORDER)
    theme["CTkLabel"]["text_color"] = list(TEXT)
    theme["CTkButton"]["fg_color"] = [BLUE, BLUE]
    theme["CTkButton"]["hover_color"] = ["#174f7c", "#144870"]
    theme["CTkButton"]["text_color"] = ["#ffffff", "#ffffff"]
    theme["CTkButton"]["text_color_disabled"] = list(DISABLED_TEXT)
    theme["CTkEntry"]["fg_color"] = ["#ffffff", "#343638"]
    theme["CTkEntry"]["border_color"] = ["#6b7480", "#565b5e"]
    theme["CTkEntry"]["text_color"] = list(TEXT)
    theme["CTkEntry"]["placeholder_text_color"] = ["#5f6b78", "gray62"]
    # Umschalter: weisse Schrift auf dunklem Grau bzw. Blau (beides über 5:1 Kontrast)
    theme["CTkSegmentedButton"]["fg_color"] = ["#5f6b78", "gray29"]
    theme["CTkSegmentedButton"]["unselected_color"] = ["#5f6b78", "gray29"]
    theme["CTkSegmentedButton"]["unselected_hover_color"] = ["#4b5563", "gray41"]
    theme["CTkSegmentedButton"]["selected_color"] = [BLUE, BLUE]
    theme["CTkSegmentedButton"]["selected_hover_color"] = ["#174f7c", "#144870"]
    theme["CTkSegmentedButton"]["text_color"] = ["#ffffff", "#dce4ee"]
    theme["CTkOptionMenu"]["fg_color"] = [BLUE, BLUE]
    theme["CTkOptionMenu"]["button_color"] = ["#174f7c", "#144870"]
    theme["CTkOptionMenu"]["text_color"] = ["#ffffff", "#dce4ee"]
    theme["CTkCheckBox"]["fg_color"] = [BLUE, BLUE]
    theme["CTkCheckBox"]["border_color"] = ["#4b5563", "#949A9F"]
    theme["CTkCheckBox"]["text_color"] = list(TEXT)
    theme["CTkProgressBar"]["fg_color"] = ["#c4cad1", "#4A4D50"]
    theme["CTkProgressBar"]["progress_color"] = [BLUE, BLUE]
    theme["CTkScrollbar"]["button_color"] = ["#8c959f", "gray41"]
    theme["CTkScrollbar"]["button_hover_color"] = ["#5f6b78", "gray53"]


def is_dark():
    return ctk.get_appearance_mode() == "Dark"


def now(color):
    """Die passende Farbe für den aktuellen Modus (für normale tk-Widgets)."""
    if isinstance(color, (tuple, list)):
        return color[1] if is_dark() else color[0]
    return color
