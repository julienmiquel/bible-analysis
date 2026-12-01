/**
 * ConceptSpace3DCanvas — Moteur 3D Canvas HTML5 sans dépendance externe.
 * Orbite tactile/souris, inertie, tri en profondeur, ombrage sphérique et ponts cosinus.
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

  class ConceptSpace3DCanvas {
    constructor(canvas, tooltipEl, callbacks = {}) {
      this.canvas = canvas;
      this.ctx = canvas.getContext("2d");
      this.tooltip = tooltipEl;
      this.cb = callbacks;

      this.uiLang = "fr";
      this.colorBy = "domain"; // "domain" | "tradition" | "cluster"
      this.showEdges = true;
      this.searchQuery = "";
      this.autoRotate = false;

      this.points = [];
      this.edges = [];
      this.clusters = [];
      this.pointByKey = new Map();
      this.neighborsByKey = new Map();

      this.selectedKey = null;
      this.hoveredKey = null;

      this.yaw = 0.58;
      this.pitch = 0.34;
      this.zoom = 1.0;
      this.panX = 0;
      this.panY = 0;
      this.velYaw = 0;
      this.velPitch = 0;

      this.flyAnim = null;
      this._rafId = 0;
      this._needsDraw = true;
      this._projected = [];

      this._resize();
      window.addEventListener("resize", () => {
        this._resize();
        this.requestDraw();
      });
      this._bindInteractions();
      this._loop();
    }

    _key(etype, eid) {
      return `${etype}:${eid}`;
    }

    _label(pt) {
      if (!pt) return "";
      return pt[`label_${this.uiLang}`] || pt.label_fr || pt.label_en || pt.id || "";
    }

    _pointColor(pt) {
      if (this.colorBy === "tradition") return pt.tradition_color || pt.color_hex || "#64748b";
      if (this.colorBy === "cluster") return pt.cluster_color || pt.color_hex || "#2563eb";
      return pt.color_hex || "#2563eb";
    }

    setUiLang(lang) {
      this.uiLang = lang || "fr";
      this.requestDraw();
    }

    setColorBy(mode) {
      this.colorBy = mode || "domain";
      this.requestDraw();
    }

    setShowEdges(show) {
      this.showEdges = Boolean(show);
      this.requestDraw();
    }

    setSearchQuery(q) {
      this.searchQuery = String(q || "").trim().toLowerCase();
      this.requestDraw();
    }

    setAutoRotate(enabled) {
      this.autoRotate = Boolean(enabled);
      this.requestDraw();
    }

    setSelected(entityType, entityId) {
      this.selectedKey = entityType && entityId ? this._key(entityType, entityId) : null;
      this.requestDraw();
    }

    setData(spaceData) {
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

      if (this.selectedKey && !this.pointByKey.has(this.selectedKey)) {
        this.selectedKey = null;
      }
      if (spaceData && spaceData.query_seed) {
        const sk = this._key(spaceData.query_seed.entity_type, spaceData.query_seed.id);
        const pt = this.pointByKey.get(sk);
        if (pt) {
          this.selectedKey = sk;
          this.flyToPoint(pt);
        }
      }
      this.requestDraw();
    }

    fitToScreen() {
      this.yaw = 0.58;
      this.pitch = 0.34;
      this.zoom = 1.0;
      this.panX = 0;
      this.panY = 0;
      this.velYaw = 0;
      this.velPitch = 0;
      this.flyAnim = null;
      this.requestDraw();
    }

    zoomBy(factor) {
      this.zoom = Math.max(0.45, Math.min(4.2, this.zoom * factor));
      this.requestDraw();
    }

    flyToPoint(pt) {
      if (!pt) return;
      const targetYaw = -Math.atan2(pt.x, Math.max(0.0001, pt.z));
      const rHoriz = Math.hypot(pt.x, pt.z);
      const targetPitch = Math.max(-1.25, Math.min(1.25, Math.atan2(pt.y, Math.max(0.15, rHoriz))));
      this.flyAnim = {
        startYaw: this.yaw,
        startPitch: this.pitch,
        startZoom: this.zoom,
        startPanX: this.panX,
        startPanY: this.panY,
        targetYaw,
        targetPitch,
        targetZoom: Math.max(this.zoom, 1.35),
        t0: performance.now(),
        dur: 520,
      };
      this.velYaw = 0;
      this.velPitch = 0;
      this.requestDraw();
    }

    _resize() {
      const rect = this.canvas.getBoundingClientRect();
      const w = Math.max(280, Math.round(rect.width || this.canvas.parentElement?.clientWidth || 720));
      const h = Math.max(260, Math.round(rect.height || 520));
      const dpr = Math.min(2.0, window.devicePixelRatio || 1);
      this.width = w;
      this.height = h;
      this.dpr = dpr;
      this.canvas.width = Math.round(w * dpr);
      this.canvas.height = Math.round(h * dpr);
    }

    requestDraw() {
      this._needsDraw = true;
    }

    _loop() {
      const tick = (now) => {
        let active = this._needsDraw;
        if (this.flyAnim) {
          const p = Math.min(1, (now - this.flyAnim.t0) / this.flyAnim.dur);
          const ease = 1 - Math.pow(1 - p, 3);
          let dy = this.flyAnim.targetYaw - this.flyAnim.startYaw;
          while (dy > Math.PI) dy -= Math.PI * 2;
          while (dy < -Math.PI) dy += Math.PI * 2;
          this.yaw = this.flyAnim.startYaw + dy * ease;
          this.pitch = this.flyAnim.startPitch + (this.flyAnim.targetPitch - this.flyAnim.startPitch) * ease;
          this.zoom = this.flyAnim.startZoom + (this.flyAnim.targetZoom - this.flyAnim.startZoom) * ease;
          this.panX = this.flyAnim.startPanX * (1 - ease);
          this.panY = this.flyAnim.startPanY * (1 - ease);
          if (p >= 1) this.flyAnim = null;
          active = true;
        } else {
          if (this.autoRotate) {
            this.yaw += 0.0032;
            active = true;
          }
          if (Math.abs(this.velYaw) > 0.0002 || Math.abs(this.velPitch) > 0.0002) {
            this.yaw += this.velYaw;
            this.pitch = Math.max(-1.45, Math.min(1.45, this.pitch + this.velPitch));
            this.velYaw *= 0.91;
            this.velPitch *= 0.91;
            active = true;
          }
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

    _draw() {
      const ctx = this.ctx;
      const w = this.width;
      const h = this.height;
      if (!w || !h) return;

      ctx.save();
      ctx.scale(this.dpr, this.dpr);

      const isDark = document.documentElement.getAttribute("data-theme") === "dark";
      const bgGrad = ctx.createRadialGradient(w * 0.5, h * 0.45, 20, w * 0.5, h * 0.5, Math.max(w, h) * 0.72);
      if (isDark) {
        bgGrad.addColorStop(0, "#111c36");
        bgGrad.addColorStop(1, "#070c18");
      } else {
        bgGrad.addColorStop(0, "#ffffff");
        bgGrad.addColorStop(1, "#eef3fa");
      }
      ctx.fillStyle = bgGrad;
      ctx.fillRect(0, 0, w, h);

      // Anneau équatorial 3D discret & trièdre d'axes
      ctx.lineWidth = 1;
      ctx.strokeStyle = isDark ? "rgba(148,163,184,0.14)" : "rgba(100,116,139,0.14)";
      ctx.beginPath();
      for (let i = 0; i <= 64; i++) {
        const ang = (i / 64) * Math.PI * 2;
        const p = this._project(Math.cos(ang) * 1.1, 0, Math.sin(ang) * 1.1);
        if (i === 0) ctx.moveTo(p.sx, p.sy);
        else ctx.lineTo(p.sx, p.sy);
      }
      ctx.stroke();

      const origin = this._project(0, 0, 0);
      const axes = [
        [1.18, 0, 0, "X"],
        [0, 1.18, 0, "Y"],
        [0, 0, 1.18, "Z"],
      ];
      ctx.font = "600 10px -apple-system, BlinkMacSystemFont, sans-serif";
      for (const [ax, ay, az, lbl] of axes) {
        const end = this._project(ax, ay, az);
        ctx.strokeStyle = isDark ? "rgba(148,163,184,0.22)" : "rgba(100,116,139,0.2)";
        ctx.beginPath();
        ctx.moveTo(origin.sx, origin.sy);
        ctx.lineTo(end.sx, end.sy);
        ctx.stroke();
        ctx.fillStyle = isDark ? "rgba(148,163,184,0.5)" : "rgba(100,116,139,0.55)";
        ctx.fillText(lbl, end.sx + 4, end.sy + 3);
      }

      if (!this.points.length) {
        ctx.fillStyle = isDark ? "#94a3b8" : "#475569";
        ctx.font = "500 14px -apple-system, BlinkMacSystemFont, sans-serif";
        ctx.textAlign = "center";
        ctx.fillText("Aucun point 3D dans ce filtre.", w / 2, h / 2);
        ctx.restore();
        return;
      }

      const activeFocus = this.hoveredKey || this.selectedKey;
      const focusNbrs = activeFocus ? this.neighborsByKey.get(activeFocus) : null;
      const q = this.searchQuery;

      const projMap = new Map();
      const projected = [];
      for (const pt of this.points) {
        const key = this._key(pt.entity_type, pt.id);
        const pr = this._project(pt.x, pt.y, pt.z);
        const baseR =
          pt.entity_type === "book"
            ? 5.2 + Math.sqrt(Math.max(1, pt.weight)) * 0.12
            : pt.entity_type === "persona"
              ? 6.4
              : pt.entity_type === "chapter"
                ? 3.1 + Math.sqrt(Math.max(1, pt.weight)) * 0.28
                : 3.4 + Math.sqrt(Math.max(1, pt.weight)) * 0.16;
        const rad = Math.max(2.6, Math.min(13.5, baseR * (3.25 / pr.depth) * Math.min(1.4, Math.sqrt(this.zoom))));
        const item = { pt, key, sx: pr.sx, sy: pr.sy, depth: pr.depth, rad };
        projMap.set(key, item);
        projected.push(item);
      }

      // Arêtes cosinus en 3D
      if (this.showEdges && this.edges.length) {
        for (const e of this.edges) {
          const ka = this._key(e.source_type, e.source_id);
          const kb = this._key(e.target_type, e.target_id);
          const pa = projMap.get(ka);
          const pb = projMap.get(kb);
          if (!pa || !pb) continue;
          const isHighlight = activeFocus && (ka === activeFocus || kb === activeFocus);
          if (activeFocus && !isHighlight) {
            ctx.strokeStyle = isDark ? "rgba(148,163,184,0.04)" : "rgba(100,116,139,0.05)";
            ctx.lineWidth = 0.7;
          } else if (isHighlight) {
            ctx.strokeStyle = isDark ? "rgba(56,189,248,0.8)" : "rgba(37,99,235,0.75)";
            ctx.lineWidth = 1.8;
          } else {
            const alpha = Math.max(0.08, Math.min(0.32, (e.cosine_sim - 0.5) * 0.7));
            ctx.strokeStyle = isDark ? `rgba(148,163,184,${alpha})` : `rgba(71,85,105,${alpha * 0.85})`;
            ctx.lineWidth = 1.0;
          }
          ctx.beginPath();
          ctx.moveTo(pa.sx, pa.sy);
          ctx.lineTo(pb.sx, pb.sy);
          ctx.stroke();
        }
      }

      // Tri du fond vers le premier plan (Z-buffer du peintre)
      projected.sort((a, b) => b.depth - a.depth);
      this._projected = projected;

      const labelCandidates = [];
      for (const item of projected) {
        const { pt, key, sx, sy, rad } = item;
        if (sx < -40 || sx > w + 40 || sy < -40 || sy > h + 40) continue;

        const lbl = this._label(pt);
        const matchesText = q && lbl.toLowerCase().includes(q);
        const simHit = q && pt.query_sim >= 0.72;
        const isSel = key === this.selectedKey;
        const isHov = key === this.hoveredKey;
        const isNbr = focusNbrs && focusNbrs.has(key);

        let dim = false;
        if (activeFocus && !isSel && !isHov && !isNbr) dim = true;
        if (q && !matchesText && !simHit && !isSel && !isHov) dim = true;

        const hex = this._pointColor(pt);
        const rgb = hexToRgb(hex);
        const depthFade = Math.max(0.42, Math.min(1.0, 2.75 / item.depth));
        ctx.globalAlpha = dim ? 0.16 : depthFade;

        if (isSel || isHov || matchesText) {
          ctx.beginPath();
          ctx.arc(sx, sy, rad + 4.5, 0, Math.PI * 2);
          ctx.strokeStyle = isSel ? "#f59e0b" : "#38bdf8";
          ctx.lineWidth = 2.2;
          ctx.stroke();
        }

        if (pt.entity_type === "persona") {
          // Losange doré / distinctif pour les personnages & penseurs
          const dr = rad * 1.15;
          ctx.beginPath();
          ctx.moveTo(sx, sy - dr);
          ctx.lineTo(sx + dr, sy);
          ctx.lineTo(sx, sy + dr);
          ctx.lineTo(sx - dr, sy);
          ctx.closePath();
          ctx.fillStyle = hex;
          ctx.fill();
          ctx.strokeStyle = isDark ? "#fef08a" : "#78350f";
          ctx.lineWidth = 1.1;
          ctx.stroke();
        } else {
          // Sphère 3D ombrée
          const sph = ctx.createRadialGradient(
            sx - rad * 0.34,
            sy - rad * 0.34,
            rad * 0.12,
            sx,
            sy,
            rad
          );
          sph.addColorStop(0, shadeColor(rgb, 1.45));
          sph.addColorStop(0.58, hex);
          sph.addColorStop(1, shadeColor(rgb, 0.55));
          ctx.beginPath();
          ctx.arc(sx, sy, rad, 0, Math.PI * 2);
          ctx.fillStyle = sph;
          ctx.fill();
        }

        if (!dim || isSel || isHov) {
          const prio =
            (isSel ? 1e7 : 0) +
            (isHov ? 5e6 : 0) +
            (matchesText ? 2e6 : 0) +
            (isNbr ? 4e5 : 0) +
            (pt.query_sim || 0) * 1e5 +
            pt.weight * 10 -
            item.depth * 20;
          labelCandidates.push({ item, lbl, prio, isSel, isHov, matchesText });
        }
      }
      ctx.globalAlpha = 1;

      // Étiquettes anti-chevauchement des nœuds majeurs & voisins
      labelCandidates.sort((a, b) => b.prio - a.prio);
      const boxes = [];
      ctx.font = "600 11px -apple-system, BlinkMacSystemFont, sans-serif";
      const maxLabels = Math.min(48, Math.max(16, Math.floor((w * h) / 14000)));
      let drawn = 0;

      for (const cand of labelCandidates) {
        if (drawn >= maxLabels && !cand.isSel && !cand.isHov && !cand.matchesText) break;
        const { sx, sy, rad } = cand.item;
        const shortLbl = cand.lbl.length > 26 ? `${cand.lbl.slice(0, 24)}…` : cand.lbl;
        const tw = ctx.measureText(shortLbl).width;
        const bw = tw + 10;
        const bh = 18;
        const bx = sx - bw * 0.5;
        const by = sy - rad - bh - 4;
        if (bx < 4 || bx + bw > w - 4 || by < 4 || by + bh > h - 4) continue;

        let overlaps = false;
        if (!cand.isSel && !cand.isHov) {
          for (const b of boxes) {
            if (bx < b.x + b.w + 3 && bx + bw + 3 > b.x && by < b.y + b.h + 2 && by + bh + 2 > b.y) {
              overlaps = true;
              break;
            }
          }
        }
        if (overlaps) continue;
        boxes.push({ x: bx, y: by, w: bw, h: bh });
        drawn++;

        ctx.fillStyle = cand.isSel
          ? "rgba(245, 158, 11, 0.94)"
          : isDark
            ? "rgba(15, 23, 42, 0.84)"
            : "rgba(255, 255, 255, 0.88)";
        ctx.strokeStyle = cand.isSel || cand.isHov ? "#f59e0b" : isDark ? "rgba(148,163,184,0.3)" : "rgba(148,163,184,0.45)";
        ctx.lineWidth = 1;
        ctx.beginPath();
        if (ctx.roundRect) ctx.roundRect(bx, by, bw, bh, 6);
        else ctx.rect(bx, by, bw, bh);
        ctx.fill();
        ctx.stroke();

        ctx.fillStyle = cand.isSel ? "#0f172a" : isDark ? "#f1f5f9" : "#0f172a";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(shortLbl, sx, by + bh * 0.5 + 0.5);
      }

      ctx.restore();
    }

    _hitTest(cx, cy) {
      // Itère de l'avant-plan vers l'arrière (inverse du tri)
      for (let i = this._projected.length - 1; i >= 0; i--) {
        const it = this._projected[i];
        const hitR = Math.max(9, it.rad + 5);
        if (Math.hypot(cx - it.sx, cy - it.sy) <= hitR) {
          return it;
        }
      }
      return null;
    }

    _updateTooltip(hit, cx, cy) {
      if (!this.tooltip) return;
      if (!hit) {
        this.tooltip.classList.add("hidden");
        return;
      }
      const p = hit.pt;
      const typeLabels = { topic: "Concept", chapter: "Chapitre", book: "Livre", persona: "Penseur" };
      const simTxt = p.query_sim > 0 ? ` · sim ${Math.round(p.query_sim * 100)}%` : "";
      this.tooltip.innerHTML =
        `<strong>${this._label(p)}</strong><br/>` +
        `<span class="muted">${typeLabels[p.entity_type] || p.entity_type} · ${p.weight} versets · cluster ${p.cluster_id}${simTxt}</span>`;
      this.tooltip.style.left = `${Math.min(this.width - 210, Math.max(10, cx + 12))}px`;
      this.tooltip.style.top = `${Math.min(this.height - 54, Math.max(10, cy + 12))}px`;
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
          this.requestDraw();
        }
        this._updateTooltip(hit, cx, cy);
      });

      this.canvas.addEventListener("mouseleave", () => {
        this.hoveredKey = null;
        this._updateTooltip(null, 0, 0);
        this.requestDraw();
      });

      this.canvas.addEventListener("click", (ev) => {
        if (moved) return;
        const rect = this.canvas.getBoundingClientRect();
        const hit = this._hitTest(ev.clientX - rect.left, ev.clientY - rect.top);
        if (hit) {
          this.selectedKey = hit.key;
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

      // Tactile 1 doigt (orbite + tap) & 2 doigts (pinch-to-zoom + pan)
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
