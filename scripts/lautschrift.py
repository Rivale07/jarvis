"""Lautschrift Vorschlag fuer das Aussprache Woerterbuch (Schritt 7).

Phonemisiert ein englisches Wort mit espeak-ng (das in Piper eingebaut ist) und bildet
englische Laute auf die naechsten deutschen ab. Thorsten hat nur deutsche Laute gelernt:
"th", englisches "w" oder "r" wuerden sonst Muell ergeben.

  .\\.venv\\Scripts\\python.exe -m scripts.lautschrift Huffman "Pull Request"

Ausgabe: fertige Zeilen fuer data/aussprache.txt, zum Beispiel
  Huffman = [[hˈafmən]]
"""

import sys

from backend import config

# Englische Laute, die Thorsten nicht kennt, auf die naechsten deutschen abgebildet.
# Laengere Folgen zuerst. Rechts nur Laute, die auch in deutschem Text vorkommen (siehe deutsche_laute).
#   espeak schreibt im Deutschen "r" als r und "-er" am Wortende als ɜ, Diphthong "eu" als ɔø.
ENGLISCH_ZU_DEUTSCH = [
    ("oʊ", "oː"), ("əʊ", "oː"), ("ɔɪ", "ɔø"), ("ɪə", "iːɜ"), ("ʊə", "uːɜ"), ("eə", "ɛːɜ"),
    ("ɝ", "œːr"), ("ɚ", "ɜ"), ("ɾ", "t"),       # ɾ ist im Englischen ein weiches t ("Router")
    ("ɹ", "r"), ("θ", "s"), ("ð", "d"), ("w", "v"), ("æ", "ɛ"), ("ʌ", "a"), ("ɒ", "ɔ"),
    ("ᵻ", "ɪ"), ("ɫ", "l"), ("ʔ", ""), ("ɬ", "l"), ("ɐ", "a"),
]

_stimme = None
_deutsch: set[str] | None = None


def _laden():
    global _stimme
    if _stimme is None:
        from piper import PiperVoice
        _stimme = PiperVoice.load(str(config.TTS_STIMME))
    return _stimme


def _espeak(sprache: str, text: str) -> str:
    from piper.phonemize_espeak import EspeakPhonemizer
    stimme = _laden()
    p = EspeakPhonemizer(stimme.espeak_data_dir)
    return "".join("".join(satz) for satz in p.phonemize(sprache, text)).strip()


def deutsche_laute() -> set[str]:
    """Alle Lautzeichen, die espeak fuer deutschen Text erzeugt. Nur die kennt Thorsten gut."""
    global _deutsch
    if _deutsch is None:
        probe = ("Zwölf Boxkämpfer jagen Viktor quer über den großen Sylter Deich. Fix, Schwyz! quäkt Jürgen "
                 "blöd vom Paß. Ich möchte morgen früh um halb acht mit dem Zug nach Zürich fahren, weil "
                 "dort eine Ausstellung über Raumfahrt eröffnet wird. Heute Abend regnet es, aber die Sonne "
                 "kommt bald wieder. Häuser, Bäume, Eulen, Leute, Geige, Chor, Rache, Ich, Ach, Juni, Genie, "
                 "Ingenieur, Dschungel, Tschüss, Pfeife, Quelle, Xylophon, Theorie, Rhythmus, Vase, Wasser.")
        _deutsch = set(_espeak("de", probe))
    return _deutsch


def vorschlag(wort: str) -> tuple[str, str, set[str]]:
    """(englische Lautschrift, deutsche Lautschrift, Zeichen, die Thorsten trotzdem nicht kennt)"""
    englisch = _espeak("en-us", wort)
    deutsch = englisch
    for von, nach in ENGLISCH_ZU_DEUTSCH:
        deutsch = deutsch.replace(von, nach)
    fremd = {z for z in deutsch if z not in deutsche_laute() and not z.isspace()}
    return englisch, deutsch, fremd


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    for wort in sys.argv[1:]:
        englisch, deutsch, fremd = vorschlag(wort)
        print(f"{wort} = [[{deutsch}]]    # englisch: {englisch}"
              + (f"  ACHTUNG unbekannt: {''.join(sorted(fremd))}" if fremd else ""))


if __name__ == "__main__":
    main()
