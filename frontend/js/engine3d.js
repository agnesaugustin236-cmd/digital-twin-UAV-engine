/**
 * engine3d.js — holographic UAV engine viewer
 *
 * Requires three.js (r128+) and engine-parts.js loaded first.
 * No OrbitControls, no model file — the engine is generated from primitives.
 *
 *   const mini = new UAVEngine3D({ container: el, mode: 'mini' });
 *   UAVEngine3D.bindExpand(mini);
 *   mini.setPartStatus('hp_turbine', 'alert');   // 'ok' | 'watch' | 'alert'
 */
(function (global) {
  'use strict';

  var COLOR = {
    ok: 0x4fc3ff,
    watch: 0xffb547,
    alert: 0xff5470,
    grid: 0x1c4a78
  };

  var TINT = {
    intake: 0x5fd0ff,
    compression: 0x49bdff,
    hot: 0x86e4ff,
    drive: 0x3aa2e8,
    aux: 0x2f8fd6
  };

  var TAU = Math.PI * 2;
  function rad(d) { return d * Math.PI / 180; }

  // ------------------------------------------------------------ materials

  function skin(color, opacity) {
    return new THREE.MeshBasicMaterial({
      color: color,
      transparent: true,
      opacity: opacity === undefined ? 0.10 : opacity,
      depthWrite: false,
      side: THREE.DoubleSide
    });
  }

  function wire(color, opacity) {
    return new THREE.LineBasicMaterial({
      color: color,
      transparent: true,
      opacity: opacity === undefined ? 0.8 : opacity
    });
  }

  function glow(color, opacity) {
    return new THREE.MeshBasicMaterial({
      color: color,
      transparent: true,
      opacity: opacity === undefined ? 0.06 : opacity,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      side: THREE.BackSide
    });
  }

  // ------------------------------------------------------------ part builder

  /**
   * A part is a Group of solid translucent shells plus wireframe overlays.
   * Everything inside carries the part id so the raycaster resolves a hit
   * no matter which sub-mesh is clicked.
   */
  function Part(id, group) {
    this.node = new THREE.Group();
    this.tint = TINT[group] || COLOR.ok;
    this.node.userData.partId = id;
    this.node.userData.tint = this.tint;
    this.skins = [];
    this.wires = [];
  }

  Part.prototype.shell = function (geo, pos, rot, opts) {
    opts = opts || {};
    var m = new THREE.Mesh(geo, skin(this.tint, opts.opacity));
    this._place(m, pos, rot);
    this.node.add(m);
    this.skins.push(m);

    if (opts.wire !== false) {
      var w = new THREE.LineSegments(
        new THREE.EdgesGeometry(geo, opts.angle || 16),
        wire(this.tint, opts.wireOpacity)
      );
      this._place(w, pos, rot);
      this.node.add(w);
      this.wires.push(w);
    }

    if (opts.glow) {
      var g = new THREE.Mesh(geo, glow(this.tint, opts.glow === true ? 0.07 : opts.glow));
      this._place(g, pos, rot);
      g.scale.multiplyScalar(1.07);
      this.node.add(g);
    }
    return m;
  };

  /** Outline-only element: rings, hoops, detail lines. */
  Part.prototype.ring = function (radius, pos, opacity, segments) {
    var pts = [];
    var seg = segments || 40;
    for (var i = 0; i <= seg; i++) {
      var a = (i / seg) * TAU;
      pts.push(new THREE.Vector3(0, Math.cos(a) * radius, Math.sin(a) * radius));
    }
    var line = new THREE.Line(
      new THREE.BufferGeometry().setFromPoints(pts),
      wire(this.tint, opacity === undefined ? 0.5 : opacity)
    );
    line.position.x = pos;
    this.node.add(line);
    this.wires.push(line);
    return line;
  };

  /** A row of radial blades — the dense mechanical texture of the reference. */
  Part.prototype.bladeRow = function (x, radius, inner, count, thickness, twist) {
    var geo = new THREE.BoxGeometry(thickness, radius - inner, 0.045);
    for (var i = 0; i < count; i++) {
      var a = (i / count) * TAU;
      var blade = new THREE.Mesh(geo, skin(this.tint, 0.34));
      blade.position.set(x, Math.cos(a) * (inner + (radius - inner) / 2), Math.sin(a) * (inner + (radius - inner) / 2));
      blade.rotation.x = -a;
      blade.rotation.y = twist || 0;
      blade.userData.partId = this.node.userData.partId;
      this.node.add(blade);
      this.skins.push(blade);
    }
  };

  /** Bolt flange — small spheres around a circle. */
  Part.prototype.bolts = function (x, radius, count) {
    var geo = new THREE.SphereGeometry(0.045, 6, 6);
    for (var i = 0; i < count; i++) {
      var a = (i / count) * TAU;
      var b = new THREE.Mesh(geo, skin(this.tint, 0.55));
      b.position.set(x, Math.cos(a) * radius, Math.sin(a) * radius);
      b.userData.partId = this.node.userData.partId;
      this.node.add(b);
      this.skins.push(b);
    }
  };

  /** Radial struts inside a duct. */
  Part.prototype.struts = function (x, len, radius, inner, count) {
    var geo = new THREE.BoxGeometry(len, radius - inner, 0.07);
    for (var i = 0; i < count; i++) {
      var a = (i / count) * TAU;
      var s = new THREE.Mesh(geo, skin(this.tint, 0.3));
      s.position.set(x, Math.cos(a) * (inner + (radius - inner) / 2), Math.sin(a) * (inner + (radius - inner) / 2));
      s.rotation.x = -a;
      s.userData.partId = this.node.userData.partId;
      this.node.add(s);
      this.skins.push(s);
      var e = new THREE.LineSegments(new THREE.EdgesGeometry(geo, 16), wire(this.tint, 0.4));
      e.position.copy(s.position); e.rotation.copy(s.rotation);
      this.node.add(e); this.wires.push(e);
    }
  };

  Part.prototype._place = function (obj, pos, rot) {
    if (pos) obj.position.set(pos[0], pos[1], pos[2]);
    if (rot) obj.rotation.set(rot[0], rot[1], rot[2]);
  };

  // ------------------------------------------------------------ the engine

  var SPIN_X = rad(90);   // stand a cylinder up along the X axis

  function buildEngine() {
    var root = new THREE.Group();
    var parts = {};

    function mk(id, group) {
      var p = new Part(id, group);
      parts[id] = p.node;
      root.add(p.node);
      return p;
    }

    // -- nose cone ---------------------------------------------------------
    var nose = mk('spinner', 'intake');
    nose.shell(new THREE.ConeGeometry(0.52, 1.35, 24), [-4.25, 0, 0], [0, 0, -SPIN_X], { glow: true, angle: 8 });
    nose.ring(0.5, -3.62, 0.7);

    // -- propeller hub -----------------------------------------------------
    var hub = mk('propeller_hub', 'drive');
    hub.shell(new THREE.CylinderGeometry(0.62, 0.58, 0.75, 24), [-3.45, 0, 0], [0, 0, SPIN_X], { angle: 8, glow: true });
    hub.bolts(-3.1, 0.55, 10);
    hub.ring(0.66, -3.45, 0.6);

    // -- propeller blades: twisted, built from stacked segments ------------
    var prop = new THREE.Group();
    prop.userData.partId = 'propeller_blade';
    prop.userData.tint = TINT.intake;
    var bladeParts = new Part('propeller_blade', 'intake');
    for (var b = 0; b < 6; b++) {
      var arm = new THREE.Group();
      arm.rotation.x = (b / 6) * TAU;
      for (var s = 0; s < 7; s++) {
        var t = s / 6;
        var chord = 0.62 - t * 0.34;            // blade narrows toward the tip
        var seg = new THREE.BoxGeometry(chord, 0.42, 0.075);
        var m = new THREE.Mesh(seg, skin(TINT.intake, 0.2));
        m.position.set(0, 0.85 + s * 0.42, 0);
        m.rotation.y = rad(34 - t * 26);         // the twist
        m.userData.partId = 'propeller_blade';
        arm.add(m);
        var e = new THREE.LineSegments(new THREE.EdgesGeometry(seg, 16), wire(TINT.intake, 0.55));
        e.position.copy(m.position); e.rotation.copy(m.rotation);
        e.userData.partId = 'propeller_blade';
        arm.add(e);
        bladeParts.skins.push(m); bladeParts.wires.push(e);
      }
      prop.add(arm);
    }
    prop.position.x = -3.45;
    root.add(prop);
    parts.propeller_blade = prop;

    // -- inlet duct --------------------------------------------------------
    var inlet = mk('inlet_duct', 'intake');
    inlet.shell(new THREE.CylinderGeometry(1.12, 1.0, 1.25, 30, 1, true), [-2.35, 0, 0], [0, 0, SPIN_X], { angle: 1, glow: 0.05 });
    inlet.struts(-2.35, 1.1, 1.0, 0.3, 6);
    inlet.ring(1.12, -2.95, 0.75);
    inlet.bolts(-2.95, 1.12, 16);

    // -- low-pressure compressor ------------------------------------------
    var lpc = mk('lp_compressor', 'compression');
    lpc.shell(new THREE.CylinderGeometry(1.02, 0.96, 1.9, 30, 1, true), [-1.2, 0, 0], [0, 0, SPIN_X], { angle: 1, glow: 0.05 });
    lpc.shell(new THREE.CylinderGeometry(0.44, 0.38, 1.9, 20), [-1.2, 0, 0], [0, 0, SPIN_X], { angle: 8, opacity: 0.14 });
    for (var r = 0; r < 5; r++) {
      var x = -2.0 + r * 0.4;
      lpc.bladeRow(x, 0.92 - r * 0.03, 0.44, 22, 0.05, rad(28 - r * 3));
      lpc.ring(0.98, x + 0.2, 0.32);
    }
    lpc.bolts(-0.28, 0.98, 16);

    // -- high-pressure compressor -----------------------------------------
    var hpc = mk('hp_compressor', 'compression');
    hpc.shell(new THREE.CylinderGeometry(0.94, 0.84, 1.7, 30, 1, true), [0.25, 0, 0], [0, 0, SPIN_X], { angle: 1, glow: 0.05 });
    hpc.shell(new THREE.CylinderGeometry(0.4, 0.5, 1.7, 20), [0.25, 0, 0], [0, 0, SPIN_X], { angle: 8, opacity: 0.14 });
    for (var r2 = 0; r2 < 5; r2++) {
      var x2 = -0.45 + r2 * 0.33;
      hpc.bladeRow(x2, 0.8 - r2 * 0.045, 0.42 + r2 * 0.02, 26, 0.04, rad(30 - r2 * 4));
      hpc.ring(0.88, x2 + 0.16, 0.3);
    }
    hpc.bolts(1.05, 0.88, 16);

    // -- fuel injector ring ------------------------------------------------
    var inj = mk('fuel_injector', 'hot');
    inj.shell(new THREE.TorusGeometry(0.74, 0.07, 8, 30), [1.22, 0, 0], [0, rad(90), 0], { angle: 20 });
    var nozGeo = new THREE.ConeGeometry(0.09, 0.3, 8);
    for (var n = 0; n < 8; n++) {
      var an = (n / 8) * TAU;
      var nz = new THREE.Mesh(nozGeo, skin(TINT.hot, 0.35));
      nz.position.set(1.4, Math.cos(an) * 0.66, Math.sin(an) * 0.66);
      nz.rotation.z = -SPIN_X;
      nz.userData.partId = 'fuel_injector';
      inj.node.add(nz); inj.skins.push(nz);
    }

    // -- combustion chamber ------------------------------------------------
    var comb = mk('combustion_chamber', 'hot');
    comb.shell(new THREE.CylinderGeometry(1.06, 1.0, 1.55, 30, 1, true), [1.9, 0, 0], [0, 0, SPIN_X], { angle: 1, glow: 0.09 });
    comb.shell(new THREE.CylinderGeometry(0.78, 0.74, 1.4, 24, 1, true), [1.9, 0, 0], [0, 0, SPIN_X], { angle: 1, opacity: 0.16 });
    var canGeo = new THREE.CylinderGeometry(0.17, 0.15, 1.3, 10, 1, true);
    for (var c = 0; c < 8; c++) {
      var ac = (c / 8) * TAU;
      var can = new THREE.Mesh(canGeo, skin(TINT.hot, 0.24));
      can.position.set(1.9, Math.cos(ac) * 0.9, Math.sin(ac) * 0.9);
      can.rotation.z = SPIN_X;
      can.userData.partId = 'combustion_chamber';
      comb.node.add(can); comb.skins.push(can);
    }
    comb.ring(1.06, 1.15, 0.7);
    comb.ring(1.06, 2.65, 0.7);
    comb.bolts(2.66, 1.02, 18);

    // -- high-pressure turbine --------------------------------------------
    var hpt = mk('hp_turbine', 'hot');
    hpt.shell(new THREE.CylinderGeometry(0.98, 1.02, 0.8, 30, 1, true), [2.9, 0, 0], [0, 0, SPIN_X], { angle: 1, glow: 0.08 });
    hpt.bladeRow(2.72, 0.9, 0.46, 30, 0.05, rad(-34));
    hpt.bladeRow(3.06, 0.92, 0.46, 30, 0.05, rad(-30));
    hpt.ring(0.98, 3.3, 0.5);

    // -- low-pressure turbine ---------------------------------------------
    var lpt = mk('lp_turbine', 'hot');
    lpt.shell(new THREE.CylinderGeometry(1.04, 1.1, 0.85, 30, 1, true), [3.75, 0, 0], [0, 0, SPIN_X], { angle: 1, glow: 0.08 });
    lpt.bladeRow(3.56, 0.98, 0.48, 32, 0.05, rad(-28));
    lpt.bladeRow(3.94, 1.0, 0.48, 32, 0.05, rad(-24));
    lpt.bolts(4.18, 1.06, 18);

    // -- exhaust nozzle ----------------------------------------------------
    var noz = mk('exhaust_nozzle', 'hot');
    noz.shell(new THREE.CylinderGeometry(1.06, 0.6, 1.3, 30, 1, true), [4.85, 0, 0], [0, 0, SPIN_X], { angle: 1, glow: 0.1 });
    noz.shell(new THREE.ConeGeometry(0.42, 1.0, 18), [4.7, 0, 0], [0, 0, SPIN_X], { angle: 8, opacity: 0.14 });
    noz.ring(0.6, 5.5, 0.8);

    // -- shaft and bearings ------------------------------------------------
    var shaft = mk('bearings', 'drive');
    shaft.shell(new THREE.CylinderGeometry(0.17, 0.17, 8.4, 16), [0.6, 0, 0], [0, 0, SPIN_X], { angle: 8, opacity: 0.2 });
    [-2.6, -0.3, 2.1, 4.0].forEach(function (bx) {
      shaft.shell(new THREE.CylinderGeometry(0.3, 0.3, 0.26, 18), [bx, 0, 0], [0, 0, SPIN_X], { angle: 8, opacity: 0.3 });
    });

    // -- gearbox -----------------------------------------------------------
    var gb = mk('gearbox', 'drive');
    gb.shell(new THREE.BoxGeometry(1.05, 1.1, 1.0), [-2.5, -0.62, 0], null, { glow: 0.06 });
    gb.shell(new THREE.CylinderGeometry(0.34, 0.34, 0.9, 16), [-2.5, -0.35, 0], [0, 0, 0], { angle: 8, opacity: 0.16 });

    // -- auxiliary pods ----------------------------------------------------
    var lube = mk('lubrication_system', 'aux');
    lube.shell(new THREE.BoxGeometry(0.85, 0.42, 0.55), [-0.7, -1.12, 0.62], [0, 0, 0], { glow: 0.05 });
    lube.shell(new THREE.CylinderGeometry(0.06, 0.06, 1.2, 8), [-0.1, -1.12, 0.62], [0, 0, SPIN_X], { angle: 20, opacity: 0.2 });

    var fuel = mk('fuel_system', 'aux');
    fuel.shell(new THREE.BoxGeometry(0.9, 0.4, 0.55), [-0.2, 1.16, 0.6], [0, 0, 0], { glow: 0.05 });
    fuel.shell(new THREE.CylinderGeometry(0.055, 0.055, 1.5, 8), [0.6, 1.16, 0.6], [0, 0, SPIN_X], { angle: 20, opacity: 0.2 });

    var acc = mk('accessory_drive', 'aux');
    acc.shell(new THREE.CylinderGeometry(0.24, 0.24, 1.0, 14), [1.4, -1.1, 0.55], [rad(18), 0, 0], { angle: 8, glow: 0.05 });
    acc.shell(new THREE.BoxGeometry(0.5, 0.36, 0.4), [1.4, -1.55, 0.55]);

    var cool = mk('cooling_system', 'aux');
    cool.shell(new THREE.BoxGeometry(0.7, 0.38, 0.5), [2.4, 1.22, 0.55], [0, 0, 0], { glow: 0.05 });
    cool.shell(new THREE.CylinderGeometry(0.05, 0.05, 1.1, 8), [2.9, 1.22, 0.55], [0, 0, SPIN_X], { angle: 20, opacity: 0.2 });

    return { root: root, parts: parts };
  }

  /** Holographic platform: concentric ellipses and radial ticks under the engine. */
  function buildPlatform() {
    var g = new THREE.Group();
    var y = -2.5;

    [2.6, 4.0, 5.4].forEach(function (radius, i) {
      var pts = [];
      for (var k = 0; k <= 80; k++) {
        var a = (k / 80) * TAU;
        pts.push(new THREE.Vector3(Math.cos(a) * radius * 1.35, y, Math.sin(a) * radius));
      }
      var ring = new THREE.LineLoop(
        new THREE.BufferGeometry().setFromPoints(pts),
        wire(COLOR.grid, 0.5 - i * 0.12)
      );
      g.add(ring);
    });

    for (var t = 0; t < 36; t++) {
      var a2 = (t / 36) * TAU;
      var inner = 5.1, outer = t % 3 === 0 ? 5.7 : 5.4;
      var seg = new THREE.Line(
        new THREE.BufferGeometry().setFromPoints([
          new THREE.Vector3(Math.cos(a2) * inner * 1.35, y, Math.sin(a2) * inner),
          new THREE.Vector3(Math.cos(a2) * outer * 1.35, y, Math.sin(a2) * outer)
        ]),
        wire(COLOR.grid, 0.4)
      );
      g.add(seg);
    }
    return g;
  }

  // ------------------------------------------------------------ viewer

  function UAVEngine3D(options) {
    this.opts = Object.assign({
      mode: 'mini',
      autoRotate: true,
      rotateSpeed: 0.0042,
      showLabels: null,
      showPlatform: null,
      onSelect: null
    }, options || {});

    this.container = this.opts.container;
    if (!this.container) throw new Error('UAVEngine3D needs a container element.');
    if (this.opts.showLabels === null) this.opts.showLabels = this.opts.mode === 'full';
    if (this.opts.showPlatform === null) this.opts.showPlatform = this.opts.mode === 'full';

    this.parts = window.UAV_ENGINE_PARTS || [];
    this.status = {};
    this.selected = null;
    this.spin = true;
    this.exploded = false;
    this._explodeAmount = 0;
    this.yaw = rad(-28);
    this.pitch = rad(10);
    this.zoom = this.opts.mode === 'full' ? 15.5 : 14.5;
    this._labels = {};
    this._running = false;

    this._init();
  }

  UAVEngine3D.prototype._init = function () {
    var self = this;
    var el = this.container;
    el.classList.add('uav3d', this.opts.mode === 'full' ? 'uav3d--full' : 'uav3d--mini');

    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(36, 1, 0.1, 200);
    this.camera.position.set(0, 0, this.zoom);

    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.setClearColor(0x000000, 0);
    el.appendChild(this.renderer.domElement);

    var built = buildEngine();
    this.engine = built.root;
    this.engine.position.x = -0.6;          // centre the long body in frame
    this.partNodes = built.parts;
    this._home = {};
    var self2 = this;
    Object.keys(this.partNodes).forEach(function (id) {
      var n = self2.partNodes[id];
      self2._home[id] = n.position.clone();
    });

    this.pivot = new THREE.Group();
    this.pivot.add(this.engine);
    if (this.opts.showPlatform) this.pivot.add(buildPlatform());
    this.scene.add(this.pivot);

    this.overlay = document.createElement('div');
    this.overlay.className = 'uav3d__labels';
    this.svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    this.svg.setAttribute('class', 'uav3d__leaders');
    this.overlay.appendChild(this.svg);
    el.appendChild(this.overlay);

    if (this.opts.showLabels) this._buildLabels();

    this.raycaster = new THREE.Raycaster();
    this.pointer = new THREE.Vector2();
    this._bindPointer();

    this._resize();
    this._ro = new ResizeObserver(function () { self._resize(); });
    this._ro.observe(el);

    this.start();
  };

  UAVEngine3D.prototype._buildLabels = function () {
    var self = this;
    this.parts.forEach(function (part) {
      var node = document.createElement('button');
      node.type = 'button';
      node.className = 'uav3d__label';
      node.dataset.part = part.id;
      node.innerHTML = '<span class="uav3d__dot"></span><span>' + part.name + '</span>';
      node.addEventListener('click', function (e) { e.stopPropagation(); self.select(part.id); });
      self.overlay.appendChild(node);

      var line = document.createElementNS('http://www.w3.org/2000/svg', 'polyline');
      line.setAttribute('class', 'uav3d__leader');
      self.svg.appendChild(line);

      var tick = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
      tick.setAttribute('class', 'uav3d__tick');
      tick.setAttribute('r', '2.5');
      self.svg.appendChild(tick);

      self._labels[part.id] = { el: node, line: line, tick: tick, part: part };
    });
  };

  UAVEngine3D.prototype._bindPointer = function () {
    var self = this;
    var dom = this.renderer.domElement;
    var dragging = false, moved = 0, lastX = 0, lastY = 0;
    var pinch = 0;

    dom.style.touchAction = 'none';

    dom.addEventListener('pointerdown', function (e) {
      if (self.opts.mode === 'mini') return;
      dragging = true; moved = 0;
      lastX = e.clientX; lastY = e.clientY;
      dom.setPointerCapture(e.pointerId);
      self.spin = false;
      if (self.onSpinChange) self.onSpinChange(false);
    });

    dom.addEventListener('pointermove', function (e) {
      if (!dragging) return;
      var dx = e.clientX - lastX, dy = e.clientY - lastY;
      moved += Math.abs(dx) + Math.abs(dy);
      lastX = e.clientX; lastY = e.clientY;
      self.yaw += dx * 0.006;
      self.pitch = Math.max(rad(-75), Math.min(rad(75), self.pitch + dy * 0.005));
    });

    function release(e) {
      if (!dragging) return;
      dragging = false;
      try { dom.releasePointerCapture(e.pointerId); } catch (err) {}
      if (moved < 6) self._pick(e);
    }
    dom.addEventListener('pointerup', release);
    dom.addEventListener('pointercancel', release);

    dom.addEventListener('wheel', function (e) {
      if (self.opts.mode === 'mini') return;
      e.preventDefault();
      self.zoom = Math.max(7, Math.min(28, self.zoom + e.deltaY * 0.012));
    }, { passive: false });

    dom.addEventListener('touchmove', function (e) {
      if (self.opts.mode === 'mini' || e.touches.length !== 2) return;
      e.preventDefault();
      var dx = e.touches[0].clientX - e.touches[1].clientX;
      var dy = e.touches[0].clientY - e.touches[1].clientY;
      var d = Math.sqrt(dx * dx + dy * dy);
      if (pinch) self.zoom = Math.max(7, Math.min(28, self.zoom + (pinch - d) * 0.03));
      pinch = d;
    }, { passive: false });

    dom.addEventListener('touchend', function () { pinch = 0; });
  };

  UAVEngine3D.prototype._pick = function (e) {
    var rect = this.renderer.domElement.getBoundingClientRect();
    this.pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    this.pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
    this.raycaster.setFromCamera(this.pointer, this.camera);
    var hits = this.raycaster.intersectObjects(this.engine.children, true);
    for (var i = 0; i < hits.length; i++) {
      var o = hits[i].object;
      while (o && !o.userData.partId) o = o.parent;
      if (o && o.userData.partId) { this.select(o.userData.partId); return; }
    }
    this.select(null);
  };

  UAVEngine3D.prototype.select = function (partId) {
    this.selected = partId;
    var self = this;
    Object.keys(this._labels).forEach(function (id) {
      self._labels[id].el.classList.toggle('is-active', id === partId);
    });
    this._applyMaterials();
    if (this.opts.onSelect) {
      var part = this.parts.filter(function (p) { return p.id === partId; })[0] || null;
      this.opts.onSelect(part, this.status[partId] || 'ok');
    }
  };

  UAVEngine3D.prototype.setPartStatus = function (partId, status) {
    this.status[partId] = status;
    this._applyMaterials();
    var lbl = this._labels[partId];
    if (lbl) {
      lbl.el.classList.remove('is-ok', 'is-watch', 'is-alert');
      lbl.el.classList.add('is-' + status);
    }
  };

  UAVEngine3D.prototype._applyMaterials = function () {
    var self = this;
    Object.keys(this.partNodes).forEach(function (id) {
      var node = self.partNodes[id];
      var status = self.status[id] || 'ok';
      var tint = node.userData.tint || COLOR.ok;
      var color = status === 'ok' ? tint : COLOR[status];
      var active = self.selected === id;
      node.traverse(function (child) {
        if (!child.material || !child.material.color) return;
        child.material.color.setHex(active ? 0xffffff : color);
        if (child.isLine || child.isLineSegments || child.isLineLoop) {
          child.material.opacity = active ? 1 : (status === 'ok' ? 0.78 : 0.95);
        }
      });
    });
  };

  UAVEngine3D.prototype.toggleExploded = function () {
    this.exploded = !this.exploded;
    return this.exploded;
  };

  UAVEngine3D.prototype._updateExplode = function () {
    var target = this.exploded ? 1 : 0;
    if (Math.abs(this._explodeAmount - target) < 0.002) {
      this._explodeAmount = target;
      return;
    }
    this._explodeAmount += (target - this._explodeAmount) * 0.1;
    var k = this._explodeAmount;
    var self = this;
    this.parts.forEach(function (p) {
      var node = self.partNodes[p.id];
      var home = self._home[p.id];
      if (!node || !home || !p.explode) return;
      node.position.set(
        home.x + p.explode[0] * k,
        home.y + p.explode[1] * k,
        home.z + p.explode[2] * k
      );
    });
  };

  UAVEngine3D.prototype._resize = function () {
    var w = this.container.clientWidth || 1;
    var h = this.container.clientHeight || 1;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.svg.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
    this.svg.setAttribute('width', w);
    this.svg.setAttribute('height', h);
    // pull the camera back on narrow screens so the engine still fits
    this._fit = w < 560 ? 1.35 : 1;
  };

  UAVEngine3D.prototype._project = function (v, w, h) {
    var p = v.clone().project(this.camera);
    return { x: (p.x * 0.5 + 0.5) * w, y: (-p.y * 0.5 + 0.5) * h, behind: p.z > 1 };
  };

  UAVEngine3D.prototype._updateLabels = function () {
    if (!this.opts.showLabels) return;
    var w = this.container.clientWidth, h = this.container.clientHeight;
    var self = this;
    var a3 = new THREE.Vector3(), b3 = new THREE.Vector3();

    Object.keys(this._labels).forEach(function (id) {
      var L = self._labels[id];
      var ex = self._explodeAmount;
      var off = L.part.explode || [0, 0, 0];
      a3.set(
        L.part.anchor[0] + off[0] * ex - 0.6,
        L.part.anchor[1] + off[1] * ex,
        L.part.anchor[2] + off[2] * ex
      );
      b3.set(L.part.label[0] - 0.6, L.part.label[1], L.part.label[2]);
      self.pivot.localToWorld(a3);
      self.pivot.localToWorld(b3);

      var a = self._project(a3, w, h);
      var b = self._project(b3, w, h);

      b.x = Math.max(80, Math.min(w - 80, b.x));
      b.y = Math.max(22, Math.min(h - 22, b.y));

      // elbowed leader line, like the reference render
      var midY = b.y;
      var elbowX = a.x + (b.x - a.x) * 0.45;
      L.line.setAttribute('points',
        a.x + ',' + a.y + ' ' + elbowX + ',' + a.y + ' ' + elbowX + ',' + midY + ' ' + b.x + ',' + midY);

      L.tick.setAttribute('cx', a.x);
      L.tick.setAttribute('cy', a.y);

      L.el.style.transform = 'translate(-50%, -50%) translate(' + b.x + 'px,' + b.y + 'px)';
      L.el.style.opacity = a.behind ? 0.3 : 1;
      L.line.style.opacity = a.behind ? 0.12 : 0.45;
      L.tick.style.opacity = a.behind ? 0.2 : 0.9;
    });
  };

  UAVEngine3D.prototype._frame = function () {
    if (!this._running) return;
    if (this.spin && this.opts.autoRotate) this.yaw += this.opts.rotateSpeed;

    this.pivot.rotation.y = this.yaw;
    this.pivot.rotation.x = this.pitch;

    // the propeller turns whether or not the view is spinning
    if (this.partNodes.propeller_blade) this.partNodes.propeller_blade.rotation.x += 0.055;

    this._updateExplode();

    var targetZ = this.zoom * (this._fit || 1);
    this.camera.position.z += (targetZ - this.camera.position.z) * 0.12;

    this.renderer.render(this.scene, this.camera);
    this._updateLabels();
    this._raf = requestAnimationFrame(this._frame.bind(this));
  };

  UAVEngine3D.prototype.start = function () {
    if (this._running) return;
    this._running = true;
    this._frame();
  };

  UAVEngine3D.prototype.stop = function () {
    this._running = false;
    if (this._raf) cancelAnimationFrame(this._raf);
  };

  UAVEngine3D.prototype.resetView = function () {
    this.yaw = rad(-28);
    this.pitch = rad(10);
    this.zoom = this.opts.mode === 'full' ? 15.5 : 14.5;
    this.spin = true;
    this.exploded = false;
    this.select(null);
  };

  UAVEngine3D.prototype.toggleSpin = function () {
    this.spin = !this.spin;
    return this.spin;
  };

  UAVEngine3D.prototype.snapshot = function (filename) {
    var url = this.renderer.domElement.toDataURL('image/png');
    var a = document.createElement('a');
    a.href = url;
    a.download = filename || 'uav-engine.png';
    a.click();
  };

  UAVEngine3D.prototype.dispose = function () {
    this.stop();
    if (this._ro) this._ro.disconnect();
    this.renderer.dispose();
    this.container.innerHTML = '';
  };

  // ------------------------------------------------------------ expand

  UAVEngine3D.bindExpand = function (miniViewer) {
    var full = null, shell = null;

    function ensureShell() {
      if (shell) return shell;
      shell = document.createElement('div');
      shell.className = 'uav3d-modal';
      shell.setAttribute('role', 'dialog');
      shell.setAttribute('aria-modal', 'true');
      shell.setAttribute('aria-label', 'Engine inspector');
      shell.innerHTML =
        '<div class="uav3d-modal__panel">' +
          '<header class="uav3d-modal__bar">' +
            '<h2>Engine inspector</h2>' +
            '<button type="button" class="uav3d-x" data-act="close" aria-label="Close inspector">&times;</button>' +
          '</header>' +
          '<div class="uav3d-modal__stage"></div>' +
          '<aside class="uav3d-modal__detail" hidden><h3></h3><p></p></aside>' +
          '<footer class="uav3d-hud">' +
            '<button type="button" class="uav3d-hud__btn" data-act="explode">' +
              '<span class="uav3d-hud__icon">|||</span>Exploded view</button>' +
            '<div class="uav3d-hud__center">' +
              '<button type="button" class="uav3d-dial" data-act="spin" aria-label="Pause rotation">360&deg;</button>' +
              '<p>Drag to rotate &middot; Scroll to zoom &middot; Click a component</p>' +
            '</div>' +
            '<button type="button" class="uav3d-hud__btn" data-act="snap">' +
              '<span class="uav3d-hud__icon">&#9633;</span>Capture</button>' +
          '</footer>' +
        '</div>';
      document.body.appendChild(shell);

      var stage = shell.querySelector('.uav3d-modal__stage');
      var detail = shell.querySelector('.uav3d-modal__detail');
      var dial = shell.querySelector('.uav3d-dial');

      shell.addEventListener('click', function (e) {
        var btn = e.target.closest ? e.target.closest('[data-act]') : null;
        var act = btn && btn.dataset.act;
        if (e.target === shell || act === 'close') return close();
        if (act === 'explode') {
          btn.classList.toggle('is-on', full.toggleExploded());
        }
        if (act === 'spin') {
          var on = full.toggleSpin();
          dial.classList.toggle('is-paused', !on);
          dial.setAttribute('aria-label', on ? 'Pause rotation' : 'Resume rotation');
        }
        if (act === 'snap') full.snapshot();
      });

      document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape' && shell.classList.contains('is-open')) close();
      });

      full = new UAVEngine3D({
        container: stage,
        mode: 'full',
        showLabels: true,
        showPlatform: true,
        onSelect: function (part) {
          if (!part) { detail.hidden = true; return; }
          detail.hidden = false;
          detail.querySelector('h3').textContent = part.name;
          detail.querySelector('p').textContent = part.info;
        }
      });

      full.onSpinChange = function (on) { dial.classList.toggle('is-paused', !on); };

      return shell;
    }

    function open() {
      ensureShell();
      Object.keys(miniViewer.status).forEach(function (id) {
        full.setPartStatus(id, miniViewer.status[id]);
      });
      shell.classList.add('is-open');
      document.body.classList.add('uav3d-locked');
      full.start();
      full._resize();
    }

    function close() {
      if (!shell) return;
      shell.classList.remove('is-open');
      document.body.classList.remove('uav3d-locked');
      full.stop();
    }

    miniViewer.container.addEventListener('click', open);
    miniViewer.container.setAttribute('tabindex', '0');
    miniViewer.container.setAttribute('role', 'button');
    miniViewer.container.setAttribute('aria-label', 'Open the engine inspector');
    miniViewer.container.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); }
    });

    return { open: open, close: close, get viewer() { return full; } };
  };

  global.UAVEngine3D = UAVEngine3D;
})(window);
