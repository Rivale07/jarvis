// Oberflaeche von Jarvis (9a): Verbindung zum Backend, grosse Ansicht, Leiste, Einstellungen, Editor.
// Die App raet nie selbst: sie zeigt nur, was backend/ablauf.py und backend/fenster.py schicken.
// Den Port haengt Jarvis an die Adresse an (?port=...), er steht nur in backend/config.py.
// Laeuft auch ohne die App im Browser (dann ohne Fenster Knoepfe).

// Die App gibt den Port nach "#" mit (pywebview kodiert ein "?" in Dateiadressen kaputt), der Browser nach "?"
const PARAM = new URLSearchParams(location.search || location.hash.slice(1));
const port = PARAM.get("port") || new URLSearchParams(location.hash.slice(1)).get("port") || "8765";
const $ = (id) => document.getElementById(id);
const koerper = document.body;

let ws = null;
let api = null;               // window.pywebview.api in der App
let einst = {};               // Einstellungen von Jarvis
let grenzen = {};
let neustartNoetig = [];
let zustandJetzt = "getrennt";
let pausiert = false;
let sichtbar = true;
let grafikBeschaeftigt = false;
let vorschauAktiv = false;

// ------------------------------------------------------------------ Zustaende

const ZUSTAENDE = {
  wartet:       { name: "Wartet",        info: "Sag „Hey Jarvis“, Strg+Alt+J, Leertaste oder Klick aufs Hologramm" },
  hoert:        { name: "Hört zu",       info: "Ich höre dir zu" },
  erkennt:      { name: "Erkennt",       info: "Mache aus deiner Stimme Text" },
  denkt:        { name: "Denkt",         info: "Claude überlegt" },
  sucht:        { name: "Sucht",         info: "" },
  spricht:      { name: "Spricht",       info: "Reden oder „Hey Jarvis“ unterbricht, „Stopp“, Esc oder Klick macht still" },
  folgefrage:   { name: "Hört noch zu",  info: "Du kannst ohne „Hey Jarvis“ weiterfragen" },
  unterbrochen: { name: "Unterbrochen",  info: "" },
  pausiert:     { name: "Mikro stumm",   info: "Reagiert nicht auf Stimme und Taste. Tippen geht" },
  kein_mikro:   { name: "Kein Mikro",    info: "Headset anstecken oder einschalten. Jarvis merkt es von selbst. Tippen geht" },
  getrennt:     { name: "Keine Verbindung", info: "Jarvis läuft nicht. Versuche es wieder ..." },
};
// Standardtexte vom Backend (ablauf.TEXTE), die nicht extra angezeigt werden
const STANDARD_TEXTE = new Set(["Bereit.", "Hoere zu ...", "Erkenne ...", "Denke ...", "Spricht ...",
  "Hoere noch zu ...", "Unterbrochen.", "Pausiert.", "Kein Mikro."]);

function zustandZeigen(zustand, text, sekunden) {
  zustandJetzt = zustand;
  const z = ZUSTAENDE[zustand] || { name: text || zustand, info: "" };
  koerper.dataset.zustand = zustand;
  $("zustand-name").textContent = z.name;
  $("kopf-zustand").textContent = z.name;
  $("l-zustand").textContent = z.name;
  // Weicht der Text vom Standard ab (z. B. "Okay, still.", "Schreibt ..."), steht er als Info da
  $("zustand-info").textContent = text && !STANDARD_TEXTE.has(text) ? text : z.info;
  if (zustand === "pausiert") stummZeigen(true);
  else if (zustand === "wartet" && pausiert) stummZeigen(false);
  restzeitZeigen(zustand === "folgefrage" ? sekunden : null);
  if (!vorschauAktiv) Holo.zustand(zustand);
  if (zustand !== "sucht") document.querySelectorAll(".chip.laeuft").forEach((c) => { c.classList.remove("laeuft"); c.classList.add("fertig"); });
  if (zustand === "wartet" || zustand === "folgefrage" || zustand === "pausiert") antwortFertig();
  if (zustand !== "spricht") pegelLeiste(0);
  document.title = `Jarvis – ${z.name}`;
}

function restzeitZeigen(sekunden) {
  const balken = $("restzeit-balken");
  balken.style.transition = "none";
  balken.style.width = "100%";
  $("restzeit").classList.toggle("an", !!sekunden);
  if (!sekunden) return;
  balken.offsetWidth;
  balken.style.transition = `width ${sekunden}s linear`;
  balken.style.width = "0%";
}

function stummZeigen(an) {
  pausiert = an;
  document.querySelectorAll(".stumm-knopf").forEach((k) => {
    k.classList.toggle("stumm", an);
    k.textContent = an ? "Mikro stumm" : "Mikro an";
  });
  document.querySelector('#menue [data-m="stumm"]').textContent = an ? "Mikro wieder an" : "Mikro stumm";
}

// ------------------------------------------------------------------ Ereignisse und Werkzeug Chips

const WERKZEUG = { netz: "Sucht im Netz", seite: "Liest eine Seite", wetter: "Wetter wird geholt",
                   gedaechtnis: "Schaut im Gedächtnis nach" };

function ereignisZeigen(d) {
  const li = document.createElement("li");
  const zeit = document.createElement("b");
  zeit.textContent = d.zeit || "";
  li.append(zeit, document.createTextNode(d.text));
  $("ereignisse").prepend(li);
  while ($("ereignisse").children.length > 80) $("ereignisse").lastChild.remove();
  if (d.art === "suche") {
    document.querySelectorAll(".chip.laeuft").forEach((c) => { c.classList.remove("laeuft"); c.classList.add("fertig"); });
    const chip = document.createElement("span");
    chip.className = "chip laeuft";
    chip.textContent = WERKZEUG[d.werkzeug] || d.text;
    chip.title = d.text;
    $("chips").append(chip);
  }
}

// ------------------------------------------------------------------ Gespraech: Du Zeile und Antwort

let aktuell = null;     // { el, leise, roh, saetze: bool, timer: [], fertig }
let frageZeile = null;

function s(sekunden) {
  return sekunden === null || sekunden === undefined ? "?" : `${sekunden.toFixed(2)} s`;
}

function altesPaarWeg() {
  // Die letzte Frage mit Antwort rutscht nach oben in den Verlauf (blass, wie frueher im Fenster)
  const du = $("du"), an = $("antwort");
  if (!du.textContent.trim() && !an.textContent.trim()) return;
  const paar = document.createElement("div");
  paar.className = "paar";
  if (du.dataset.text) {
    const f = document.createElement("div");
    f.className = "f";
    f.textContent = "Du: " + du.dataset.text;
    paar.append(f);
  }
  const a = document.createElement("div");
  a.textContent = an.dataset.ganz || an.innerText.replace(/\s+/g, " ").trim();
  paar.append(a);
  $("frueher").append(paar);
  while ($("frueher").children.length > 20) $("frueher").firstChild.remove();
  timerWeg();
  an.innerHTML = "";
  an.className = "";
  an.dataset.ganz = "";
  du.textContent = "";
  du.dataset.text = "";
  du.classList.remove("an");
  $("chips").innerHTML = "";
  aktuell = null;
}

function duZeigen(text, info) {
  altesPaarWeg();
  const du = $("du");
  du.dataset.text = text;
  du.textContent = "Du: " + text;
  if (info) {
    const k = document.createElement("small");
    k.textContent = info;
    du.append(k);
  }
  du.classList.add("an");
  $("l-du").textContent = "Du: " + text;
  $("l-satz").textContent = "";
  ganzUnten();
}

function ganzUnten() {
  const g = $("gespraech");
  requestAnimationFrame(() => { g.scrollTop = g.scrollHeight; });
}

function timerWeg() {
  if (aktuell) { aktuell.timer.forEach(clearTimeout); aktuell.timer = []; }
  pegelStrom = null;
}

function antwortStart(d) {
  const an = $("antwort");
  if (aktuell && an.textContent.trim()) { altesPaarWeg(); }
  timerWeg();
  an.innerHTML = "";
  an.className = d.leise ? "leise" : "";
  aktuell = { el: an, leise: !!d.leise, roh: "", saetze: false, timer: [], fertig: false };
  gehirnZeigen(d.gehirn, d.grund);
  $("l-satz").textContent = "";
}

function gehirnZeigen(gehirn, grund) {
  if (!gehirn) return;
  const schild = $("gehirn-schild");
  schild.className = "gehirn " + gehirn.toLowerCase();
  schild.textContent = grund ? `${gehirn} · ${grund}` : gehirn;
  $("l-gehirn").textContent = gehirn;
}

let mdPlan = 0;
function antwortStueck(d) {
  if (!aktuell) antwortStart({});
  aktuell.roh += d.text;
  if (aktuell.leise && !mdPlan) {
    mdPlan = requestAnimationFrame(() => {
      mdPlan = 0;
      if (!aktuell) return;
      aktuell.el.innerHTML = markdown(aktuell.roh);
      $("l-satz").textContent = aktuell.roh.replace(/\s+/g, " ").trim().slice(-160);
      ganzUnten();
    });
  }
}

// Ein Satz ist ab d.start (Sekunden, Uhrzeit wie Date.now()/1000) zu hoeren. Jedes Wort erscheint genau
// zu seiner Zeit (echte Zeiten von der Stimme), immer als Originalwort.
const versatz = [];        // gemessene Verspaetung der Woerter in ms (Timer), fuer die Pruefung
function satzZeigen(d) {
  if (!aktuell) antwortStart({});
  if (aktuell.leise) return;
  aktuell.saetze = true;
  const satz = document.createElement("span");
  satz.className = "satz";
  satz.dataset.nr = d.nr;
  const woerter = d.woerter.map((w) => {
    const sp = document.createElement("span");
    sp.className = "w";
    sp.textContent = w.w;
    satz.append(sp);
    return sp;
  });
  aktuell.el.append(satz);
  const basis = d.start * 1000;
  d.woerter.forEach((w, i) => {
    const soll = basis + w.t * 1000;
    const id = setTimeout(() => {
      versatz.push(Date.now() - soll);
      if (versatz.length > 500) versatz.shift();
      woerter[i].classList.add("on");
      if (i === 0) aeltereVerblassen(satz);
      if (!vorschauAktiv) Holo.wort();
      leisteSatz(satz);
      if (i === 0) ganzUnten();
    }, Math.max(0, soll - Date.now()));
    aktuell.timer.push(id);
  });
  pegelStrom = { start: basis, werte: d.pegel || [] };
}

function aeltereVerblassen(neu) {
  const alle = [...aktuell.el.querySelectorAll(".satz")];
  const i = alle.indexOf(neu);
  alle.forEach((sz, k) => {
    sz.classList.toggle("alt", k === i - 1);
    sz.classList.toggle("aelter", k < i - 1);
  });
}

function leisteSatz(satz) {
  $("l-satz").textContent = [...satz.querySelectorAll(".w.on")].map((w) => w.textContent).join(" ");
}

function antwortUnterbrochen(d) {
  if (!aktuell) return;
  timerWeg();
  const an = aktuell.el;
  if (!aktuell.leise && aktuell.saetze) {
    // Nur was wirklich zu hoeren war: ganze Saetze vor satz_nr, vom Satz satz_nr die ersten d.woerter Woerter
    an.querySelectorAll(".satz").forEach((sz) => {
      const nr = +sz.dataset.nr;
      const ws = [...sz.querySelectorAll(".w")];
      if (nr < d.satz_nr) ws.forEach((w) => w.classList.add("on"));
      else if (nr === d.satz_nr) ws.forEach((w, i) => { if (i < d.woerter) w.classList.add("on"); else w.remove(); });
      else sz.remove();
    });
  } else if (!aktuell.leise) {
    an.textContent = d.angezeigt || d.text || "";
  }
  const cut = document.createElement("span");
  cut.className = "cut";
  cut.textContent = "abgebrochen";
  if (d.rest) {
    cut.title = "Klick zeigt den Rest, der nicht mehr gesagt wurde";
    cut.addEventListener("click", () => {
      const rest = document.createElement("span");
      rest.className = "rest";
      rest.textContent = " " + d.rest;
      cut.replaceWith(rest);
    }, { once: true });
  }
  an.append(cut);
  an.dataset.ganz = (d.angezeigt || d.text || "") + " [abgebrochen]";
  aktuell.fertig = true;
  $("l-satz").innerHTML = "";
  $("l-satz").append(document.createTextNode((d.angezeigt || "").split(/(?<=[.!?])\s/).pop() + " "));
  const lc = document.createElement("span");
  lc.className = "cut";
  lc.textContent = "abgebrochen";
  $("l-satz").append(lc);
}

function antwortFertig() {
  // Laut, aber keine Saetze mit Zeiten bekommen (Stimme ging nicht): dann den Text so zeigen
  if (aktuell && !aktuell.leise && !aktuell.saetze && !aktuell.fertig && aktuell.roh.trim()) {
    aktuell.el.textContent = aktuell.roh.trim();
  }
  if (aktuell) {
    aktuell.fertig = true;
    if (!aktuell.el.dataset.ganz) aktuell.el.dataset.ganz = aktuell.roh.replace(/\s+/g, " ").trim();
  }
}

function zeitenZeigen(d) {
  const teile = [];
  if (d.pause !== null) teile.push(`Pause ${s(d.pause)}`);
  if (d.erkennen !== null) teile.push(`Erkennen ${s(d.erkennen)}`);
  teile.push(`Claude ${s(d.claude)}`, `erster Satz ${s(d.satz)}`, `Stimme ${s(d.stimme)}`);
  if (d.abgabe !== null && d.abgabe !== undefined) teile.push(`(an Sonnet abgegeben nach ${s(d.abgabe)})`);
  if (d.suchen && d.suchen.length) teile.push(`(${d.suchen.join(", ")}; Antwort danach nach ${s(d.nach_werkzeug)})`);
  const z = $("zeiten");
  z.innerHTML = "";
  const gesamt = document.createElement("b");
  if (d.stimme === null && d.gesamt === null && aktuell && aktuell.leise) {
    // leise: es gibt keinen Ton, also die Zeit bis zum ersten Text
    gesamt.textContent = `Text nach ${s(d.claude)}`;
    gesamt.className = d.claude !== null && d.claude <= 2 ? "gut" : "langsam";
    teile.length = 0;
  } else {
    gesamt.textContent = `Bis zum ersten Ton: ${s(d.gesamt)}`;
    gesamt.className = d.gesamt !== null && d.gesamt <= 2 ? "gut" : "langsam";
  }
  z.append(gesamt, document.createElement("br"), document.createTextNode(teile.join(" + ")));
}

// Kleines Markdown fuer leise Antworten: Absaetze, Listen, Ueberschriften, Code, fett, kursiv, Links.
// Erst alles maskieren, dann nur die eigenen Auszeichnungen einsetzen (kein fremdes HTML).
function maske(t) {
  return t.replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";");
}
function inline(t) {
  const codes = [];
  t = t.replace(/`([^`]+)`/g, (_, c) => { codes.push(c); return `\u0000${codes.length - 1}\u0000`; });
  t = maske(t)
    .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, (_, txt, url) => `<a href="#" data-url="${url}">${txt}</a>`)
    .replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>")
    .replace(/(^|[^*])\*([^*\s][^*]*)\*/g, "$1<i>$2</i>");
  return t.replace(/\u0000(\d+)\u0000/g, (_, i) => `<code>${maske(codes[+i])}</code>`);
}
function markdown(text) {
  const zeilen = text.replace(/\r/g, "").split("\n");
  let html = "", liste = null, absatz = [], code = null;
  const absatzZu = () => { if (absatz.length) { html += `<p>${inline(absatz.join(" "))}</p>`; absatz = []; } };
  const listeZu = () => { if (liste) { html += `</${liste}>`; liste = null; } };
  for (const z of zeilen) {
    if (code !== null) {
      if (/^\s*```/.test(z)) { html += `<pre><code>${maske(code.join("\n"))}</code></pre>`; code = null; }
      else code.push(z);
      continue;
    }
    if (/^\s*```/.test(z)) { absatzZu(); listeZu(); code = []; continue; }
    let m;
    if ((m = z.match(/^\s*(#{1,4})\s+(.*)$/))) { absatzZu(); listeZu(); html += `<h${m[1].length + 1}>${inline(m[2])}</h${m[1].length + 1}>`; continue; }
    if ((m = z.match(/^\s*[-*•]\s+(.*)$/)) || (m = z.match(/^\s*\d+[.)]\s+(.*)$/))) {
      absatzZu();
      const art = /^\s*\d/.test(z) ? "ol" : "ul";
      if (liste !== art) { listeZu(); html += `<${art}>`; liste = art; }
      html += `<li>${inline(m[1])}</li>`;
      continue;
    }
    if (!z.trim()) { absatzZu(); listeZu(); continue; }
    listeZu();
    absatz.push(z.trim());
  }
  if (code !== null) html += `<pre><code>${maske(code.join("\n"))}</code></pre>`;
  absatzZu(); listeZu();
  return html;
}
document.addEventListener("click", (e) => {
  const a = e.target.closest("a[data-url]");
  if (!a) return;
  e.preventDefault();
  if (api) api.oeffnen(a.dataset.url); else window.open(a.dataset.url, "_blank");
});

// ------------------------------------------------------------------ Pegel: Mikro beim Zuhoeren, Stimme beim Sprechen

let pegelStrom = null;   // { start (ms), werte (20 pro Sekunde) }
function pegelLeiste(v) {
  $("l-pegel").firstChild.style.width = Math.round(Math.min(1, v) * 100) + "%";
}
setInterval(() => {
  if (zustandJetzt !== "spricht" || !pegelStrom) return;
  const i = Math.floor((Date.now() - pegelStrom.start) / 50);
  pegelLeiste(i >= 0 && i < pegelStrom.werte.length ? pegelStrom.werte[i] / 100 : 0);
}, 50);

// ------------------------------------------------------------------ Verbindung

function verbinden() {
  ws = new WebSocket(`ws://127.0.0.1:${port}`);
  ws.onopen = () => {
    $("text").disabled = false;
    senden({ typ: "einstellungen" });
  };
  ws.onclose = () => {
    $("text").disabled = true;
    zustandZeigen("getrennt");
    setTimeout(verbinden, 2000);
  };
  ws.onmessage = (e) => {
    const d = JSON.parse(e.data);
    switch (d.typ) {
      case "zustand": zustandZeigen(d.zustand, d.text, d.sekunden); break;
      case "ereignis": ereignisZeigen(d); break;
      case "mikro": $("mikro").textContent = d.name || "keins"; break;
      case "pausiert": stummZeigen(!!d.an); break;
      case "pegel": if (d.quelle === "mikro") { Holo.pegel(d.wert); pegelLeiste(Math.min(1, d.wert * 7)); } break;
      case "erkannt": duZeigen(d.text || "(nichts verstanden)", `erkannt in ${s(d.sekunden)}`); break;
      case "antwort_verwerfen":
        timerWeg();
        $("antwort").innerHTML = "";
        aktuell = null;
        if (d.frage_auch) { $("du").textContent = ""; $("du").dataset.text = ""; $("du").classList.remove("an"); }
        break;
      case "antwort_start": antwortStart(d); break;
      case "antwort_gehirn": gehirnZeigen(d.gehirn, d.grund); break;
      case "antwort_stueck": antwortStueck(d); break;
      case "satz": satzZeigen(d); break;
      case "antwort_zeit": $("zeiten").textContent = `erstes Wort nach ${s(d.sekunden)}`; break;
      case "zeiten": zeitenZeigen(d); break;
      case "antwort_unterbrochen": antwortUnterbrochen(d); break;
      case "fehler": {
        if (!aktuell) antwortStart({});
        const f = document.createElement("div");
        f.className = "fehler";
        f.textContent = d.text;
        aktuell.el.append(f);
        break;
      }
      case "grafik": grafikBeschaeftigt = !!d.beschaeftigt; holoLaufen();
        $("grafik-hinweis").textContent = d.beschaeftigt ? "Grafikkarte beschäftigt (Spiel?): Hologramm schläft" : ""; break;
      case "gehirn_neustart": meldung(d.text); if (d.zustand !== "fertig") $("zustand-info").textContent = d.text; break;
      case "einstellungen": einstellungenBekommen(d); break;
      case "einstellung_ok": einstellungOk(d); break;
      case "editor_liste": editorListe(d.dateien); break;
      case "editor_datei": editorDatei(d); break;
      case "editor_gespeichert": editorGespeichert(d); break;
    }
  };
}

function senden(daten) {
  if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(daten));
}

let meldungT = 0;
function meldung(text) {
  $("meldung").textContent = text;
  $("meldung").classList.add("an");
  clearTimeout(meldungT);
  meldungT = setTimeout(() => $("meldung").classList.remove("an"), 3500);
}

// ------------------------------------------------------------------ Bedienung

function zuhoeren() { senden({ typ: "zuhoeren" }); }
function stopp() { senden({ typ: "stopp" }); }
function stummUmschalten() { senden({ typ: "pausieren", an: !pausiert }); }

Holo.beiKlick = () => {
  if (zustandJetzt === "spricht") stopp();
  else zuhoeren();
};

$("k-stumm").addEventListener("click", stummUmschalten);
$("l-stumm").addEventListener("click", stummUmschalten);
$("k-ansicht").addEventListener("click", () => ansichtWechseln("leiste"));
$("l-gross").addEventListener("click", () => ansichtWechseln("gross"));
$("k-weg").addEventListener("click", () => api && api.verstecken());
$("k-einst").addEventListener("click", () => einstellungenOeffnen());

function ansichtWechseln(name) {
  if (api) api.ansicht(name || (koerper.classList.contains("gross") ? "leiste" : "gross"));
  else App.ansichtGesetzt(name || (koerper.classList.contains("gross") ? "leiste" : "gross"));
}

const feld = $("text");
let leiseAn = true;
$("leise").addEventListener("click", () => {
  leiseAn = !leiseAn;
  leiseZeigen();
  senden({ typ: "einstellung", schluessel: "getippt_leise", wert: leiseAn });
});
function leiseZeigen() {
  $("leise").classList.toggle("an", leiseAn);
  $("leise").textContent = leiseAn ? "Leise" : "Laut";
  $("leise").title = leiseAn ? "Getippt heisst leise: Antwort nur als Text. Klick: auch vorlesen"
                             : "Antwort wird auch vorgelesen. Klick: nur als Text";
}
$("modell").addEventListener("change", () => {
  senden({ typ: "einstellung", schluessel: "modell_getippt", wert: $("modell").value });
  feld.focus();
});

$("eingabe").addEventListener("submit", (e) => {
  e.preventDefault();
  const text = feld.value.trim();
  if (!text || !ws || ws.readyState !== WebSocket.OPEN) return;
  duZeigen(text, leiseAn ? "getippt, leise" : "getippt");
  senden({ typ: "text", text, leise: leiseAn, modell: $("modell").value });
  feld.value = "";
  feld.blur();     // damit die Leertaste danach wieder zum Reden geht
});
feld.addEventListener("keydown", (e) => {
  if (e.key.length === 1 || e.key === "Backspace") Holo.tippen(.3);   // wie in der Vorlage: Tippen bewegt die Funken
});

document.addEventListener("keydown", (e) => {
  const ziel = e.target.tagName;
  if (e.key === "Escape") {
    // Esc heisst immer Stopp (und schliesst offene Menues)
    stopp();
    menueZu();
    if (ziel === "INPUT") feld.blur();
    return;
  }
  if (ziel === "INPUT" || ziel === "TEXTAREA" || ziel === "SELECT") return;
  if (ziel === "BUTTON" && (e.key === " " || e.key === "Enter")) return;
  if (e.code === "Space" && !e.repeat) {
    e.preventDefault();
    zuhoeren();
    return;
  }
  if (e.key.length === 1) Holo.tippen(.35);
});

// Rechtsklick Menue
document.addEventListener("contextmenu", (e) => {
  if (e.target.closest("input, textarea")) return;     // dort bleibt Kopieren und Einfuegen
  e.preventDefault();
  const m = $("menue");
  m.hidden = false;
  const b = m.getBoundingClientRect();
  m.style.left = Math.min(e.clientX, innerWidth - b.width - 6) + "px";
  m.style.top = Math.min(e.clientY, innerHeight - b.height - 6) + "px";
});
function menueZu() { $("menue").hidden = true; }
document.addEventListener("pointerdown", (e) => { if (!e.target.closest("#menue")) menueZu(); });
$("menue").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  menueZu();
  const was = b.dataset.m;
  if (was === "ansicht") ansichtWechseln();
  else if (was === "stumm") stummUmschalten();
  else if (was === "einst") einstellungenOeffnen();
  else if (was === "protokoll") senden({ typ: "protokoll_live" });
  else if (was === "beenden") { if (confirm("Jarvis ganz beenden?")) senden({ typ: "beenden" }); }
});

// Groesse aendern (rahmenlos gibt es keinen Rand): Griff unten rechts
(() => {
  const g = $("griff");
  let start = null;
  g.addEventListener("pointerdown", (e) => {
    start = { x: e.screenX, y: e.screenY, w: outerWidth, h: outerHeight };
    g.setPointerCapture(e.pointerId);
  });
  g.addEventListener("pointermove", (e) => {
    if (!start || !api) return;
    api.groesse(start.w + (e.screenX - start.x), start.h + (e.screenY - start.y));
  });
  g.addEventListener("pointerup", () => { start = null; });
})();

// ------------------------------------------------------------------ fuer backend/app.py

window.App = {
  ansichtGesetzt(name) {
    koerper.classList.toggle("gross", name === "gross");
    koerper.classList.toggle("leiste", name === "leiste");
    if (name === "leiste") einstellungenZu();
    holoLaufen();
    setTimeout(() => Holo.platz(), 50);
  },
  sichtbar(ja) {
    sichtbar = !!ja;
    holoLaufen();
  },
  versatz() {
    // Verspaetung der Woerter gegen ihre Sollzeit (ms): Median und 95. Perzentil
    const v = [...versatz].sort((a, b) => a - b);
    return v.length ? { n: v.length, median: v[Math.floor(v.length / 2)], p95: v[Math.floor(v.length * .95)] } : null;
  },
};

function holoLaufen() {
  // Das Hologramm zeichnet nur, wenn es zu sehen ist: grosse Ansicht, Fenster sichtbar, an, keine Spiel Last
  const an = einst.hologramm !== false;
  koerper.classList.toggle("ohne-holo", !an);
  Holo.an(an && koerper.classList.contains("gross"));
  Holo.laufen(sichtbar && !document.hidden && !grafikBeschaeftigt && koerper.classList.contains("gross") && an);
}
document.addEventListener("visibilitychange", holoLaufen);

window.addEventListener("pywebviewready", () => {
  api = window.pywebview.api;
  koerper.classList.add("app");
  api.info().then((i) => { App.ansichtGesetzt(i.ansicht); App.sichtbar(i.sichtbar); });
});

// ------------------------------------------------------------------ Einstellungen

const FELDER = {
  app: [
    ["startansicht", "Ansicht beim Start", "Beim Anmelden: nur im Tray, grosse Ansicht oder Leiste. Wirkt beim nächsten Start",
      { tray: "Nur Tray", gross: "Grosse Ansicht", leiste: "Leiste" }],
    ["leiste_oben", "Leiste immer im Vordergrund", ""],
    ["getippt_leise", "Getippt heisst leise", "Getippte Fragen nur als Text beantworten, ohne Stimme und ohne Folgefrage"],
    ["hologramm", "Hologramm zeigen", "Aus: nur Text, schont die Grafikkarte"],
    ["fps", "Bilder pro Sekunde", "Wenn etwas passiert. Mehr sieht flüssiger aus, braucht mehr Grafikkarte"],
    ["fps_ruhe", "Bilder pro Sekunde in Ruhe", "Wenn Jarvis wartet, stumm ist oder kein Mikro hat"],
    ["schriftgroesse", "Schriftgrösse in Prozent", ""],
    ["taste_app", "Taste: App zeigen und verstecken", "Zum Beispiel win+shift+j"],
    ["taste_zuhoeren", "Taste: Zuhören", "Zum Beispiel ctrl+alt+j. Wirkt sofort"],
  ],
  jarvis: [
    ["wakeword", "„Hey Jarvis“ hören", "Aus: nur noch Taste, Leertaste und Klick"],
    ["folgefrage_s", "Folgefragen Fenster in Sekunden", "So lange hört Jarvis nach einer Antwort ohne „Hey Jarvis“ zu. 0 = aus"],
    ["modell_getippt", "Modell für getippte Fragen", "Sprache läuft immer auf Auto",
      { auto: "Auto", haiku: "Haiku", sonnet: "Sonnet", opus: "Opus" }],
    ["stimme_tempo", "Tempo der Stimme", "1 = normal, höher = schneller", null, 0.05],
    ["stimme_lautstaerke", "Lautstärke der Stimme", "1 = volle Lautstärke", null, 0.05],
    ["autostart", "Mit Windows starten", "Legt die Verknüpfung im Autostart an oder entfernt sie"],
    ["protokoll_tage", "Protokolle behalten (Tage)", "Mindestens 90"],
  ],
  hologramm: [
    ["hologramm_sucht", "Wenn Jarvis sucht", "", { a: "A: Scanner", b: "B: Kometen" }],
    ["hologramm_pausiert", "Wenn das Mikro stumm ist", "", { a: "A: Gedimmt", b: "B: Eingezogen" }],
  ],
};

function einstellungenBekommen(d) {
  einst = d.werte || {};
  grenzen = d.grenzen || grenzen;
  neustartNoetig = d.neustart || [];
  // anwenden, was die Oberflaeche selbst betrifft
  document.documentElement.style.setProperty("--schrift", (einst.schriftgroesse || 100) / 100);
  Holo.bildrate(einst.fps, einst.fps_ruhe);
  if (!vorschauAktiv) Holo.vorschlag(einst.hologramm_sucht, einst.hologramm_pausiert);
  leiseAn = einst.getippt_leise !== false;
  leiseZeigen();
  if (einst.modell_getippt) $("modell").value = einst.modell_getippt;
  holoLaufen();
  for (const teil of Object.keys(FELDER)) felderBauen(teil);
}

function felderBauen(teil) {
  const seite = document.querySelector(`[data-seite="${teil}"]`);
  let box = seite.querySelector(".felder");
  if (!box) { box = document.createElement("div"); box.className = "felder"; seite.prepend(box); }
  if (box.contains(document.activeElement)) return;     // nicht unter den Fingern neu bauen
  box.innerHTML = "";
  for (const [k, titel, hilfe, auswahl, schritt] of FELDER[teil]) {
    const g = grenzen[k] || {};
    const zeile = document.createElement("div");
    zeile.className = "zeile";
    const lab = document.createElement("label");
    lab.textContent = titel;
    lab.htmlFor = "e-" + k;
    let ein;
    if (g.typ === "bool") {
      ein = document.createElement("input");
      ein.type = "checkbox";
      ein.checked = !!einst[k];
      ein.addEventListener("change", () => setzen(k, ein.checked, zeile));
    } else if (g.werte) {
      ein = document.createElement("select");
      for (const w of g.werte) {
        const o = document.createElement("option");
        o.value = w;
        o.textContent = (auswahl && auswahl[w]) || w;
        ein.append(o);
      }
      ein.value = einst[k];
      ein.addEventListener("change", () => setzen(k, ein.value, zeile));
    } else if (g.min !== undefined) {
      ein = document.createElement("input");
      ein.type = "number";
      ein.min = g.min; ein.max = g.max; ein.step = schritt || 1;
      ein.value = einst[k];
      ein.addEventListener("change", () => {
        const v = schritt ? parseFloat(ein.value) : parseInt(ein.value, 10);
        if (!isNaN(v)) setzen(k, v, zeile);
      });
    } else {
      ein = document.createElement("input");
      ein.type = "text";
      ein.value = einst[k] || "";
      ein.addEventListener("change", () => setzen(k, ein.value.trim().toLowerCase(), zeile));
    }
    ein.id = "e-" + k;
    zeile.append(lab, ein);
    const h = document.createElement("div");
    h.className = "klein";
    h.textContent = hilfe || "";
    if (neustartNoetig.includes(k)) {
      const n = document.createElement("span");
      n.className = "neustart";
      n.textContent = (hilfe ? " · " : "") + "wirkt nach einem Neustart von Jarvis";
      h.append(n);
    }
    const ok = document.createElement("span");
    ok.className = "rueck";
    h.append(" ", ok);
    zeile.append(h);
    zeile.dataset.k = k;
    box.append(zeile);
  }
}

function setzen(k, wert, zeile) {
  senden({ typ: "einstellung", schluessel: k, wert });
  const r = zeile && zeile.querySelector(".rueck");
  if (r) { r.textContent = "..."; r.className = "rueck"; }
}

function einstellungOk(d) {
  const zeile = document.querySelector(`.zeile[data-k="${d.schluessel}"]`);
  const r = zeile && zeile.querySelector(".rueck");
  if (r) { r.textContent = d.meldung; r.className = "rueck " + (d.ok ? "ok" : "nein"); }
  else if (!d.ok) meldung(d.meldung);
}

function einstellungenOeffnen() {
  if (koerper.classList.contains("leiste")) ansichtWechseln("gross");
  $("einst").hidden = false;
  senden({ typ: "einstellungen" });
}
function einstellungenZu() {
  $("einst").hidden = true;
  vorschauEnde();
}
$("einst-zu").addEventListener("click", einstellungenZu);
document.querySelectorAll("#einst-kopf nav button").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll("#einst-kopf nav button").forEach((x) => x.classList.toggle("an", x === b));
  document.querySelectorAll("#einst-inhalt .seite").forEach((s) => s.classList.toggle("an", s.dataset.seite === b.dataset.tab));
  koerper.classList.toggle("editor-breit", b.dataset.tab === "editor");
  koerper.classList.toggle("einst-schmal", b.dataset.tab === "hologramm");
  if (b.dataset.tab === "editor") senden({ typ: "editor_liste" });
  if (b.dataset.tab !== "hologramm") vorschauEnde();
}));

// Vorschau aller Zustaende und Vorschlaege
const VORSCHAU = [
  ["idle", "Ruhe"], ["listen", "Hört zu"], ["think", "Denkt"], ["speak", "Spricht"], ["error", "Kein Mikro"],
  ["sucht:a", "Sucht A: Scanner"], ["sucht:b", "Sucht B: Kometen"],
  ["pause:a", "Pausiert A: Gedimmt"], ["pause:b", "Pausiert B: Eingezogen"],
];
let vorschauT = 0;
(() => {
  const box = $("vorschau-knoepfe");
  for (const [s, name] of VORSCHAU) {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = name;
    b.dataset.s = s;
    b.addEventListener("click", () => vorschau(s, b));
    box.append(b);
  }
  const z = document.createElement("button");
  z.type = "button";
  z.textContent = "Wieder echt";
  z.addEventListener("click", vorschauEnde);
  box.append(z);
})();
function vorschau(s, knopf) {
  vorschauAktiv = true;
  clearInterval(vorschauT);
  document.querySelectorAll("#vorschau-knoepfe button").forEach((b) => b.classList.toggle("an", b === knopf));
  const [zust, vor] = s.split(":");
  if (vor) Holo.vorschlag(zust === "sucht" ? vor : null, zust === "pause" ? vor : null);
  Holo.vorschau(zust);
  let t = 0;
  if (zust === "speak") vorschauT = setInterval(() => Holo.wort(), 380);
  if (zust === "listen") vorschauT = setInterval(() => { t += .08; Holo.pegel(Math.max(0, Math.sin(t * 7) * .5 + Math.sin(t * 13.7) * .3) * .1); }, 80);
}
function vorschauEnde() {
  if (!vorschauAktiv) return;
  vorschauAktiv = false;
  clearInterval(vorschauT);
  document.querySelectorAll("#vorschau-knoepfe button").forEach((b) => b.classList.remove("an"));
  Holo.vorschlag(einst.hologramm_sucht, einst.hologramm_pausiert);
  Holo.zustand(zustandJetzt);
}

// ------------------------------------------------------------------ Editor fuer Persona, Gedaechtnis, Notizen

let editorPfad = null, editorOriginal = "";
function editorListe(dateien) {
  const ul = $("editor-liste");
  ul.innerHTML = "";
  let gruppe = null;
  const NAMEN = { persona: "Persona", gedaechtnis: "Gedächtnis", notizen: "Notizen" };
  for (const d of dateien) {
    if (d.art !== gruppe) {
      gruppe = d.art;
      const g = document.createElement("li");
      g.className = "gruppe";
      g.textContent = NAMEN[d.art] || d.art;
      ul.append(g);
    }
    const li = document.createElement("li");
    li.textContent = d.pfad === "persona.md" ? "persona.md" : d.pfad.replace(/^[^/]+\//, "");
    li.title = d.pfad;
    li.dataset.pfad = d.pfad;
    li.classList.toggle("an", d.pfad === editorPfad);
    li.addEventListener("click", () => {
      if (editorPfad && $("editor-text").value !== editorOriginal && !confirm("Änderungen verwerfen?")) return;
      senden({ typ: "editor_lesen", pfad: d.pfad });
    });
    ul.append(li);
  }
}
function editorDatei(d) {
  if (d.text === null) { $("editor-meldung").textContent = d.fehler || "Nicht lesbar"; return; }
  editorPfad = d.pfad;
  editorOriginal = d.text;
  $("editor-name").textContent = d.pfad;
  $("editor-text").value = d.text;
  $("editor-text").disabled = false;
  $("editor-speichern").disabled = false;
  $("editor-meldung").textContent = d.gesperrt ? "Der Gedächtnis-Schreiber läuft gerade, Speichern ist gesperrt." : "";
  document.querySelectorAll("#editor-liste li").forEach((li) => li.classList.toggle("an", li.dataset.pfad === d.pfad));
}
$("editor-speichern").addEventListener("click", () => {
  if (!editorPfad) return;
  $("editor-meldung").textContent = "Speichere ...";
  senden({ typ: "editor_speichern", pfad: editorPfad, text: $("editor-text").value });
});
function editorGespeichert(d) {
  $("editor-meldung").textContent = d.meldung;
  if (d.ok && d.pfad === editorPfad) editorOriginal = $("editor-text").value;
}
$("editor-text").addEventListener("keydown", (e) => {
  if (e.key === "s" && e.ctrlKey) { e.preventDefault(); $("editor-speichern").click(); }
});

// ------------------------------------------------------------------ Start

stummZeigen(false);
leiseZeigen();
zustandZeigen("getrennt");
verbinden();
