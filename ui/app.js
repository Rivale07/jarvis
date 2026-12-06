// Verbindung zum Backend, Anzeige vom Zustand, vom erkannten Text und der Antwort.
// Den Port haengt das Backend beim Oeffnen an die Adresse an (?port=...),
// er steht also nur in backend/config.py.

const port = new URLSearchParams(location.search).get("port") || "8765";
const verlauf = document.getElementById("verlauf");
const kasten = document.getElementById("zustand");
const zustandName = document.getElementById("zustand-name");
const zustandInfo = document.getElementById("zustand-info");
const restzeit = document.getElementById("restzeit");
const restzeitBalken = document.getElementById("restzeit-balken");
const ereignisListe = document.getElementById("ereignisse");
const knopf = document.getElementById("reden");
const pauseKnopf = document.getElementById("pause");
const formular = document.getElementById("eingabe");
const feld = document.getElementById("text");
let ws = null;
let antwort = null;      // die Zeile, in die gerade die Antwort laeuft
let letzteFrage = null;  // die letzte erkannte Frage (fuer das Zusammenfuehren)
let pausiert = false;

// Was Jarvis gerade tut. Name gross, Info klein darunter.
// Unbekannte Zustaende (spaeter z. B. von Werkzeugen) zeigen einfach ihren Text.
const ZUSTAENDE = {
  wartet:       { name: "Wartet",        info: "Sag „Hey Jarvis“, drück Strg+Alt+J oder die Leertaste" },
  hoert:        { name: "Hört zu",       info: "Ich höre dir zu" },
  erkennt:      { name: "Erkennt",       info: "Mache aus deiner Stimme Text" },
  denkt:        { name: "Denkt",         info: "Claude überlegt" },
  sucht:        { name: "Sucht im Netz", info: "" },
  spricht:      { name: "Spricht",       info: "Reden oder „Hey Jarvis“ unterbricht, „Stopp“ macht still" },
  folgefrage:   { name: "Hört noch zu",  info: "Du kannst ohne „Hey Jarvis“ weiterfragen" },
  unterbrochen: { name: "Unterbrochen",  info: "" },
  pausiert:     { name: "Pausiert",      info: "Reagiert nicht auf Stimme und Taste. Tippen geht" },
  kein_mikro:   { name: "Kein Mikro",    info: "Headset anstecken oder einschalten. Jarvis merkt es von selbst. Tippen geht" },
  getrennt:     { name: "Keine Verbindung", info: "Jarvis läuft nicht. Versuche es wieder ..." },
};

// Standardtexte vom Backend (ZUSTAENDE in main.py), die nicht extra angezeigt werden
const STANDARD_TEXTE = new Set(["Bereit.", "Hoere zu ...", "Erkenne ...", "Denke ...", "Spricht ...",
  "Hoere noch zu ...", "Unterbrochen.", "Pausiert."]);

function zustandZeigen(zustand, text, sekunden) {
  const z = ZUSTAENDE[zustand] || { name: text || zustand, info: "" };
  kasten.dataset.zustand = zustand;
  zustandName.textContent = z.name;
  // Weicht der Text vom Standard ab (z. B. "Okay, still."), steht er als Info da
  zustandInfo.textContent = text && !STANDARD_TEXTE.has(text) ? text : z.info;
  knopf.classList.toggle("aktiv", zustand === "hoert" || zustand === "folgefrage");
  pausiert = zustand === "pausiert" || (pausiert && zustand !== "wartet");
  pauseKnopf.textContent = pausiert ? "Fortsetzen" : "Pausieren";
  pauseKnopf.classList.toggle("an", pausiert);
  knopf.disabled = pausiert || zustand === "getrennt";
  restzeitZeigen(zustand === "folgefrage" ? sekunden : null);
  document.title = `Jarvis – ${z.name}`;
}

function restzeitZeigen(sekunden) {
  // Balken, der in "sekunden" leer laeuft
  restzeitBalken.style.transition = "none";
  restzeitBalken.style.width = "100%";
  restzeit.classList.toggle("an", !!sekunden);
  if (!sekunden) return;
  restzeitBalken.offsetWidth;    // Neustart der Animation erzwingen
  restzeitBalken.style.transition = `width ${sekunden}s linear`;
  restzeitBalken.style.width = "0%";
}

function ereignisZeigen(d) {
  const li = document.createElement("li");
  const zeit = document.createElement("b");
  zeit.textContent = d.zeit || "";
  li.append(zeit, document.createTextNode(d.text));
  li.dataset.art = d.art || "";
  ereignisListe.prepend(li);
  // Mehr behalten und scrollbar (Olivers Test 6h: rutschten zu schnell weg). Vollstaendig steht
  // alles im Ablaufprotokoll (Tray Menue).
  while (ereignisListe.children.length > 60) ereignisListe.lastChild.remove();
}

function verbinden() {
  ws = new WebSocket(`ws://127.0.0.1:${port}`);
  ws.onopen = () => { knopf.disabled = false; pauseKnopf.disabled = false; feld.disabled = false; };
  ws.onclose = () => {
    knopf.disabled = true;
    pauseKnopf.disabled = true;
    feld.disabled = true;
    zustandZeigen("getrennt");
    setTimeout(verbinden, 2000);
  };
  ws.onmessage = (e) => {
    const d = JSON.parse(e.data);
    if (d.typ === "zustand") {
      zustandZeigen(d.zustand, d.text, d.sekunden);
    } else if (d.typ === "ereignis") {
      ereignisZeigen(d);
    } else if (d.typ === "mikro") {
      document.getElementById("mikro").textContent = "Mikro: " + (d.name || "keins");
    } else if (d.typ === "erkannt") {
      letzteFrage = zeile("du", d.text || "(nichts verstanden)", `erkannt in ${s(d.sekunden)}`);
    } else if (d.typ === "antwort_verwerfen") {
      // Fortsetzung (der erste Teil kommt gleich als ganze Frage) oder Ruhe: die leere Antwort weg,
      // bei der Fortsetzung auch der erste Teil der Frage. Nichts von "(noch nichts gesagt)".
      if (antwort) { antwort.remove(); antwort = null; }
      if (d.frage_auch && letzteFrage) { letzteFrage.remove(); letzteFrage = null; }
    } else if (d.typ === "antwort_start") {
      antwort = zeile("jarvis", "", "");
      if (d.gehirn) {
        // Schild: welches Gehirn antwortet und warum
        const schild = document.createElement("em");
        schild.className = "gehirn " + d.gehirn.toLowerCase();
        schild.textContent = d.grund ? `${d.gehirn} · ${d.grund}` : d.gehirn;
        antwort.insertBefore(schild, antwort.firstChild);
      }
    } else if (d.typ === "antwort_gehirn") {
      // Haiku hat an Sonnet abgegeben: Schild der laufenden Antwort anpassen
      const schild = antwort && antwort.querySelector("em.gehirn");
      if (schild) {
        schild.className = "gehirn " + d.gehirn.toLowerCase();
        schild.textContent = d.grund ? `${d.gehirn} · ${d.grund}` : d.gehirn;
      }
    } else if (d.typ === "antwort_zeit") {
      antwort.querySelector("small").textContent = `erstes Wort nach ${s(d.sekunden)}`;
    } else if (d.typ === "zeiten") {
      // Aufschluesselung: was wie lange gedauert hat bis zum ersten Ton
      const teile = [];
      if (d.pause !== null) teile.push(`Pause ${s(d.pause)}`);
      if (d.erkennen !== null) teile.push(`Erkennen ${s(d.erkennen)}`);
      teile.push(`Claude ${s(d.claude)}`, `erster Satz ${s(d.satz)}`, `Stimme ${s(d.stimme)}`);
      if (d.abgabe !== null && d.abgabe !== undefined) teile.push(`(an Sonnet abgegeben nach ${s(d.abgabe)})`);
      if (d.suchen && d.suchen.length) teile.push(`(${d.suchen.join(", ")}; Antwort danach nach ${s(d.nach_werkzeug)})`);
      const info = antwort.querySelector("small");
      info.innerHTML = "";
      const gesamt = document.createElement("b");
      gesamt.textContent = `Bis zum ersten Ton: ${s(d.gesamt)}`;
      gesamt.className = d.gesamt !== null && d.gesamt <= 2 ? "gut" : "langsam";
      info.append(gesamt, document.createTextNode("  =  " + teile.join(" + ")));    } else if (d.typ === "antwort_stueck") {
      antwort.querySelector("span").textContent += d.text;
      antwort.scrollIntoView();
    } else if (d.typ === "antwort_unterbrochen") {
      // Nur stehen lassen, was wirklich vorgelesen wurde
      antwort.querySelector("span").textContent = d.text || "(noch nichts gesagt)";
      antwort.querySelector("small").textContent = "unterbrochen";
      antwort.classList.add("unterbrochen");
    } else if (d.typ === "fehler") {
      zeile("fehler", d.text, "");
    }
  };
}

function s(sekunden) {
  return sekunden === null || sekunden === undefined ? "?" : `${sekunden.toFixed(2)} s`;
}

function zeile(klasse, text, info) {
  const div = document.createElement("div");
  div.className = klasse;
  const inhalt = document.createElement("span");
  inhalt.textContent = text;
  const klein = document.createElement("small");
  klein.textContent = info;
  div.append(inhalt, klein);
  verlauf.appendChild(div);
  div.scrollIntoView();
  return div;
}

function senden(daten) {
  if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(daten));
}

function zuhoeren() { senden({ typ: "zuhoeren" }); }

knopf.addEventListener("click", zuhoeren);
pauseKnopf.addEventListener("click", () => senden({ typ: "pausieren", an: !pausiert }));
document.addEventListener("keydown", (e) => {
  if (e.code === "Space" && !e.repeat && document.activeElement.tagName !== "INPUT") {
    e.preventDefault();
    zuhoeren();
  }
});

formular.addEventListener("submit", (e) => {
  e.preventDefault();
  const text = feld.value.trim();
  if (!text || !ws || ws.readyState !== WebSocket.OPEN) return;
  zeile("du", text, "getippt");
  senden({ typ: "text", text });
  feld.value = "";
  feld.blur();    // damit die Leertaste danach wieder zum Reden geht
});

knopf.disabled = true;
pauseKnopf.disabled = true;
feld.disabled = true;
zustandZeigen("getrennt");
verbinden();
