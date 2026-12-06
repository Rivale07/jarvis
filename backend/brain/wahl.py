"""Welches Gehirn antwortet zuerst?

Seit 6h (2026-12-03, Grundsatz "Bedeutung erkennt die KI") gibt es hier keine Stichwortregeln mehr:
Immer antwortet zuerst das schnelle Gehirn (Haiku) und entscheidet selbst. Ist die Frage zu gross,
wuenscht Oliver ausdruecklich das starke Gehirn ("denk gruendlich", "frag Sonnet") oder soll eine
abgebrochene Antwort von Sonnet weitergehen ("mach weiter"), schreibt Haiku nur
config.ABGABE_ZEICHEN, und main.py fragt Sonnet. Wie das gemeint ist, steht im Systemprompt.

Die Wahl liefert den Namen des Gehirns aus config.GEHIRNE, nicht das Modell direkt. So kommt ein
drittes Gehirn spaeter mit einem Eintrag dazu.
"""

from dataclasses import dataclass

from backend import config

ABGABE_GRUND = "von Haiku abgegeben"
OFFEN_GRUND = "abgebrochene Sonnet-Antwort offen"


@dataclass
class Wahl:
    gehirn: str                  # Name aus config.GEHIRNE, z. B. "schnell"
    grund: str                   # kurz, fuer Anzeige und Protokoll
    art: str = "sofort"          # "sofort" (jetzt antworten und vorlesen), spaeter auch "hintergrund"
    darf_abgeben: bool = False   # das schnelle Gehirn darf an das starke abgeben

    @property
    def modell(self) -> str:
        return config.GEHIRNE[self.gehirn]


def waehlen(text: str, vorher: Wahl | None = None, folgefrage: bool = False,
            unterbrochen: Wahl | None = None) -> Wahl:
    """Waehlt das Gehirn, das zuerst gefragt wird: das Standardgehirn, das abgeben darf.

    Ausnahme (6j, ein Zustand, keine Stichwortregel): unterbrochen ist das Gehirn einer abgebrochenen
    Antwort, deren Hinweis noch offen ist. War das das starke Gehirn, antwortet es direkt. Grund:
    Claude hat seine ganze geschriebene Antwort im Verlauf, auch den nie gesprochenen Teil. Haiku nannte
    bei "Wo warst du stehen geblieben?" daraus Dinge, die Oliver nie gehoert hat (wenn er nicht abgab).
    text, vorher und folgefrage entscheiden nichts mehr."""
    if unterbrochen is not None and unterbrochen.gehirn == "stark":
        return Wahl("stark", OFFEN_GRUND)
    return Wahl(config.GEHIRN_STANDARD, "Standard", darf_abgeben=config.GEHIRN_STANDARD != "stark")
