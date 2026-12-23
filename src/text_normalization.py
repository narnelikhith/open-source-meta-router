import unicodedata


def normalize_text(text):
    text = unicodedata.normalize("NFC", text)

    for char in ("\u200b", "\ufeff", "\u2060"):
        text = text.replace(char, "")

    return text.strip().casefold()
