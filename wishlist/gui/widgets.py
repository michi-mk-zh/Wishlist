"""Kleine Bausteine für die Oberfläche: Symbole für Buttons und Tooltips."""
import math
import tkinter as tk

import customtkinter as ctk
from PIL import Image, ImageDraw

# Gross zeichnen und klein anzeigen, dann werden die Linien schön glatt
_SIZE = 64


def _new_canvas():
    image = Image.new("RGBA", (_SIZE, _SIZE), (0, 0, 0, 0))
    return image, ImageDraw.Draw(image)


def make_icon(name, color="#ffffff", size=16):
    """Zeichnet ein einfaches Symbol und gibt es als CTkImage zurück.

    name: "check", "plus", "trash", "undo", "lock", "gift", "bell", "sun", "moon", "link" oder "shield"
    color: eine Farbe – oder ein Paar (hell, dunkel), dann wechselt das Symbol mit dem Modus.
    """
    if isinstance(color, (tuple, list)):
        light, dark = color
    else:
        light = dark = color
    return ctk.CTkImage(light_image=_draw(name, light), dark_image=_draw(name, dark), size=(size, size))


def _draw(name, color):
    """Zeichnet ein Symbol in einer Farbe und gibt das Bild (PIL) zurück."""
    image, draw = _new_canvas()
    width = 7

    if name == "check":
        draw.line([(12, 34), (26, 48), (52, 18)], fill=color, width=width, joint="curve")
    elif name == "plus":
        draw.line([(32, 10), (32, 54)], fill=color, width=width)
        draw.line([(10, 32), (54, 32)], fill=color, width=width)
    elif name == "trash":
        draw.line([(10, 16), (54, 16)], fill=color, width=width)                 # Deckel
        draw.line([(24, 16), (24, 8), (40, 8), (40, 16)], fill=color, width=5)    # Griff
        draw.line([(16, 16), (20, 56), (44, 56), (48, 16)], fill=color, width=5)  # Eimer
    elif name == "undo":
        draw.arc([(14, 14), (54, 54)], start=200, end=90, fill=color, width=width)
        draw.polygon([(6, 22), (22, 12), (24, 30)], fill=color)                   # Pfeilspitze
    elif name == "lock":
        draw.arc([(20, 6), (44, 38)], start=180, end=360, fill=color, width=5)    # Bügel
        draw.line([(20, 22), (20, 30)], fill=color, width=5)
        draw.line([(44, 22), (44, 30)], fill=color, width=5)
        draw.rounded_rectangle([(12, 28), (52, 58)], radius=6, fill=color)       # Schloss
    elif name == "gift":
        draw.rectangle([(10, 28), (54, 56)], outline=color, width=5)              # Schachtel
        draw.rectangle([(6, 20), (58, 30)], fill=color)                           # Deckel
        draw.line([(32, 20), (32, 56)], fill=color, width=5)                      # Band
        draw.ellipse([(16, 6), (32, 20)], outline=color, width=4)                 # Schleife links
        draw.ellipse([(32, 6), (48, 20)], outline=color, width=4)                 # Schleife rechts
    elif name == "bell":
        draw.pieslice([(12, 8), (52, 56)], start=180, end=360, fill=color)        # Glocke oben
        draw.rectangle([(12, 31), (52, 46)], fill=color)
        draw.line([(6, 48), (58, 48)], fill=color, width=6)                       # Rand
        draw.ellipse([(26, 50), (38, 60)], fill=color)                            # Klöppel
    elif name == "sun":
        draw.ellipse([(20, 20), (44, 44)], outline=color, width=5)
        for x1, y1, x2, y2 in ((32, 4, 32, 12), (32, 52, 32, 60), (4, 32, 12, 32), (52, 32, 60, 32),
                               (12, 12, 17, 17), (47, 47, 52, 52), (12, 52, 17, 47), (47, 17, 52, 12)):
            draw.line([(x1, y1), (x2, y2)], fill=color, width=5)
    elif name == "moon":
        draw.ellipse([(8, 8), (56, 56)], fill=color)
        draw.ellipse([(22, 0), (66, 44)], fill=(0, 0, 0, 0))   # ausschneiden -> Sichel
    elif name == "link":
        draw.line([(30, 10), (54, 10), (54, 34)], fill=color, width=6)            # Pfeil nach oben rechts
        draw.line([(54, 10), (28, 36)], fill=color, width=6)
        draw.line([(42, 40), (42, 54), (10, 54), (10, 22), (24, 22)], fill=color, width=6)  # Kasten
    elif name == "shield":
        draw.polygon([(32, 4), (56, 14), (52, 40), (32, 60), (12, 40), (8, 14)], outline=color, width=5)
        draw.line([(20, 32), (29, 41), (45, 23)], fill=color, width=6)
    elif name == "gear":
        # Zahnrad: 8 breite Zähne rundherum, in der Mitte ein Loch
        points = []
        for tooth in range(8):
            middle = tooth * math.pi / 4
            for angle, radius in ((-0.30, 23), (-0.17, 31), (0.17, 31), (0.30, 23), (0.48, 23)):
                points.append((32 + radius * math.cos(middle + angle), 32 + radius * math.sin(middle + angle)))
        draw.polygon(points, fill=color)
        draw.ellipse([(21, 21), (43, 43)], fill=(0, 0, 0, 0))                    # Loch
    elif name in ("eye", "eye_off"):
        draw.ellipse([(4, 16), (60, 48)], outline=color, width=5)                 # Auge
        draw.ellipse([(22, 22), (42, 42)], fill=color)                            # Pupille
        if name == "eye_off":
            draw.line([(8, 56), (56, 8)], fill=color, width=6)                    # durchgestrichen
    else:
        raise ValueError(f"Unbekanntes Symbol: {name}")

    return image


class Tooltip:
    """Zeigt einen kleinen Erklärungstext, solange die Maus über einem Widget ist."""

    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.window = None
        widget.bind("<Enter>", self.show, add="+")
        widget.bind("<Leave>", self.hide, add="+")

    def show(self, event=None):
        if self.window is not None:
            return
        scale = ctk.ScalingTracker.get_widget_scaling(self.widget)
        x = self.widget.winfo_rootx()
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6

        self.window = tk.Toplevel(self.widget)
        self.window.wm_overrideredirect(True)   # ohne Titelleiste und Rahmen
        self.window.wm_geometry(f"+{x}+{y}")
        tk.Label(
            self.window, text=self.text, justify="left", wraplength=int(320 * scale),
            background="#0f0f0f", foreground="#dce4ee",
            # Minus = Grösse in Pixeln, mal "scale" wie bei der Tabelle (sonst winzig bei 150 %/200 %)
            font=("Segoe UI", -int(16 * scale)),
            padx=int(16 * scale), pady=int(12 * scale), borderwidth=1, relief="solid",
        ).pack()

        # Ragt der Tooltip rechts aus dem App-Fenster, wird er gerade so weit nach links geschoben
        self.window.update_idletasks()
        app = self.widget.winfo_toplevel()
        right_edge = app.winfo_rootx() + app.winfo_width() - self.window.winfo_width() - 8
        if x > right_edge:
            self.window.wm_geometry(f"+{max(right_edge, 0)}+{y}")

    def hide(self, event=None):
        if self.window is not None:
            self.window.destroy()
            self.window = None
