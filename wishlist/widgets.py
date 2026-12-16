"""Kleine Bausteine für die Oberfläche: Symbole für Buttons und Tooltips."""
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

    name: "check", "plus", "trash" oder "undo"
    """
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
    else:
        raise ValueError(f"Unbekanntes Symbol: {name}")

    return ctk.CTkImage(light_image=image, dark_image=image, size=(size, size))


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
