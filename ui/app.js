// Oberflaeche von Jarvis (9a, umgebaut in 9b): Verbindung zum Backend, grosse Ansicht, Leiste, die Seite fuer
// Einstellungen und Log, Editor, Gemerkt mit Rueckgaengig, Quellen, Kopieren.
// Die App raet nie selbst: sie zeigt nur, was backend/ablauf.py, fenster.py und app_dienst.py schicken.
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
let statusClaude = { art: null };

function el(tag, klasse, text) {
  const e = document.createElement(tag);
  if (klasse) e.className = klasse;
  if (text !== undefined) e.textContent = text;
  return e;
}
function symbol(name) {
  const ns = "http://www.w3.org/2000/svg";
  const s = document.createElementNS(ns, "svg");
  const u = document.createElementNS(ns, "use");
  u.setAttribute("href", "#i-" + name);
  s.append(u);
  return s;
}
function symbolSetzen(knopf, name) {
  knopf.querySelector("use").setAttribute("href", "#i-" + name);
}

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
  $("kopf-zustand").textContent = z.name;
  $("l-zustand").textContent = z.name;
  // Weicht der Text vom Standard ab (z. B. "Okay, still.", "Schreibt ..."), steht er im Tooltip
  const info = text && !STANDARD_TEXTE.has(text) ? text : z.info;
  $("zustand-marke").dataset.tipp = info || z.name;
  $("l-punkt").dataset.tipp = info || z.name;
  if (zustand === "pausiert") stummZeigen(true);
  else if (zustand === "wartet" && pausiert) stummZeigen(false);
  restzeitZeigen(zustand === "folgefrage" ? sekunden : null);
  if (!vorschauAktiv) Holo.zustand(zustand);
  if (zustand !== "sucht") document.querySelectorAll(".chip.laeuft").forEach((c) => { c.classList.remove("laeuft"); c.classList.add("fertig"); });
  if (zustand === "wartet" || zustand === "folgefrage" || zustand === "pausiert") antwortFertig();
  if (zustand !== "hoert" && zustand !== "folgefrage") pegelLeiste(0);
  document.title = `Jarvis – ${z.name}`;
}

function restzeitZeigen(sekunden) {
  // Folgefragen Fenster: eine feine Linie unter der Zustands Marke laeuft ab
  let r = $("zustand-marke").querySelector(".rest");
  if (r) r.remove();
  if (!sekunden) return;
  r = el("i", "rest");
  r.style.width = "100%";
  $("zustand-marke").append(r);
  r.offsetWidth;
  r.style.transition = `width ${sekunden}s linear`;
  r.style.width = "0%";
}

function stummZeigen(an) {
  pausiert = an;
  document.querySelectorAll("#k-stumm, #l-stumm").forEach((k) => {
    k.classList.toggle("warn", an);
    symbolSetzen(k, an ? "mikro-aus" : "mikro");
    k.dataset.tipp = an ? "Mikro ist stumm. Klick: wieder an" : "Mikro stumm schalten";
    k.setAttribute("aria-pressed", an);
  });
  document.querySelector('#menue [data-m="stumm"]').textContent = an ? "Mikro wieder an" : "Mikro stumm";
}

// ------------------------------------------------------------------ Log (Ereignisse)

const WERKZEUG = { netz: "Sucht im Netz", seite: "Liest eine Seite", wetter: "Wetter wird geholt",
                   gedaechtnis: "Schaut im Gedächtnis nach" };

function logEintrag(text, zeit, wichtig) {
  const li = el("li", wichtig ? "wichtig" : "");
  const t = el("time", "", zeit || new Date().toTimeString().slice(0, 8));
  li.append(t, el("span", "", text));
  $("log-liste").prepend(li);
  while ($("log-liste").children.length > 300) $("log-liste").lastChild.remove();
}

function ereignisZeigen(d) {
  logEintrag(d.text, d.zeit, d.art === "fehler");
  if (d.art === "suche") {
    const paar = aktuellesPaar();
    paar.querySelectorAll(".chip.laeuft").forEach((c) => { c.classList.remove("laeuft"); c.classList.add("fertig"); });
    const chip = el("span", "chip laeuft", WERKZEUG[d.werkzeug] || d.text);
    chip.dataset.tipp = d.text;
    paar.querySelector(".chips").append(chip);
  }
}

// ------------------------------------------------------------------ Gespraech: Paare aus Du Zeile und Antwort
// Jede Frage mit ihrer Antwort ist ein Paar im Verlauf. Das letzte ist das aktuelle, die aelteren blass.

let aktuell = null;     // { paar, el (Antwort), leise, roh, saetze, timer, fertig, nr }

function s(sekunden) {
  return sekunden === null || sekunden === undefined ? "?" : `${sekunden.toFixed(2)} s`;
}

function neuesPaar() {
  document.querySelectorAll("#verlauf .paar:not(.alt)").forEach((p) => p.classList.add("alt"));
  timerWeg();
  const paar = el("div", "paar");
  paar.append(el("div", "du"), el("div", "chips"), el("div", "antwort"), el("div", "quellen"), el("div", "fuss"));
  $("verlauf").append(paar);
  while ($("verlauf").children.length > 30) $("verlauf").firstChild.remove();
  aktuell = null;
  return paar;
}

function aktuellesPaar() {
  return $("verlauf").querySelector(".paar:not(.alt)") || neuesPaar();
}

function duZeigen(text, info) {
  // Eine neue Frage: das alte Paar rutscht in den Verlauf
  const paar = neuesPaar();
  const du = paar.querySelector(".du");
  du.dataset.text = text;
  du.textContent = "Du: " + text;
  if (info) du.append(el("small", "", info));
  $("l-du").textContent = "Du: " + text;
  $("l-du").classList.remove("warn");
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
  let paar = aktuellesPaar();
  // Kommt eine zweite Antwort ohne neue Frage (z. B. Meldung vom Gedaechtnis), bekommt sie ein eigenes Paar
  if (aktuell && aktuell.el.textContent.trim()) paar = neuesPaar();
  timerWeg();
  const an = paar.querySelector(".antwort");
  an.innerHTML = "";
  an.className = "antwort" + (d.leise ? " text" : "");
  paar.dataset.nr = d.nr || "";
  aktuell = { paar, el: an, leise: !!d.leise, roh: "", saetze: false, timer: [], fertig: false, nr: d.nr };
  gehirnZeigen(d.gehirn, d.grund);
  $("l-satz").textContent = "";
}

function fussTeil(paar, klasse) {
  const fuss = paar.querySelector(".fuss");
  let t = fuss.querySelector("." + klasse.split(" ")[0]);
  if (!t) {
    t = el("span", klasse);
    // feste Reihenfolge: Gehirn, Zeiten, Gemerkt, Kopieren
    const ordnung = ["gehirn", "zeiten", "gemerkt", "kopieren"];
    const nach = [...fuss.children].find((c) => ordnung.indexOf(c.classList[0]) > ordnung.indexOf(klasse.split(" ")[0]));
    fuss.insertBefore(t, nach || null);
  }
  return t;
}

function gehirnZeigen(gehirn, grund) {
  if (!gehirn) return;
  const paar = aktuell ? aktuell.paar : aktuellesPaar();
  const schild = fussTeil(paar, "gehirn");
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
      if (aktuell.fertig) kopierenDran(aktuell.paar);     // Codebloecke wieder mit Knopf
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
  const satz = el("span", "satz");
  satz.dataset.nr = d.nr;
  const woerter = d.woerter.map((w) => {
    const sp = el("span", "w", w.w);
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

function abgebrochenMarke(rest) {
  const m = el(rest ? "button" : "span", "marke", "abgebrochen");
  if (rest) {
    m.type = "button";
    m.dataset.tipp = "Klick zeigt den Rest, der nicht mehr gesagt wurde";
    m.addEventListener("click", () => {
      m.replaceWith(el("span", "rest", " " + rest));
    }, { once: true });
  }
  return m;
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
  an.append(abgebrochenMarke(d.rest));
  an.dataset.ganz = (d.angezeigt || d.text || "") + " (abgebrochen)";
  aktuell.fertig = true;
  kopierenDran(aktuell.paar);
  $("l-satz").innerHTML = "";
  $("l-satz").append(document.createTextNode((d.angezeigt || "").split(/(?<=[.!?])\s/).pop() + " "), abgebrochenMarke(null));
}

function antwortFertig() {
  // Laut, aber keine Saetze mit Zeiten bekommen (Stimme ging nicht): dann den Text so zeigen
  if (aktuell && !aktuell.leise && !aktuell.saetze && !aktuell.fertig && aktuell.roh.trim()) {
    aktuell.el.textContent = aktuell.roh.trim();
  }
  if (aktuell && !aktuell.fertig) {
    aktuell.fertig = true;
    if (!aktuell.el.dataset.ganz) aktuell.el.dataset.ganz = aktuell.roh.trim();
    if (aktuell.el.dataset.ganz) kopierenDran(aktuell.paar);
  }
}

function zeitenZeigen(d) {
  const paar = aktuell ? aktuell.paar : aktuellesPaar();
  const z = fussTeil(paar, "zeiten");
  const teile = [];
  if (d.pause !== null) teile.push(`Pause ${s(d.pause)}`);
  if (d.erkennen !== null) teile.push(`Erkennen ${s(d.erkennen)}`);
  teile.push(`Claude ${s(d.claude)}`, `erster Satz ${s(d.satz)}`, `Stimme ${s(d.stimme)}`);
  if (d.abgabe !== null && d.abgabe !== undefined) teile.push(`an Sonnet abgegeben nach ${s(d.abgabe)}`);
  if (d.suchen && d.suchen.length) teile.push(`Antwort nach der Suche nach ${s(d.nach_werkzeug)}`);
  z.innerHTML = "";
  const gesamt = el("b");
  if (d.stimme === null && d.gesamt === null && aktuell && aktuell.leise) {
    // leise: es gibt keinen Ton, also die Zeit bis zum ersten Text
    gesamt.textContent = `Text nach ${s(d.claude)}`;
    gesamt.className = d.claude !== null && d.claude <= 2 ? "gut" : "langsam";
    z.dataset.tipp = `Claude ${s(d.claude)}`;
  } else {
    gesamt.textContent = `erster Ton nach ${s(d.gesamt)}`;
    gesamt.className = d.gesamt !== null && d.gesamt <= 2 ? "gut" : "langsam";
    z.dataset.tipp = teile.join(" + ");
  }
  z.append(gesamt);
  if (d.suchen && d.suchen.length) logEintrag(`Gesucht: ${d.suchen.join(", ")}`);
}

// ------------------------------------------------------------------ Kopieren, Quellen, Gemerkt

function kopieren(text, knopf) {
  const fertig = () => {
    if (!knopf) return;
    knopf.classList.add("ok");
    symbolSetzen(knopf, "haken");
    knopf.dataset.tipp = "Kopiert";
    setTimeout(() => { knopf.classList.remove("ok"); symbolSetzen(knopf, "kopieren"); knopf.dataset.tipp = "Kopieren"; }, 1400);
  };
  if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(fertig, () => altKopieren(text, fertig));
  else altKopieren(text, fertig);
}
function altKopieren(text, fertig) {
  const t = el("textarea");
  t.value = text;
  t.style.position = "fixed"; t.style.opacity = "0";
  document.body.append(t);
  t.select();
  document.execCommand("copy");
  t.remove();
  fertig();
}
function kopierKnopf(text) {
  const k = el("button", "symbol kopieren");
  k.type = "button";
  k.dataset.tipp = "Kopieren";
  k.append(symbol("kopieren"));
  k.addEventListener("click", (e) => { e.stopPropagation(); kopieren(typeof text === "function" ? text() : text, k); });
  return k;
}
function kopierenDran(paar) {
  const an = paar.querySelector(".antwort");
  const fuss = paar.querySelector(".fuss");
  if (!fuss.querySelector(".kopieren")) {
    fuss.append(kopierKnopf(() => an.dataset.ganz || an.innerText.trim()));
  }
  // Codebloecke bekommen ihren eigenen Knopf
  an.querySelectorAll("pre").forEach((pre) => {
    if (pre.parentElement.classList.contains("code")) return;
    const box = el("div", "code");
    pre.replaceWith(box);
    box.append(pre, kopierKnopf(() => pre.innerText));
  });
}

function quelleZeigen(d) {
  const paar = aktuell ? aktuell.paar : aktuellesPaar();
  const box = paar.querySelector(".quellen");
  if ([...box.children].some((a) => a.dataset.url === d.url)) return;
  const a = el("a", "marke quelle", d.titel || d.url);
  a.href = "#";
  a.dataset.url = d.url;
  a.dataset.tipp = d.url;
  a.prepend(symbol("extern"));
  box.append(a);
  logEintrag(`Seite geöffnet: ${d.url}`);
}

const aenderungen = {};      // id -> Aenderung (fuer das Fenster mit vorher und nachher)
let letzteAenderung = null;
function gemerktZeigen(d) {
  aenderungen[d.id] = d;
  letzteAenderung = d.id;
  const namen = d.dateien.map((f) => f.pfad.replace(/^[^/]+\//, "")).join(", ");
  logEintrag(`${d.wer === "Editor" ? "Gespeichert im Editor" : "Gemerkt"}: ${d.dateien.map((f) => `${f.pfad} (${f.art})`).join(", ")}`);
  document.querySelectorAll(".marke.gemerkt").forEach((m) => { if (m.dataset.id !== d.id) m.dataset.letzte = ""; });
  editorRueckPruefen();
  if (d.wer === "Editor") return;
  const paar = document.querySelector(`#verlauf .paar[data-nr="${d.nr}"]`) || aktuellesPaar();
  const m = fussTeil(paar, "gemerkt marke");
  const knopf = el("button", "marke gemerkt");
  knopf.type = "button";
  knopf.dataset.id = d.id;
  knopf.dataset.tipp = "Klick zeigt, was sich geändert hat";
  knopf.append(symbol("gemerkt"), document.createTextNode("Gemerkt: " + namen));
  knopf.addEventListener("click", () => aenderungZeigen(d.id));
  m.replaceWith(knopf);
}
function rueckgaengigGemacht(d) {
  if (aenderungen[d.id]) aenderungen[d.id].rueckgaengig = true;
  document.querySelectorAll(`.marke.gemerkt[data-id="${d.id}"]`).forEach((m) => {
    m.classList.add("weg");
    m.dataset.tipp = "Rückgängig gemacht. Klick zeigt, was es war";
  });
  logEintrag(`Rückgängig: ${(aenderungen[d.id] ? aenderungen[d.id].dateien.map((f) => f.pfad).join(", ") : d.id)}`, null, true);
  // Ist die betroffene Datei im Editor offen (und nicht veraendert), neu laden
  const a = aenderungen[d.id];
  if (a && editorPfad && a.dateien.some((f) => f.pfad === editorPfad) && $("editor-text").value === editorOriginal)
    senden({ typ: "editor_lesen", pfad: editorPfad });
  editorRueckPruefen();
}

// Zeilen Vergleich (kurze Dateien): laengste gemeinsame Folge
function vergleich(a, b) {
  const x = (a || "").split("\n"), y = (b || "").split("\n");
  const n = x.length, m = y.length;
  const L = Array.from({ length: n + 1 }, () => new Uint16Array(m + 1));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--)
    L[i][j] = x[i] === y[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
  const aus = [];
  let i = 0, j = 0;
  while (i < n && j < m) {
    if (x[i] === y[j]) { aus.push(["gleich", x[i]]); i++; j++; }
    else if (L[i + 1][j] >= L[i][j + 1]) aus.push(["weg", x[i++]]);
    else aus.push(["neu", y[j++]]);
  }
  while (i < n) aus.push(["weg", x[i++]]);
  while (j < m) aus.push(["neu", y[j++]]);
  return aus.filter(([art, z], k) => !(art === "gleich" && !z.trim() && k === aus.length - 1));
}

let dialogId = null;
function aenderungZeigen(id) {
  const d = aenderungen[id];
  if (!d) return;
  dialogId = id;
  $("dialog-titel").textContent = `${d.wer === "Editor" ? "Gespeichert im Editor" : "Gemerkt"} um ${d.zeit}`;
  const inhalt = $("dialog-inhalt");
  inhalt.innerHTML = "";
  for (const f of d.dateien) {
    inhalt.append(el("h3", "", `${f.pfad} (${f.art})`));
    const box = el("div", "diff");
    for (const [art, z] of vergleich(f.vorher, f.nachher)) box.append(el("div", art, z || " "));
    inhalt.append(box);
  }
  $("dialog-meldung").textContent = d.rueckgaengig ? "Schon rückgängig gemacht." : "";
  $("dialog-rueck").disabled = !!d.rueckgaengig || id !== letzteAenderung;
  $("dialog-rueck").dataset.tipp = id !== letzteAenderung ? "Rückgängig geht nur für die letzte Änderung" : "Die Fassung von vorher wiederherstellen";
  $("dialog-grund").hidden = false;
  $("dialog-zu").focus();
}
function dialogZu() { $("dialog-grund").hidden = true; dialogId = null; }
$("dialog-zu").addEventListener("click", dialogZu);
$("dialog-grund").addEventListener("click", (e) => { if (e.target === $("dialog-grund")) dialogZu(); });
$("dialog-rueck").addEventListener("click", () => {
  if (!dialogId) return;
  $("dialog-meldung").textContent = "...";
  senden({ typ: "rueckgaengig", id: dialogId });
});
function rueckgaengigOk(d) {
  if (dialogId === d.id) {
    $("dialog-meldung").textContent = d.meldung;
    if (d.ok) $("dialog-rueck").disabled = true;
  }
  if (editorRueckId === d.id) $("editor-meldung").textContent = d.meldung;
  if (!d.ok) meldung(d.meldung);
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

// ------------------------------------------------------------------ Limit und Anmeldung bei Claude

function statusZeigen(d) {
  const vorher = statusClaude.art;
  statusClaude = d;
  const band = $("band");
  const text = $("band-text");
  text.innerHTML = "";
  let zeigen = null;
  if (d.art === "limit") zeigen = ["Limit erreicht.", d.wann ? `Claude ist wieder frei ab ${d.wann}.` : "Wann es wieder geht, sagt Claude nicht.", "fehler"];
  else if (d.art === "anmeldung") zeigen = ["Anmeldung bei Claude abgelaufen.", null, "fehler"];
  else if (d.bald) zeigen = ["Anmeldung läuft bald ab.", d.bald.text.replace(/ Im Terminal.*$/, ""), "warnung"];
  if (zeigen) {
    text.append(el("b", "", zeigen[0] + " "));
    if (zeigen[1]) text.append(document.createTextNode(zeigen[1] + " "));
    if (d.art === "anmeldung" || (d.bald && !d.art)) {
      text.append(document.createTextNode("Im Terminal "), el("code", "", "claude auth login"),
        document.createTextNode(" ausführen, danach Jarvis neu starten."));
    }
    band.className = zeigen[2];
    band.hidden = false;
  } else {
    band.hidden = true;
  }
  // Leiste: die Zeile unter dem Zustand
  if (d.art) {
    $("l-du").textContent = d.art === "limit" ? `Limit erreicht${d.wann ? ", frei ab " + d.wann : ""}`
                                             : "Anmeldung abgelaufen: claude auth login, dann neu starten";
    $("l-du").classList.add("warn");
  } else if (vorher && $("l-du").classList.contains("warn")) {
    $("l-du").textContent = "";
    $("l-du").classList.remove("warn");
  }
  if (d.art !== vorher) logEintrag(d.art ? (d.text || zeigen[0]) : "Claude geht wieder", null, !!d.art);
}

// ------------------------------------------------------------------ Pegel: Mikro beim Zuhoeren

let pegelStrom = null;   // { start (ms), werte (20 pro Sekunde) }, beim Sprechen fuer das Hologramm
function pegelLeiste(v) {
  $("l-pegel").firstChild.style.width = Math.round(Math.min(1, v) * 100) + "%";
}

// ------------------------------------------------------------------ Verbindung

function verbinden() {
  ws = new WebSocket(`ws://127.0.0.1:${port}`);
  ws.onopen = () => {
    $("text").disabled = false;
    senden({ typ: "einstellungen" });
    senden({ typ: "claude_status" });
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
      case "mikro": $("mikro").textContent = d.name || "keins"; logEintrag(`Mikro: ${d.name || "keins"}`); break;
      case "pausiert": stummZeigen(!!d.an); break;
      case "pegel": if (d.quelle === "mikro") { Holo.pegel(d.wert); pegelLeiste(Math.min(1, d.wert * 7)); } break;
      case "erkannt": duZeigen(d.text || "(nichts verstanden)", `erkannt in ${s(d.sekunden)}`); break;
      case "antwort_verwerfen": {
        timerWeg();
        const paar = aktuellesPaar();
        if (d.frage_auch) paar.remove();
        else { paar.querySelector(".antwort").innerHTML = ""; paar.querySelector(".fuss").innerHTML = ""; }
        aktuell = null;
        break;
      }
      case "antwort_start": antwortStart(d); break;
      case "antwort_gehirn": gehirnZeigen(d.gehirn, d.grund); break;
      case "antwort_stueck": antwortStueck(d); break;
      case "satz": satzZeigen(d); break;
      case "antwort_zeit": break;
      case "zeiten": zeitenZeigen(d); break;
      case "antwort_unterbrochen": antwortUnterbrochen(d); break;
      case "quelle": quelleZeigen(d); break;
      case "gemerkt": gemerktZeigen(d); break;
      case "rueckgaengig_ok": rueckgaengigOk(d); break;
      case "rueckgaengig_gemacht": rueckgaengigGemacht(d); break;
      case "claude_status": statusZeigen(d); break;
      case "fehler": {
        if (!aktuell) antwortStart({});
        aktuell.el.append(el("div", "fehler", d.text));
        logEintrag(`Fehler: ${d.text}`, null, true);
        break;
      }
      case "grafik":
        grafikBeschaeftigt = !!d.beschaeftigt;
        holoLaufen();
        logEintrag(d.beschaeftigt ? `Spiel erkannt (${d.programm}, ${d.last} %): Hologramm schläft` : "Spiel vorbei: Hologramm wach");
        break;
      case "gehirn_neustart": meldung(d.text); logEintrag(d.text); break;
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

// ------------------------------------------------------------------ Tooltip im Stil der App (data-tipp)

(() => {
  const t = $("tipp");
  let ziel = null, timer = 0;
  const zeigen = () => {
    if (!ziel || !ziel.isConnected || !ziel.dataset.tipp) return;
    t.textContent = ziel.dataset.tipp;
    t.hidden = false;
    const r = ziel.getBoundingClientRect(), b = t.getBoundingClientRect();
    let x = r.left + r.width / 2 - b.width / 2, y = r.bottom + 6;
    if (y + b.height > innerHeight - 4) y = r.top - b.height - 6;
    t.style.left = Math.max(4, Math.min(innerWidth - b.width - 4, x)) + "px";
    t.style.top = Math.max(4, y) + "px";
  };
  document.addEventListener("pointerover", (e) => {
    const n = e.target.closest("[data-tipp]");
    if (n === ziel) return;
    ziel = n;
    clearTimeout(timer);
    t.hidden = true;
    if (n) timer = setTimeout(zeigen, 450);
  });
  document.addEventListener("pointerdown", () => { clearTimeout(timer); t.hidden = true; });
})();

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
$("k-leiste").addEventListener("click", () => ansichtWechseln("leiste"));
$("l-gross").addEventListener("click", () => ansichtWechseln("gross"));
$("l-zu").addEventListener("click", () => api && api.verstecken());
$("k-einst").addEventListener("click", () => seiteOeffnen("app"));
$("k-log").addEventListener("click", () => seiteOeffnen("log"));
$("protokoll-live").addEventListener("click", () => senden({ typ: "protokoll_live" }));

// Fensterknoepfe (es gibt sie im Kopf und auf der Seite)
document.querySelectorAll(".f-min").forEach((k) => k.addEventListener("click", () => api && api.minimieren()));
document.querySelectorAll(".f-max").forEach((k) => k.addEventListener("click", () => api && api.maximieren_umschalten()));
document.querySelectorAll(".f-zu").forEach((k) => k.addEventListener("click", () => api && api.verstecken()));

function ansichtWechseln(name) {
  if (api) api.ansicht(name || (koerper.classList.contains("gross") ? "leiste" : "gross"));
  else App.ansichtGesetzt(name || (koerper.classList.contains("gross") ? "leiste" : "gross"));
}

// Auswahlfeld (eigenes, statt select): box.dataset.wert, box.auswahl(werte, namen, beiWahl)
function auswahlBauen(box, werte, namen, beiWahl) {
  box.innerHTML = "";
  box.classList.add("auswahl");
  const k = el("button");
  k.type = "button";
  k.setAttribute("aria-haspopup", "listbox");
  const name = el("span");
  k.append(name, symbol("pfeil"));
  box.append(k);
  const zeigen = () => { name.textContent = (namen && namen[box.dataset.wert]) || box.dataset.wert; };
  box.setzen = (w) => { box.dataset.wert = w; zeigen(); };
  zeigen();
  let liste = null;
  const zu = () => { if (liste) { liste.remove(); liste = null; document.removeEventListener("pointerdown", aussen, true); } };
  const aussen = (e) => { if (!box.contains(e.target)) zu(); };
  const waehlen = (w) => { zu(); if (w !== box.dataset.wert) { box.setzen(w); beiWahl(w); } k.focus(); };
  k.addEventListener("click", () => {
    if (liste) return zu();
    liste = el("ul");
    liste.setAttribute("role", "listbox");
    for (const w of werte) {
      const li = el("li", w === box.dataset.wert ? "an" : "", (namen && namen[w]) || w);
      li.setAttribute("role", "option");
      li.addEventListener("click", () => waehlen(w));
      liste.append(li);
    }
    box.append(liste);
    const r = k.getBoundingClientRect(), b = liste.getBoundingClientRect();
    liste.style.minWidth = r.width + "px";
    liste.style.left = Math.min(r.left, innerWidth - b.width - 6) + "px";
    liste.style.top = (r.bottom + b.height + 6 > innerHeight ? r.top - b.height - 4 : r.bottom + 4) + "px";
    document.addEventListener("pointerdown", aussen, true);
  });
  k.addEventListener("keydown", (e) => {
    const i = werte.indexOf(box.dataset.wert);
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const n = werte[(i + (e.key === "ArrowDown" ? 1 : -1) + werte.length) % werte.length];
      box.setzen(n); beiWahl(n);
    } else if (e.key === "Escape" && liste) { e.stopPropagation(); zu(); }
  });
  return box;
}

const MODELLE = { auto: "Auto", haiku: "Haiku", sonnet: "Sonnet", opus: "Opus" };
auswahlBauen($("modell"), Object.keys(MODELLE), MODELLE, (w) => {
  senden({ typ: "einstellung", schluessel: "modell_getippt", wert: w });
  feld.focus();
});

const feld = $("text");
let leiseAn = true;
$("leise").addEventListener("click", () => {
  leiseAn = !leiseAn;
  leiseZeigen();
  senden({ typ: "einstellung", schluessel: "getippt_leise", wert: leiseAn });
});
function leiseZeigen() {
  const k = $("leise");
  symbolSetzen(k, leiseAn ? "leise" : "laut");
  k.classList.toggle("an", !leiseAn);
  k.setAttribute("aria-pressed", leiseAn);
  k.dataset.tipp = leiseAn ? "Getippt heisst leise: Antwort nur als Text. Klick: auch vorlesen"
                           : "Getippte Antworten werden auch vorgelesen. Klick: nur als Text";
}

$("eingabe").addEventListener("submit", (e) => {
  e.preventDefault();
  const text = feld.value.trim();
  if (!text || !ws || ws.readyState !== WebSocket.OPEN) return;
  duZeigen(text, leiseAn ? "getippt, leise" : "getippt");
  senden({ typ: "text", text, leise: leiseAn, modell: $("modell").dataset.wert });
  feld.value = "";
  feld.blur();     // damit die Leertaste danach wieder zum Reden geht
});
feld.addEventListener("keydown", (e) => {
  if (e.key.length === 1 || e.key === "Backspace") Holo.tippen(.3);   // wie in der Vorlage: Tippen bewegt die Funken
});

document.addEventListener("keydown", (e) => {
  const ziel = e.target.tagName;
  if (tasteNimmt) return;
  if (e.key === "Escape") {
    // Esc heisst Stopp. Ist etwas offen (Fenster, Menue, Seite), schliesst es zuerst das
    if (!$("dialog-grund").hidden) { dialogZu(); return; }
    if (!$("menue").hidden) { menueZu(); return; }
    if (!$("seite").hidden) { seiteZu(); return; }
    stopp();
    if (ziel === "INPUT") feld.blur();
    return;
  }
  if (!$("seite").hidden || !$("dialog-grund").hidden) return;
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
  else if (was === "einst") seiteOeffnen("app");
  else if (was === "log") seiteOeffnen("log");
  else if (was === "protokoll") senden({ typ: "protokoll_live" });
  else if (was === "beenden") { if (confirm("Jarvis ganz beenden?")) senden({ typ: "beenden" }); }
});

// ------------------------------------------------------------------ fuer backend/app.py

window.App = {
  ansichtGesetzt(name) {
    koerper.classList.toggle("gross", name === "gross");
    koerper.classList.toggle("leiste", name === "leiste");
    if (name === "leiste") { seiteZu(); dialogZu(); }
    holoLaufen();
    setTimeout(() => { Holo.platz(); leisteHoehe(); }, 50);
  },
  sichtbar(ja) {
    sichtbar = !!ja;
    holoLaufen();
  },
  maximiert(ja) {
    document.querySelectorAll(".f-max").forEach((k) => {
      symbolSetzen(k, ja ? "wieder" : "max");
      k.dataset.tipp = ja ? "Wiederherstellen" : "Maximieren";
    });
    holoLaufen();
  },
  versatz() {
    // Verspaetung der Woerter gegen ihre Sollzeit (ms): Median und 95. Perzentil
    const v = [...versatz].sort((a, b) => a - b);
    return v.length ? { n: v.length, median: v[Math.floor(v.length / 2)], p95: v[Math.floor(v.length * .95)] } : null;
  },
  // fuer den Test der Ansichten (scripts/ansicht_test.py)
  seite(kat) { if (kat) seiteOeffnen(kat); else seiteZu(); },
  schrift(prozent) { document.documentElement.style.setProperty("--schrift", prozent / 100); leisteHoehe(); },
  pruefen: () => ansichtPruefen(),
};

function leisteHoehe() {
  // Die Leiste ist so niedrig wie moeglich. Braucht der Text mehr (grosse Schrift), waechst sie mit
  if (!api || !koerper.classList.contains("leiste")) return;
  requestAnimationFrame(() => {
    const st = getComputedStyle($("leiste"));
    const noetig = Math.ceil($("l-text").scrollHeight + parseFloat(st.paddingTop) + parseFloat(st.paddingBottom) + 2);
    if (noetig > innerHeight) api.groesse(innerWidth, noetig);
  });
}

function holoLaufen() {
  // Das Hologramm zeichnet nur, wenn es zu sehen ist: grosse Ansicht, Fenster sichtbar und nicht minimiert, nicht
  // verdeckt, keine Seite offen (dort zeichnet es nur in der Vorschau), kein Spiel. Sonst immer gleich schnell.
  const an = einst.hologramm !== false;
  koerper.classList.toggle("ohne-holo", !an);
  const seiteOffen = !$("seite").hidden;
  const inVorschau = seiteOffen && document.querySelector('.kategorie[data-kat="hologramm"]').classList.contains("an");
  Holo.ziel(inVorschau ? $("holo-klein") : $("holo"));
  Holo.an(inVorschau || (an && koerper.classList.contains("gross")));
  Holo.laufen(sichtbar && !document.hidden && !grafikBeschaeftigt &&
              (inVorschau || (!seiteOffen && koerper.classList.contains("gross") && an)));
}
document.addEventListener("visibilitychange", holoLaufen);
{
  let t = 0;
  addEventListener("resize", () => { clearTimeout(t); t = setTimeout(leisteHoehe, 150); });
}

window.addEventListener("pywebviewready", () => {
  api = window.pywebview.api;
  koerper.classList.add("app");
  api.info().then((i) => { App.ansichtGesetzt(i.ansicht); App.sichtbar(i.sichtbar); App.maximiert(i.maximiert); });
});

// ------------------------------------------------------------------ Seite: Einstellungen, Log, Dev Schicht

const KATEGORIEN = { app: "Einstellungen · App", jarvis: "Einstellungen · Jarvis", hologramm: "Einstellungen · Hologramm",
                     editor: "Persona und Gedächtnis", log: "Log", dev: "Dev Schicht" };

function seiteOeffnen(kat) {
  if (koerper.classList.contains("leiste")) ansichtWechseln("gross");
  $("seite").hidden = false;
  koerper.classList.add("seite-offen");
  kategorieZeigen(kat || "app");
  senden({ typ: "einstellungen" });
}
function seiteZu() {
  if ($("seite").hidden) return;
  $("seite").hidden = true;
  koerper.classList.remove("seite-offen");
  vorschauEnde();
  holoLaufen();
  setTimeout(() => Holo.platz(), 30);
}
function kategorieZeigen(kat) {
  document.querySelectorAll("#kategorien button").forEach((b) => b.classList.toggle("an", b.dataset.kat === kat));
  document.querySelectorAll("#seite-inhalt .kategorie").forEach((s) => s.classList.toggle("an", s.dataset.kat === kat));
  $("seite-titel").textContent = KATEGORIEN[kat] || "Einstellungen";
  if (kat === "editor") senden({ typ: "editor_liste" });
  if (kat !== "hologramm") vorschauEnde();
  holoLaufen();
  if (kat === "hologramm") setTimeout(() => Holo.platz(), 30);
}
$("zurueck").addEventListener("click", seiteZu);
document.querySelectorAll("#kategorien button").forEach((b) => b.addEventListener("click", () => kategorieZeigen(b.dataset.kat)));

// Felder: [schluessel, Titel, Hilfe, Namen der Werte (Auswahl), Schritt (Regler)]
const FELDER = {
  app: [
    ["startansicht", "Ansicht beim Start", "Beim Anmelden: nur im Tray, grosse Ansicht oder Leiste. Wirkt beim nächsten Start",
      { tray: "Nur Tray", gross: "Grosse Ansicht", leiste: "Leiste" }],
    ["leiste_oben", "Leiste immer im Vordergrund", ""],
    ["getippt_leise", "Getippt heisst leise", "Getippte Fragen nur als Text beantworten, ohne Stimme und ohne Folgefrage"],
    ["schriftgroesse", "Schriftgrösse", "In Prozent", null, 5, "%"],
    ["taste_app", "Taste: App zeigen und verstecken", "Klick, dann die Tasten drücken"],
    ["taste_zuhoeren", "Taste: Zuhören", "Klick, dann die Tasten drücken. Wirkt sofort"],
  ],
  jarvis: [
    ["wakeword", "„Hey Jarvis“ hören", "Aus: nur noch Taste, Leertaste und Klick"],
    ["folgefrage_s", "Folgefragen Fenster", "So lange hört Jarvis nach einer Antwort ohne „Hey Jarvis“ zu. 0 = aus", null, 1, "s"],
    ["modell_getippt", "Modell für getippte Fragen", "Sprache läuft immer auf Auto", MODELLE],
    ["stimme_tempo", "Tempo der Stimme", "1 = normal, höher = schneller", null, 0.05, "×"],
    ["stimme_lautstaerke", "Lautstärke der Stimme", "1 = volle Lautstärke", null, 0.05, ""],
    ["autostart", "Mit Windows starten", "Legt die Verknüpfung im Autostart an oder entfernt sie"],
    ["protokoll_tage", "Protokolle behalten", "In Tagen, mindestens 90", null, 1, "Tage", "zahl"],
  ],
  hologramm: [
    ["hologramm", "Hologramm zeigen", "Aus: nur Text, schont die Grafikkarte"],
    ["fps", "Bilder pro Sekunde", "Immer gleich, auch in Ruhe. Mehr sieht flüssiger aus und braucht mehr Grafikkarte", null, 5, ""],
  ],
};

function einstellungenBekommen(d) {
  einst = d.werte || {};
  grenzen = d.grenzen || grenzen;
  neustartNoetig = d.neustart || [];
  // anwenden, was die Oberflaeche selbst betrifft
  document.documentElement.style.setProperty("--schrift", (einst.schriftgroesse || 100) / 100);
  leisteHoehe();
  Holo.bildrate(einst.fps);
  leiseAn = einst.getippt_leise !== false;
  leiseZeigen();
  if (einst.modell_getippt) $("modell").setzen(einst.modell_getippt);
  holoLaufen();
  for (const teil of Object.keys(FELDER)) felderBauen(teil);
}

function zeileBauen(k, titel, hilfe) {
  const zeile = el("div", "zeile");
  zeile.dataset.k = k;
  const b = el("div", "beschrift");
  const lab = el("label", "", titel);
  lab.htmlFor = "e-" + k;
  const h = el("span", "hilfe", hilfe || "");
  if (neustartNoetig.includes(k)) h.append(el("span", "neustart", (hilfe ? " · " : "") + "wirkt nach einem Neustart von Jarvis"));
  h.append(" ", el("span", "rueck"));
  b.append(lab, h);
  const steuer = el("div", "steuer");
  zeile.append(b, steuer);
  return [zeile, steuer];
}

function reglerBauen(k, g, schritt, einheit, beiWert, mitSchieber = true) {
  const box = el("div", "regler");
  const r = el("input");
  r.type = "range";
  r.min = g.min; r.max = g.max; r.step = schritt || 1;
  const z = el("input", "zahl");
  z.type = "number";
  z.min = g.min; z.max = g.max; z.step = schritt || 1;
  z.id = "e-" + k;
  const setzen = (v) => {
    r.value = v; z.value = v;
    r.style.setProperty("--p", ((v - g.min) / (g.max - g.min) * 100) + "%");
  };
  setzen(einst[k]);
  r.addEventListener("input", () => { z.value = r.value; r.style.setProperty("--p", ((r.value - g.min) / (g.max - g.min) * 100) + "%"); });
  const nehmen = (v) => {
    v = schritt && schritt < 1 ? Math.round(parseFloat(v) * 100) / 100 : parseInt(v, 10);
    if (isNaN(v)) return setzen(einst[k]);
    v = Math.min(g.max, Math.max(g.min, v));
    setzen(v);
    beiWert(v);
  };
  r.addEventListener("change", () => nehmen(r.value));
  z.addEventListener("change", () => nehmen(z.value));
  if (mitSchieber) box.append(r);
  box.append(z);
  if (einheit) box.append(el("span", "hilfe", einheit));
  box.setzen = setzen;
  box.schieber = r;
  box.zahl = z;
  return box;
}

let tasteNimmt = null;
function tasteBauen(k, beiWert) {
  const knopf = el("button", "knopf taste-knopf", einst[k] || "–");
  knopf.type = "button";
  knopf.id = "e-" + k;
  knopf.addEventListener("click", () => {
    if (tasteNimmt) return;
    tasteNimmt = knopf;
    knopf.classList.add("nimmt");
    knopf.textContent = "Tasten drücken ...";
    const fertig = (wert) => {
      document.removeEventListener("keydown", nimm, true);
      knopf.classList.remove("nimmt");
      knopf.textContent = wert || einst[k] || "–";
      setTimeout(() => { tasteNimmt = null; }, 0);
      if (wert && wert !== einst[k]) beiWert(wert);
    };
    const nimm = (e) => {
      e.preventDefault();
      e.stopPropagation();
      if (e.key === "Escape") return fertig(null);
      if (["Control", "Alt", "Shift", "Meta", "OS"].includes(e.key)) return;     // warten auf die eigentliche Taste
      let t = null;
      if (/^Key[A-Z]$/.test(e.code)) t = e.code.slice(3).toLowerCase();
      else if (/^Digit\d$/.test(e.code)) t = e.code.slice(5);
      else if (/^F([1-9]|1[0-2])$/.test(e.key)) t = e.key.toLowerCase();
      else if (e.code === "Space") t = "space";
      if (!t) { knopf.textContent = "Diese Taste geht nicht, eine andere ..."; return; }
      const teile = [];
      if (e.ctrlKey) teile.push("ctrl");
      if (e.altKey) teile.push("alt");
      if (e.shiftKey) teile.push("shift");
      if (e.metaKey) teile.push("win");
      if (!teile.length) { knopf.textContent = "Mit Strg, Alt, Umschalt oder Win ..."; return; }
      fertig([...teile, t].join("+"));
    };
    document.addEventListener("keydown", nimm, true);
  });
  return knopf;
}

function felderBauen(teil) {
  const box = document.querySelector(`.kategorie[data-kat="${teil}"] .felder`);
  if (box.contains(document.activeElement) && document.activeElement !== document.body) return;  // nicht unter den Fingern neu bauen
  box.innerHTML = "";
  for (const [k, titel, hilfe, auswahl, schritt, einheit, art] of FELDER[teil]) {
    const g = grenzen[k] || {};
    const [zeile, steuer] = zeileBauen(k, titel, hilfe);
    const nehmen = (v) => setzen(k, v, zeile);
    if (g.typ === "bool") {
      const s = el("button", "schalter");
      s.type = "button";
      s.id = "e-" + k;
      s.setAttribute("role", "switch");
      s.setAttribute("aria-checked", !!einst[k]);
      s.addEventListener("click", () => {
        const neu = s.getAttribute("aria-checked") !== "true";
        s.setAttribute("aria-checked", neu);
        nehmen(neu);
      });
      steuer.append(s);
    } else if (g.werte) {
      const a = el("div");
      a.id = "e-" + k;
      a.dataset.wert = einst[k];
      auswahlBauen(a, g.werte, auswahl, nehmen);
      steuer.append(a);
    } else if (k === "fps") {
      // Bilder pro Sekunde: Regler 10 bis 240 oder "wie der Bildschirm" (0)
      const bildschirm = !einst.fps;
      const r = reglerBauen(k, { min: 10, max: 240 }, schritt, "", nehmen);
      if (bildschirm) r.setzen(Holo.bildschirmRate ? Holo.bildschirmRate() : 60);
      r.schieber.disabled = r.zahl.disabled = bildschirm;
      const s = el("button", "schalter");
      s.type = "button";
      s.setAttribute("role", "switch");
      s.setAttribute("aria-checked", bildschirm);
      s.setAttribute("aria-label", "Wie der Bildschirm");
      s.addEventListener("click", () => {
        const an = s.getAttribute("aria-checked") !== "true";
        s.setAttribute("aria-checked", an);
        r.schieber.disabled = r.zahl.disabled = an;
        nehmen(an ? 0 : Math.max(10, +r.zahl.value || 60));
      });
      const ms = el("label", "mit-schalter");
      ms.append(s, document.createTextNode("wie der Bildschirm"));
      steuer.append(r, ms);
    } else if (g.min !== undefined) {
      steuer.append(reglerBauen(k, g, schritt, einheit, nehmen, art !== "zahl"));
    } else if (k.startsWith("taste_")) {
      steuer.append(tasteBauen(k, nehmen));
    } else {
      const t = el("input", "textfeld");
      t.type = "text";
      t.id = "e-" + k;
      t.value = einst[k] || "";
      t.addEventListener("change", () => nehmen(t.value.trim().toLowerCase()));
      steuer.append(t);
    }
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

// Vorschau aller Zustaende (eigene kleine Flaeche auf der Seite Hologramm)
const VORSCHAU = [
  ["idle", "Ruhe"], ["listen", "Hört zu"], ["think", "Denkt"], ["speak", "Spricht"], ["sucht", "Sucht (Scanner)"],
  ["pause", "Mikro stumm (Gedimmt)"], ["error", "Kein Mikro"],
];
let vorschauT = 0;
(() => {
  const box = $("vorschau-knoepfe");
  for (const [s, name] of VORSCHAU) {
    const b = el("button", "knopf", name);
    b.type = "button";
    b.dataset.s = s;
    b.addEventListener("click", () => vorschau(s, b));
    box.append(b);
  }
  const z = el("button", "knopf flach", "Wieder echt");
  z.type = "button";
  z.addEventListener("click", vorschauEnde);
  box.append(z);
})();
function vorschau(s, knopf) {
  vorschauAktiv = true;
  clearInterval(vorschauT);
  document.querySelectorAll("#vorschau-knoepfe .knopf").forEach((b) => b.classList.toggle("an", b === knopf));
  Holo.vorschau(s);
  let t = 0;
  if (s === "speak") vorschauT = setInterval(() => Holo.wort(), 380);
  if (s === "listen") vorschauT = setInterval(() => { t += .08; Holo.pegel(Math.max(0, Math.sin(t * 7) * .5 + Math.sin(t * 13.7) * .3) * .1); }, 80);
}
function vorschauEnde() {
  if (!vorschauAktiv) return;
  vorschauAktiv = false;
  clearInterval(vorschauT);
  document.querySelectorAll("#vorschau-knoepfe .knopf").forEach((b) => b.classList.remove("an"));
  Holo.zustand(zustandJetzt);
}

// ------------------------------------------------------------------ Editor fuer Persona, Gedaechtnis, Notizen

let editorPfad = null, editorOriginal = "", editorRueckId = null;
function editorListe(dateien) {
  const ul = $("editor-liste");
  ul.innerHTML = "";
  let gruppe = null;
  const NAMEN = { persona: "Persona", gedaechtnis: "Gedächtnis", notizen: "Notizen" };
  for (const d of dateien) {
    if (d.art !== gruppe) {
      gruppe = d.art;
      ul.append(el("li", "gruppe", NAMEN[d.art] || d.art));
    }
    const li = el("li", "", d.pfad === "persona.md" ? "persona.md" : d.pfad.replace(/^[^/]+\//, ""));
    li.dataset.tipp = d.pfad;
    li.dataset.pfad = d.pfad;
    li.tabIndex = 0;
    li.classList.toggle("an", d.pfad === editorPfad);
    const oeffnen = () => {
      if (editorPfad && $("editor-text").value !== editorOriginal && !confirm("Änderungen verwerfen?")) return;
      senden({ typ: "editor_lesen", pfad: d.pfad });
    };
    li.addEventListener("click", oeffnen);
    li.addEventListener("keydown", (e) => { if (e.key === "Enter") oeffnen(); });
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
  editorRueckPruefen();
}
function editorRueckPruefen() {
  // Rueckgaengig im Editor: wenn die letzte Aenderung (Editor oder Schreiber) diese Datei betrifft
  const a = letzteAenderung && aenderungen[letzteAenderung];
  const passt = a && !a.rueckgaengig && editorPfad && a.dateien.some((f) => f.pfad === editorPfad);
  editorRueckId = passt ? a.id : null;
  $("editor-rueck").disabled = !passt;
}
$("editor-rueck").addEventListener("click", () => {
  if (!editorRueckId) return;
  aenderungZeigen(editorRueckId);
});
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

// ------------------------------------------------------------------ Pruefung der Ansichten (9b)
// Meldet jedes Element, dessen Inhalt groesser ist als seine Box (Text laeuft heraus oder wird abgeschnitten),
// jeden Knopf, dessen Text umbricht, und jedes Element, das ein anderes ueberdeckt. Fuer scripts/ansicht_test.py.

function sichtbarEl(e) {
  if (!e.isConnected) return false;
  const st = getComputedStyle(e);
  if (st.display === "none" || st.visibility === "hidden" || +st.opacity === 0) return false;
  const r = e.getBoundingClientRect();
  return r.width > 0 && r.height > 0;
}
function beschreiben(e) {
  let s = e.tagName.toLowerCase();
  if (e.id) s += "#" + e.id;
  else if (e.classList.length) s += "." + [...e.classList].join(".");
  let p = e.parentElement, pfad = [];
  while (p && p !== document.body && pfad.length < 3) {
    pfad.unshift(p.id ? "#" + p.id : p.tagName.toLowerCase() + (p.classList[0] ? "." + p.classList[0] : ""));
    if (p.id) break;
    p = p.parentElement;
  }
  const text = (e.innerText || e.value || "").trim().replace(/\s+/g, " ").slice(0, 40);
  return `${pfad.join(" > ")} > ${s}${text ? ` "${text}"` : ""}`;
}
function ansichtPruefen() {
  const fehler = [];
  const alle = [...document.querySelectorAll("body *")].filter((e) =>
    !["SCRIPT", "STYLE", "svg", "use", "path", "rect", "circle", "symbol", "defs", "CANVAS", "BR", "OPTION"].includes(e.tagName)
    && !e.closest("svg") && sichtbarEl(e));
  const fenster = { w: innerWidth, h: innerHeight };
  for (const e of alle) {
    const st = getComputedStyle(e);
    const r = e.getBoundingClientRect();
    const scroller = /(auto|scroll)/.test(st.overflowX + st.overflowY);
    const gewollt = st.textOverflow === "ellipsis";
    // 1. Inhalt groesser als die Box (ausser Rollbereiche und gewollt gekuerzte Zeilen mit ...)
    if (!scroller && !gewollt && e.tagName !== "INPUT" && e.tagName !== "TEXTAREA") {
      if (e.scrollWidth > e.clientWidth + 1 && e.clientWidth > 0) fehler.push(`zu breit: ${beschreiben(e)} (${e.scrollWidth} > ${e.clientWidth})`);
      if (e.scrollHeight > e.clientHeight + 1 && e.clientHeight > 0 && st.overflowY !== "visible")
        fehler.push(`zu hoch: ${beschreiben(e)} (${e.scrollHeight} > ${e.clientHeight})`);
    }
    // 2. Ausserhalb des Fensters (ausser in Rollbereichen)
    const imRoller = e.parentElement && e.parentElement.closest("#gespraech, #seite-inhalt, #log-liste, #editor-liste, #dialog-inhalt, .auswahl ul, #kategorien");
    if (!imRoller && (r.right > fenster.w + 1 || r.bottom > fenster.h + 1 || r.left < -1 || r.top < -1) && e.id !== "meldung" && e.id !== "tipp")
      fehler.push(`ausserhalb des Fensters: ${beschreiben(e)}`);
    // 3. Knoepfe brechen nicht um: der Text darin steht auf einer Zeile (Symbole zaehlen nicht)
    if (e.tagName === "BUTTON" && e.innerText.trim()) {
      const tops = [];
      const gang = document.createTreeWalker(e, NodeFilter.SHOW_TEXT);
      for (let n = gang.nextNode(); n; n = gang.nextNode()) {
        if (!n.textContent.trim()) continue;
        const z = document.createRange();
        z.selectNodeContents(n);
        for (const x of z.getClientRects()) if (x.width > 1) tops.push(x.top);
      }
      const halbeZeile = parseFloat(st.fontSize) * .6;
      if (tops.length && Math.max(...tops) - Math.min(...tops) > halbeZeile) fehler.push(`Knopf bricht um: ${beschreiben(e)}`);
    }
  }
  // 4. Ueberdeckt: in der Mitte jedes Blatt Elements muss es selbst (oder ein Teil davon) oben liegen.
  // Offene Fenster (vorher und nachher) und Menues liegen absichtlich darueber: ist ein Fenster offen, zaehlt
  // nur, was darin ist, und was ein Menue oder eine Auswahl Liste zudeckt, ist in Ordnung.
  const modal = !$("dialog-grund").hidden ? $("dialog-grund") : null;
  const POPUP = "#menue, .auswahl ul, #tipp, #meldung";
  const blaetter = alle.filter((e) => (e.matches("button, input, textarea, a, label, .marke, .chip, li, h1, h3, b, time")
      || (e.children.length === 0 && e.innerText && e.innerText.trim())) && !e.closest("#tipp, #meldung")
      && (!modal || modal.contains(e)));
  for (const e of blaetter) {
    const r = e.getBoundingClientRect();
    const roller = e.closest("#gespraech, #seite-inhalt, #log-liste, #editor-liste, #dialog-inhalt, #kategorien");
    if (roller) {
      const rr = roller.getBoundingClientRect();
      if (r.top < rr.top || r.bottom > rr.bottom) continue;    // ausserhalb des sichtbaren Teils, da rollt man hin
    }
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    if (x < 0 || y < 0 || x > innerWidth || y > innerHeight) continue;
    const oben = document.elementFromPoint(x, y);
    if (!oben || oben === e || e.contains(oben) || oben.contains(e)) continue;
    if (oben.closest("svg") && e.contains(oben.closest("svg"))) continue;
    if (oben.id === "holo" || oben.id === "holo-klein") continue;
    if (oben.closest(POPUP) && !e.closest(POPUP)) continue;
    fehler.push(`überdeckt: ${beschreiben(e)} von ${beschreiben(oben)}`);
  }
  // 5. Nichts scheint durch: Seite, Menue, Fenster, Band haben einen undurchsichtigen Hintergrund
  for (const id of ["seite", "menue", "dialog", "band", "meldung", "tipp"]) {
    const e = $(id);
    if (!e || !sichtbarEl(e)) continue;
    const bg = getComputedStyle(e).backgroundColor;
    const m = bg.match(/rgba?\(([^)]+)\)/);
    const a = m ? (m[1].split(",")[3] === undefined ? 1 : parseFloat(m[1].split(",")[3])) : 0;
    if (a < 1) fehler.push(`scheint durch: #${id} (${bg})`);
  }
  return [...new Set(fehler)];
}

// ------------------------------------------------------------------ Start

stummZeigen(false);
leiseZeigen();
zustandZeigen("getrennt");
verbinden();
