"""Hoerprobe: Piper Thorsten (die heutige Stimme), als Vergleich. Laeuft in der Jarvis Umgebung.
  .\\.venv\\Scripts\\python.exe scripts\\hoertest\\thorsten.py
"""
import gemeinsam
from backend import tts

gemeinsam.laufen("0_thorsten_piper", "Piper Thorsten high, heutige Stimme, Prozessor",
                 tts.laden, lambda text: tts._umsetzung().erzeugen(text))
