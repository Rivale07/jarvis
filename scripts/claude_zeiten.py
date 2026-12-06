import json
import time

from backend import brain
from backend.brain import claude_code as cc

p = cc._ClaudeProzess("haiku")
fragen = ["Wie spät ist es?", "Was ist die Hauptstadt von Kanada?", "Erzähl einen kurzen Witz.",
          "Wie viele Beine hat eine Spinne?", "Was kann ich heute kochen?",
          "Wie heisst der höchste Berg der Schweiz?", "Was ist zwei plus zwei?",
          "Gib mir einen Tipp gegen Müdigkeit."]
for f in fragen:
    text = f"[Aktuelle Zeit: {brain._jetzt()}]\n{f}"
    p.proc.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": text}},
                                  ensure_ascii=False) + "\n")
    p.proc.stdin.flush()
    t = time.perf_counter()
    marken, bloecke, andere = {}, [], []
    while True:
        e = p.ereignisse.get()
        jetzt = round(time.perf_counter() - t, 2)
        if e.get("type") == "stream_event":
            ev = e["event"]
            typ = ev.get("type")
            if typ == "message_start":
                marken.setdefault("start", jetzt)
            if typ == "content_block_start":
                bloecke.append((ev["content_block"]["type"], jetzt))
            if typ == "content_block_delta" and ev["delta"].get("type") == "text_delta":
                marken.setdefault("text", jetzt)
        elif e.get("type") == "result":
            u = e.get("usage", {})
            print(f"{f[:26]:26s} start {marken.get('start')}  text {marken.get('text')}  ende {jetzt}  "
                  f"bloecke {bloecke}  api {e.get('duration_api_ms')}ms  "
                  f"cache_read {u.get('cache_read_input_tokens')} cache_neu {u.get('cache_creation_input_tokens')} "
                  f"input {u.get('input_tokens')}  andere {andere}")
            break
        else:
            andere.append((e.get("type"), e.get("subtype"), jetzt))
p.beenden()
