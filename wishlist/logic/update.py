"""Gibt es eine neuere Version auf GitHub? Nur das Vergleichen – das Nachfragen macht die Oberfläche."""

RELEASES_URL = "https://api.github.com/repos/michi-mk-zh/Wishlist/releases/latest"
DOWNLOAD_URL = "https://github.com/michi-mk-zh/Wishlist/releases/latest"


def version_numbers(text):
    """ "v1.10" -> (1, 10). Kein gültiger Text -> None."""
    text = str(text).strip().lstrip("vV")
    try:
        return tuple(int(part) for part in text.split("."))
    except ValueError:
        return None


def is_newer(latest, current):
    """True, wenn `latest` (z.B. der Git-Tag "v1.2") neuer ist als `current` (z.B. "1.1")."""
    new, old = version_numbers(latest), version_numbers(current)
    if new is None or old is None:
        return False
    length = max(len(new), len(old))           # 1.1 und 1.1.0 sind gleich
    return new + (0,) * (length - len(new)) > old + (0,) * (length - len(old))
