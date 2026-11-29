(function () {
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

    setData(nodes, edges) {
      const w = this.canvas.clientWidth || 800;
      const h = this.canvas.clientHeight || 540;
      const maxVc = Math.max(1, ...nodes.map((n) => n.filtered_verse_count || 1));

      this.nodeMap.clear();
      this.adj.clear();

      // Disposition initiale circulaire par domaine pour stabiliser vite sans jitter
      const domainIndex = new Map();
      let dCount = 0;
      nodes.forEach((n) => {
        if (!domainIndex.has(n.domain_id)) {
          domainIndex.set(n.domain_id, dCount++);
        }
      });

      this.nodes = nodes.map((n, idx) => {
        const prev = this.nodeMap.get(n.topic_id);
        const angle = ((domainIndex.get(n.domain_id) || 0) / Math.max(1, dCount)) * Math.PI * 2 + (idx % 7) * 0.14;
        const radSpread = n.is_focus ? 0 : 120 + (idx % 5) * 32;
        const radius = 8 + Math.sqrt((n.filtered_verse_count || 1) / maxVc) * 18;
        const node = {
          ...n,
          x: prev ? prev.x : w / 2 + Math.cos(angle) * radSpread,
          y: prev ? prev.y : h / 2 + Math.sin(angle) * radSpread,
          vx: 0,
          vy: 0,
          radius: n.is_focus ? Math.max(24, radius + 4) : radius,
        };
        this.nodeMap.set(node.topic_id, node);
        this.adj.set(node.topic_id, new Set());
        return node;
      });

      this.edges = [];
      const maxShared = Math.max(1, ...edges.map((e) => e.shared_verses || 1));
      edges.forEach((e) => {
        const a = this.nodeMap.get(e.source);
        const b = this.nodeMap.get(e.target);
        if (!a || !b) return;
        this.adj.get(a.topic_id).add(b.topic_id);
        this.adj.get(b.topic_id).add(a.topic_id);
        this.edges.push({
          ...e,
          a,
          b,
          weightNorm: (e.shared_verses || 1) / maxShared,
          key: `${a.topic_id}-${b.topic_id}`,
        });
      });

      this.resetTransform();
      this.energy = 1.0;
      if (!this.simRunning) {
        this.simRunning = true;
        requestAnimationFrame(() => this._tick());
      }
    }

    resetTransform() {
      this.transform = { x: 0, y: 0, scale: 1 };
      this._draw();
    }

    _resize() {
      const rect = this.canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const w = Math.max(320, rect.width || 720);
      const h = Math.max(460, rect.height || 540);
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

    _topicLabel(n) {
      return n[`label_${this.uiLang}`] || n.label_fr || n.label_en;
    }

    _tick() {
      if (this.nodes.length === 0) {
        this.simRunning = false;
        this._draw();
        return;
      }

      const w = this.canvas.clientWidth || 800;
      const h = this.canvas.clientHeight || 540;
      const cx = w / 2;
      const cy = h / 2;

      // Répulsion entre nœuds
      const nCount = this.nodes.length;
      const repulse = 1850;
      for (let i = 0; i < nCount; i++) {
        const n1 = this.nodes[i];
        for (let j = i + 1; j < nCount; j++) {
          const n2 = this.nodes[j];
          let dx = n2.x - n1.x;
          let dy = n2.y - n1.y;
          let distSq = dx * dx + dy * dy;
          if (distSq < 1) {
            dx = 0.5;
            dy = 0.5;
            distSq = 0.5;
          }
          const minDist = n1.radius + n2.radius + 14;
          const force = (repulse / distSq) + (distSq < minDist * minDist ? 1.8 : 0);
          const dist = Math.sqrt(distSq);
          const fx = (dx / dist) * force * 0.08;
          const fy = (dy / dist) * force * 0.08;
          n1.vx -= fx;
          n1.vy -= fy;
          n2.vx += fx;
          n2.vy += fy;
        }
      }

      // Attraction des arêtes
      for (const e of this.edges) {
        const dx = e.b.x - e.a.x;
        const dy = e.b.y - e.a.y;
        const dist = Math.max(1, Math.hypot(dx, dy));
        const targetLen = 145 - e.weightNorm * 55;
        const pull = (dist - targetLen) * (0.015 + e.weightNorm * 0.025);
        const fx = (dx / dist) * pull;
        const fy = (dy / dist) * pull;
        e.a.vx += fx;
        e.a.vy += fy;
        e.b.vx -= fx;
        e.b.vy -= fy;
      }

      // Gravité douce vers le centre & intégration
      let motion = 0;
      for (const n of this.nodes) {
        if (this.dragNode === n) continue;
        const gPull = n.is_focus ? 0.06 : 0.014;
        n.vx = (n.vx + (cx - n.x) * gPull) * 0.82;
        n.vy = (n.vy + (cy - n.y) * gPull) * 0.82;
        n.x += Math.max(-14, Math.min(14, n.vx));
        n.y += Math.max(-14, Math.min(14, n.vy));
        motion += Math.abs(n.vx) + Math.abs(n.vy);
      }

      this._draw();
      this.energy *= 0.985;
      if (motion > 0.35 || this.energy > 0.03 || this.dragNode) {
        requestAnimationFrame(() => this._tick());
      } else {
        this.simRunning = false;
      }
    }

    _draw() {
      const ctx = this.ctx;
      const w = this.canvas.clientWidth || 800;
      const h = this.canvas.clientHeight || 540;
      ctx.clearRect(0, 0, w, h);

      const isDark = document.documentElement.getAttribute("data-theme") === "dark";
      const labelColor = isDark ? "#e5e9f0" : "#1c1917";
      const edgeBase = isDark ? "rgba(148,163,184,0.22)" : "rgba(71,85,105,0.22)";

      ctx.save();
      ctx.translate(this.transform.x, this.transform.y);
      ctx.scale(this.transform.scale, this.transform.scale);

      const activeNodeId = this.hoverNode ? this.hoverNode.topic_id : this.selectedNodeId;
      const activeNeighbors = activeNodeId ? (this.adj.get(activeNodeId) || new Set()) : null;

      // Arêtes
      for (const e of this.edges) {
        const isHighlighted =
          (this.hoverEdge && this.hoverEdge.key === e.key) ||
          this.selectedEdgeKey === e.key ||
          (activeNodeId && (e.source === activeNodeId || e.target === activeNodeId));

        ctx.beginPath();
        ctx.moveTo(e.a.x, e.a.y);
        ctx.lineTo(e.b.x, e.b.y);
        if (isHighlighted) {
          ctx.strokeStyle = isDark ? "rgba(96, 165, 250, 0.88)" : "rgba(29, 78, 216, 0.82)";
          ctx.lineWidth = 1.6 + e.weightNorm * 3.8;
        } else {
          ctx.strokeStyle = activeNodeId ? "rgba(148,163,184,0.08)" : edgeBase;
          ctx.lineWidth = 0.8 + e.weightNorm * 2.4;
        }
        ctx.stroke();
      }

      // Nœuds
      for (const n of this.nodes) {
        const dimmed =
          activeNodeId &&
          n.topic_id !== activeNodeId &&
          !(activeNeighbors && activeNeighbors.has(n.topic_id));

        ctx.globalAlpha = dimmed ? 0.24 : 1.0;
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.radius, 0, Math.PI * 2);
        ctx.fillStyle = n.color_hex || "#2563eb";
        ctx.fill();

        if (n.topic_id === this.selectedNodeId || n.is_focus || (this.hoverNode && this.hoverNode.topic_id === n.topic_id)) {
          ctx.lineWidth = 3;
          ctx.strokeStyle = isDark ? "#ffffff" : "#111827";
          ctx.stroke();
        } else {
          ctx.lineWidth = 1.2;
          ctx.strokeStyle = "rgba(255,255,255,0.7)";
          ctx.stroke();
        }

        // Étiquette lisible (toujours visible pour les plus gros nœuds ou si zoomé / survolé)
        const showLabel =
          n.radius >= 11.5 ||
          this.transform.scale > 1.25 ||
          n.topic_id === activeNodeId ||
          (activeNeighbors && activeNeighbors.has(n.topic_id));
        if (showLabel) {
          const text = this._topicLabel(n);
          ctx.font = n.radius >= 15 || n.topic_id === activeNodeId ? "600 12px sans-serif" : "500 10.5px sans-serif";
          ctx.textAlign = "center";
          ctx.fillStyle = labelColor;
          ctx.fillText(text.slice(0, 26), n.x, n.y + n.radius + 13);
        }
      }

      ctx.globalAlpha = 1.0;
      ctx.restore();
    }

    _hitNode(wx, wy) {
      for (let i = this.nodes.length - 1; i >= 0; i--) {
        const n = this.nodes[i];
        if (Math.hypot(wx - n.x, wy - n.y) <= n.radius + 4) {
          return n;
        }
      }
      return null;
    }

    _hitEdge(wx, wy) {
      let best = null;
      let bestDist = 7 / this.transform.scale;
      for (const e of this.edges) {
        const dx = e.b.x - e.a.x;
        const dy = e.b.y - e.a.y;
        const lenSq = dx * dx + dy * dy;
        if (lenSq < 1) continue;
        const t = ((wx - e.a.x) * dx + (wy - e.a.y) * dy) / lenSq;
        if (t < 0.08 || t > 0.92) continue;
        const px = e.a.x + t * dx;
        const py = e.a.y + t * dy;
        const d = Math.hypot(wx - px, wy - py);
        if (d < bestDist) {
          bestDist = d;
          best = e;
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
          if (!this.simRunning) {
            this.simRunning = true;
            requestAnimationFrame(() => this._tick());
          }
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
          this.tooltip.style.left = `${Math.min(rect.width - 260, sx + 12)}px`;
          this.tooltip.style.top = `${Math.min(rect.height - 90, sy + 12)}px`;
          this.tooltip.classList.remove("hidden");
        } else if (hitE) {
          this.tooltip.innerHTML = `<strong>${this._topicLabel(hitE.a)} ⇄ ${this._topicLabel(hitE.b)}</strong><br/>${hitE.shared_verses} versets en commun · Jaccard ${hitE.jaccard}`;
          this.tooltip.style.left = `${Math.min(rect.width - 260, sx + 12)}px`;
          this.tooltip.style.top = `${Math.min(rect.height - 80, sy + 12)}px`;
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
          const nextScale = Math.max(0.35, Math.min(3.4, this.transform.scale * factor));
          const ratio = nextScale / this.transform.scale;
          this.transform.x = sx - (sx - this.transform.x) * ratio;
          this.transform.y = sy - (sy - this.transform.y) * ratio;
          this.transform.scale = nextScale;
          this._draw();
        },
        { passive: false }
      );
    }
  }

  window.TopicGraphCanvas = TopicGraphCanvas;
})();
