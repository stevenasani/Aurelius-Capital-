/* Ufficio 3D Manhattan — AURELIUS CAPITAL (Fase 5, §2).
 *
 * Regola: gli avatar si muovono / cambiano posizione SOLO quando cambia
 * lo stato reale dell'agente (da /office/state). Nessun movimento
 * casuale, nessuna attività simulata. Stato idle = alla postazione;
 * researching/validating = al monitor; meeting = tavolo del comitato;
 * completed = postazione con indicatore verde; error = postazione rossa.
 * Se WebGL o Three.js non sono disponibili, si attiva la modalità 2D
 * completa (stessi dati, stessi click, tastiera inclusa).
 */
(function () {
  "use strict";

  var ROOM_LAYOUT = {
    trading_floor: { x: -14, z: -6, w: 26, d: 12, label: "Trading Floor" },
    committee_room: { x: 14, z: -6, w: 12, d: 12, label: "Sala del Comitato" },
    cio_office: { x: 14, z: 8, w: 12, d: 8, label: "Ufficio del CIO" },
    founder_office: { x: -14, z: 8, w: 12, d: 8, label: "Ufficio del Fondatore" },
    quant_lab: { x: -26, z: -6, w: 10, d: 12, label: "Laboratorio Quantitativo" },
    macro_dept: { x: -26, z: 8, w: 10, d: 8, label: "Dipartimenti Macro e Geopolitica" },
    risk_room: { x: 2, z: 8, w: 10, d: 8, label: "Risk Room" },
    server_room: { x: 28, z: 8, w: 8, d: 8, label: "Sala Server" },
    archive: { x: 28, z: -6, w: 8, d: 12, label: "Archivio" },
    performance_center: { x: 2, z: -6, w: 10, d: 12, label: "Performance Center" },
    global_map: { x: -14, z: -18, w: 26, d: 10, label: "Mappa Globale" }
  };

  function nyHour() {
    try {
      var parts = new Intl.DateTimeFormat("en-US", {
        timeZone: "America/New_York", hour: "numeric", hour12: false
      }).formatToParts(new Date());
      var h = parts.find(function (p) { return p.type === "hour"; });
      return parseInt(h.value, 10) % 24;
    } catch (e) { return 12; }
  }

  function isDayNY() { var h = nyHour(); return h >= 7 && h < 19; }

  /* ---------------- 2D: sempre disponibile, stessi dati ---------------- */
  function render2D(container, state, onSelect) {
    container.innerHTML = "";
    var note = document.createElement("p");
    note.className = "reason";
    note.textContent = "Modalità 2D attiva (stessi dati reali della 3D, stessi click). " +
      "Stato generato: " + (state.generated_at_utc || "N/D") + " UTC. " + (state.note || "");
    container.appendChild(note);
    state.rooms.forEach(function (room) {
      var div = document.createElement("div");
      div.className = "room2d";
      var h = document.createElement("h3");
      h.textContent = room.name;
      div.appendChild(h);
      var agents = state.agents.filter(function (a) { return a.room === room.room_id; });
      if (!agents.length) {
        var p = document.createElement("p");
        p.className = "reason";
        p.textContent = room.room_id === "founder_office"
          ? "Nessun agente assegnato — postazione dell'utente (fondatore)."
          : "Nessun agente assegnato a questa stanza.";
        div.appendChild(p);
      }
      agents.forEach(function (a) {
        var b = document.createElement("button");
        b.className = "agent-chip";
        b.type = "button";
        b.setAttribute("aria-label", a.name + ", " + a.role + ", stato " + a.status);
        var dot = document.createElement("span");
        dot.className = "dot";
        dot.style.background = (state.status_colors || {})[a.status] || "#888";
        b.appendChild(dot);
        b.appendChild(document.createTextNode(a.name + " — " + a.status));
        b.addEventListener("click", function () { onSelect(a); });
        div.appendChild(b);
      });
      container.appendChild(div);
    });
  }

  /* ---------------- 3D con Three.js (vendored, locale) ---------------- */
  function Office3D(container, state, onSelect, quality) {
    this.container = container;
    this.onSelect = onSelect;
    this.quality = quality || "medium";
    this.avatars = {};
    this.angle = 0.6; this.dist = 55; this.target = { x: 0, z: 0 };
    this._build();
  }

  Office3D.prototype._build = function () {
    var THREE = window.THREE;
    var pixelRatio = this.quality === "high" ? Math.min(window.devicePixelRatio || 1, 2)
      : this.quality === "low" ? 1 : Math.min(window.devicePixelRatio || 1, 1.5);
    this.renderer = new THREE.WebGLRenderer({ antialias: this.quality !== "low" });
    this.renderer.setPixelRatio(pixelRatio);
    this.renderer.setSize(this.container.clientWidth, this.container.clientHeight);
    this.renderer.shadowMap.enabled = this.quality === "high";
    this.container.appendChild(this.renderer.domElement);
    this.scene = new THREE.Scene();
    var day = isDayNY();
    this.scene.background = new THREE.Color(day ? 0x1a2733 : 0x05070a);
    this.scene.fog = new THREE.Fog(day ? 0x1a2733 : 0x05070a, 90, 180);
    this.camera = new THREE.PerspectiveCamera(
      55, this.container.clientWidth / this.container.clientHeight, 0.1, 500);
    var hemi = new THREE.HemisphereLight(day ? 0xbfd4e6 : 0x2a3340, 0x1a1208, day ? 0.9 : 0.5);
    this.scene.add(hemi);
    var sun = new THREE.DirectionalLight(day ? 0xffe9b0 : 0x8fa8c8, day ? 1.1 : 0.35);
    sun.position.set(30, 50, 20);
    if (this.renderer.shadowMap.enabled) sun.castShadow = true;
    this.scene.add(sun);
    this._floor();
    this._skyline(day);
    this._rooms();
    this._committeeTable();
    this._globe();
    this._bindControls();
    this._animate();
  };

  Office3D.prototype._floor = function () {
    var THREE = window.THREE;
    var floor = new THREE.Mesh(
      new THREE.PlaneGeometry(90, 60),
      new THREE.MeshStandardMaterial({ color: 0x2a2118, roughness: 0.85 }));
    floor.rotation.x = -Math.PI / 2;
    floor.receiveShadow = true;
    this.scene.add(floor);
  };

  Office3D.prototype._skyline = function (day) {
    var THREE = window.THREE;
    var count = this.quality === "low" ? 18 : this.quality === "high" ? 60 : 36;
    var group = new THREE.Group();
    for (var i = 0; i < count; i++) {
      var w = 4 + ((i * 7) % 5), d = 4 + ((i * 3) % 4), h = 12 + ((i * 13) % 42);
      var angle = (i / count) * Math.PI * 2;
      var r = 62 + ((i * 11) % 14);
      var mat = new THREE.MeshStandardMaterial({
        color: 0x11161d, roughness: 0.6, metalness: 0.4,
        emissive: day ? 0x000000 : 0xb49a5e, emissiveIntensity: day ? 0 : 0.25
      });
      var b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
      b.position.set(Math.cos(angle) * r, h / 2, Math.sin(angle) * r - 5);
      group.add(b);
    }
    this.scene.add(group);
  };

  Office3D.prototype._rooms = function () {
    var THREE = window.THREE;
    var self = this;
    Object.keys(ROOM_LAYOUT).forEach(function (id) {
      var L = ROOM_LAYOUT[id];
      var border = new THREE.Mesh(
        new THREE.PlaneGeometry(L.w, L.d),
        new THREE.MeshStandardMaterial({ color: 0x171b21, roughness: 0.9 }));
      border.rotation.x = -Math.PI / 2;
      border.position.set(L.x, 0.02, L.z);
      self.scene.add(border);
      var frame = new THREE.LineLoop(
        new THREE.BufferGeometry().setFromPoints([
          new THREE.Vector3(L.x - L.w / 2, 0.05, L.z - L.d / 2),
          new THREE.Vector3(L.x + L.w / 2, 0.05, L.z - L.d / 2),
          new THREE.Vector3(L.x + L.w / 2, 0.05, L.z + L.d / 2),
          new THREE.Vector3(L.x - L.w / 2, 0.05, L.z + L.d / 2)
        ]),
        new THREE.LineBasicMaterial({ color: 0xb49a5e }));
      self.scene.add(frame);
    });
  };

  Office3D.prototype._committeeTable = function () {
    var THREE = window.THREE;
    var table = new THREE.Mesh(
      new THREE.BoxGeometry(8, 0.4, 3.4),
      new THREE.MeshStandardMaterial({ color: 0x3a2a18, roughness: 0.5 }));
    table.position.set(14, 0.9, -6);
    table.castShadow = true;
    this.scene.add(table);
  };

  Office3D.prototype._globe = function () {
    var THREE = window.THREE;
    var globe = new THREE.Mesh(
      new THREE.SphereGeometry(3.2, 24, 18),
      new THREE.MeshStandardMaterial({ color: 0x1d3a4a, roughness: 0.5, metalness: 0.3 }));
    globe.position.set(-14, 3.4, -18);
    this.scene.add(globe);
  };

  Office3D.prototype._avatarPos = function (agent) {
    var L = ROOM_LAYOUT[agent.room] || ROOM_LAYOUT.trading_floor;
    var idx = 0;
    var list = (this._stateAgents || []).filter(function (a) { return a.room === agent.room; });
    idx = Math.max(0, list.findIndex(function (a) { return a.name === agent.name; }));
    if (agent.status === "meeting") return { x: 14 + (idx % 4) * 2 - 3, z: -6 + (idx < 4 ? -2.4 : 2.4) };
    var cols = Math.max(1, Math.ceil(Math.sqrt(Math.max(1, list.length))));
    return {
      x: L.x - L.w / 2 + 2 + (idx % cols) * 3.2,
      z: L.z - L.d / 2 + 2 + Math.floor(idx / cols) * 3.2
    };
  };

  Office3D.prototype.update = function (state) {
    var THREE = window.THREE;
    this._stateAgents = state.agents;
    var self = this;
    state.agents.forEach(function (agent) {
      var color = new THREE.Color((state.status_colors || {})[agent.status] || "#888888");
      var existing = self.avatars[agent.name];
      if (!existing) {
        var group = new THREE.Group();
        var body = new THREE.Mesh(
          new THREE.CylinderGeometry(0.45, 0.55, 1.5, 12),
          new THREE.MeshStandardMaterial({ color: color, roughness: 0.6 }));
        body.position.y = 0.75; body.castShadow = true;
        var head = new THREE.Mesh(
          new THREE.SphereGeometry(0.32, 12, 10),
          new THREE.MeshStandardMaterial({ color: 0xd9c9a8, roughness: 0.7 }));
        head.position.y = 1.85;
        group.add(body); group.add(head);
        group.userData.agentName = agent.name;
        self.scene.add(group);
        self.avatars[agent.name] = { group: group, body: body };
        existing = self.avatars[agent.name];
      }
      existing.body.material.color.set(color);
      var pos = self._avatarPos(agent);
      existing.group.position.set(pos.x, 0, pos.z);
    });
  };

  Office3D.prototype._bindControls = function () {
    var self = this;
    var el = this.renderer.domElement;
    el.setAttribute("tabindex", "0");
    el.setAttribute("role", "application");
    el.setAttribute("aria-label", "Ufficio 3D: trascina per ruotare, rotella per zoom, frecce per spostare la vista, Invio su un avatar per i dettagli");
    var dragging = false, lastX = 0, lastY = 0;
    el.addEventListener("pointerdown", function (e) { dragging = true; lastX = e.clientX; lastY = e.clientY; el.setPointerCapture(e.pointerId); });
    el.addEventListener("pointerup", function () { dragging = false; });
    el.addEventListener("pointermove", function (e) {
      if (!dragging) return;
      self.angle += (e.clientX - lastX) * 0.005;
      self.target.z += (e.clientY - lastY) * 0.03;
      lastX = e.clientX; lastY = e.clientY;
    });
    el.addEventListener("wheel", function (e) {
      e.preventDefault();
      self.dist = Math.max(18, Math.min(110, self.dist + e.deltaY * 0.05));
    }, { passive: false });
    el.addEventListener("keydown", function (e) {
      if (e.key === "ArrowLeft") self.target.x -= 1.5;
      else if (e.key === "ArrowRight") self.target.x += 1.5;
      else if (e.key === "ArrowUp") self.target.z -= 1.5;
      else if (e.key === "ArrowDown") self.target.z += 1.5;
      else if (e.key === "+" || e.key === "=") self.dist = Math.max(18, self.dist - 4);
      else if (e.key === "-") self.dist = Math.min(110, self.dist + 4);
      else return;
      e.preventDefault();
    });
    el.addEventListener("click", function (e) { self._pick(e); });
  };

  Office3D.prototype._pick = function (e) {
    var THREE = window.THREE;
    var rect = this.renderer.domElement.getBoundingClientRect();
    var mouse = new THREE.Vector2(
      ((e.clientX - rect.left) / rect.width) * 2 - 1,
      -((e.clientY - rect.top) / rect.height) * 2 + 1);
    var ray = new THREE.Raycaster();
    ray.setFromCamera(mouse, this.camera);
    var groups = Object.values(this.avatars).map(function (a) { return a.group; });
    var hits = ray.intersectObjects(groups, true);
    if (!hits.length) return;
    var obj = hits[0].object;
    while (obj && !obj.userData.agentName) obj = obj.parent;
    if (!obj) return;
    var agent = (this._stateAgents || []).find(function (a) { return a.name === obj.userData.agentName; });
    if (agent) this.onSelect(agent);
  };

  Office3D.prototype._animate = function () {
    var self = this;
    function frame() {
      requestAnimationFrame(frame);
      self.camera.position.set(
        self.target.x + Math.sin(self.angle) * self.dist,
        34,
        self.target.z + Math.cos(self.angle) * self.dist);
      self.camera.lookAt(self.target.x, 0, self.target.z);
      self.renderer.render(self.scene, self.camera);
    }
    frame();
  };

  Office3D.prototype.dispose = function () {
    if (this.renderer) {
      this.renderer.dispose();
      if (this.renderer.domElement.parentNode) this.renderer.domElement.parentNode.removeChild(this.renderer.domElement);
    }
  };

  /* API pubblica usata da app.js */
  window.AureliusOffice = {
    nyHour: nyHour,
    isDayNY: isDayNY,
    render2D: render2D,
    create3D: function (container, state, onSelect, quality) {
      if (typeof window.THREE === "undefined") return null;
      try {
        var office = new Office3D(container, state, onSelect, quality);
        office.update(state);
        return office;
      } catch (e) {
        return null;
      }
    },
    webglAvailable: function () {
      try {
        var c = document.createElement("canvas");
        return !!(c.getContext("webgl") || c.getContext("experimental-webgl"));
      } catch (e) { return false; }
    }
  };
})();
