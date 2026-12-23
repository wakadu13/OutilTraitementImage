"use strict";
// Atelier : site au-dessus de Jupyter. Routes : #/ (parcours) et #/<notebook>.ipynb[/<étape>].

const page = document.getElementById("page");
const BASE = CONF.base;
const chemins = (c) => c.split("/").map(encodeURIComponent).join("/");

// ---------- Outils ----------

/** el("div.classe", {attributs}, ...enfants) */
function el(nom, attributs = {}, ...enfants) {
  const [balise, ...classes] = nom.split(".");
  const e = document.createElement(balise);
  if (classes.length) e.className = classes.join(" ");
  for (const [k, v] of Object.entries(attributs)) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined && v !== false) e.setAttribute(k, v === true ? "" : v);
  }
  e.append(...enfants.flat().filter((x) => x !== null && x !== undefined && x !== false));
  return e;
}

let minuterieAvis;
function avertir(message) {
  const avis = document.getElementById("avis");
  avis.textContent = message;
  avis.hidden = false;
  clearTimeout(minuterieAvis);
  minuterieAvis = setTimeout(() => (avis.hidden = true), 8000);
}

async function api(url, corps, options = {}) {
  let r;
  try {
    r = await fetch(BASE + url, {
      method: corps === undefined ? "GET" : "POST",
      headers: { "Content-Type": "application/json", "X-XSRFToken": CONF.xsrf },
      body: corps === undefined ? undefined : JSON.stringify(corps),
      ...options,
    });
  } catch {
    throw new Error("Le serveur ne répond plus. La fenêtre de lancer_jupyter.bat est-elle encore ouverte ?");
  }
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).message || `Erreur ${r.status}`);
  return r.status === 204 ? null : r.json();
}

const lien = (chemin, etape) => `#/${chemins(chemin)}${etape ? "/" + encodeURIComponent(etape) : ""}`;
const etatCase = { "réussi": ["ok", "✓", "réussi"], "à revoir": ["re", "↻", "à revoir"] };
const infosEtat = (etat) => etatCase[etat] || ["", "", "pas encore fait"];
function caseEtat(etat) {
  const [classe, signe] = infosEtat(etat);
  return el("span.case" + (classe && "." + classe), { "aria-hidden": "true" }, signe);
}

/** Insère du HTML rendu par le serveur : liens internes, images relatives, formules. */
function inserer(boite, html, chemin) {
  boite.innerHTML = html;
  const dossier = chemin.split("/").slice(0, -1).join("/");
  for (const a of boite.querySelectorAll("a[href]")) {
    const h = a.getAttribute("href");
    const m = h.match(/^([^:#]+\.ipynb)(#.*)?$/);
    if (m) a.href = m[1] === "Progression.ipynb" ? "#/" : `#/${chemins(dossier)}/${m[1]}`;
    else if (h.startsWith("#")) a.removeAttribute("href");
    else if (/^https?:/.test(h)) { a.target = "_blank"; a.rel = "noopener"; }
  }
  for (const i of boite.querySelectorAll("img[src]")) {
    const s = i.getAttribute("src");
    if (!/^(\w+:|\/)/.test(s)) i.src = `${BASE}files/${chemins(dossier)}/${s}`;
  }
  renderMathInElement(boite, {
    delimiters: [{ left: "$$", right: "$$", display: true }, { left: "$", right: "$", display: false }],
    throwOnError: false,
  });
}

// ---------- Noyau Jupyter ----------

class Noyau {
  constructor(chemin, nom, independant) {
    // Les programmes du tutoriel sont indépendants : un seul noyau sert à tous les chapitres.
    this.session = independant
      ? { path: "Tutoriel_cpp/Atelier (site)", type: "console", name: "Atelier", kernel: { name: nom } }
      : { path: chemin, type: "notebook", name: chemin.split("/").pop(), kernel: { name: nom } };
    this.client = crypto.randomUUID();
    this.attentes = new Map();
  }

  async ouvrir() {
    if (this.ws?.readyState === WebSocket.OPEN) return;
    this.ouverture ??= (async () => {
      const s = await api("api/sessions", this.session);
      this.id = s.kernel.id;
      const url = new URL(`${BASE}api/kernels/${this.id}/channels?session_id=${this.client}`, location.href);
      url.protocol = url.protocol.replace("http", "ws");
      this.ws = new WebSocket(url);
      this.ws.onmessage = (m) => this.recevoir(JSON.parse(m.data));
      this.ws.onclose = () => this.abandonner("La connexion au noyau est coupée. Réessaie.");
      await new Promise((ok, ko) => {
        this.ws.onopen = ok;
        this.ws.onerror = () => ko(new Error("Connexion au noyau impossible."));
      });
      await this.attendreReponse();
    })().finally(() => (this.ouverture = null));
    return this.ouverture;
  }

  /** Un noyau qui démarre peut perdre des messages : on l'interroge jusqu'à sa réponse. */
  async attendreReponse() {
    this.pret = false;
    for (let essai = 0; essai < 60 && !this.pret; essai++) {
      this.envoyer("kernel_info_request", "shell", {});
      for (let i = 0; i < 10 && !this.pret; i++) await new Promise((ok) => setTimeout(ok, 100));
    }
    if (!this.pret) { this.ws.close(); throw new Error("Le noyau ne répond pas. Réessaie."); }
  }

  envoyer(type, canal, contenu) {
    const id = crypto.randomUUID();
    this.ws.send(JSON.stringify({
      header: { msg_id: id, msg_type: type, username: "atelier", session: this.client, date: new Date().toISOString(), version: "5.3" },
      parent_header: {}, metadata: {}, content: contenu, channel: canal, buffers: [],
    }));
    return id;
  }

  recevoir(m) {
    if (m.msg_type === "kernel_info_reply") this.pret = true;
    const etat = m.msg_type === "status" && m.content.execution_state;
    if (etat === "restarting" || etat === "dead") return this.abandonner("Le noyau s'est arrêté. Relance la cellule.");
    const a = this.attentes.get(m.parent_header?.msg_id);
    if (!a) return;
    if (m.msg_type === "execute_reply") { a.reponse = m.content; }
    else if (etat === "idle") { a.fini = true; }
    else a.surMessage(m);
    if (a.reponse && a.fini) {
      this.attentes.delete(m.parent_header.msg_id);
      a.ok(a.reponse);
    }
  }

  abandonner(raison) {
    for (const a of this.attentes.values()) a.ko(new Error(raison));
    this.attentes.clear();
  }

  async executer(code, surMessage) {
    await this.ouvrir();
    return new Promise((ok, ko) => {
      const id = this.envoyer("execute_request", "shell",
        { code, silent: false, store_history: true, user_expressions: {}, allow_stdin: true, stop_on_error: false });
      this.attentes.set(id, { ok, ko, surMessage });
    });
  }

  repondre(valeur) { this.envoyer("input_reply", "stdin", { status: "ok", value: valeur }); }
  async interrompre() { if (this.id) await api(`api/kernels/${this.id}/interrupt`, {}); }
  async redemarrer() {
    await this.ouvrir();
    this.abandonner("Noyau redémarré.");
    await api(`api/kernels/${this.id}/restart`, {});
    this.ws.onclose = null;
    this.ws.close();
    await this.ouvrir();
  }
  fermer() {
    if (!this.ws) return;
    this.ws.onclose = null;
    this.ws.close();
    this.abandonner("Page quittée.");
  }
}

// ---------- Sorties d'une cellule ----------

const MAX_TEXTE = 200000;
const enTexte = (x) => (Array.isArray(x) ? x.join("") : x ?? "");
const sansCouleurs = (t) => t.replace(/\x1b\[[0-9;]*[A-Za-z]/g, "");

class Sorties {
  constructor(chemin, initiales) {
    this.chemin = chemin;
    this.boite = el("div.sorties", { "aria-live": "polite" });
    this.liste = [];
    for (const s of initiales || []) this.ajouter(s);
  }

  vider() { this.liste = []; this.boite.replaceChildren(); this.effacerAvant = false; }

  ajouter(s) {
    if (this.effacerAvant) this.vider();
    if (s.output_type === "stream") {
      let texte = enTexte(s.text);
      const derniere = this.liste.at(-1);
      if (derniere?.output_type === "stream" && derniere.name === s.name) {
        if (derniere.text.length > MAX_TEXTE) return;
        if (derniere.text.length + texte.length > MAX_TEXTE) texte = texte.slice(0, MAX_TEXTE) + "\n… (suite coupée)";
        derniere.text += texte;
        this.boite.lastElementChild.append(sansCouleurs(texte));
      } else {
        this.liste.push({ output_type: "stream", name: s.name, text: texte });
        this.boite.append(el("pre" + (s.name === "stderr" ? ".stderr" : ""), {}, sansCouleurs(texte)));
      }
    } else {
      this.liste.push(s);
      this.boite.append(s.output_type === "error" ? this.erreur(s) : this.donnees(s.data || {}, s.metadata || {}));
    }
    this.boite.scrollTop = this.boite.scrollHeight;
  }

  erreur(s) { return el("pre.erreur", {}, sansCouleurs((s.traceback || []).join("\n")) || `${s.ename} : ${s.evalue}`); }

  donnees(d, meta) {
    const titre = meta.atelier?.titre; // nom du fichier écrit par un programme C++
    for (const type of ["image/png", "image/jpeg"]) {
      if (!d[type]) continue;
      const image = el("img", { src: `data:${type};base64,${enTexte(d[type]).replace(/\s/g, "")}`, alt: titre || "Image produite par le programme" });
      return titre ? el("figure", {}, image, el("figcaption", {}, titre)) : image;
    }
    const boite = el("div.carte-noyau");
    if (d["image/svg+xml"]) boite.append(el("img", { src: "data:image/svg+xml;utf8," + encodeURIComponent(enTexte(d["image/svg+xml"])), alt: "" }));
    else if (d["text/html"]) inserer(boite, enTexte(d["text/html"]), this.chemin);
    else if (d["text/markdown"]) {
      const source = enTexte(d["text/markdown"]);
      boite.textContent = source;
      api("atelier/api/markdown", { source }).then((r) => inserer(boite, r.html, this.chemin)).catch(() => {});
    } else return el("pre", {}, sansCouleurs(enTexte(d["text/plain"])));
    return boite;
  }
}

// ---------- Cellules ----------

class Cahier {
  constructor(donnees) {
    Object.assign(this, donnees);
    // Un seul noyau pour tous les chapitres du tutoriel ; un TD garde le sien, lancé dans son dossier
    // (ses images et ses en-têtes s'y trouvent).
    this.noyau = new Noyau(this.chemin, this.noyau, this.independant && this.tutoriel);
    this.vues = new Map();      // étape -> élément (gardé : on retrouve ses sorties en revenant)
    this.programmes = new Map(); // id de cellule -> Programme
  }

  programme(c) {
    if (!this.programmes.has(c.id)) this.programmes.set(c.id, new Programme(this, c));
    return this.programmes.get(c.id);
  }

  enregistrer(c, plus = {}, options = {}) {
    return api("atelier/api/cellule", { chemin: this.chemin, id: c.id, source: c.source, ...plus }, options);
  }

  async toutEnregistrer(options) {
    await Promise.all([...this.programmes.values()].map((p) => p.enregistrer(options)));
  }

  /** L'état des exercices vient toujours du serveur (le noyau y écrit aussi). */
  async actualiserEtats() {
    const neuf = await api("atelier/api/cahier?chemin=" + encodeURIComponent(this.chemin));
    const etats = new Map(neuf.etapes.map((e) => [e.id, e.etat]));
    for (const e of this.etapes) e.etat = etats.get(e.id) ?? null;
    this.surEtats?.();
  }

  /** Noyaux à état (TD) : redémarre puis rejoue les cellules situées avant l'étape. */
  async preparer(etape, surAvance) {
    const avant = this.etapes.slice(0, this.etapes.indexOf(etape)).flatMap((e) => e.cellules).filter((c) => c.type === "code" && c.source.trim());
    await this.noyau.redemarrer();
    for (const [i, c] of avant.entries()) {
      surAvance(i + 1, avant.length);
      await this.programme(c).executer({ garder: false });
    }
  }
}

class Programme {
  constructor(cahier, c) {
    this.cahier = cahier;
    this.c = c;
    this.sorties = new Sorties(cahier.chemin, c.sorties);
    this.etat = el("span.etat", { role: "status" });
    this.stop = el("button", { onclick: () => cahier.noyau.interrompre().catch((e) => avertir(e.message)), hidden: true }, "■ Arrêter");
    this.boutons = [];
    this.actions = el("div.actions");
    const bouton = (texte, agir, principal) => {
      const b = el("button" + (principal ? ".principal" : ""), { onclick: agir }, texte);
      this.boutons.push(b);
      this.actions.append(b);
    };
    bouton("", () => this.executer(), true);
    bouton("▶ Essayer avec mes saisies", () => this.executer({ libre: true }));
    this.nommerBoutons();
    this.actions.append(this.stop, this.etat);
    const zone = el("div");
    this.boite = el("div.programme", {}, zone, this.actions, this.sorties.boite);
    this.editeur = CodeMirror(zone, {
      value: c.source, lineNumbers: true, indentUnit: 4, matchBrackets: true, autoCloseBrackets: true, viewportMargin: Infinity,
      mode: cahier.independant || !/^python/.test(cahier.noyau.session.kernel.name) ? "text/x-c++src" : "text/x-python",
      screenReaderLabel: "Éditeur de code",
      extraKeys: {
        "Shift-Enter": () => this.executer(), "Ctrl-Enter": () => this.executer(), "Cmd-Enter": () => this.executer(),
        "Ctrl-/": "toggleComment", "Cmd-/": "toggleComment",
        Tab: (cm) => cm.somethingSelected() ? cm.indentSelection("add") : cm.replaceSelection("    "),
        Esc: (cm) => cm.getInputField().blur(), // pour sortir de l'éditeur au clavier
      },
    });
    this.editeur.on("change", () => {
      c.source = this.editeur.getValue();
      this.modifie = true;
      this.etat.textContent = "";
      this.nommerBoutons();
      clearTimeout(this.minuterie);
      this.minuterie = setTimeout(() => this.enregistrer(), 1200);
    });
  }

  nommerBoutons() {
    const verifiable = /^\s*\/\/@ verifier /m.test(this.c.source);
    this.boutons[0].textContent = verifiable ? "✓ Vérifier" : "▶ Exécuter";
    this.boutons[1].hidden = !verifiable;
  }

  async enregistrer(options) {
    clearTimeout(this.minuterie);
    if (!this.modifie) return;
    this.modifie = false;
    try {
      await this.cahier.enregistrer(this.c, {}, options);
      if (!this.enCours) this.etat.textContent = "Enregistré";
    } catch (e) {
      this.modifie = true;
      this.etat.textContent = "Non enregistré";
      avertir("Non enregistré : " + e.message);
    }
  }

  demander(invite, secret) {
    const champ = el("input", { type: secret ? "password" : "text", "aria-label": invite || "Saisie", autocomplete: "off" });
    const ligne = el("form.saisie", { onsubmit: (e) => {
      e.preventDefault();
      ligne.remove();
      this.cahier.noyau.repondre(champ.value);
    } }, el("span", {}, invite), champ, el("button.principal", {}, "Envoyer"));
    this.sorties.boite.append(ligne);
    ligne.scrollIntoView({ block: "nearest" });
    champ.focus();
  }

  async executer({ libre = false, garder = true } = {}) {
    if (this.enCours) return;
    this.enCours = true;
    for (const b of this.boutons) b.disabled = true;
    this.stop.hidden = false;
    this.etat.textContent = "En cours…";
    this.sorties.vider();
    const code = libre ? this.c.source.replace(/^\s*\/\/@ verifier .*$/m, "") : this.c.source;
    const debut = performance.now();
    let compteur = null;
    try {
      const r = await this.cahier.noyau.executer(code, ({ msg_type: t, content: m }) => {
        if (t === "input_request") this.demander(m.prompt, m.password);
        else if (t === "stream") this.sorties.ajouter({ output_type: t, name: m.name, text: m.text });
        else if (t === "display_data") this.sorties.ajouter({ output_type: t, data: m.data, metadata: m.metadata || {} });
        else if (t === "execute_result") this.sorties.ajouter({ output_type: t, data: m.data, metadata: m.metadata || {}, execution_count: m.execution_count });
        else if (t === "error") this.sorties.ajouter({ output_type: t, ename: m.ename, evalue: m.evalue, traceback: m.traceback });
        else if (t === "clear_output") { if (m.wait) this.sorties.effacerAvant = true; else this.sorties.vider(); }
      });
      compteur = r.execution_count ?? null;
      this.etat.textContent = `Terminé en ${((performance.now() - debut) / 1000).toFixed(1).replace(".", ",")} s`;
    } catch (e) {
      this.etat.textContent = "Interrompu";
      this.sorties.ajouter({ output_type: "error", ename: "Arrêt", evalue: e.message, traceback: [e.message] });
    } finally {
      this.enCours = false;
      for (const b of this.boutons) b.disabled = false;
      this.stop.hidden = true;
      this.sorties.boite.querySelector(".saisie")?.remove();
    }
    if (!garder) return;
    try {
      clearTimeout(this.minuterie);
      this.modifie = false;
      await this.cahier.enregistrer(this.c, { sorties: this.sorties.liste, compteur });
      if (/^\s*\/\/@ (verifier|fait|refaire|bilan)/m.test(code)) await this.cahier.actualiserEtats();
    } catch (e) {
      this.modifie = true;
      avertir("Non enregistré : " + e.message);
    }
  }
}

function vueTexte(cahier, c) {
  const boite = el("div");
  const lire = () => {
    const reponse = c.source.startsWith("✍️");
    const texte = el("div");
    inserer(texte, c.html, cahier.chemin);
    const vue = el("div.texte" + (reponse ? ".reponse" : ""), { ondblclick: ecrire }, texte,
      el("button.modifier", { onclick: ecrire, title: "Modifier ce texte (ou double-clic)" }, reponse ? "✎ Écrire" : "✎"));
    boite.replaceChildren(vue);
  };
  const ecrire = () => {
    const zone = el("textarea", { "aria-label": "Texte de la cellule (Markdown)" });
    zone.value = c.source;
    const valider = async () => {
      const ancienne = c.source;
      c.source = zone.value;
      try {
        c.html = (await cahier.enregistrer(c)).html;
        lire();
      } catch (e) {
        c.source = ancienne;
        avertir("Non enregistré : " + e.message);
      }
    };
    zone.addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.shiftKey)) { e.preventDefault(); valider(); } });
    boite.replaceChildren(el("div.redaction", {}, zone,
      el("button.principal", { onclick: valider }, "Enregistrer"), " ", el("button", { onclick: lire }, "Annuler")));
    zone.focus();
  };
  lire();
  return boite;
}

// ---------- Pages ----------

let cahier = null;

async function pageAccueil() {
  const plan = await api("atelier/api/plan");
  const tuto = plan.parties.flatMap((p) => p.cahiers).flatMap((c) => c.exercices.map((e) => ({ ...e, chemin: c.chemin })));
  const tds = plan.tds.flatMap((c) => c.exercices.map((e) => ({ ...e, titre: `${c.titre} : ${e.titre}`, chemin: c.chemin, numero: "" })));
  const nombre = (etat) => tuto.filter((e) => e.etat === etat).length;
  const reussis = nombre("réussi"), revoir = nombre("à revoir");
  const suivant = tuto.find((e) => !e.etat);
  const refaire = [...tuto, ...tds].filter((e) => e.etat === "à revoir");
  let dernier = null;
  try { dernier = JSON.parse(localStorage.getItem("atelier-dernier")); } catch { /* rien à reprendre */ }

  const cases = (c) => el("div.cases", {}, c.exercices.map((e) => {
    const [classe, signe, mot] = infosEtat(e.etat);
    const bulle = `${c.numero && e.numero} ${e.titre} : ${mot}`.trim();
    return el("a.case" + (classe && "." + classe), { href: lien(c.chemin, e.etape), title: bulle, "aria-label": bulle }, signe);
  }));
  const fiche = (c) => el("article.fiche", {},
    el("a", { href: lien(c.chemin) }, c.numero && el("span.num", {}, c.numero), el("span", {}, c.titre)),
    el("div.bas", {}, cases(c), el("span.compte", {},
      c.langage && el("span.langue" + (c.langage === "Python" ? ".py" : ""), {}, c.langage),
      `${c.exercices.filter((e) => e.etat === "réussi").length} / ${c.exercices.length}`)));
  const section = (titre, cahiers) => el("section", {}, el("h2", {}, titre), el("div.grille", {}, cahiers.map(fiche)));

  document.title = "Atelier C++ et images";
  page.replaceChildren(el("div.accueil", {},
    el("section.tete", {},
      el("div.score", {}, el("b", {}, String(reussis)), ` / ${tuto.length} exercices réussis dans le tutoriel`),
      dernier ? el("a.principal", { href: dernier.lien }, "Reprendre : " + dernier.titre)
        : suivant && el("a.principal", { href: lien(tuto[0].chemin) }, "Commencer le tutoriel"),
      el("div.jauge", {}, el("div", { style: `width:${(100 * reussis) / tuto.length}%` })),
      el("div.legende", {},
        el("span", {}, caseEtat("réussi"), ` ${reussis} réussis`), el("span", {}, caseEtat("à revoir"), ` ${revoir} à revoir`),
        el("span", {}, caseEtat(), ` ${tuto.length - reussis - revoir} pas encore faits`),
        suivant && el("span", {}, "Prochain exercice : ", el("a", { href: lien(suivant.chemin, suivant.etape) }, `${suivant.numero} ${suivant.titre}`)))),
    refaire.length > 0 && el("details.refaire", { open: true }, el("summary", {}, `À refaire (${refaire.length})`),
      el("ul", {}, refaire.map((e) => el("li", {}, el("a", { href: lien(e.chemin, e.etape) }, `${e.numero} ${e.titre}`.trim()))))),
    section("TD de traitement d'images", plan.tds),
    plan.parties.map((p) => section(p.titre, p.cahiers)),
    el("section", {}, el("h2", {}, "Documents"), el("ul.documents", {}, plan.documents.map((d) =>
      el("li", {}, el("a", { href: `${BASE}files/${chemins(d)}`, target: "_blank", rel: "noopener" }, d)))))));
}

function vueEtape(etape) {
  if (cahier.vues.has(etape.id)) return cahier.vues.get(etape.id);
  const corps = etape.cellules.filter((c) => !c.id.startsWith("bilan-")) // remplacée par les boutons du bas
    .map((c) => (c.type === "markdown" ? vueTexte(cahier, c) : c.type === "code" ? cahier.programme(c).boite : null));
  const vue = el("div", {}, corps);
  if (etape.exercice) {
    const bilan = el("div.bilan");
    const noter = async (reussi) => {
      try {
        await api("atelier/api/noter", { exercice: etape.exercice, reussi });
        await cahier.actualiserEtats();
      } catch (e) { avertir(e.message); }
    };
    etape.afficherBilan = () => bilan.replaceChildren(caseEtat(etape.etat),
      el("span.mot", {}, `Exercice ${infosEtat(etape.etat)[2]}`),
      el("button", { onclick: () => noter(true), disabled: etape.etat === "réussi" }, "✓ Je l'ai réussi"),
      el("button", { onclick: () => noter(false), disabled: etape.etat === "à revoir" }, "↻ À revoir"));
    etape.afficherBilan();
    vue.append(bilan);
  }
  cahier.vues.set(etape.id, vue);
  return vue;
}

async function pageCahier(chemin, idEtape) {
  if (cahier?.chemin !== chemin) {
    page.replaceChildren(el("p.attente", {}, "Chargement…"));
    cahier = new Cahier(await api("atelier/api/cahier?chemin=" + encodeURIComponent(chemin)));
  }
  const moi = cahier;
  const i = Math.max(0, cahier.etapes.findIndex((e) => e.id === idEtape));
  const etape = cahier.etapes[i];
  const navigation = el("nav.plan", { "aria-label": "Plan du cahier" });
  const dessinerPlan = () => {
    const item = (e) => el("a", { href: lien(chemin, e.id), "aria-current": e === etape && "page" },
      e.exercice && caseEtat(e.etat), el("span", {}, e.titre));
    const separer = cahier.tutoriel; // tutoriel : les leçons d'abord, puis les exercices
    const exercices = separer ? cahier.etapes.filter((e) => e.exercice) : [];
    navigation.replaceChildren(el("h1", {}, cahier.titre),
      ...cahier.etapes.filter((e) => !exercices.includes(e)).map(item),
      ...(exercices.length ? [el("h2", {}, "Exercices"), ...exercices.map(item)] : []));
  };
  cahier.surEtats = () => { dessinerPlan(); for (const e of moi.etapes) e.afficherBilan?.(); };
  dessinerPlan();

  const codeAvant = cahier.etapes.slice(0, i).some((e) => e.cellules.some((c) => c.type === "code"));
  const etatNoyau = el("span", { role: "status" });
  const preparer = el("button", { onclick: async () => {
    preparer.disabled = true;
    try {
      await moi.preparer(etape, (k, n) => (etatNoyau.textContent = `Cellule ${k} sur ${n}…`));
      etatNoyau.textContent = "Prêt.";
    } catch (e) { etatNoyau.textContent = ""; avertir(e.message); }
    preparer.disabled = false;
  } }, "⟳ Repartir à neuf et exécuter les étapes précédentes");
  const voisin = (e, texte) => (e ? el("a", { href: lien(chemin, e.id) }, texte(e.titre)) : el("a", { href: "#/" }, "Retour au parcours"));

  page.replaceChildren(el("div.cahier", {}, navigation, el("div.etape", {},
    !cahier.independant && codeAvant && el("div.outils-etat", {}, preparer, etatNoyau,
      el("span", {}, "À faire en arrivant : cette étape utilise les variables des précédentes.")),
    vueEtape(etape),
    el("nav.pied", { "aria-label": "Étapes voisines" },
      voisin(cahier.etapes[i - 1], (t) => "← " + t), voisin(cahier.etapes[i + 1], (t) => t + " →")))));
  for (const c of etape.cellules) if (c.type === "code") cahier.programmes.get(c.id)?.editeur.refresh();
  navigation.querySelector("[aria-current]")?.scrollIntoView({ block: "nearest" });
  window.scrollTo(0, 0);
  document.title = `${etape.titre} · Atelier`;
  document.getElementById("lab").href = `${BASE}lab/tree/${chemins(chemin)}`;
  if (!chemin.endsWith("/Sommaire.ipynb"))
    localStorage.setItem("atelier-dernier", JSON.stringify({ lien: lien(chemin, etape.id), titre: etape.titre }));
}

async function router() {
  const route = decodeURIComponent(location.hash.slice(2));
  const m = route.match(/^(.+\.ipynb)(?:\/(.*))?$/);
  try {
    if (cahier) {
      await cahier.toutEnregistrer();
      if (cahier.chemin !== m?.[1]) { cahier.noyau.fermer(); cahier = null; }
    }
    document.getElementById("lab").href = `${BASE}lab`;
    if (m) await pageCahier(m[1], m[2]);
    else await pageAccueil();
  } catch (e) {
    page.replaceChildren(el("p.attente", {}, e.message, " ", el("button", { onclick: router }, "Réessayer")));
  }
}

window.addEventListener("hashchange", router);
window.addEventListener("pagehide", () => cahier?.toutEnregistrer({ keepalive: true }));
router();
