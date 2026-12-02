/**
 * ConceptSpace3DCanvas — Moteur 3D WebGL (36 812+ versets UMAP à 60 FPS) + HUD Canvas 2D & repli Canvas 2D.
 * Orbite tactile/souris, inertie, shader sphérique ombré, décodage binaire UMAP et surbrillance sémantique.
 */
(function () {
  function hexToRgb(hex) {
    const clean = String(hex || "#3b82f6").replace("#", "");
    const full = clean.length === 3 ? clean.replace(/(.)/g, "$1$1") : clean.padEnd(6, "0");
    const n = parseInt(full, 16);
    if (Number.isNaN(n)) return [59, 130, 246];
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }

  function shadeColor(rgb, factor) {
    const r = Math.max(0, Math.min(255, Math.round(rgb[0] * factor)));
    const g = Math.max(0, Math.min(255, Math.round(rgb[1] * factor)));
    const b = Math.max(0, Math.min(255, Math.round(rgb[2] * factor)));
    return `rgb(${r},${g},${b})`;
  }

  const _CLUSTER_COLORS = [
    "#2563eb", "#7c3aed", "#db2777", "#dc2626",
    "#ea580c", "#d97706", "#16a34a", "#0d9488",
    "#0284c7", "#4f46e5", "#9333ea", "#be123c",
    "#059669", "#65a30d", "#0891b2", "#b45309",
    "#3b82f6", "#8b5cf6", "#ec4899", "#ef4444",
    "#f97316", "#f59e0b", "#22c55e", "#14b8a6",
  ];

  const VS_POINTS = `
    attribute vec3 aPos;
    attribute vec3 aPosPure;
    attribute vec3 aColor;
    attribute float aSize;
    attribute float aFlag;
    uniform float uCosY, uSinY, uCosP, uSinP;
    uniform float uScaleBase, uZoomSqrt, uHalfW, uHalfH, uPanX, uPanY, uDpr, uCamDist, uAlpha;
    varying vec3 vColor;
    varying float vFlag;
    void main() {
      vec3 pos = mix(aPos, aPosPure, uAlpha);
      float x1 = pos.x * uCosY - pos.z * uSinY;
      float z1 = pos.x * uSinY + pos.z * uCosY;
      float y2 = pos.y * uCosP - z1 * uSinP;
      float z2 = pos.y * uSinP + z1 * uCosP;
      float depth = max(0.35, uCamDist - z2);
      float pScale = (uCamDist / depth) * uScaleBase;
      float sx = uHalfW + uPanX + x1 * pScale;
      float sy = uHalfH + uPanY - y2 * pScale;
      float ndcX = (sx / uHalfW) - 1.0;
      float ndcY = 1.0 - (sy / uHalfH);
      float ndcZ = clamp((depth - 0.35) / 6.5, 0.0, 0.995);
      gl_Position = vec4(ndcX, ndcY, ndcZ, 1.0);
      float radPx = clamp(aSize * (uCamDist / depth) * uZoomSqrt, 1.6, 15.0);
      gl_PointSize = radPx * 2.0 * uDpr;
      vColor = aColor;
      vFlag = aFlag;
    }
  `;

  const FS_POINTS = `
    precision mediump float;
    varying vec3 vColor;
    varying float vFlag;
    void main() {
      vec2 p = gl_PointCoord * 2.0 - 1.0;
      float r2 = dot(p, p);
      if (r2 > 1.0) discard;
      float nz = sqrt(max(0.0, 1.0 - r2));
      vec3 nrm = normalize(vec3(p.x, -p.y, nz));
      float diff = clamp(dot(nrm, normalize(vec3(-0.36, 0.45, 0.81))), 0.0, 1.0);
      float spec = pow(clamp(dot(nrm, normalize(vec3(-0.25, 0.35, 0.90))), 0.0, 1.0), 18.0) * 0.32;
      vec3 col = vColor * (0.45 + 0.72 * diff) + vec3(spec);
      if (vFlag > 1.5 && r2 > 0.62) {
        col = vec3(0.96, 0.65, 0.08);
      } else if (vFlag > 0.5 && vFlag < 1.5 && r2 > 0.72) {
        col = vec3(0.22, 0.74, 0.97);
      }
      gl_FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
    }
  `;

  const VS_LINES = `
    attribute vec3 aPos;
    attribute vec3 aPosPure;
    uniform float uCosY, uSinY, uCosP, uSinP;
    uniform float uScaleBase, uHalfW, uHalfH, uPanX, uPanY, uCamDist, uAlpha;
    void main() {
      vec3 pos = mix(aPos, aPosPure, uAlpha);
      float x1 = pos.x * uCosY - pos.z * uSinY;
      float z1 = pos.x * uSinY + pos.z * uCosY;
      float y2 = pos.y * uCosP - z1 * uSinP;
      float z2 = pos.y * uSinP + z1 * uCosP;
      float depth = max(0.35, uCamDist - z2);
      float pScale = (uCamDist / depth) * uScaleBase;
      float sx = uHalfW + uPanX + x1 * pScale;
      float sy = uHalfH + uPanY - y2 * pScale;
      float ndcX = (sx / uHalfW) - 1.0;
      float ndcY = 1.0 - (sy / uHalfH);
      float ndcZ = clamp((depth - 0.35) / 6.5 + 0.002, 0.0, 0.998);
      gl_Position = vec4(ndcX, ndcY, ndcZ, 1.0);
    }
  `;

  const FS_LINES = `
    precision mediump float;
    uniform vec4 uLineColor;
    void main() {
      gl_FragColor = uLineColor;
    }
  `;

  function compileShader(gl, type, src) {
    const sh = gl.createShader(type);
    gl.shaderSource(sh, src);
    gl.compileShader(sh);
    if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
      gl.deleteShader(sh);
      return null;
    }
    return sh;
  }

  function createProgram(gl, vsSrc, fsSrc) {
    const vs = compileShader(gl, gl.VERTEX_SHADER, vsSrc);
    const fs = compileShader(gl, gl.FRAGMENT_SHADER, fsSrc);
    if (!vs || !fs) return null;
    const prog = gl.createProgram();
    gl.attachShader(prog, vs);
    gl.attachShader(prog, fs);
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
      gl.deleteProgram(prog);
      return null;
    }
    return prog;
  }

  class ConceptSpace3DCanvas {
    constructor(canvas, tooltipEl, callbacks = {}) {
      this.canvas = canvas;
      this.tooltip = tooltipEl;
      this.cb = callbacks;

      this.gl = null;
      this.ctx = null;
      this.hudCanvas = null;
      this.hudCtx = null;

      try {
        this.gl = canvas.getContext("webgl2", { antialias: true, alpha: false })
          || canvas.getContext("webgl", { antialias: true, alpha: false })
          || canvas.getContext("experimental-webgl", { antialias: true, alpha: false });
      } catch (_e) {
        this.gl = null;
      }

      if (this.gl) {
        this._initWebGL();
        this._initHudCanvas();
      } else {
        this.ctx = canvas.getContext("2d");
      }

      this.uiLang = "fr";
      this.colorBy = "domain"; // "domain" | "tradition" | "cluster" | "testament" | "era" | "region"
      this.showEdges = true;
      this.searchQuery = "";
      this.autoRotate = false;
      this.decontextualizeAlpha = 0.0;

      // Mode entités (topics/chapters/books_personas/mixed)
      this.dataKind = "entities"; // "entities" | "verses_umap"
      this.points = [];
      this.edges = [];
      this.clusters = [];
      this.pointByKey = new Map();
      this.neighborsByKey = new Map();

      // Mode binaire UMAP (36 812 versets individuels)
      this.umapCount = 0;
      this.umapCoords = null;
      this.umapPureCoords = null;
      this.umapCtxLoad = null;
      this.umapEraIdx = null;
      this.umapRegionIdx = null;
      this.umapEras = [];
      this.umapRegions = [];
      this.umapIds = null;
      this.umapBook = null;
      this.umapChap = null;
      this.umapVerse = null;
      this.umapDom = null;
      this.umapClust = null;
      this.umapDomains = [];
      this.umapBooksPalette = {};
      this.umapSemanticHits = [];
      this.umapHitSet = new Set();

      this.selectedKey = null;
      this.hoveredKey = null;

      this.yaw = 0.58;
      this.pitch = 0.34;
      this.zoom = 1.05;
      this.panX = 0;
      this.panY = 0;
      this.velYaw = 0;
      this.velPitch = 0;

      this.flyAnim = null;
      this._rafId = 0;
      this._needsDraw = true;
      this._vboDirty = true;
      this._projected = [];

      this._resize();
      window.addEventListener("resize", () => {
        this._resize();
        this.requestDraw();
      });
      this._bindInteractions();
      this._loop();
    }

    isWebGLActive() {
      return Boolean(this.gl);
    }

    _initWebGL() {
      const gl = this.gl;
      this.ptProg = createProgram(gl, VS_POINTS, FS_POINTS);
      this.lineProg = createProgram(gl, VS_LINES, FS_LINES);
      if (!this.ptProg || !this.lineProg) {
        this.gl = null;
        this.ctx = this.canvas.getContext("2d");
        return;
      }
      this.bufPos = gl.createBuffer();
      this.bufPosPure = gl.createBuffer();
      this.bufCol = gl.createBuffer();
      this.bufSize = gl.createBuffer();
      this.bufFlag = gl.createBuffer();
      this.bufLinePos = gl.createBuffer();
      this.bufLinePosPure = gl.createBuffer();
      this.vertexCount = 0;
      this.lineVertexCount = 0;

      this.ptLocs = {
        aPos: gl.getAttribLocation(this.ptProg, "aPos"),
        aPosPure: gl.getAttribLocation(this.ptProg, "aPosPure"),
        aColor: gl.getAttribLocation(this.ptProg, "aColor"),
        aSize: gl.getAttribLocation(this.ptProg, "aSize"),
        aFlag: gl.getAttribLocation(this.ptProg, "aFlag"),
        uCosY: gl.getUniformLocation(this.ptProg, "uCosY"),
        uSinY: gl.getUniformLocation(this.ptProg, "uSinY"),
        uCosP: gl.getUniformLocation(this.ptProg, "uCosP"),
        uSinP: gl.getUniformLocation(this.ptProg, "uSinP"),
        uScaleBase: gl.getUniformLocation(this.ptProg, "uScaleBase"),
        uZoomSqrt: gl.getUniformLocation(this.ptProg, "uZoomSqrt"),
        uHalfW: gl.getUniformLocation(this.ptProg, "uHalfW"),
        uHalfH: gl.getUniformLocation(this.ptProg, "uHalfH"),
        uPanX: gl.getUniformLocation(this.ptProg, "uPanX"),
        uPanY: gl.getUniformLocation(this.ptProg, "uPanY"),
        uDpr: gl.getUniformLocation(this.ptProg, "uDpr"),
        uCamDist: gl.getUniformLocation(this.ptProg, "uCamDist"),
        uAlpha: gl.getUniformLocation(this.ptProg, "uAlpha"),
      };
      this.lineLocs = {
        aPos: gl.getAttribLocation(this.lineProg, "aPos"),
        aPosPure: gl.getAttribLocation(this.lineProg, "aPosPure"),
        uCosY: gl.getUniformLocation(this.lineProg, "uCosY"),
        uSinY: gl.getUniformLocation(this.lineProg, "uSinY"),
        uCosP: gl.getUniformLocation(this.lineProg, "uCosP"),
        uSinP: gl.getUniformLocation(this.lineProg, "uSinP"),
        uScaleBase: gl.getUniformLocation(this.lineProg, "uScaleBase"),
        uHalfW: gl.getUniformLocation(this.lineProg, "uHalfW"),
        uHalfH: gl.getUniformLocation(this.lineProg, "uHalfH"),
        uPanX: gl.getUniformLocation(this.lineProg, "uPanX"),
        uPanY: gl.getUniformLocation(this.lineProg, "uPanY"),
        uCamDist: gl.getUniformLocation(this.lineProg, "uCamDist"),
        uAlpha: gl.getUniformLocation(this.lineProg, "uAlpha"),
        uLineColor: gl.getUniformLocation(this.lineProg, "uLineColor"),
      };
    }

    _initHudCanvas() {
      const parent = this.canvas.parentElement;
      if (!parent) return;
      if (getComputedStyle(parent).position === "static") {
        parent.style.position = "relative";
      }
      const hud = document.createElement("canvas");
      hud.className = "space3d-hud-canvas";
      hud.style.position = "absolute";
      hud.style.pointerEvents = "none";
      hud.style.zIndex = "2";
      parent.appendChild(hud);
      this.hudCanvas = hud;
      this.hudCtx = hud.getContext("2d");
    }

    _key(etype, eid) {
      return `${etype}:${eid}`;
    }

    _label(pt) {
      if (!pt) return "";
      return pt[`label_${this.uiLang}`] || pt.label_fr || pt.label_en || pt.id || "";
    }

    _entityColor(pt) {
      if (this.colorBy === "era") return pt.era_color || pt.color_hex || "#64748b";
      if (this.colorBy === "region") return pt.region_color || pt.color_hex || "#64748b";
      if (this.colorBy === "tradition") return pt.tradition_color || pt.color_hex || "#64748b";
      if (this.colorBy === "cluster") return pt.cluster_color || pt.color_hex || "#2563eb";
      if (this.colorBy === "testament") {
        const bid = Number(pt.book_id || 0);
        if (bid >= 1 && bid <= 39) return "#2563eb";
        if (bid >= 40 && bid <= 66) return "#dc2626";
        if (bid >= 101 && bid <= 112) return "#d97706";
        if (bid >= 200) return "#0d9488";
        return "#64748b";
      }
      return pt.color_hex || "#2563eb";
    }

    _verseColorHex(i) {
      if (this.colorBy === "era" && this.umapEraIdx && this.umapEras.length) {
        const eObj = this.umapEras[this.umapEraIdx[i]];
        return (eObj && eObj.color_hex) || _CLUSTER_COLORS[this.umapEraIdx[i] % _CLUSTER_COLORS.length];
      }
      if (this.colorBy === "region" && this.umapRegionIdx && this.umapRegions.length) {
        const rObj = this.umapRegions[this.umapRegionIdx[i]];
        return (rObj && rObj.color_hex) || _CLUSTER_COLORS[this.umapRegionIdx[i] % _CLUSTER_COLORS.length];
      }
      if (this.colorBy === "cluster") {
        return _CLUSTER_COLORS[this.umapClust[i] % _CLUSTER_COLORS.length];
      }
      if (this.colorBy === "tradition") {
        const bp = this.umapBooksPalette[String(this.umapBook[i])];
        return (bp && bp.color_hex) || "#64748b";
      }
      if (this.colorBy === "testament") {
        const bid = this.umapBook[i];
        if (bid >= 1 && bid <= 39) return "#2563eb";
        if (bid >= 40 && bid <= 66) return "#dc2626";
        if (bid >= 101 && bid <= 112) return "#d97706";
        return "#0d9488";
      }
      const dObj = this.umapDomains[this.umapDom[i]];
      return (dObj && dObj.color_hex) || _CLUSTER_COLORS[this.umapDom[i] % _CLUSTER_COLORS.length];
    }

    _interpEntityPos(pt) {
      const a = this.decontextualizeAlpha || 0;
      if (a <= 0 || pt.x_pure === undefined) return [pt.x, pt.y, pt.z];
      return [
        pt.x + (pt.x_pure - pt.x) * a,
        pt.y + (pt.y_pure - pt.y) * a,
        pt.z + (pt.z_pure - pt.z) * a,
      ];
    }

    _interpVersePos(i) {
      const a = this.decontextualizeAlpha || 0;
      const x0 = this.umapCoords[i * 3];
      const y0 = this.umapCoords[i * 3 + 1];
      const z0 = this.umapCoords[i * 3 + 2];
      if (a <= 0 || !this.umapPureCoords) return [x0, y0, z0];
      return [
        x0 + (this.umapPureCoords[i * 3] - x0) * a,
        y0 + (this.umapPureCoords[i * 3 + 1] - y0) * a,
        z0 + (this.umapPureCoords[i * 3 + 2] - z0) * a,
      ];
    }

    setDecontextualizeAlpha(alpha) {
      this.decontextualizeAlpha = Math.max(0, Math.min(1, Number(alpha) || 0));
      this.requestDraw();
    }

    setUiLang(lang) {
      this.uiLang = lang || "fr";
      this.requestDraw();
    }

    setColorBy(mode) {
      this.colorBy = mode || "domain";
      this._vboDirty = true;
      this.requestDraw();
    }

    setShowEdges(show) {
      this.showEdges = Boolean(show);
      this.requestDraw();
    }

    setSearchQuery(q) {
      this.searchQuery = String(q || "").trim().toLowerCase();
      this._vboDirty = true;
      this.requestDraw();
    }

    setAutoRotate(enabled) {
      this.autoRotate = Boolean(enabled);
      this.requestDraw();
    }

    setSelected(entityType, entityId) {
      this.selectedKey = entityType && entityId ? this._key(entityType, entityId) : null;
      this._vboDirty = true;
      this.requestDraw();
    }

    setData(spaceData) {
      this.dataKind = "entities";
      this.umapCount = 0;
      this.points = (spaceData && spaceData.points) || [];
      this.edges = (spaceData && spaceData.edges) || [];
      this.clusters = (spaceData && spaceData.clusters) || [];

      this.pointByKey = new Map();
      this.neighborsByKey = new Map();
      for (const p of this.points) {
        const k = this._key(p.entity_type, p.id);
        this.pointByKey.set(k, p);
        this.neighborsByKey.set(k, new Set());
      }
      for (const e of this.edges) {
        const ka = this._key(e.source_type, e.source_id);
        const kb = this._key(e.target_type, e.target_id);
        if (this.neighborsByKey.has(ka)) this.neighborsByKey.get(ka).add(kb);
        if (this.neighborsByKey.has(kb)) this.neighborsByKey.get(kb).add(ka);
      }

      if (spaceData && spaceData.query_seed) {
        const sk = this._key(spaceData.query_seed.entity_type, spaceData.query_seed.id);
        const spt = this.pointByKey.get(sk);
        if (spt) {
          this.selectedKey = sk;
          this.flyToPoint(spt);
        }
      }
      this._vboDirty = true;
      this.requestDraw();
    }

    setVerseUmapData(umapData) {
      this.dataKind = "verses_umap";
      this.points = [];
      this.edges = [];
      this.clusters = (umapData && umapData.clusters) || [];
      this.umapDomains = (umapData && umapData.domains) || [];
      this.umapBooksPalette = (umapData && umapData.books_palette) || {};
      this.umapSemanticHits = (umapData && umapData.semantic_hits) || [];
      this.umapHitSet = new Set(this.umapSemanticHits.map((h) => `verse:${h.verse_id}`));

      const b64 = (umapData && umapData.packed_b64) || "";
      if (!b64) {
        this.umapCount = 0;
        this._vboDirty = true;
        this.requestDraw();
        return;
      }

      const binStr = atob(b64);
      const n = Math.floor(binStr.length / 16);
      const rawBytes = new Uint8Array(n * 16);
      for (let i = 0; i < rawBytes.length; i++) {
        rawBytes[i] = binStr.charCodeAt(i);
      }
      const dv = new DataView(rawBytes.buffer);

      this.umapCount = n;
      this.umapCoords = new Float32Array(n * 3);
      this.umapPureCoords = null;
      this.umapCtxLoad = null;
      this.umapEraIdx = null;
      this.umapRegionIdx = null;
      this.umapIds = new Int32Array(n);
      this.umapBook = new Uint16Array(n);
      this.umapChap = new Uint8Array(n);
      this.umapVerse = new Uint8Array(n);
      this.umapDom = new Uint8Array(n);
      this.umapClust = new Uint8Array(n);

      for (let i = 0; i < n; i++) {
        const off = i * 16;
        this.umapIds[i] = dv.getUint32(off, true);
        this.umapCoords[i * 3] = dv.getInt16(off + 4, true) / 32767.0;
        this.umapCoords[i * 3 + 1] = dv.getInt16(off + 6, true) / 32767.0;
        this.umapCoords[i * 3 + 2] = dv.getInt16(off + 8, true) / 32767.0;
        this.umapBook[i] = dv.getUint16(off + 10, true);
        this.umapChap[i] = dv.getUint8(off + 12);
        this.umapVerse[i] = dv.getUint8(off + 13);
        this.umapDom[i] = dv.getUint8(off + 14);
        this.umapClust[i] = dv.getUint8(off + 15);
      }

      if (umapData.query_focus) {
        if (this.umapSemanticHits.length) {
          this.selectedKey = `verse:${this.umapSemanticHits[0].verse_id}`;
        }
        this.flyToPoint(umapData.query_focus);
      }
      this._vboDirty = true;
      this.requestDraw();
    }

    setVerseUmapPureData(pureData) {
      if (!pureData) return;
      this.umapEras = pureData.eras || [];
      this.umapRegions = pureData.regions || [];
      if (Array.isArray(pureData.semantic_hits) && pureData.semantic_hits.length && this.decontextualizeAlpha > 0.05) {
        this.umapSemanticHits = pureData.semantic_hits;
        this.umapHitSet = new Set(this.umapSemanticHits.map((h) => `verse:${h.verse_id}`));
        if (pureData.query_focus) {
          this.selectedKey = `verse:${this.umapSemanticHits[0].verse_id}`;
          this.flyToPoint(pureData.query_focus);
        }
      }
      const b64 = pureData.packed_pure_b64 || "";
      if (!b64 || !this.umapCount) return;

      const binStr = atob(b64);
      const n = Math.min(this.umapCount, Math.floor(binStr.length / 8));
      const rawBytes = new Uint8Array(n * 8);
      for (let i = 0; i < rawBytes.length; i++) {
        rawBytes[i] = binStr.charCodeAt(i);
      }
      const dv = new DataView(rawBytes.buffer);
      const pureCoords = new Float32Array(this.umapCount * 3);
      pureCoords.set(this.umapCoords);
      const ctxLoad = new Uint8Array(this.umapCount);
      const eraIdx = new Uint8Array(this.umapCount);
      const regionIdx = new Uint8Array(this.umapCount);

      for (let i = 0; i < n; i++) {
        const off = i * 8;
        pureCoords[i * 3] = dv.getInt16(off, true) / 32767.0;
        pureCoords[i * 3 + 1] = dv.getInt16(off + 2, true) / 32767.0;
        pureCoords[i * 3 + 2] = dv.getInt16(off + 4, true) / 32767.0;
        ctxLoad[i] = dv.getUint8(off + 6);
        const packedMeta = dv.getUint8(off + 7);
        eraIdx[i] = (packedMeta >> 4) & 0x0f;
        regionIdx[i] = packedMeta & 0x0f;
      }
      this.umapPureCoords = pureCoords;
      this.umapCtxLoad = ctxLoad;
      this.umapEraIdx = eraIdx;
      this.umapRegionIdx = regionIdx;
      this._vboDirty = true;
      this.requestDraw();
    }

    _resize() {
      const rect = this.canvas.getBoundingClientRect();
      this.dpr = Math.min(window.devicePixelRatio || 1, 2);
      this.width = Math.max(300, Math.floor(rect.width));
      this.height = Math.max(300, Math.floor(rect.height));
      this.canvas.width = Math.floor(this.width * this.dpr);
      this.canvas.height = Math.floor(this.height * this.dpr);
      if (this.hudCanvas) {
        this.hudCanvas.width = Math.floor(this.width * this.dpr);
        this.hudCanvas.height = Math.floor(this.height * this.dpr);
        this.hudCanvas.style.left = `${this.canvas.offsetLeft}px`;
        this.hudCanvas.style.top = `${this.canvas.offsetTop}px`;
        this.hudCanvas.style.width = `${this.width}px`;
        this.hudCanvas.style.height = `${this.height}px`;
      }
      this.requestDraw();
    }

    fitToScreen() {
      this.flyAnim = {
        t0: performance.now(),
        dur: 420,
        y0: this.yaw,
        p0: this.pitch,
        z0: this.zoom,
        px0: this.panX,
        py0: this.panY,
        y1: 0.58,
        p1: 0.34,
        z1: 1.05,
        px1: 0,
        py1: 0,
      };
      this.velYaw = 0;
      this.velPitch = 0;
      this.requestDraw();
    }

    zoomBy(factor) {
      this.zoom = Math.max(0.45, Math.min(6.0, this.zoom * factor));
      this.requestDraw();
    }

    flyToPoint(pt) {
      if (!pt) return;
      const [px, py, pz] = pt.x_pure !== undefined ? this._interpEntityPos(pt) : [pt.x, pt.y, pt.z];
      const lenXZ = Math.hypot(px, pz) || 1e-4;
      const targetYaw = Math.atan2(-px, pz);
      const targetPitch = Math.max(-1.25, Math.min(1.25, Math.atan2(py, lenXZ)));
      this.flyAnim = {
        t0: performance.now(),
        dur: 560,
        y0: this.yaw,
        p0: this.pitch,
        z0: this.zoom,
        px0: this.panX,
        py0: this.panY,
        y1: targetYaw,
        p1: targetPitch,
        z1: Math.max(this.zoom, this.dataKind === "verses_umap" ? 1.85 : 1.45),
        px1: 0,
        py1: 0,
      };
      this.velYaw = 0;
      this.velPitch = 0;
      this.requestDraw();
    }

    requestDraw() {
      this._needsDraw = true;
    }

    _loop() {
      const tick = (now) => {
        let active = this._needsDraw;
        if (this.flyAnim) {
          const t = Math.min(1, (now - this.flyAnim.t0) / this.flyAnim.dur);
          const ease = 1 - Math.pow(1 - t, 3);
          this.yaw = this.flyAnim.y0 + (this.flyAnim.y1 - this.flyAnim.y0) * ease;
          this.pitch = this.flyAnim.p0 + (this.flyAnim.p1 - this.flyAnim.p0) * ease;
          this.zoom = this.flyAnim.z0 + (this.flyAnim.z1 - this.flyAnim.z0) * ease;
          this.panX = this.flyAnim.px0 + (this.flyAnim.px1 - this.flyAnim.px0) * ease;
          this.panY = this.flyAnim.py0 + (this.flyAnim.py1 - this.flyAnim.py0) * ease;
          if (t >= 1) this.flyAnim = null;
          active = true;
        } else if (this.autoRotate) {
          this.yaw += 0.0042;
          active = true;
        } else if (Math.abs(this.velYaw) > 0.0002 || Math.abs(this.velPitch) > 0.0002) {
          this.yaw += this.velYaw;
          this.pitch = Math.max(-1.45, Math.min(1.45, this.pitch + this.velPitch));
          this.velYaw *= 0.91;
          this.velPitch *= 0.91;
          active = true;
        }
        if (active) {
          this._needsDraw = false;
          this._draw();
        }
        this._rafId = requestAnimationFrame(tick);
      };
      this._rafId = requestAnimationFrame(tick);
    }

    _project(x, y, z) {
      const cosY = Math.cos(this.yaw);
      const sinY = Math.sin(this.yaw);
      const cosP = Math.cos(this.pitch);
      const sinP = Math.sin(this.pitch);

      const x1 = x * cosY - z * sinY;
      const z1 = x * sinY + z * cosY;
      const y2 = y * cosP - z1 * sinP;
      const z2 = y * sinP + z1 * cosP;

      const camDist = 3.25;
      const depth = Math.max(0.35, camDist - z2);
      const scaleBase = Math.min(this.width, this.height) * 0.42 * this.zoom;
      const pScale = (camDist / depth) * scaleBase;
      const sx = this.width * 0.5 + this.panX + x1 * pScale;
      const sy = this.height * 0.5 + this.panY - y2 * pScale;
      return { sx, sy, depth, pScale, z2 };
    }

    _rebuildWebGLBuffers() {
      const gl = this.gl;
      if (!gl) return;
      this._vboDirty = false;
      const isDark = document.documentElement.getAttribute("data-theme") === "dark";
      const dimBase = isDark ? [0.14, 0.19, 0.30] : [0.76, 0.80, 0.86];

      if (this.dataKind === "verses_umap") {
        const n = this.umapCount;
        this.vertexCount = n;
        this.lineVertexCount = 0;
        if (!n) return;

        const cols = new Float32Array(n * 3);
        const sizes = new Float32Array(n);
        const flags = new Float32Array(n);
        const hasSearch = this.umapHitSet.size > 0;
        const activeSel = this.selectedKey || this.hoveredKey;

        for (let i = 0; i < n; i++) {
          const key = `verse:${this.umapIds[i]}`;
          const isSel = key === this.selectedKey;
          const isHov = key === this.hoveredKey;
          const isHit = hasSearch && this.umapHitSet.has(key);
          const hex = this._verseColorHex(i);
          const [r, g, b] = hexToRgb(hex);

          const dim = (hasSearch && !isHit && !isSel && !isHov) || (activeSel && !hasSearch && !isSel && !isHov && false);
          if (dim) {
            cols[i * 3] = (r / 255) * 0.25 + dimBase[0] * 0.75;
            cols[i * 3 + 1] = (g / 255) * 0.25 + dimBase[1] * 0.75;
            cols[i * 3 + 2] = (b / 255) * 0.25 + dimBase[2] * 0.75;
            sizes[i] = 1.9;
            flags[i] = 0.0;
          } else {
            cols[i * 3] = r / 255;
            cols[i * 3 + 1] = g / 255;
            cols[i * 3 + 2] = b / 255;
            sizes[i] = isSel ? 7.2 : isHov ? 6.4 : isHit ? 5.6 : (n > 8000 ? 2.45 : 3.2);
            flags[i] = isSel ? 2.0 : (isHov || isHit) ? 1.0 : 0.0;
          }
        }

        gl.bindBuffer(gl.ARRAY_BUFFER, this.bufPos);
        gl.bufferData(gl.ARRAY_BUFFER, this.umapCoords, gl.STATIC_DRAW);
        gl.bindBuffer(gl.ARRAY_BUFFER, this.bufPosPure);
        gl.bufferData(gl.ARRAY_BUFFER, this.umapPureCoords || this.umapCoords, gl.STATIC_DRAW);
        gl.bindBuffer(gl.ARRAY_BUFFER, this.bufCol);
        gl.bufferData(gl.ARRAY_BUFFER, cols, gl.STATIC_DRAW);
        gl.bindBuffer(gl.ARRAY_BUFFER, this.bufSize);
        gl.bufferData(gl.ARRAY_BUFFER, sizes, gl.STATIC_DRAW);
        gl.bindBuffer(gl.ARRAY_BUFFER, this.bufFlag);
        gl.bufferData(gl.ARRAY_BUFFER, flags, gl.STATIC_DRAW);
        return;
      }

      // Mode entités (topics / chapters / books_personas / mixed)
      const n = this.points.length;
      this.vertexCount = n;
      if (n) {
        const pos = new Float32Array(n * 3);
        const posPure = new Float32Array(n * 3);
        const cols = new Float32Array(n * 3);
        const sizes = new Float32Array(n);
        const flags = new Float32Array(n);
        const activeFocus = this.hoveredKey || this.selectedKey;
        const focusNbrs = activeFocus ? this.neighborsByKey.get(activeFocus) : null;
        const q = this.searchQuery;

        for (let i = 0; i < n; i++) {
          const pt = this.points[i];
          const key = this._key(pt.entity_type, pt.id);
          const lbl = this._label(pt);
          const matchesText = q && lbl.toLowerCase().includes(q);
          const simHit = q && pt.query_sim >= 0.72;
          const isSel = key === this.selectedKey;
          const isHov = key === this.hoveredKey;
          const isNbr = focusNbrs && focusNbrs.has(key);

          let dim = false;
          if (activeFocus && !isSel && !isHov && !isNbr) dim = true;
          if (q && !matchesText && !simHit && !isSel && !isHov) dim = true;

          pos[i * 3] = pt.x;
          pos[i * 3 + 1] = pt.y;
          pos[i * 3 + 2] = pt.z;
          posPure[i * 3] = pt.x_pure !== undefined ? pt.x_pure : pt.x;
          posPure[i * 3 + 1] = pt.y_pure !== undefined ? pt.y_pure : pt.y;
          posPure[i * 3 + 2] = pt.z_pure !== undefined ? pt.z_pure : pt.z;

          const [r, g, b] = hexToRgb(this._entityColor(pt));
          if (dim) {
            cols[i * 3] = (r / 255) * 0.28 + dimBase[0] * 0.72;
            cols[i * 3 + 1] = (g / 255) * 0.28 + dimBase[1] * 0.72;
            cols[i * 3 + 2] = (b / 255) * 0.28 + dimBase[2] * 0.72;
          } else {
            cols[i * 3] = r / 255;
            cols[i * 3 + 1] = g / 255;
            cols[i * 3 + 2] = b / 255;
          }
          const baseR =
            pt.entity_type === "book"
              ? 5.2 + Math.sqrt(Math.max(1, pt.weight)) * 0.12
              : pt.entity_type === "persona"
                ? 6.4
                : pt.entity_type === "chapter"
                  ? 3.1 + Math.sqrt(Math.max(1, pt.weight)) * 0.26
                  : 3.4 + Math.sqrt(Math.max(1, pt.weight)) * 0.16;
          sizes[i] = Math.min(12.5, dim ? baseR * 0.7 : baseR);
          flags[i] = isSel ? 2.0 : (isHov || matchesText || simHit) ? 1.0 : 0.0;
        }
        gl.bindBuffer(gl.ARRAY_BUFFER, this.bufPos);
        gl.bufferData(gl.ARRAY_BUFFER, pos, gl.STATIC_DRAW);
        gl.bindBuffer(gl.ARRAY_BUFFER, this.bufPosPure);
        gl.bufferData(gl.ARRAY_BUFFER, posPure, gl.STATIC_DRAW);
        gl.bindBuffer(gl.ARRAY_BUFFER, this.bufCol);
        gl.bufferData(gl.ARRAY_BUFFER, cols, gl.STATIC_DRAW);
        gl.bindBuffer(gl.ARRAY_BUFFER, this.bufSize);
        gl.bufferData(gl.ARRAY_BUFFER, sizes, gl.STATIC_DRAW);
        gl.bindBuffer(gl.ARRAY_BUFFER, this.bufFlag);
        gl.bufferData(gl.ARRAY_BUFFER, flags, gl.STATIC_DRAW);
      }

      // Lignes 3D des arêtes cosinus (brut + pur)
      const edgePos = [];
      const edgePosPure = [];
      for (const e of this.edges) {
        const pa = this.pointByKey.get(this._key(e.source_type, e.source_id));
        const pb = this.pointByKey.get(this._key(e.target_type, e.target_id));
        if (!pa || !pb) continue;
        edgePos.push(pa.x, pa.y, pa.z, pb.x, pb.y, pb.z);
        edgePosPure.push(
          pa.x_pure !== undefined ? pa.x_pure : pa.x,
          pa.y_pure !== undefined ? pa.y_pure : pa.y,
          pa.z_pure !== undefined ? pa.z_pure : pa.z,
          pb.x_pure !== undefined ? pb.x_pure : pb.x,
          pb.y_pure !== undefined ? pb.y_pure : pb.y,
          pb.z_pure !== undefined ? pb.z_pure : pb.z,
        );
      }
      this.lineVertexCount = edgePos.length / 3;
      if (this.lineVertexCount > 0) {
        gl.bindBuffer(gl.ARRAY_BUFFER, this.bufLinePos);
        gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(edgePos), gl.STATIC_DRAW);
        gl.bindBuffer(gl.ARRAY_BUFFER, this.bufLinePosPure);
        gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(edgePosPure), gl.STATIC_DRAW);
      }
    }

    _drawWebGL() {
      const gl = this.gl;
      if (!gl || !this.width || !this.height) return;
      if (this._vboDirty) this._rebuildWebGLBuffers();

      const isDark = document.documentElement.getAttribute("data-theme") === "dark";
      const cw = this.canvas.width;
      const ch = this.canvas.height;
      gl.viewport(0, 0, cw, ch);
      if (isDark) gl.clearColor(0.035, 0.055, 0.115, 1.0);
      else gl.clearColor(0.955, 0.968, 0.988, 1.0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.enable(gl.DEPTH_TEST);
      gl.depthFunc(gl.LEQUAL);

      const cosY = Math.cos(this.yaw);
      const sinY = Math.sin(this.yaw);
      const cosP = Math.cos(this.pitch);
      const sinP = Math.sin(this.pitch);
      const camDist = 3.25;
      const scaleBase = Math.min(this.width, this.height) * 0.42 * this.zoom;
      const zoomSqrt = Math.min(1.5, Math.sqrt(this.zoom));
      const halfW = this.width * 0.5;
      const halfH = this.height * 0.5;

      // Arêtes 3D (mode entités uniquement)
      if (this.dataKind === "entities" && this.showEdges && this.lineVertexCount > 0) {
        gl.enable(gl.BLEND);
        gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
        gl.useProgram(this.lineProg);
        const lL = this.lineLocs;
        gl.uniform1f(lL.uCosY, cosY);
        gl.uniform1f(lL.uSinY, sinY);
        gl.uniform1f(lL.uCosP, cosP);
        gl.uniform1f(lL.uSinP, sinP);
        gl.uniform1f(lL.uScaleBase, scaleBase);
        gl.uniform1f(lL.uHalfW, halfW);
        gl.uniform1f(lL.uHalfH, halfH);
        gl.uniform1f(lL.uPanX, this.panX);
        gl.uniform1f(lL.uPanY, this.panY);
        gl.uniform1f(lL.uCamDist, camDist);
        gl.uniform1f(lL.uAlpha, this.decontextualizeAlpha || 0.0);
        if (isDark) gl.uniform4f(lL.uLineColor, 0.58, 0.65, 0.76, 0.18);
        else gl.uniform4f(lL.uLineColor, 0.30, 0.38, 0.50, 0.16);
        gl.bindBuffer(gl.ARRAY_BUFFER, this.bufLinePos);
        gl.enableVertexAttribArray(lL.aPos);
        gl.vertexAttribPointer(lL.aPos, 3, gl.FLOAT, false, 0, 0);
        if (lL.aPosPure >= 0) {
          gl.bindBuffer(gl.ARRAY_BUFFER, this.bufLinePosPure);
          gl.enableVertexAttribArray(lL.aPosPure);
          gl.vertexAttribPointer(lL.aPosPure, 3, gl.FLOAT, false, 0, 0);
        }
        gl.drawArrays(gl.LINES, 0, this.lineVertexCount);
        gl.disable(gl.BLEND);
      }

      if (this.vertexCount > 0) {
        gl.useProgram(this.ptProg);
        const pL = this.ptLocs;
        gl.uniform1f(pL.uCosY, cosY);
        gl.uniform1f(pL.uSinY, sinY);
        gl.uniform1f(pL.uCosP, cosP);
        gl.uniform1f(pL.uSinP, sinP);
        gl.uniform1f(pL.uScaleBase, scaleBase);
        gl.uniform1f(pL.uZoomSqrt, zoomSqrt);
        gl.uniform1f(pL.uHalfW, halfW);
        gl.uniform1f(pL.uHalfH, halfH);
        gl.uniform1f(pL.uPanX, this.panX);
        gl.uniform1f(pL.uPanY, this.panY);
        gl.uniform1f(pL.uDpr, this.dpr);
        gl.uniform1f(pL.uCamDist, camDist);
        gl.uniform1f(pL.uAlpha, this.decontextualizeAlpha || 0.0);

        gl.bindBuffer(gl.ARRAY_BUFFER, this.bufPos);
        gl.enableVertexAttribArray(pL.aPos);
        gl.vertexAttribPointer(pL.aPos, 3, gl.FLOAT, false, 0, 0);

        if (pL.aPosPure >= 0) {
          gl.bindBuffer(gl.ARRAY_BUFFER, this.bufPosPure);
          gl.enableVertexAttribArray(pL.aPosPure);
          gl.vertexAttribPointer(pL.aPosPure, 3, gl.FLOAT, false, 0, 0);
        }

        gl.bindBuffer(gl.ARRAY_BUFFER, this.bufCol);
        gl.enableVertexAttribArray(pL.aColor);
        gl.vertexAttribPointer(pL.aColor, 3, gl.FLOAT, false, 0, 0);

        gl.bindBuffer(gl.ARRAY_BUFFER, this.bufSize);
        gl.enableVertexAttribArray(pL.aSize);
        gl.vertexAttribPointer(pL.aSize, 1, gl.FLOAT, false, 0, 0);

        gl.bindBuffer(gl.ARRAY_BUFFER, this.bufFlag);
        gl.enableVertexAttribArray(pL.aFlag);
        gl.vertexAttribPointer(pL.aFlag, 1, gl.FLOAT, false, 0, 0);

        gl.drawArrays(gl.POINTS, 0, this.vertexCount);
      }

      this._drawHudOverlay(isDark);
    }

    _drawHudOverlay(isDark) {
      const ctx = this.hudCtx;
      if (!ctx || !this.width || !this.height) return;
      const w = this.width;
      const h = this.height;

      ctx.save();
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, this.hudCanvas.width, this.hudCanvas.height);
      ctx.scale(this.dpr, this.dpr);

      // Équateur 3D discret et axes X/Y/Z
      ctx.lineWidth = 1;
      ctx.strokeStyle = isDark ? "rgba(148,163,184,0.16)" : "rgba(100,116,139,0.16)";
      ctx.beginPath();
      for (let i = 0; i <= 64; i++) {
        const ang = (i / 64) * Math.PI * 2;
        const p = this._project(Math.cos(ang) * 1.08, 0, Math.sin(ang) * 1.08);
        if (i === 0) ctx.moveTo(p.sx, p.sy);
        else ctx.lineTo(p.sx, p.sy);
      }
      ctx.stroke();

      const origin = this._project(0, 0, 0);
      ctx.font = "600 10px -apple-system, BlinkMacSystemFont, sans-serif";
      for (const [ax, ay, az, lbl] of [[1.12, 0, 0, "X"], [0, 1.12, 0, "Y"], [0, 0, 1.12, "Z"]]) {
        const end = this._project(ax, ay, az);
        ctx.strokeStyle = isDark ? "rgba(148,163,184,0.22)" : "rgba(100,116,139,0.22)";
        ctx.beginPath();
        ctx.moveTo(origin.sx, origin.sy);
        ctx.lineTo(end.sx, end.sy);
        ctx.stroke();
        ctx.fillStyle = isDark ? "rgba(148,163,184,0.55)" : "rgba(71,85,105,0.6)";
        ctx.fillText(lbl, end.sx + 4, end.sy + 3);
      }

      if (this.vertexCount === 0) {
        ctx.fillStyle = isDark ? "#94a3b8" : "#475569";
        ctx.font = "500 14px -apple-system, BlinkMacSystemFont, sans-serif";
        ctx.textAlign = "center";
        ctx.fillText("Aucun point 3D dans ce filtre.", w / 2, h / 2);
        ctx.restore();
        return;
      }

      // Étiquettes des constellations / entités / hits sémantiques
      const boxes = [];
      ctx.font = "600 11px -apple-system, BlinkMacSystemFont, sans-serif";
      const drawPill = (sx, sy, txt, prioHighlight = false, accentHex = "") => {
        const shortLbl = txt.length > 26 ? `${txt.slice(0, 24)}…` : txt;
        const tw = ctx.measureText(shortLbl).width;
        const bw = tw + 12;
        const bh = 18;
        const bx = sx - bw * 0.5;
        const by = sy - bh - 7;
        if (bx < 4 || bx + bw > w - 4 || by < 4 || by + bh > h - 4) return false;
        if (!prioHighlight) {
          for (const b of boxes) {
            if (bx < b.x + b.w + 4 && bx + bw + 4 > b.x && by < b.y + b.h + 3 && by + bh + 3 > b.y) {
              return false;
            }
          }
        }
        boxes.push({ x: bx, y: by, w: bw, h: bh });
        ctx.fillStyle = prioHighlight
          ? "rgba(245, 158, 11, 0.95)"
          : isDark
            ? "rgba(15, 23, 42, 0.82)"
            : "rgba(255, 255, 255, 0.88)";
        ctx.strokeStyle = accentHex || (prioHighlight ? "#f59e0b" : isDark ? "rgba(148,163,184,0.35)" : "rgba(148,163,184,0.45)");
        ctx.lineWidth = 1;
        ctx.beginPath();
        if (ctx.roundRect) ctx.roundRect(bx, by, bw, bh, 6);
        else ctx.rect(bx, by, bw, bh);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = prioHighlight ? "#0f172a" : isDark ? "#f1f5f9" : "#0f172a";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(shortLbl, sx, by + bh * 0.5 + 0.5);
        return true;
      };

      if (this.dataKind === "verses_umap") {
        // Surbrillance des Top 8 résultats sémantiques en mode UMAP
        for (let hi = 0; hi < Math.min(8, this.umapSemanticHits.length); hi++) {
          const hit = this.umapSemanticHits[hi];
          const pr = this._project(hit.x, hit.y, hit.z);
          ctx.beginPath();
          ctx.arc(pr.sx, pr.sy, hi === 0 ? 11 : 7.5, 0, Math.PI * 2);
          ctx.strokeStyle = hi === 0 ? "#f59e0b" : "#38bdf8";
          ctx.lineWidth = 2;
          ctx.stroke();
          drawPill(pr.sx, pr.sy - 6, `${hit.usfm_ref} (${Math.round((hit.cosine_sim || 0) * 100)}%)`, hi === 0);
        }
        // Labels des 24 constellations UMAP
        for (const cl of this.clusters) {
          const pr = this._project(cl.x, cl.y, cl.z);
          drawPill(pr.sx, pr.sy, this._label(cl), false, cl.color_hex);
        }
      } else {
        const activeFocus = this.hoveredKey || this.selectedKey;
        const focusNbrs = activeFocus ? this.neighborsByKey.get(activeFocus) : null;
        const q = this.searchQuery;
        const cands = [];
        for (const pt of this.points) {
          const key = this._key(pt.entity_type, pt.id);
          const isSel = key === this.selectedKey;
          const isHov = key === this.hoveredKey;
          const isNbr = focusNbrs && focusNbrs.has(key);
          const lbl = this._label(pt);
          const matchesText = q && lbl.toLowerCase().includes(q);
          if (activeFocus && !isSel && !isHov && !isNbr && !matchesText) continue;
          const [ix, iy, iz] = this._interpEntityPos(pt);
          const pr = this._project(ix, iy, iz);
          const prio = (isSel ? 1e7 : 0) + (isHov ? 5e6 : 0) + (matchesText ? 2e6 : 0) + (isNbr ? 4e5 : 0) + pt.weight * 10 - pr.depth * 20;
          cands.push({ pt, lbl, pr, prio, isSel, isHov, matchesText });
        }
        cands.sort((a, b) => b.prio - a.prio);
        let drawn = 0;
        const maxL = Math.min(44, Math.max(16, Math.floor((w * h) / 14500)));
        for (const c of cands) {
          if (drawn >= maxL && !c.isSel && !c.isHov && !c.matchesText) break;
          if (drawPill(c.pr.sx, c.pr.sy - 5, c.lbl, c.isSel || c.isHov)) drawn++;
        }
      }

      // Badge WebGL discret
      ctx.fillStyle = isDark ? "rgba(56,189,248,0.65)" : "rgba(37,99,235,0.65)";
      ctx.font = "700 10px -apple-system, BlinkMacSystemFont, sans-serif";
      ctx.textAlign = "right";
      ctx.fillText(`WebGL 3D · ${this.vertexCount.toLocaleString()} pts`, w - 10, h - 10);
      ctx.restore();
    }

    _draw() {
      if (this.gl) {
        this._drawWebGL();
        return;
      }
      this._draw2DFallback();
    }

    _draw2DFallback() {
      const ctx = this.ctx;
      const w = this.width;
      const h = this.height;
      if (!ctx || !w || !h) return;

      ctx.save();
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.scale(this.dpr, this.dpr);

      const isDark = document.documentElement.getAttribute("data-theme") === "dark";
      ctx.fillStyle = isDark ? "#0b1120" : "#f4f7fb";
      ctx.fillRect(0, 0, w, h);

      if (this.dataKind === "verses_umap") {
        const step = this.umapCount > 12000 ? 2 : 1;
        this._projected = [];
        for (let i = 0; i < this.umapCount; i += step) {
          const [x, y, z] = this._interpVersePos(i);
          const pr = this._project(x, y, z);
          if (pr.sx < -20 || pr.sx > w + 20 || pr.sy < -20 || pr.sy > h + 20) continue;
          ctx.fillStyle = this._verseColorHex(i);
          ctx.fillRect(pr.sx - 1.5, pr.sy - 1.5, 3, 3);
        }
        ctx.restore();
        return;
      }

      const projected = [];
      for (const pt of this.points) {
        const key = this._key(pt.entity_type, pt.id);
        const [ix, iy, iz] = this._interpEntityPos(pt);
        const pr = this._project(ix, iy, iz);
        const rad = Math.max(2.6, Math.min(12.5, (3.2 + Math.sqrt(Math.max(1, pt.weight)) * 0.16) * (3.25 / pr.depth)));
        projected.push({ pt, key, sx: pr.sx, sy: pr.sy, depth: pr.depth, rad });
      }
      projected.sort((a, b) => b.depth - a.depth);
      this._projected = projected;
      for (const item of projected) {
        ctx.beginPath();
        ctx.arc(item.sx, item.sy, item.rad, 0, Math.PI * 2);
        ctx.fillStyle = this._entityColor(item.pt);
        ctx.fill();
      }
      ctx.restore();
    }

    _hitTest(cx, cy) {
      const cosY = Math.cos(this.yaw);
      const sinY = Math.sin(this.yaw);
      const cosP = Math.cos(this.pitch);
      const sinP = Math.sin(this.pitch);
      const camDist = 3.25;
      const scaleBase = Math.min(this.width, this.height) * 0.42 * this.zoom;
      const halfW = this.width * 0.5 + this.panX;
      const halfH = this.height * 0.5 + this.panY;

      if (this.dataKind === "verses_umap") {
        let bestIdx = -1;
        let bestDepth = 999;
        let bestDist = 11;
        const a = this.decontextualizeAlpha || 0;
        const hasPure = Boolean(this.umapPureCoords) && a > 0;
        for (let i = 0; i < this.umapCount; i++) {
          let x = this.umapCoords[i * 3];
          let y = this.umapCoords[i * 3 + 1];
          let z = this.umapCoords[i * 3 + 2];
          if (hasPure) {
            x += (this.umapPureCoords[i * 3] - x) * a;
            y += (this.umapPureCoords[i * 3 + 1] - y) * a;
            z += (this.umapPureCoords[i * 3 + 2] - z) * a;
          }
          const x1 = x * cosY - z * sinY;
          const z1 = x * sinY + z * cosY;
          const y2 = y * cosP - z1 * sinP;
          const z2 = y * sinP + z1 * cosP;
          const depth = Math.max(0.35, camDist - z2);
          const pScale = (camDist / depth) * scaleBase;
          const sx = halfW + x1 * pScale;
          const sy = halfH - y2 * pScale;
          const d = Math.hypot(cx - sx, cy - sy);
          if (d <= 10.5 && depth < bestDepth) {
            bestDepth = depth;
            bestDist = d;
            bestIdx = i;
          }
        }
        if (bestIdx < 0) return null;
        const vid = this.umapIds[bestIdx];
        const bid = this.umapBook[bestIdx];
        const ch = this.umapChap[bestIdx];
        const vnum = this.umapVerse[bestIdx];
        const dObj = this.umapDomains[this.umapDom[bestIdx]] || {};
        const bp = this.umapBooksPalette[String(bid)] || {};
        const eObj = this.umapEraIdx && this.umapEras.length ? this.umapEras[this.umapEraIdx[bestIdx]] : null;
        const ctxLoadPct = this.umapCtxLoad ? Math.round((this.umapCtxLoad[bestIdx] / 255) * 100) : null;
        const [ix, iy, iz] = this._interpVersePos(bestIdx);
        return {
          key: `verse:${vid}`,
          dist: bestDist,
          pt: {
            entity_type: "verse",
            id: vid,
            verse_id: vid,
            book_id: bid,
            chapter: ch,
            verse: vnum,
            book_name: bp[`name_${this.uiLang}`] || bp.name_fr || bp.usfm_code || `Livre ${bid}`,
            domain_name: dObj[`name_${this.uiLang}`] || dObj.name_fr || "",
            era_label: eObj ? (eObj[`label_${this.uiLang}`] || eObj.label_fr) : "",
            ctx_load_pct: ctxLoadPct,
            cluster_id: this.umapClust[bestIdx],
            x: ix,
            y: iy,
            z: iz,
          },
        };
      }

      let best = null;
      let bestDepth = 999;
      for (const pt of this.points) {
        const [ix, iy, iz] = this._interpEntityPos(pt);
        const pr = this._project(ix, iy, iz);
        const rad = Math.max(9, Math.min(18, 8 * (camDist / pr.depth) * Math.sqrt(this.zoom)));
        if (Math.hypot(cx - pr.sx, cy - pr.sy) <= rad && pr.depth < bestDepth) {
          bestDepth = pr.depth;
          best = { pt, key: this._key(pt.entity_type, pt.id), sx: pr.sx, sy: pr.sy, depth: pr.depth };
        }
      }
      return best;
    }

    _updateTooltip(hit, cx, cy) {
      if (!this.tooltip) return;
      if (!hit) {
        this.tooltip.classList.add("hidden");
        return;
      }
      const p = hit.pt;
      if (p.entity_type === "verse") {
        const ctxTxt = p.ctx_load_pct !== null && p.ctx_load_pct !== undefined ? ` · ctx ${p.ctx_load_pct}%` : "";
        const eraTxt = p.era_label ? ` · ${p.era_label}` : "";
        this.tooltip.innerHTML =
          `<strong>${p.book_name} ${p.chapter}:${p.verse}</strong><br/>` +
          `<span class="muted">${p.domain_name || "Verset"}${eraTxt}${ctxTxt}</span>`;
      } else {
        const typeLabels = { topic: "Concept", chapter: "Chapitre", book: "Livre", persona: "Penseur" };
        const simTxt = p.query_sim > 0 ? ` · sim ${Math.round(p.query_sim * 100)}%` : "";
        this.tooltip.innerHTML =
          `<strong>${this._label(p)}</strong><br/>` +
          `<span class="muted">${typeLabels[p.entity_type] || p.entity_type} · ${p.weight} versets · cluster ${p.cluster_id}${simTxt}</span>`;
      }
      this.tooltip.style.left = `${Math.min(this.width - 220, Math.max(10, cx + 12))}px`;
      this.tooltip.style.top = `${Math.min(this.height - 56, Math.max(10, cy + 12))}px`;
      this.tooltip.classList.remove("hidden");
    }

    _bindInteractions() {
      let dragging = false;
      let moved = false;
      let panMode = false;
      let lx = 0;
      let ly = 0;
      let pinchDist = 0;
      let pinchMid = null;

      this.canvas.addEventListener("mousedown", (ev) => {
        dragging = true;
        moved = false;
        panMode = ev.shiftKey || ev.button === 2;
        lx = ev.clientX;
        ly = ev.clientY;
        this.flyAnim = null;
        this.velYaw = 0;
        this.velPitch = 0;
        this.canvas.style.cursor = "grabbing";
      });
      this.canvas.addEventListener("contextmenu", (ev) => ev.preventDefault());

      window.addEventListener("mousemove", (ev) => {
        if (!dragging) return;
        const dx = ev.clientX - lx;
        const dy = ev.clientY - ly;
        lx = ev.clientX;
        ly = ev.clientY;
        if (Math.hypot(dx, dy) > 2) moved = true;
        if (panMode) {
          this.panX += dx;
          this.panY += dy;
        } else {
          this.velYaw = dx * 0.0075;
          this.velPitch = dy * 0.0075;
          this.yaw += this.velYaw;
          this.pitch = Math.max(-1.45, Math.min(1.45, this.pitch + this.velPitch));
        }
        this.requestDraw();
      });

      window.addEventListener("mouseup", () => {
        if (dragging) {
          dragging = false;
          this.canvas.style.cursor = "grab";
        }
      });

      this.canvas.addEventListener("mousemove", (ev) => {
        if (dragging) return;
        const rect = this.canvas.getBoundingClientRect();
        const cx = ev.clientX - rect.left;
        const cy = ev.clientY - rect.top;
        const hit = this._hitTest(cx, cy);
        const newHov = hit ? hit.key : null;
        if (newHov !== this.hoveredKey) {
          this.hoveredKey = newHov;
          this._vboDirty = true;
          this.requestDraw();
        }
        this._updateTooltip(hit, cx, cy);
      });

      this.canvas.addEventListener("mouseleave", () => {
        this.hoveredKey = null;
        this._updateTooltip(null, 0, 0);
        this._vboDirty = true;
        this.requestDraw();
      });

      this.canvas.addEventListener("click", (ev) => {
        if (moved) return;
        const rect = this.canvas.getBoundingClientRect();
        const hit = this._hitTest(ev.clientX - rect.left, ev.clientY - rect.top);
        if (hit) {
          this.selectedKey = hit.key;
          this._vboDirty = true;
          this.flyToPoint(hit.pt);
          if (this.cb.onSelectPoint) this.cb.onSelectPoint(hit.pt);
        }
      });

      this.canvas.addEventListener("dblclick", () => this.fitToScreen());

      this.canvas.addEventListener("wheel", (ev) => {
        ev.preventDefault();
        const factor = ev.deltaY < 0 ? 1.11 : 0.9;
        this.zoomBy(factor);
      }, { passive: false });

      this.canvas.addEventListener("touchstart", (ev) => {
        this.flyAnim = null;
        this.velYaw = 0;
        this.velPitch = 0;
        if (ev.touches.length === 1) {
          dragging = true;
          moved = false;
          lx = ev.touches[0].clientX;
          ly = ev.touches[0].clientY;
        } else if (ev.touches.length === 2) {
          dragging = false;
          const t0 = ev.touches[0];
          const t1 = ev.touches[1];
          pinchDist = Math.hypot(t1.clientX - t0.clientX, t1.clientY - t0.clientY);
          pinchMid = { x: (t0.clientX + t1.clientX) / 2, y: (t0.clientY + t1.clientY) / 2 };
        }
      }, { passive: true });

      this.canvas.addEventListener("touchmove", (ev) => {
        if (ev.touches.length === 1 && dragging) {
          ev.preventDefault();
          const dx = ev.touches[0].clientX - lx;
          const dy = ev.touches[0].clientY - ly;
          lx = ev.touches[0].clientX;
          ly = ev.touches[0].clientY;
          if (Math.hypot(dx, dy) > 3) moved = true;
          this.velYaw = dx * 0.008;
          this.velPitch = dy * 0.008;
          this.yaw += this.velYaw;
          this.pitch = Math.max(-1.45, Math.min(1.45, this.pitch + this.velPitch));
          this.requestDraw();
        } else if (ev.touches.length === 2) {
          ev.preventDefault();
          const t0 = ev.touches[0];
          const t1 = ev.touches[1];
          const nd = Math.hypot(t1.clientX - t0.clientX, t1.clientY - t0.clientY);
          const nmid = { x: (t0.clientX + t1.clientX) / 2, y: (t0.clientY + t1.clientY) / 2 };
          if (pinchDist > 0) this.zoomBy(nd / pinchDist);
          if (pinchMid) {
            this.panX += nmid.x - pinchMid.x;
            this.panY += nmid.y - pinchMid.y;
          }
          pinchDist = nd;
          pinchMid = nmid;
          this.requestDraw();
        }
      }, { passive: false });

      this.canvas.addEventListener("touchend", (ev) => {
        if (ev.touches.length === 0 && dragging && !moved) {
          const rect = this.canvas.getBoundingClientRect();
          const hit = this._hitTest(lx - rect.left, ly - rect.top);
          if (hit) {
            this.selectedKey = hit.key;
            this._vboDirty = true;
            this.flyToPoint(hit.pt);
            if (this.cb.onSelectPoint) this.cb.onSelectPoint(hit.pt);
          }
        }
        dragging = false;
        pinchDist = 0;
        pinchMid = null;
      });
    }
  }

  window.ConceptSpace3DCanvas = ConceptSpace3DCanvas;
})();
