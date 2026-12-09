"""Welches Gehirn antwortet zuerst?

Seit 6h (2026-12-03, Grundsatz "Bedeutung erkennt die KI") gibt es hier keine Stichwortregeln mehr:
Immer antwortet zuerst das schnelle Gehirn (Haiku) und entscheidet selbst. Ist die Frage zu gross,
wuenscht Oliver ausdruecklich das starke Gehirn ("denk gruendlich", "frag Sonnet") oder soll eine
abgebrochene Antwort von Sonnet weitergehen ("mach weiter"), schreibt Haiku nur
config.ABGABE_ZEICHEN, und antworten.py fragt Sonnet. Wie das gemeint ist, steht im Systemprompt.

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
    darf_abgeben: bool = False   # das schnelle Gehirn darf an das starke abgeben

    @property
    def modell(self) -> str:
        return config.GEHIRNE[self.gehirn]


def waehlen(sonnet_offen: bool = False) -> Wahl:
    """Waehlt das Gehirn, das zuerst gefragt wird: das Standardgehirn, das abgeben darf.

    Ausnahme (6j, ein Zustand, keine Stichwortregel): sonnet_offen heisst, eine abgebrochene Antwort
    des starken Gehirns hat noch einen offenen Hinweis. Dann antwortet das starke Gehirn direkt. Grund:
    Claude hat seine ganze geschriebene Antwort im Verlauf, auch den nie gesprochenen Teil. Haiku nannte
    bei "Wo warst du stehen geblieben?" daraus Dinge, die Oliver nie gehoert hat (wenn er nicht abgab).
    Text, vorige Wahl und Folgefrage entschieden seit 6h nichts mehr und fielen in 6k weg."""
    if sonnet_offen:
        return Wahl("stark", OFFEN_GRUND)
    return Wahl(config.GEHIRN_STANDARD, "Standard", darf_abgeben=config.GEHIRN_STANDARD != "stark")


VON_HAND_GRUND = "von Hand gewählt"


def von_hand(modell: str, sonnet_offen: bool = False) -> Wahl:
    """9a: Modellwahl in der App, nur fuer Getipptes. "auto" ist die normale Wahl oben. "haiku" antwortet
    selbst, ohne Abgabe (ohne Vorspann gibt Haiku laut Systemprompt nie ab), "sonnet" und "opus" direkt."""
    gehirn = config.MODELLWAHL.get(modell)
    if gehirn is None:
        return waehlen(sonnet_offen)
    return Wahl(gehirn, VON_HAND_GRUND)
