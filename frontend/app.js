/* AURELIUS CAPITAL — frontend statico (Fase 5).
 * Chiama solo le API reali del backend. N/D dove il dato manca.
 * Tutti i testi provenienti da API/utenti sono inseriti con textContent
 * o escapeHtml (niente innerHTML con dati non fidati).
 */
(function () {
  "use strict";

  var PAGES = [
    ["overview", "Overview"], ["terminale", "Terminale"], ["agenti", "Agenti"],
    ["comitato", "Comitato"], ["opportunita", "Opportunità"], ["storico", "Storico"],
    ["performance", "Performance"], ["report", "Report"], ["knowledge", "Knowledge Graph"],
    ["laboratorio", "Laboratorio"], ["rischio", "Rischio"], ["stato-dati", "Stato Dati"],
    ["ufficio", "Ufficio 3D"], ["impostazioni", "Impostazioni"]
  ];
  var caps = null;
  var officeTimer = null;
  var office3d = null;

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function nd(v) { return (v === null || v === undefined || v === "") ? '<span class="nd">N/D</span>' : esc(v); }
  function fmt(v) { return (v === null || v === undefined) ? "N/D" : String(v); }

  async function api(path, opts) {
    var res = await fetch(path, opts || {});
    var text = await res.text();
    var data = null;
    try { data = JSON.parse(text); } catch (e) { data = { raw: text }; }
    if (!res.ok) {
      var msg = (data && data.detail) || ("Errore HTTP " + res.status);
      throw new Error(msg);
    }
    return data;
  }
  function getCaps() {
    if (caps) return Promise.resolve(caps);
    return api("/capabilities").then(function (c) { caps = c; return c; });
  }

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  }
  function card(title) {
    var c = el("section", "card");
    c.appendChild(el("h2", null, title));
    return c;
  }
  function errorBox(msg) {
    var d = el("div", "error-box");
    d.setAttribute("role", "alert");
    d.textContent = "Errore: " + msg + " (i dati mostrati restano quelli verificati finora; niente inventato)";
    return d;
  }
  function table(headers, rows) {
    var t = document.createElement("table");
    var thead = document.createElement("thead");
    var tr = document.createElement("tr");
    headers.forEach(function (h) { tr.appendChild(el("th", null, h)); });
    thead.appendChild(tr); t.appendChild(thead);
    var tb = document.createElement("tbody");
    rows.forEach(function (row) {
      var r = document.createElement("tr");
      row.forEach(function (cell) {
        var td = document.createElement("td");
        if (cell && cell.html) td.innerHTML = cell.html;
        else td.textContent = cell == null ? "N/D" : String(cell);
        r.appendChild(td);
      });
      tb.appendChild(r);
    });
    t.appendChild(tb);
    return t;
  }
  function badge(text, cls) {
    return { html: '<span class="badge ' + esc(cls || "") + '">' + esc(text) + "</span>" };
  }

  /* ---------- navigazione ---------- */
  function buildNav() {
    var nav = document.getElementById("nav");
    PAGES.forEach(function (p) {
      var b = el("button", null, p[1]);
      b.type = "button";
      b.dataset.page = p[0];
      b.addEventListener("click", function () { location.hash = "#/" + p[0]; });
      nav.appendChild(b);
    });
    nav.addEventListener("keydown", function (e) {
      if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
      var btns = Array.prototype.slice.call(nav.querySelectorAll("button"));
      var i = btns.indexOf(document.activeElement);
      if (i < 0) return;
      var n = (i + (e.key === "ArrowRight" ? 1 : -1) + btns.length) % btns.length;
      btns[n].focus();
      e.preventDefault();
    });
  }
  function currentPage() {
    var h = (location.hash || "#/overview").replace(/^#\/?/, "");
    return PAGES.some(function (p) { return p[0] === h; }) ? h : "overview";
  }
  function render() {
    var page = currentPage();
    document.querySelectorAll("#nav button").forEach(function (b) {
      if (b.dataset.page === page) b.setAttribute("aria-current", "page");
      else b.removeAttribute("aria-current");
    });
    stopOfficePolling();
    var view = document.getElementById("view");
    view.innerHTML = "";
    var fn = VIEWS[page] || VIEWS.overview;
    fn(view).catch(function (err) { view.appendChild(errorBox(err.message)); });
    document.getElementById("view").focus();
  }
  function stopOfficePolling() {
    if (officeTimer) { clearInterval(officeTimer); officeTimer = null; }
    if (office3d && office3d.dispose) { try { office3d.dispose(); } catch (e) {} office3d = null; }
  }

  /* ---------- viste ---------- */
  var VIEWS = {};

  VIEWS.overview = async function (view) {
    var c = card("Overview — AURELIUS CAPITAL");
    c.appendChild(el("p", null, "Strumento di ricerca e paper trading multi-agente. Non è un fondo regolamentato, non esegue ordini reali."));
    view.appendChild(c);
    var health = await api("/health");
    var cap = await getCaps();
    var g = el("div", "grid");
    [["Stato backend", health.status], ["Modalità", health.mode],
     ["Versione", health.version], ["PDF report", cap.pdf_available ? "Disponibile" : "Non disponibile (reportlab assente)"],
     ["Scheduler", cap.scheduler_active ? "Attivo" : "Non attivo — avviare da terminale"],
     ["Morning Briefing", cap.morning_time + " Europe/Rome"]].forEach(function (kv) {
      var d = el("div", "card"); d.appendChild(el("h3", null, kv[0])); d.appendChild(el("p", null, kv[1])); g.appendChild(d);
    });
    view.appendChild(g);
    try {
      var sig = await api("/signals");
      var prop = await api("/committee/proposals");
      var perf = await api("/performance");
      var s = card("Riepilogo reale");
      s.appendChild(el("p", null, "Segnali registrati: " + sig.signals.length + " — Proposte di comitato: " + prop.proposals.length +
        " — Modalità con trade valutabili: " + Object.keys(perf.modes || {}).join(", ") + " (vuoto = N/D, nessun trade chiuso)."));
      view.appendChild(s);
    } catch (e) { view.appendChild(errorBox(e.message)); }
  };

  VIEWS.terminale = async function (view) {
    view.appendChild(card("Terminale — quote e fonti")).querySelector("h2");
    var q = card("Quote crypto (CoinGecko, live quando collegato)");
    try {
      var quotes = await api("/quotes");
      if (!quotes.quotes.length) q.appendChild(el("p", "nd", "N/D — " + (quotes.note || "nessun feed collegato in questa risposta")));
      else q.appendChild(table(["Simbolo", "Prezzo USD", "Fonte", "Aggiornato UTC", "Latenza ms"],
        quotes.quotes.map(function (x) { return [x.symbol, x.price_usd, x.source, x.fetched_at_utc, x.latency_ms]; })));
    } catch (e) { q.appendChild(errorBox(e.message)); }
    view.appendChild(q);
    var s = card("Matrice fonti (§5) — stato misurato, non dichiarato");
    try {
      var src = await api("/sources");
      s.appendChild(table(["Fonte", "Stato", "Ultimo dato valido", "Latenza ms", "Nota/errore"],
        (src.sources || []).map(function (x) {
          return [x.name || x.source_id, badge(x.status, x.status), x.last_valid_at || null, x.latency_ms, x.error || x.reason || null];
        })));
      s.appendChild(el("p", "reason", "Cache TTL 300 s (ECB 600 s); rate limit 10 chiamate/60 s sulle fonti. Gold Desk: BASIC senza tick/footprint reali."));
    } catch (e) { s.appendChild(errorBox(e.message)); }
    view.appendChild(s);
  };

  VIEWS.agenti = async function (view) {
    view.appendChild(card("Agenti — 24 ruoli (§3)"));
    var list = card("Ruoli e giudizi indipendenti");
    try {
      var agents = await api("/agents");
      var an = await api("/agents/analyze", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
      var map = {};
      (an.analyses || []).forEach(function (a) { map[a.agent] = a; });
      list.appendChild(table(["Agente", "Ruolo", "Giudizio (senza evidenza)", "Confidence", "Dissenso"],
        agents.agents.map(function (a) {
          var x = map[a.name] || {};
          return [a.name, a.role, x.judgement || null, x.confidence, x.dissent || null];
        })));
      if (an.injection_flags && Object.keys(an.injection_flags).length)
        list.appendChild(el("p", "notice", "Pattern di istruzione rilevati e neutralizzati: " + JSON.stringify(an.injection_flags)));
      else list.appendChild(el("p", "reason", "Senza evidenza ogni agente risponde «insufficient data» (confidence N/D): nessun giudizio inventato."));
    } catch (e) { list.appendChild(errorBox(e.message)); }
    view.appendChild(list);

    var taskCard = card("Task reali degli agenti (stati usati anche dall'ufficio 3D)");
    var form = document.createElement("form");
    form.className = "inline";
    form.innerHTML =
      '<div><label for="t-assignee">Agente</label><select id="t-assignee"></select></div>' +
      '<div><label for="t-priority">Priorità (1 = massima)</label><input id="t-priority" type="number" min="1" max="5" value="3"></div>' +
      '<div><label for="t-evidence">Evidenza JSON (lista di oggetti con source)</label><textarea id="t-evidence" rows="2">[{"source": "coingecko", "symbol": "BTC", "change_pct": 2.5}]</textarea></div>' +
      '<div><button class="action" type="submit">Crea task (queued)</button></div>';
    var msg = el("p", null, "");
    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      try {
        var ev = JSON.parse(document.getElementById("t-evidence").value);
        var body = {
          assignee: document.getElementById("t-assignee").value,
          priority: parseInt(document.getElementById("t-priority").value, 10) || 3,
          input_data: { evidence: ev },
          sources: ev.map(function (x) { return x.source; }).filter(Boolean)
        };
        var created = await api("/agents/tasks", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
        msg.textContent = "Task creato: " + created.task_id + " (queued). Eseguilo dalla tabella sotto.";
        render();
      } catch (err) { msg.textContent = "Errore: " + err.message; }
    });
    taskCard.appendChild(form); taskCard.appendChild(msg);
    var tasksDiv = el("div");
    taskCard.appendChild(tasksDiv);
    view.appendChild(taskCard);
    try {
      var agents2 = await api("/agents");
      var sel = document.getElementById("t-assignee");
      agents2.agents.forEach(function (a) {
        var o = document.createElement("option"); o.value = a.name; o.textContent = a.name; sel.appendChild(o);
      });
      var tasks = await api("/agents/tasks");
      if (!tasks.tasks.length) tasksDiv.appendChild(el("p", "nd", "N/D — nessun task reale creato in questa sessione."));
      else {
        var tb = table(["Task", "Agente", "Stato", "Fonti", "Giudizio", "Azioni"],
          tasks.tasks.map(function (t) {
            return [t.task_id.slice(0, 8) + "…", t.assignee, badge(t.status, t.status),
              (t.sources || []).join(", ") || null,
              (t.output_data && t.output_data.judgement) || null, { html: "" }];
          }));
        tasksDiv.appendChild(tb);
        tasks.tasks.forEach(function (t, i) {
          var row = tb.querySelectorAll("tbody tr")[i];
          var btn = el("button", "secondary", "Esegui");
          btn.type = "button";
          btn.disabled = !(t.status === "queued" || t.status === "error");
          if (btn.disabled) btn.title = "Eseguibile solo da queued o error (stato attuale: " + t.status + ")";
          btn.addEventListener("click", async function () {
            try { await api("/agents/tasks/" + t.task_id + "/run", { method: "POST" }); render(); }
            catch (err) { msg.textContent = "Errore: " + err.message; }
          });
          row.lastChild.appendChild(btn);
        });
      }
    } catch (e) { tasksDiv.appendChild(errorBox(e.message)); }
  };

  VIEWS.comitato = async function (view) {
    view.appendChild(card("Comitato di investimento (§13) — 7 membri, voti indipendenti, veto CRO/Data"));
    var list = card("Proposte");
    var form = document.createElement("form");
    form.className = "inline";
    form.innerHTML =
      '<div><label for="p-title">Titolo proposta</label><input id="p-title" required></div>' +
      '<div><label for="p-symbol">Simbolo</label><input id="p-symbol" value="XAUUSD" required></div>' +
      '<div><label for="p-dir">Direzione</label><select id="p-dir"><option>LONG</option><option>SHORT</option></select></div>' +
      '<div><button class="action" type="submit">Crea proposta</button></div>';
    var msg = el("p", null, "");
    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      try {
        await api("/committee/proposals", { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ title: document.getElementById("p-title").value, symbol: document.getElementById("p-symbol").value, direction: document.getElementById("p-dir").value }) });
        render();
      } catch (err) { msg.textContent = "Errore: " + err.message; }
    });
    list.appendChild(form); list.appendChild(msg);
    try {
      var data = await api("/committee/proposals");
      if (!data.proposals.length) list.appendChild(el("p", "nd", "N/D — nessuna proposta registrata."));
      data.proposals.forEach(function (p) {
        var d = el("div", "card");
        d.appendChild(el("h3", null, p.title + " — " + p.symbol + " " + p.direction));
        d.appendChild(el("p", null, "Stato: " + p.state + " | Voti: " + Object.keys(p.votes || {}).length +
          " | Veto: " + (Object.keys(p.vetoes || {}).join(", ") || "nessuno") +
          " | Rischio autorizzato: " + (p.risk_authorized ? "sì" : "no")));
        var votes = Object.values(p.votes || {});
        if (votes.length) d.appendChild(table(["Membro", "Voto", "Motivazione"],
          votes.map(function (v) { return [v.member, v.vote, v.rationale || null]; })));
        var vf = document.createElement("form");
        vf.className = "inline";
        vf.innerHTML =
          '<div><label>Membro votante</label><select class="v-member">' +
          ["CIO", "Chief Economist", "Gold Analyst", "Crypto Analyst", "Chief Risk Officer", "Statistical Auditor", "Data Integrity Officer"]
            .map(function (m) { return "<option>" + esc(m) + "</option>"; }).join("") + '</select></div>' +
          '<div><label>Voto</label><select class="v-vote"><option>strongly bullish</option><option>bullish</option><option>neutral</option><option>bearish</option><option>strongly bearish</option><option>insufficient data</option></select></div>' +
          '<div><button class="action" type="submit">Vota</button></div>' +
          '<div><button class="secondary" type="button" data-act="decide">Decidi (quorum)</button></div>' +
          '<div><button class="secondary" type="button" data-act="risk">Autorizza rischio (solo CRO)</button></div>';
        vf.addEventListener("submit", async function (e) {
          e.preventDefault();
          try {
            await api("/committee/proposals/" + p.proposal_id + "/vote", { method: "POST", headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ member: vf.querySelector(".v-member").value, vote: vf.querySelector(".v-vote").value }) });
            render();
          } catch (err) { msg.textContent = "Errore voto: " + err.message; }
        });
        vf.querySelector('[data-act="decide"]').addEventListener("click", async function () {
          try { await api("/committee/proposals/" + p.proposal_id + "/decide", { method: "POST" }); render(); }
          catch (err) { msg.textContent = "Errore: " + err.message; }
        });
        vf.querySelector('[data-act="risk"]').addEventListener("click", async function () {
          try { await api("/committee/proposals/" + p.proposal_id + "/authorize-risk", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ officer: "Chief Risk Officer", approved: true }) }); render(); }
          catch (err) { msg.textContent = "Errore: " + err.message; }
        });
        d.appendChild(vf);
        list.appendChild(d);
      });
    } catch (e) { list.appendChild(errorBox(e.message)); }
    view.appendChild(list);
  };

  VIEWS.opportunita = async function (view) {
    view.appendChild(card("Opportunità e segnali (§12/§14) — LONG/SHORT/WAIT/NO TRADE, probabilità N/D se non calibrata"));
    var list = card("Segnali registrati");
    try {
      var sig = await api("/signals");
      if (!sig.signals.length) list.appendChild(el("p", "nd", "N/D — nessun segnale registrato."));
      else list.appendChild(table(["ID", "Stato", "Ultimo evento", "Payload"],
        sig.signals.map(function (s) { return [s.signal_id.slice(0, 8) + "…", s.state, s.last_event_at, JSON.stringify(s.payload || {})]; })));
    } catch (e) { list.appendChild(errorBox(e.message)); }
    var form = document.createElement("form");
    form.className = "inline";
    form.innerHTML =
      '<div><label for="s-symbol">Simbolo</label><input id="s-symbol" value="BTC/USD"></div>' +
      '<div><label for="s-dir">Direzione</label><select id="s-dir"><option>LONG</option><option>SHORT</option></select></div>' +
      '<div><label for="s-el">Entry low</label><input id="s-el" type="number" step="any" value="44950"></div>' +
      '<div><label for="s-eh">Entry high</label><input id="s-eh" type="number" step="any" value="45050"></div>' +
      '<div><label for="s-sl">Stop loss</label><input id="s-sl" type="number" step="any" value="44800"></div>' +
      '<div><label for="s-tp">Take profit</label><input id="s-tp" type="number" step="any" value="45500"></div>' +
      '<div><button class="action" type="submit">Registra segnale (PROPOSED, nessun trade)</button></div>';
    var msg = el("p", null, "");
    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      try {
        var r = await api("/signals", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({
          symbol: document.getElementById("s-symbol").value, direction: document.getElementById("s-dir").value,
          entry_low: parseFloat(document.getElementById("s-el").value), entry_high: parseFloat(document.getElementById("s-eh").value),
          stop_loss: parseFloat(document.getElementById("s-sl").value), take_profit: parseFloat(document.getElementById("s-tp").value)
        }) });
        msg.textContent = "Segnale registrato: " + r.signal_id;
        render();
      } catch (err) { msg.textContent = "Errore: " + err.message; }
    });
    list.appendChild(form); list.appendChild(msg);
    view.appendChild(list);
  };

  VIEWS.storico = async function (view) {
    view.appendChild(card("Storico — registro append-only (§15), hash chain"));
    var c = card("Eventi (max 100)");
    try {
      var reg = await api("/registry");
      if (!reg.events.length) c.appendChild(el("p", "nd", "N/D — nessun evento registrato."));
      else c.appendChild(table(["Timestamp UTC", "Signal ID", "Stato", "Payload"],
        reg.events.map(function (e) { return [e.timestamp, (e.signal_id || "").slice(0, 8) + "…", e.state, JSON.stringify(e.payload || {})]; })));
    } catch (e) { c.appendChild(errorBox(e.message)); }
    view.appendChild(c);
  };

  VIEWS.performance = async function (view) {
    view.appendChild(card("Performance Center (§16) — modalità mai aggregate, N/D su campioni inadeguati"));
    var c = card("Metriche dai trade chiusi verificati");
    try {
      var perf = await api("/performance");
      var modes = perf.modes || {};
      if (!Object.keys(modes).length) c.appendChild(el("p", "nd", "N/D — nessun trade chiuso valutabile registrato."));
      Object.keys(modes).forEach(function (mode) {
        var m = modes[mode];
        c.appendChild(el("h3", null, "Modalità " + mode));
        c.appendChild(table(["Metrica", "Valore"],
          [["Trade chiusi", m.n_closed], ["Win rate %", m.win_rate], ["Profit factor", m.profit_factor],
           ["Expectancy", m.expectancy], ["Sharpe", m.sharpe], ["Sortino", m.sortino],
           ["Calmar", m.calmar], ["Max drawdown", m.max_drawdown], ["P&L netto", m.total_pnl_net]]
            .map(function (kv) { return [kv[0], kv[1]]; })));
      });
    } catch (e) { c.appendChild(errorBox(e.message)); }
    view.appendChild(c);
  };

  VIEWS.report = async function (view) {
    view.appendChild(card("Report automatici (§23)"));
    var cap = await getCaps();
    var c = card("Genera report");
    var form = document.createElement("form");
    form.className = "inline";
    form.innerHTML =
      '<div><label for="r-kind">Tipo</label><select id="r-kind"><option>morning</option><option>london</option><option>ny_opening</option><option>intraday</option><option>closing</option><option>weekly</option><option>monthly</option></select></div>' +
      '<div><button class="action" type="submit">Mostra JSON</button></div>' +
      '<div><a id="r-csv" class="secondary" href="#">Scarica CSV</a></div>' +
      '<div><a id="r-pdf" class="secondary" href="#">Scarica PDF</a></div>';
    var out = el("pre", null, "");
    out.style.whiteSpace = "pre-wrap";
    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      var kind = document.getElementById("r-kind").value;
      document.getElementById("r-csv").href = "/reports/" + kind + "?format=csv";
      var pdf = document.getElementById("r-pdf");
      if (cap.pdf_available) { pdf.href = "/reports/" + kind + "?format=pdf"; pdf.removeAttribute("aria-disabled"); }
      try { var r = await api("/reports/" + kind); out.textContent = JSON.stringify(r, null, 2); }
      catch (err) { out.textContent = "Errore: " + err.message; }
    });
    c.appendChild(form); c.appendChild(out);
    var pdfLink = form.querySelector("#r-pdf");
    if (!cap.pdf_available) {
      pdfLink.setAttribute("aria-disabled", "true");
      pdfLink.addEventListener("click", function (e) { e.preventDefault(); });
      var reason = el("p", "reason", "PDF disabilitato: " + cap.pdf_note);
      c.appendChild(reason);
    }
    c.appendChild(el("p", "reason", "Morning Briefing: " + cap.morning_time + " Europe/Rome. Scheduler attivo: " +
      (cap.scheduler_active ? "sì" : "no — " + cap.scheduler_note)));
    view.appendChild(c);
  };

  VIEWS.knowledge = async function (view) {
    view.appendChild(card("Knowledge Graph e scenari (§20) — probabilità sempre N/D"));
    var c = card("Grafo");
    try {
      var g = await api("/knowledge-graph");
      c.appendChild(el("p", null, "Nodi: " + (g.nodes || []).length + " — Archi: " + (g.edges || []).length + " — Scenari: " + (g.scenarios || []).length));
      if ((g.nodes || []).length) c.appendChild(table(["ID", "Tipo", "Etichetta", "Fonte", "Incertezza"],
        g.nodes.map(function (n) { return [n.node_id, n.node_type, n.label, n.source, n.uncertainty]; })));
      if ((g.scenarios || []).length) c.appendChild(table(["ID", "Tipo", "Descrizione", "Probabilità"],
        g.scenarios.map(function (s) { return [s.scenario_id, s.kind, s.description, "N/D"]; })));
      else c.appendChild(el("p", "nd", "N/D — nessuno scenario registrato."));
    } catch (e) { c.appendChild(errorBox(e.message)); }
    var form = document.createElement("form");
    form.className = "inline";
    form.innerHTML =
      '<div><label for="k-id">ID nodo</label><input id="k-id" required></div>' +
      '<div><label for="k-type">Tipo</label><input id="k-type" value="institution"></div>' +
      '<div><label for="k-label">Etichetta</label><input id="k-label" required></div>' +
      '<div><label for="k-src">Fonte</label><input id="k-src" required></div>' +
      '<div><button class="action" type="submit">Aggiungi nodo</button></div>';
    var msg = el("p", null, "");
    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      try {
        await api("/knowledge-graph/nodes", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({
          node_id: document.getElementById("k-id").value, node_type: document.getElementById("k-type").value,
          label: document.getElementById("k-label").value, source: document.getElementById("k-src").value }) });
        render();
      } catch (err) { msg.textContent = "Errore: " + err.message; }
    });
    c.appendChild(form); c.appendChild(msg);
    view.appendChild(c);
  };

  VIEWS.laboratorio = async function (view) {
    view.appendChild(card("Laboratorio quantitativo (§17) — walk-forward, purge/embargo, no look-ahead"));
    var c = card("Esegui run SMA crossover (unica strategia built-in)");
    var form = document.createElement("form");
    form.className = "inline";
    form.innerHTML =
      '<div><label for="l-prices">Prezzi (virgola, es. 100,101,102…)</label><textarea id="l-prices" rows="3">100,101,102,101,103,105,104,106,108,107,109,111,110,112,114,113,115,117,116,118,120,119,121,123,122,124,126,125,127,129</textarea></div>' +
      '<div><label for="l-splits">Split walk-forward</label><input id="l-splits" type="number" min="1" max="5" value="3"></div>' +
      '<div><button class="action" type="submit">Esegui run</button></div>';
    var out = el("pre", null, "");
    out.style.whiteSpace = "pre-wrap";
    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      try {
        var prices = document.getElementById("l-prices").value.split(",").map(function (x) { return parseFloat(x.trim()); }).filter(function (x) { return !isNaN(x); });
        var r = await api("/lab/run", { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name: "ui-run", prices: prices, n_splits: parseInt(document.getElementById("l-splits").value, 10) || 3 }) });
        out.textContent = JSON.stringify(r, null, 2);
      } catch (err) { out.textContent = "Errore: " + err.message; }
    });
    c.appendChild(form); c.appendChild(out);
    c.appendChild(el("p", "reason", "Calibrazione su train non implementata (limite dichiarato): i parametri SMA sono fissi, non fittati sui dati."));
    view.appendChild(c);
  };

  VIEWS.rischio = async function (view) {
    view.appendChild(card("Rischio e portafoglio (§18) — capitale virtuale 10.000.000 USD"));
    var c = card("Limiti");
    try {
      var r = await api("/risk");
      c.appendChild(table(["Parametro", "Valore"],
        [["Capitale virtuale USD", r.virtual_capital_usd], ["Rischio per trade", r.risk_per_trade_pct + " (" + r.risk_per_trade_usd + " USD)"],
         ["Limite perdita giornaliera", r.daily_loss_limit_pct + " (" + r.daily_loss_limit_usd + " USD)"],
         ["Max nuovi ingressi/giorno", r.max_new_entries_per_day], ["Reward/risk netto minimo", r.min_net_reward_risk],
         ["Kill switch attivo", r.kill_switch_active ? "SÌ" : "no"]].map(function (kv) { return [kv[0], kv[1]]; })));
      var btn = el("button", "action", r.kill_switch_active ? "Disattiva kill switch" : "Attiva kill switch");
      btn.type = "button";
      btn.addEventListener("click", async function () {
        try { await api("/risk/kill-switch", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ active: !r.kill_switch_active, reason: "kill switch da UI Rischio" }) }); render(); }
        catch (err) { c.appendChild(errorBox(err.message)); }
      });
      c.appendChild(btn);
      c.appendChild(el("p", "reason", "Nessun ordine reale: il kill switch blocca solo nuovi trade simulati. Nessuna martingala."));
    } catch (e) { c.appendChild(errorBox(e.message)); }
    view.appendChild(c);
  };

  VIEWS["stato-dati"] = async function (view) {
    view.appendChild(card("Stato dati e provenienza (§6)"));
    var c = card("Fonti");
    try {
      var src = await api("/sources");
      c.appendChild(table(["Fonte", "Stato", "Ultimo dato valido", "Latenza ms", "Errore"],
        (src.sources || []).map(function (x) { return [x.name || x.source_id, badge(x.status, x.status), x.last_valid_at || null, x.latency_ms, x.error || null]; })));
      c.appendChild(el("p", "reason", "Ogni record ha source_id, URL, timestamp UTC, provenance, qualità, verifica e freschezza. Assenze = N/D. Fonti esterne: input non fidati."));
    } catch (e) { c.appendChild(errorBox(e.message)); }
    view.appendChild(c);
  };

  VIEWS.ufficio = async function (view) {
    view.appendChild(card("Ufficio 3D — Manhattan (§2)"));
    var note = el("p", "notice", "Gli avatar riflettono SOLO stati reali (task in /agents/tasks e proposte di comitato aperte). " +
      "Nessun task reale = idle. La posizione cambia solo quando cambia lo stato reale. Ciclo giorno/notte secondo America/New_York.");
    view.appendChild(note);
    var controls = document.createElement("div");
    controls.className = "card";
    controls.innerHTML =
      '<label for="o-quality">Qualità 3D</label>' +
      '<select id="o-quality"><option value="low">Bassa (dispositivi meno potenti)</option><option value="medium" selected>Media</option><option value="high">Alta</option></select> ' +
      '<button class="secondary" type="button" id="o-2d">Modalità 2D</button> ' +
      '<button class="secondary" type="button" id="o-3d">Modalità 3D</button> ' +
      '<button class="action" type="button" id="o-refresh">Aggiorna stati reali</button>';
    view.appendChild(controls);
    var holder = el("div");
    view.appendChild(holder);
    var detail = card("Dettaglio agente — seleziona un avatar");
    detail.appendChild(el("p", "nd", "N/D — nessun agente selezionato."));
    view.appendChild(detail);

    var mode2d = (localStorage.getItem("aurelius-office-mode") || "") === "2d";
    var quality = localStorage.getItem("aurelius-office-quality") || "medium";
    document.getElementById("o-quality").value = quality;

    function showAgent(a) {
      detail.innerHTML = "";
      detail.appendChild(el("h2", null, "Dettaglio agente — " + a.name));
      var dl = document.createElement("dl");
      dl.className = "kv";
      [["Ruolo", a.role], ["Stanza", a.room], ["Stato", a.status],
       ["Task", a.task_id || "N/D"], ["Ultimo aggiornamento task", a.task_updated_at_utc || "N/D"],
       ["Fonti", (a.sources || []).join(", ") || "N/D"],
       ["Giudizio", (a.output && a.output.judgement) || "N/D"],
       ["Confidence", (a.output && a.output.confidence) == null ? "N/D" : String(a.output.confidence)],
       ["Dissenso", (a.output && a.output.dissent) || "N/D"],
       ["Errore", a.error || "N/D"],
       ["Proposta in riunione", a.meeting_proposal || "N/D"],
       ["Voti in comitato", (a.votes || []).map(function (v) { return v.title + ": " + v.vote + " (" + v.state + ")"; }).join("; ") || "N/D"]
      ].forEach(function (kv) {
        dl.appendChild(el("dt", null, kv[0]));
        var dd = document.createElement("dd"); dd.textContent = kv[1]; dl.appendChild(dd);
      });
      detail.appendChild(dl);
      if (a.injection_flags && Object.keys(a.injection_flags).length)
        detail.appendChild(el("p", "notice", "Pattern di istruzione neutralizzati in questo task: " + JSON.stringify(a.injection_flags)));
    }

    async function load() {
      try {
        var state = await api("/office/state");
        holder.innerHTML = "";
        if (mode2d || !window.AureliusOffice || !window.AureliusOffice.webglAvailable()) {
          var div2 = el("div"); div2.id = "office2d";
          holder.appendChild(div2);
          window.AureliusOffice.render2D(div2, state, showAgent);
          if (office3d) { office3d.dispose(); office3d = null; }
        } else {
          var div3 = el("div"); div3.id = "office3d";
          holder.appendChild(div3);
          office3d = window.AureliusOffice.create3D(div3, state, showAgent, quality);
          if (!office3d) {
            var divF = el("div"); divF.id = "office2d";
            holder.appendChild(divF);
            window.AureliusOffice.render2D(divF, state, showAgent);
            holder.insertBefore(el("p", "notice", "3D non disponibile in questo browser — attivata la modalità 2D completa."), holder.firstChild);
          }
        }
      } catch (e) { holder.appendChild(errorBox(e.message)); }
    }
    await load();
    officeTimer = setInterval(load, 15000);
    document.getElementById("o-quality").addEventListener("change", function (e) {
      quality = e.target.value;
      localStorage.setItem("aurelius-office-quality", quality);
      load();
    });
    document.getElementById("o-2d").addEventListener("click", function () {
      mode2d = true; localStorage.setItem("aurelius-office-mode", "2d"); load();
    });
    document.getElementById("o-3d").addEventListener("click", function () {
      mode2d = false; localStorage.setItem("aurelius-office-mode", "3d"); load();
    });
    document.getElementById("o-refresh").addEventListener("click", load);
  };

  VIEWS.impostazioni = async function (view) {
    view.appendChild(card("Impostazioni"));
    var c = card("Configurazione del sistema (sola lettura: le chiavi non sono mai mostrate)");
    try {
      var s = await api("/settings");
      c.appendChild(table(["Chiave", "Valore"],
        Object.keys(s).map(function (k) { return [k, (k.indexOf("key") >= 0 || k.indexOf("api") >= 0) ? "N/D (segreto, mai esposto)" : s[k]]; })));
    } catch (e) { c.appendChild(errorBox(e.message)); }
    var a11y = card("Accessibilità e visualizzazione");
    var hc = document.createElement("label");
    hc.innerHTML = '<input type="checkbox" id="a-hc" style="width:auto"> Contrasto alto';
    a11y.appendChild(hc);
    a11y.appendChild(el("p", "reason", "Navigazione da tastiera: Tab per spostarsi, frecce per la barra delle pagine, Invio per attivare. " +
      "Il movimento ridotto di sistema (prefers-reduced-motion) è rispettato. Layout responsive fino a 360 px."));
    view.appendChild(c); view.appendChild(a11y);
    var box = document.getElementById("a-hc");
    box.checked = document.body.classList.contains("high-contrast");
    box.addEventListener("change", function () {
      document.body.classList.toggle("high-contrast", box.checked);
      localStorage.setItem("aurelius-high-contrast", box.checked ? "1" : "0");
    });
  };

  /* ---------- avvio ---------- */
  function init() {
    if (localStorage.getItem("aurelius-high-contrast") === "1") document.body.classList.add("high-contrast");
    buildNav();
    window.addEventListener("hashchange", render);
    api("/health").then(function (h) {
      document.getElementById("foot-status").textContent =
        "Backend: " + h.status + " — modalità " + h.mode + " — versione " + h.version + " (stato verificato, non dichiarato).";
    }).catch(function () {
      document.getElementById("foot-status").textContent = "Backend: N/D — non raggiungibile. Avviare: uvicorn backend.app.main:app --port 8000";
    });
    render();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
