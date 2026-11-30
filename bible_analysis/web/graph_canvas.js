(function () {
  const EDGE_STYLES = {
    fulfillment: { color: "#d97706", dash: [] },
    contrast: { color: "#dc2626", dash: [6, 4] },
    cause_effect: { color: "#059669", dash: [] },
    complement: { color: "#2563eb", dash: [] },
    attribute: { color: "#9333ea", dash: [] },
    illustration: { color: "#0284c7", dash: [3, 3] },
  };

  function drawRoundedRect(ctx, x, y, w, h, r) {
    const rr = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + rr, y);
    ctx.arcTo(x + w, y, x + w, y + h, rr);
    ctx.arcTo(x + w, y + h, x, y + h, rr);
    ctx.arcTo(x, y + h, x, y, rr);
    ctx.arcTo(x, y, x + w, y, rr);
    ctx.closePath();
  }

  class TopicGraphCanvas {
    constructor(canvas, tooltipEl, callbacks) {
      this.canvas = canvas;
      this.ctx = canvas.getContext("2d");
      this.tooltip = tooltipEl;
      this.callbacks = callbacks;

      this.nodes = [];
      this.edges = [];
      this.nodeMap = new Map();
      this.adj = new Map();
      this.domainAnchors = [];
      this.domainNames = new Map();

      this.layoutMode = "domain_clusters"; // "domain_clusters" | "radial" | "force"
      this.edgeMode = "backbone"; // "backbone" | "typed" | "all"
      this.searchFilter = "";

      this.transform = { x: 0, y: 0, scale: 1 };
      this.hoverNode = null;
      this.hoverEdge = null;
      this.selectedNodeId = null;
      this.selectedEdgeKey = null;
      this.dragNode = null;
      this.isPanning = false;
      this.panStart = { x: 0, y: 0 };
      this.pointerMoved = false;
      this.uiLang = "fr";

      this.simRunning = false;
      this.energy = 0;

      this._bindEvents();
      this._resize();
      window.addEventListener("resize", () => this._resize());
    }

    setUiLang(lang) {
      this.uiLang = lang;
      this._draw();
    }

    setDomainNames(domainsMeta) {
      this.domainNames.clear();
      (domainsMeta || []).forEach((d) => {
        this.domainNames.set(d.domain_id, d);
      });
      this._draw();
    }

    setLayoutMode(mode) {
      if (this.layoutMode === mode) return;
      this.layoutMode = mode;
      this._applyInitialPositions();
      this._warmSimulate(75);
      this.fitToScreen();
      this._restartSim(0.45);
    }

    setEdgeMode(mode) {
      this.edgeMode = mode;
      this._draw();
    }

    setSearchFilter(q) {
      this.searchFilter = (q || "").trim().toLowerCase();
      this._draw();
    }

    zoomBy(factor) {
      const w = this.canvas.clientWidth || 800;
      const h = this.canvas.clientHeight || 560;
      const sx = w / 2;
      const sy = h / 2;
      const nextScale = Math.max(0.25, Math.min(3.6, this.transform.scale * factor));
      const ratio = nextScale / this.transform.scale;
      this.transform.x = sx - (sx - this.transform.x) * ratio;
      this.transform.y = sy - (sy - this.transform.y) * ratio;
      this.transform.scale = nextScale;
      this._draw();
    }

    setData(nodes, edges) {
      this.nodeMap.clear();
      this.adj.clear();
      this.selectedNodeId = null;
      this.selectedEdgeKey = null;
      this.hoverNode = null;
      this.hoverEdge = null;

      const maxVc = Math.max(1, ...nodes.map((n) => n.filtered_verse_count || 1));
      this.nodes = nodes.map((n) => {
        const radius = 10 + Math.sqrt((n.filtered_verse_count || 1) / maxVc) * 20;
        const node = {
          ...n,
          x: 0,
          y: 0,
          vx: 0,
          vy: 0,
          ax: 0,
          ay: 0,
          radius: n.is_focus ? Math.max(26, radius + 5) : radius,
        };
        this.nodeMap.set(node.topic_id, node);
        this.adj.set(node.topic_id, new Set());
        return node;
      });

      this.edges = [];
      const maxShared = Math.max(1, ...edges.map((e) => e.shared_verses || 1));
      edges.forEach((e, idx) => {
        const a = this.nodeMap.get(e.source);
        const b = this.nodeMap.get(e.target);
        if (!a || !b) return;
        this.adj.get(a.topic_id).add(b.topic_id);
        this.adj.get(b.topic_id).add(a.topic_id);
        const score = Math.log((e.shared_verses || 1) + 1) * Math.max(0.25, (e.pmi || 0) + 2.0);
        this.edges.push({
          ...e,
          a,
          b,
          idx,
          weightNorm: (e.shared_verses || 1) / maxShared,
          backboneScore: score,
          bendSign: idx % 2 === 0 ? 1 : -1,
          isBackbone: false,
          key: `${a.topic_id}-${b.topic_id}`,
        });
      });

      this._computeBackboneEdges();
      this._applyInitialPositions();
      this._warmSimulate(85);
      this.fitToScreen();
      this._restartSim(0.38);
    }

    _computeBackboneEdges() {
      if (this.edges.length === 0) return;
      // Union-Find pour Arbre Couvrant Maximal (MST) + Top-2 par nœud + liens typés
      const parent = new Map();
      this.nodes.forEach((n) => parent.set(n.topic_id, n.topic_id));
      const find = (x) => {
        let p = parent.get(x);
        while (p !== parent.get(p)) p = parent.get(p);
        while (x !== p) {
          const nxt = parent.get(x);
          parent.set(x, p);
          x = nxt;
        }
        return p;
      };

      const sorted = [...this.edges].sort((u, v) => v.backboneScore - u.backboneScore);
      const nodeDeg = new Map();
      this.nodes.forEach((n) => nodeDeg.set(n.topic_id, 0));

      for (const e of sorted) {
        const ra = find(e.a.topic_id);
        const rb = find(e.b.topic_id);
        if (ra !== rb) {
          parent.set(ra, rb);
          e.isBackbone = true;
          nodeDeg.set(e.a.topic_id, nodeDeg.get(e.a.topic_id) + 1);
          nodeDeg.set(e.b.topic_id, nodeDeg.get(e.b.topic_id) + 1);
        }
      }

      for (const e of sorted) {
        if (e.relation_type) {
          e.isBackbone = true;
        }
        if (e.isBackbone) continue;
        const da = nodeDeg.get(e.a.topic_id) || 0;
        const db = nodeDeg.get(e.b.topic_id) || 0;
        if (da < 2 || db < 2) {
          e.isBackbone = true;
          nodeDeg.set(e.a.topic_id, da + 1);
          nodeDeg.set(e.b.topic_id, db + 1);
        }
      }
    }

    _applyInitialPositions() {
      const w = this.canvas.clientWidth || 860;
      const h = this.canvas.clientHeight || 560;
      const cx = w / 2;
      const cy = h / 2;
      this.domainAnchors = [];

      if (this.nodes.length === 0) return;

      if (this.layoutMode === "domain_clusters") {
        const groups = new Map();
        this.nodes.forEach((n) => {
          if (!groups.has(n.domain_id)) groups.set(n.domain_id, []);
          groups.get(n.domain_id).push(n);
        });
        const entries = [...groups.entries()].sort((a, b) => b[1].length - a[1].length);
        const totalWeight = entries.reduce((acc, [, arr]) => acc + Math.sqrt(arr.length) + 0.6, 0);
        const rx = Math.max(420, this.nodes.length * 6.5);
        const ry = Math.max(330, this.nodes.length * 5.0);

        let curAngle = -Math.PI / 2;
        entries.forEach(([domId, arr]) => {
          const slice = ((Math.sqrt(arr.length) + 0.6) / Math.max(1, totalWeight)) * Math.PI * 2;
          const midAngle = curAngle + slice / 2;
          curAngle += slice;

          const distFactor = entries.length === 1 ? 0 : (arr.length === 1 ? 1.05 : 0.92);
          const ax = cx + Math.cos(midAngle) * rx * distFactor;
          const ay = cy + Math.sin(midAngle) * ry * distFactor;
          this.domainAnchors.push({ domain_id: domId, color_hex: arr[0].color_hex, ax, ay, count: arr.length });

          arr.sort((a, b) => (b.filtered_verse_count || 0) - (a.filtered_verse_count || 0));
          arr.forEach((n, idx) => {
            n.ax = ax;
            n.ay = ay;
            if (n.is_focus) {
              n.x = cx;
              n.y = cy;
              return;
            }
            const gAng = idx * 2.39996;
            const gRad = idx === 0 ? 0 : 28 + Math.sqrt(idx) * 32;
            n.x = ax + Math.cos(gAng) * gRad;
            n.y = ay + Math.sin(gAng) * gRad;
            n.vx = 0;
            n.vy = 0;
          });
        });
        return;
      }

      if (this.layoutMode === "radial") {
        const sorted = [...this.nodes].sort((a, b) => {
          if (a.is_focus !== b.is_focus) return a.is_focus ? -1 : 1;
          return (b.filtered_verse_count || 0) - (a.filtered_verse_count || 0);
        });
        const hasFocus = sorted[0] && sorted[0].is_focus;
        const innerCut = hasFocus ? 1 : Math.min(8, Math.ceil(sorted.length * 0.14));
        const midCut = Math.min(sorted.length, innerCut + Math.ceil(sorted.length * 0.34));

        sorted.forEach((n, idx) => {
          let r = 0;
          let ang = 0;
          if (hasFocus && idx === 0) {
            r = 0;
          } else if (idx < innerCut) {
            r = 135;
            ang = (idx / Math.max(1, innerCut)) * Math.PI * 2;
          } else if (idx < midCut) {
            r = 285;
            ang = ((idx - innerCut) / Math.max(1, midCut - innerCut)) * Math.PI * 2 + 0.22;
          } else {
            r = 450;
            ang = ((idx - midCut) / Math.max(1, sorted.length - midCut)) * Math.PI * 2 + 0.11;
          }
          n.ax = cx + Math.cos(ang) * r;
          n.ay = cy + Math.sin(ang) * r;
          n.x = n.ax;
          n.y = n.ay;
          n.vx = 0;
          n.vy = 0;
        });
        return;
      }

      // "force"
      const sortedForce = [...this.nodes].sort((a, b) => (a.domain_id || "").localeCompare(b.domain_id || ""));
      sortedForce.forEach((n, idx) => {
        if (n.is_focus) {
          n.x = cx;
          n.y = cy;
        } else {
          const ang = idx * 2.39996;
          const r = 70 + Math.sqrt(idx + 1) * 52;
          n.x = cx + Math.cos(ang) * r;
          n.y = cy + Math.sin(ang) * r;
        }
        n.ax = cx;
        n.ay = cy;
        n.vx = 0;
        n.vy = 0;
      });
    }

    _stepPhysics() {
      const nCount = this.nodes.length;
      if (nCount === 0) return 0;

      const w = this.canvas.clientWidth || 860;
      const h = this.canvas.clientHeight || 560;
      const cx = w / 2;
      const cy = h / 2;

      const repulse = this.layoutMode === "domain_clusters" ? 2600 : 4800;
      const padDist = this.layoutMode === "domain_clusters" ? 32 : 38;

      for (let i = 0; i < nCount; i++) {
        const n1 = this.nodes[i];
        for (let j = i + 1; j < nCount; j++) {
          const n2 = this.nodes[j];
          let dx = n2.x - n1.x;
          let dy = n2.y - n1.y;
          let distSq = dx * dx + dy * dy;
          if (distSq < 1) {
            dx = 0.7;
            dy = 0.5;
            distSq = 0.74;
          }
          const dist = Math.sqrt(distSq);
          const minDist = n1.radius + n2.radius + padDist;
          let force = (repulse / distSq) * 0.085;
          if (dist < minDist) {
            force += (minDist - dist) * 0.42;
          }
          const fx = (dx / dist) * force;
          const fy = (dy / dist) * force;
          n1.vx -= fx;
          n1.vy -= fy;
          n2.vx += fx;
          n2.vy += fy;
        }
      }

      // Attraction principalement sur les arêtes squelette pour éviter l'écrasement en pelote
      for (const e of this.edges) {
        if (this.layoutMode === "domain_clusters" && e.a.domain_id !== e.b.domain_id && !e.isBackbone) {
          continue;
        }
        const dx = e.b.x - e.a.x;
        const dy = e.b.y - e.a.y;
        const dist = Math.max(1, Math.hypot(dx, dy));
        const sameDom = e.a.domain_id === e.b.domain_id;
        const targetLen = this.layoutMode === "domain_clusters"
          ? (sameDom ? 95 : 270)
          : (185 - e.weightNorm * 55);
        const k = e.isBackbone ? 0.022 : 0.008;
        const pull = (dist - targetLen) * k;
        const fx = (dx / dist) * pull;
        const fy = (dy / dist) * pull;
        e.a.vx += fx;
        e.a.vy += fy;
        e.b.vx -= fx;
        e.b.vy -= fy;
      }

      let motion = 0;
      for (const n of this.nodes) {
        if (this.dragNode === n) continue;
        if (this.layoutMode === "domain_clusters") {
          const tx = n.is_focus ? cx : (n.ax ?? cx);
          const ty = n.is_focus ? cy : (n.ay ?? cy);
          const pull = n.is_focus ? 0.14 : 0.048;
          n.vx = (n.vx + (tx - n.x) * pull) * 0.78;
          n.vy = (n.vy + (ty - n.y) * pull) * 0.78;
        } else if (this.layoutMode === "radial") {
          n.vx = (n.vx + ((n.ax ?? cx) - n.x) * 0.075) * 0.76;
          n.vy = (n.vy + ((n.ay ?? cy) - n.y) * 0.075) * 0.76;
        } else {
          const gPull = n.is_focus ? 0.08 : 0.014;
          n.vx = (n.vx + (cx - n.x) * gPull) * 0.8;
          n.vy = (n.vy + (cy - n.y) * gPull) * 0.8;
        }
        n.x += Math.max(-18, Math.min(18, n.vx));
        n.y += Math.max(-18, Math.min(18, n.vy));
        motion += Math.abs(n.vx) + Math.abs(n.vy);
      }
      return motion;
    }

    _warmSimulate(steps) {
      for (let i = 0; i < steps; i++) {
        this._stepPhysics();
      }
    }

    _restartSim(energy = 0.5) {
      this.energy = energy;
      if (!this.simRunning) {
        this.simRunning = true;
        requestAnimationFrame(() => this._tick());
      }
    }

    _tick() {
      if (this.nodes.length === 0) {
        this.simRunning = false;
        this._draw();
        return;
      }
      const motion = this._stepPhysics();
      this._draw();
      this.energy *= 0.965;
      if (motion > 0.3 || this.energy > 0.04 || this.dragNode) {
        requestAnimationFrame(() => this._tick());
      } else {
        this.simRunning = false;
      }
    }

    fitToScreen() {
      if (this.nodes.length === 0) {
        this.transform = { x: 0, y: 0, scale: 1 };
        this._draw();
        return;
      }
      const w = this.canvas.clientWidth || 860;
      const h = this.canvas.clientHeight || 560;
      let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
      for (const n of this.nodes) {
        const pad = n.radius + 45;
        if (n.x - pad < minX) minX = n.x - pad;
        if (n.x + pad > maxX) maxX = n.x + pad;
        if (n.y - pad < minY) minY = n.y - pad;
        if (n.y + pad > maxY) maxY = n.y + pad;
      }
      const spanW = Math.max(200, maxX - minX);
      const spanH = Math.max(200, maxY - minY);
      const scale = Math.max(0.28, Math.min(1.45, Math.min((w - 50) / spanW, (h - 50) / spanH)));
      const midX = (minX + maxX) / 2;
      const midY = (minY + maxY) / 2;
      this.transform = {
        x: w / 2 - midX * scale,
        y: h / 2 - midY * scale,
        scale,
      };
      this._draw();
    }

    resetTransform() {
      this.fitToScreen();
    }

    _resize() {
      const rect = this.canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const w = Math.max(320, rect.width || 760);
      const h = Math.max(500, rect.height || 580);
      this.canvas.width = Math.floor(w * dpr);
      this.canvas.height = Math.floor(h * dpr);
      this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      this._draw();
    }

    _screenToWorld(sx, sy) {
      return {
        x: (sx - this.transform.x) / this.transform.scale,
        y: (sy - this.transform.y) / this.transform.scale,
      };
    }

    _worldToScreen(wx, wy) {
      return {
        x: wx * this.transform.scale + this.transform.x,
        y: wy * this.transform.scale + this.transform.y,
      };
    }

    _topicLabel(n) {
      return n[`label_${this.uiLang}`] || n.label_fr || n.label_en;
    }

    _edgeControlPoint(e) {
      const mx = (e.a.x + e.b.x) / 2;
      const my = (e.a.y + e.b.y) / 2;
      const dx = e.b.x - e.a.x;
      const dy = e.b.y - e.a.y;
      const dist = Math.max(1, Math.hypot(dx, dy));
      const curve = Math.min(34, dist * 0.11) * e.bendSign;
      return {
        cx: mx + (-dy / dist) * curve,
        cy: my + (dx / dist) * curve,
      };
    }

    _matchesSearch(n) {
      if (!this.searchFilter) return false;
      const hay = `${n.label_fr} ${n.label_es} ${n.label_el} ${n.label_en} ${n.topic_key}`.toLowerCase();
      return hay.includes(this.searchFilter);
    }

    _isEdgeVisible(e, activeNodeId) {
      if (
        (this.hoverEdge && this.hoverEdge.key === e.key) ||
        this.selectedEdgeKey === e.key ||
        (activeNodeId && (e.source === activeNodeId || e.target === activeNodeId))
      ) {
        return true;
      }
      if (this.edgeMode === "all") return true;
      if (this.edgeMode === "typed") return Boolean(e.relation_type);
      return e.isBackbone;
    }

    _draw() {
      const ctx = this.ctx;
      const w = this.canvas.clientWidth || 860;
      const h = this.canvas.clientHeight || 560;
      ctx.clearRect(0, 0, w, h);

      const isDark = document.documentElement.getAttribute("data-theme") === "dark";
      const labelColor = isDark ? "#eceff4" : "#1c1917";
      const pillBg = isDark ? "rgba(25, 29, 36, 0.90)" : "rgba(255, 255, 255, 0.92)";
      const pillBorder = isDark ? "rgba(148, 163, 184, 0.35)" : "rgba(28, 25, 23, 0.18)";
      const edgeMuted = isDark ? "rgba(148, 163, 184, 0.22)" : "rgba(71, 85, 105, 0.20)";

      ctx.save();
      ctx.translate(this.transform.x, this.transform.y);
      ctx.scale(this.transform.scale, this.transform.scale);

      const activeNodeId = this.hoverNode ? this.hoverNode.topic_id : this.selectedNodeId;
      const activeNeighbors = activeNodeId ? (this.adj.get(activeNodeId) || new Set()) : null;
      const hasSearch = Boolean(this.searchFilter);

      // Halos doux de clusters par domaine (mode Clusters)
      if (this.layoutMode === "domain_clusters" && this.nodes.length > 0) {
        const byDom = new Map();
        this.nodes.forEach((n) => {
          if (!byDom.has(n.domain_id)) byDom.set(n.domain_id, []);
          byDom.get(n.domain_id).push(n);
        });
        byDom.forEach((arr, domId) => {
          if (arr.length < 2) return;
          let gx = 0, gy = 0;
          arr.forEach((n) => { gx += n.x; gy += n.y; });
          gx /= arr.length;
          gy /= arr.length;
          let maxR = 45;
          arr.forEach((n) => {
            const d = Math.hypot(n.x - gx, n.y - gy) + n.radius + 26;
            if (d > maxR) maxR = d;
          });
          const col = arr[0].color_hex || "#64748b";
          ctx.save();
          ctx.beginPath();
          ctx.arc(gx, gy, maxR, 0, Math.PI * 2);
          ctx.fillStyle = col;
          ctx.globalAlpha = isDark ? 0.08 : 0.06;
          ctx.fill();
          ctx.globalAlpha = isDark ? 0.32 : 0.24;
          ctx.lineWidth = 1.4 / this.transform.scale;
          ctx.setLineDash([5 / this.transform.scale, 5 / this.transform.scale]);
          ctx.strokeStyle = col;
          ctx.stroke();
          ctx.setLineDash([]);

          const dMeta = this.domainNames.get(domId);
          const dLabel = dMeta ? (dMeta[`name_${this.uiLang}`] || dMeta.name_fr) : domId;
          ctx.globalAlpha = isDark ? 0.80 : 0.72;
          ctx.font = `700 ${Math.max(10, 11.5 / this.transform.scale)}px sans-serif`;
          ctx.textAlign = "center";
          ctx.fillStyle = col;
          ctx.fillText(dLabel.split(",")[0].split("&")[0].trim(), gx, gy - maxR - 6 / this.transform.scale);
          ctx.restore();
        });
      }

      // Arêtes courbes quadratiques (élaguées sauf survol/sélection)
      for (const e of this.edges) {
        if (!this._isEdgeVisible(e, activeNodeId)) continue;
        const isHighlighted =
          (this.hoverEdge && this.hoverEdge.key === e.key) ||
          this.selectedEdgeKey === e.key ||
          (activeNodeId && (e.source === activeNodeId || e.target === activeNodeId));

        const { cx, cy } = this._edgeControlPoint(e);
        const st = e.relation_type ? EDGE_STYLES[e.relation_type] : null;

        ctx.save();
        ctx.beginPath();
        ctx.moveTo(e.a.x, e.a.y);
        ctx.quadraticCurveTo(cx, cy, e.b.x, e.b.y);
        if (st && (isHighlighted || e.relation_type || this.edgeMode === "typed")) {
          ctx.strokeStyle = st.color;
          ctx.globalAlpha = isHighlighted ? 0.94 : (activeNodeId ? 0.14 : 0.62);
          ctx.lineWidth = (isHighlighted ? 2.4 : 1.3) + e.weightNorm * 2.8;
          if (st.dash.length) ctx.setLineDash(st.dash);
        } else if (isHighlighted) {
          ctx.strokeStyle = isDark ? "#60a5fa" : "#1d4ed8";
          ctx.globalAlpha = 0.88;
          ctx.lineWidth = 1.8 + e.weightNorm * 3.4;
        } else {
          ctx.strokeStyle = edgeMuted;
          ctx.globalAlpha = activeNodeId ? 0.10 : 0.85;
          ctx.lineWidth = 0.9 + e.weightNorm * 2.1;
        }
        ctx.stroke();
        ctx.setLineDash([]);

        // Marqueur central pour les relations sémantiques typées
        if (st && (isHighlighted || this.edgeMode === "typed" || this.transform.scale > 0.72)) {
          const mx = 0.25 * e.a.x + 0.5 * cx + 0.25 * e.b.x;
          const my = 0.25 * e.a.y + 0.5 * cy + 0.25 * e.b.y;
          ctx.beginPath();
          ctx.arc(mx, my, isHighlighted ? 4.2 : 3.0, 0, Math.PI * 2);
          ctx.fillStyle = st.color;
          ctx.globalAlpha = isHighlighted ? 1.0 : 0.82;
          ctx.fill();
        }
        ctx.restore();
      }

      // Nœuds
      for (const n of this.nodes) {
        const isMatched = this._matchesSearch(n);
        const isNeighbor = activeNeighbors && activeNeighbors.has(n.topic_id);
        const isFocusOrActive =
          n.topic_id === activeNodeId ||
          n.topic_id === this.selectedNodeId ||
          n.is_focus ||
          (this.hoverNode && this.hoverNode.topic_id === n.topic_id);
        const dimmed =
          (activeNodeId && n.topic_id !== activeNodeId && !isNeighbor) ||
          (hasSearch && !isMatched && !isFocusOrActive);

        ctx.save();
        ctx.globalAlpha = dimmed ? 0.20 : 1.0;
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.radius, 0, Math.PI * 2);
        ctx.fillStyle = n.color_hex || "#2563eb";
        ctx.fill();

        if (isFocusOrActive || isMatched) {
          ctx.lineWidth = 3.2;
          ctx.strokeStyle = isMatched ? "#f59e0b" : (isDark ? "#ffffff" : "#111827");
          ctx.stroke();
        } else {
          ctx.lineWidth = 1.4;
          ctx.strokeStyle = isDark ? "rgba(255,255,255,0.45)" : "rgba(255,255,255,0.85)";
          ctx.stroke();
        }
        ctx.restore();
      }

      ctx.restore();

      // Étiquettes en coordonnées écran avec pilule + anti-collision stricte
      const candidates = [];
      for (const n of this.nodes) {
        const isMatched = this._matchesSearch(n);
        const isActive = n.topic_id === activeNodeId || n.topic_id === this.selectedNodeId || n.is_focus;
        const isNeighbor = activeNeighbors && activeNeighbors.has(n.topic_id);
        let priority = 3;
        if (isActive || isMatched) priority = 1;
        else if (isNeighbor) priority = 2;
        else if (activeNodeId) continue; // En mode focus/survol, garde le graphe épuré
        candidates.push({ n, priority, isActive: isActive || isMatched });
      }
      candidates.sort((u, v) => {
        if (u.priority !== v.priority) return u.priority - v.priority;
        return (v.n.filtered_verse_count || 0) - (u.n.filtered_verse_count || 0);
      });

      const placedBoxes = [];
      const overlaps = (box) =>
        placedBoxes.some(
          (b) => !(box.x2 < b.x1 || box.x1 > b.x2 || box.y2 < b.y1 || box.y1 > b.y2)
        );

      for (const { n, priority, isActive } of candidates) {
        const sp = this._worldToScreen(n.x, n.y);
        const sr = n.radius * this.transform.scale;
        if (sp.x < -80 || sp.x > w + 80 || sp.y < -40 || sp.y > h + 40) continue;

        const text = this._topicLabel(n);
        const label = text.length > 26 ? text.slice(0, 25) + "…" : text;
        ctx.font = isActive || n.radius >= 19 ? "600 12px sans-serif" : "500 11px sans-serif";
        const tw = ctx.measureText(label).width;
        const boxW = tw + 12;
        const boxH = 18;
        const bx = sp.x - boxW / 2;
        const by = sp.y + sr + 4;
        const box = { x1: bx - 3, y1: by - 2, x2: bx + boxW + 3, y2: by + boxH + 2 };

        if (priority >= 3 && this.transform.scale < 1.65 && overlaps(box)) {
          continue;
        }
        if (priority === 2 && overlaps(box)) {
          continue;
        }
        placedBoxes.push(box);

        ctx.save();
        drawRoundedRect(ctx, bx, by, boxW, boxH, 6);
        ctx.fillStyle = pillBg;
        ctx.fill();
        ctx.lineWidth = isActive ? 1.5 : 1;
        ctx.strokeStyle = isActive ? (n.color_hex || "#2563eb") : pillBorder;
        ctx.stroke();

        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillStyle = labelColor;
        ctx.fillText(label, sp.x, by + boxH / 2 + 0.5);
        ctx.restore();
      }
    }

    _hitNode(wx, wy, extraPx = 5) {
      for (let i = this.nodes.length - 1; i >= 0; i--) {
        const n = this.nodes[i];
        if (Math.hypot(wx - n.x, wy - n.y) <= n.radius + extraPx / this.transform.scale) {
          return n;
        }
      }
      return null;
    }

    _hitEdge(wx, wy, extraPx = 9) {
      const activeNodeId = this.hoverNode ? this.hoverNode.topic_id : this.selectedNodeId;
      let best = null;
      let bestDist = extraPx / this.transform.scale;
      for (const e of this.edges) {
        if (!this._isEdgeVisible(e, activeNodeId)) continue;
        const { cx, cy } = this._edgeControlPoint(e);
        for (let step = 1; step <= 11; step++) {
          const t = step / 12;
          const omt = 1 - t;
          const px = omt * omt * e.a.x + 2 * omt * t * cx + t * t * e.b.x;
          const py = omt * omt * e.a.y + 2 * omt * t * cy + t * t * e.b.y;
          const d = Math.hypot(wx - px, wy - py);
          if (d < bestDist) {
            bestDist = d;
            best = e;
          }
        }
      }
      return best;
    }

    _bindEvents() {
      this.canvas.addEventListener("mousedown", (ev) => {
        const rect = this.canvas.getBoundingClientRect();
        const sx = ev.clientX - rect.left;
        const sy = ev.clientY - rect.top;
        const wPos = this._screenToWorld(sx, sy);
        const hitN = this._hitNode(wPos.x, wPos.y);
        this.pointerMoved = false;
        if (hitN) {
          this.dragNode = hitN;
          this._restartSim(0.25);
        } else {
          this.isPanning = true;
          this.panStart = { x: sx - this.transform.x, y: sy - this.transform.y };
        }
      });

      window.addEventListener("mousemove", (ev) => {
        const rect = this.canvas.getBoundingClientRect();
        const sx = ev.clientX - rect.left;
        const sy = ev.clientY - rect.top;
        const wPos = this._screenToWorld(sx, sy);

        if (this.dragNode) {
          this.pointerMoved = true;
          this.dragNode.x = wPos.x;
          this.dragNode.y = wPos.y;
          this.dragNode.vx = 0;
          this.dragNode.vy = 0;
          this._draw();
          return;
        }
        if (this.isPanning) {
          this.pointerMoved = true;
          this.transform.x = sx - this.panStart.x;
          this.transform.y = sy - this.panStart.y;
          this._draw();
          return;
        }

        if (sx < 0 || sy < 0 || sx > rect.width || sy > rect.height) {
          this.tooltip.classList.add("hidden");
          return;
        }

        const hitN = this._hitNode(wPos.x, wPos.y);
        const hitE = hitN ? null : this._hitEdge(wPos.x, wPos.y);
        if (hitN !== this.hoverNode || hitE !== this.hoverEdge) {
          this.hoverNode = hitN;
          this.hoverEdge = hitE;
          this.canvas.style.cursor = hitN || hitE ? "pointer" : "grab";
          this._draw();
        }

        if (hitN) {
          this.tooltip.innerHTML = `<strong>${this._topicLabel(hitN)}</strong><br/>FR: ${hitN.label_fr}<br/>ES: ${hitN.label_es}<br/>EL: ${hitN.label_el}<br/><span class="muted">${hitN.filtered_verse_count} versets</span>`;
          this.tooltip.style.left = `${Math.min(rect.width - 280, sx + 14)}px`;
          this.tooltip.style.top = `${Math.min(rect.height - 105, sy + 14)}px`;
          this.tooltip.classList.remove("hidden");
        } else if (hitE) {
          const relInfo = hitE.relation_type ? `<br/><em>[${hitE.relation_type}]</em> ${hitE.rationale_fr || ""}` : "";
          this.tooltip.innerHTML = `<strong>${this._topicLabel(hitE.a)} ⇄ ${this._topicLabel(hitE.b)}</strong><br/>${hitE.shared_verses} versets partagés · PMI ${hitE.pmi}${relInfo}`;
          this.tooltip.style.left = `${Math.min(rect.width - 300, sx + 14)}px`;
          this.tooltip.style.top = `${Math.min(rect.height - 110, sy + 14)}px`;
          this.tooltip.classList.remove("hidden");
        } else {
          this.tooltip.classList.add("hidden");
        }
      });

      window.addEventListener("mouseup", (ev) => {
        if (this.dragNode && !this.pointerMoved) {
          this.selectedNodeId = this.dragNode.topic_id;
          this.selectedEdgeKey = null;
          this.callbacks.onSelectNode(this.dragNode);
          this._draw();
        } else if (this.isPanning && !this.pointerMoved) {
          const rect = this.canvas.getBoundingClientRect();
          const wPos = this._screenToWorld(ev.clientX - rect.left, ev.clientY - rect.top);
          const hitE = this._hitEdge(wPos.x, wPos.y);
          if (hitE) {
            this.selectedEdgeKey = hitE.key;
            this.selectedNodeId = null;
            this.callbacks.onSelectEdge(hitE);
            this._draw();
          }
        }
        this.dragNode = null;
        this.isPanning = false;
      });

      this.canvas.addEventListener(
        "wheel",
        (ev) => {
          ev.preventDefault();
          const rect = this.canvas.getBoundingClientRect();
          const sx = ev.clientX - rect.left;
          const sy = ev.clientY - rect.top;
          const factor = ev.deltaY < 0 ? 1.12 : 0.89;
          const nextScale = Math.max(0.25, Math.min(3.6, this.transform.scale * factor));
          const ratio = nextScale / this.transform.scale;
          this.transform.x = sx - (sx - this.transform.x) * ratio;
          this.transform.y = sy - (sy - this.transform.y) * ratio;
          this.transform.scale = nextScale;
          this._draw();
        },
        { passive: false }
      );

      // Interactions tactiles mobile : tap nœud/arête, glisser, pincer pour zoomer
      this.touchStartScreen = null;
      this.lastTapScreen = null;
      this.pinchPrevDist = 0;
      this.pinchPrevMid = null;

      this.canvas.addEventListener(
        "touchstart",
        (ev) => {
          const rect = this.canvas.getBoundingClientRect();
          if (ev.touches.length === 2) {
            ev.preventDefault();
            this.dragNode = null;
            this.isPanning = false;
            this.pointerMoved = true;
            const t0 = ev.touches[0];
            const t1 = ev.touches[1];
            this.pinchPrevDist = Math.hypot(t1.clientX - t0.clientX, t1.clientY - t0.clientY);
            this.pinchPrevMid = {
              x: (t0.clientX + t1.clientX) / 2 - rect.left,
              y: (t0.clientY + t1.clientY) / 2 - rect.top,
            };
            return;
          }
          if (ev.touches.length === 1) {
            this.pinchPrevDist = 0;
            this.pinchPrevMid = null;
            const t0 = ev.touches[0];
            const sx = t0.clientX - rect.left;
            const sy = t0.clientY - rect.top;
            const wPos = this._screenToWorld(sx, sy);
            const hitN = this._hitNode(wPos.x, wPos.y, 14);
            this.touchStartScreen = { x: sx, y: sy };
            this.lastTapScreen = { x: sx, y: sy };
            this.pointerMoved = false;
            if (hitN) {
              this.dragNode = hitN;
              this._restartSim(0.22);
            } else {
              this.isPanning = true;
              this.panStart = { x: sx - this.transform.x, y: sy - this.transform.y };
            }
          }
        },
        { passive: false }
      );

      this.canvas.addEventListener(
        "touchmove",
        (ev) => {
          const rect = this.canvas.getBoundingClientRect();
          if (ev.touches.length === 2) {
            ev.preventDefault();
            const t0 = ev.touches[0];
            const t1 = ev.touches[1];
            const dist = Math.hypot(t1.clientX - t0.clientX, t1.clientY - t0.clientY);
            const mid = {
              x: (t0.clientX + t1.clientX) / 2 - rect.left,
              y: (t0.clientY + t1.clientY) / 2 - rect.top,
            };
            if (this.pinchPrevDist > 0 && this.pinchPrevMid) {
              const factor = dist / this.pinchPrevDist;
              const nextScale = Math.max(0.25, Math.min(3.6, this.transform.scale * factor));
              const ratio = nextScale / this.transform.scale;
              this.transform.x = mid.x - (mid.x - this.transform.x) * ratio + (mid.x - this.pinchPrevMid.x);
              this.transform.y = mid.y - (mid.y - this.transform.y) * ratio + (mid.y - this.pinchPrevMid.y);
              this.transform.scale = nextScale;
              this._draw();
            }
            this.pinchPrevDist = dist;
            this.pinchPrevMid = mid;
            return;
          }
          if (ev.touches.length === 1) {
            ev.preventDefault();
            const t0 = ev.touches[0];
            const sx = t0.clientX - rect.left;
            const sy = t0.clientY - rect.top;
            this.lastTapScreen = { x: sx, y: sy };
            if (
              this.touchStartScreen &&
              Math.hypot(sx - this.touchStartScreen.x, sy - this.touchStartScreen.y) > 8
            ) {
              this.pointerMoved = true;
            }
            if (this.dragNode && this.pointerMoved) {
              const wPos = this._screenToWorld(sx, sy);
              this.dragNode.x = wPos.x;
              this.dragNode.y = wPos.y;
              this.dragNode.vx = 0;
              this.dragNode.vy = 0;
              this._draw();
            } else if (this.isPanning) {
              this.transform.x = sx - this.panStart.x;
              this.transform.y = sy - this.panStart.y;
              this._draw();
            }
          }
        },
        { passive: false }
      );

      this.canvas.addEventListener("touchend", (ev) => {
        if (ev.touches.length === 0) {
          if (!this.pointerMoved && this.lastTapScreen) {
            if (this.dragNode) {
              this.selectedNodeId = this.dragNode.topic_id;
              this.selectedEdgeKey = null;
              this.callbacks.onSelectNode(this.dragNode);
              this._draw();
            } else {
              const wPos = this._screenToWorld(this.lastTapScreen.x, this.lastTapScreen.y);
              const hitE = this._hitEdge(wPos.x, wPos.y, 16);
              if (hitE) {
                this.selectedEdgeKey = hitE.key;
                this.selectedNodeId = null;
                this.callbacks.onSelectEdge(hitE);
                this._draw();
              }
            }
          }
          this.dragNode = null;
          this.isPanning = false;
          this.pinchPrevDist = 0;
          this.pinchPrevMid = null;
          this.touchStartScreen = null;
        }
      });

      this.canvas.addEventListener("touchcancel", () => {
        this.dragNode = null;
        this.isPanning = false;
        this.pinchPrevDist = 0;
        this.pinchPrevMid = null;
        this.touchStartScreen = null;
      });
    }
  }

  window.TopicGraphCanvas = TopicGraphCanvas;
})();
