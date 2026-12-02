(function () {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";

  // Contours schématiques hors-ligne (lon, lat) pour situer instantanément les foyers historiques
  const LAND_PATHS = [
    // Europe occidentale, Grèce & Italie
    [[-9, 36], [-9, 44], [2, 51], [12, 54], [24, 52], [28, 42], [24, 38], [21, 39], [18, 40], [15, 38], [12, 42], [9, 44], [3, 43], [-2, 36]],
    // Anatolie & Levant & Arabie
    [[26, 41], [41, 41], [48, 37], [56, 26], [53, 18], [43, 13], [35, 29], [34, 31], [35, 34], [36, 36], [27, 37]],
    // Afrique du Nord & Égypte
    [[-8, 35], [10, 37], [15, 32], [32, 31], [34, 26], [38, 20], [32, 16], [10, 16], [-8, 22]],
    // Iran, Inde & Asie
    [[48, 37], [65, 38], [76, 34], [88, 27], [105, 39], [122, 40], [120, 24], [105, 19], [90, 22], [78, 9], [68, 24], [57, 25], [49, 30]],
    // Mésoamérique
    [[-108, 26], [-96, 24], [-88, 21], [-84, 10], [-92, 14], [-104, 19]],
  ];

  const REFERENCE_ANCHORS = [
    { label: "Jérusalem", lat: 31.78, lon: 35.23 },
    { label: "Babylone", lat: 32.54, lon: 44.42 },
    { label: "Athènes", lat: 37.98, lon: 23.73 },
    { label: "Rome", lat: 41.90, lon: 12.49 },
    { label: "Alexandrie", lat: 31.20, lon: 29.92 },
    { label: "Antioche", lat: 36.20, lon: 36.16 },
    { label: "Bénarès", lat: 25.32, lon: 83.00 },
    { label: "Qufu", lat: 35.59, lon: 116.99 },
    { label: "Mexico", lat: 19.43, lon: -99.13 },
  ];

  function escHtml(s) {
    return String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function computeBbox(points) {
    const valid = (points || []).filter((p) => Number.isFinite(p.latitude) && Number.isFinite(p.longitude));
    const allNearEast = valid.length > 0 && valid.every((p) => p.longitude >= 4 && p.longitude <= 62 && p.latitude >= 16 && p.latitude <= 50);
    if (allNearEast) {
      return { minLon: 4, maxLon: 58, minLat: 17, maxLat: 49 };
    }
    return { minLon: -115, maxLon: 128, minLat: 6, maxLat: 56 };
  }

  function projectPoint(lat, lon, bbox, w, h, pad) {
    const iw = w - pad * 2;
    const ih = h - pad * 2;
    const x = pad + ((lon - bbox.minLon) / Math.max(1e-3, bbox.maxLon - bbox.minLon)) * iw;
    const y = pad + ((bbox.maxLat - lat) / Math.max(1e-3, bbox.maxLat - bbox.minLat)) * ih;
    return [Math.max(pad, Math.min(w - pad, x)), Math.max(pad, Math.min(h - pad, y))];
  }

  function buildBaseSvg(bbox, w, h, pad) {
    const landD = LAND_PATHS.map((poly) => {
      const pts = poly.map(([lon, lat], idx) => {
        const [px, py] = projectPoint(lat, lon, bbox, w, h, pad);
        return `${idx === 0 ? "M" : "L"}${px.toFixed(1)},${py.toFixed(1)}`;
      });
      return pts.join(" ") + " Z";
    }).join(" ");

    const anchorsSvg = REFERENCE_ANCHORS.filter(
      (a) => a.lon >= bbox.minLon && a.lon <= bbox.maxLon && a.lat >= bbox.minLat && a.lat <= bbox.maxLat
    )
      .map((a) => {
        const [ax, ay] = projectPoint(a.lat, a.lon, bbox, w, h, pad);
        return `<g class="ctx-map-ref">
          <circle cx="${ax.toFixed(1)}" cy="${ay.toFixed(1)}" r="2.2" fill="currentColor" opacity="0.45"/>
          <text x="${(ax + 4).toFixed(1)}" y="${(ay + 3).toFixed(1)}" font-size="9" opacity="0.58" fill="currentColor">${escHtml(a.label)}</text>
        </g>`;
      })
      .join("");

    return `
      <defs>
        <marker id="ctxStoryArrow" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--accent, #2563eb)" opacity="0.72"/>
        </marker>
      </defs>
      <rect x="0" y="0" width="${w}" height="${h}" rx="10" class="ctx-map-sea"/>
      <path d="${landD}" class="ctx-map-land"/>
      ${anchorsSvg}
    `;
  }

  function renderChapter(containerEl, histCtx) {
    if (!containerEl || !histCtx) return;
    const lat = Number(histCtx.latitude || 31.78);
    const lon = Number(histCtx.longitude || 35.23);
    const w = 320;
    const h = 156;
    const pad = 12;
    const bbox = computeBbox([{ latitude: lat, longitude: lon }]);
    const [cx, cy] = projectPoint(lat, lon, bbox, w, h, pad);
    const col = escHtml(histCtx.era_color || "#2563eb");
    const place = escHtml(histCtx.place_label_fr || "");
    const anchorX = cx > w * 0.62 ? cx - 8 : cx + 8;
    const anchorAlign = cx > w * 0.62 ? "end" : "start";

    containerEl.innerHTML = `
      <svg xmlns="${SVG_NS}" viewBox="0 0 ${w} ${h}" class="ctx-geo-svg" role="img" aria-label="Carte : ${place}">
        ${buildBaseSvg(bbox, w, h, pad)}
        <circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="10" fill="${col}" opacity="0.22"/>
        <circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="5" fill="${col}" stroke="#ffffff" stroke-width="1.6"/>
        <text x="${anchorX.toFixed(1)}" y="${(cy - 6).toFixed(1)}" text-anchor="${anchorAlign}" font-size="10.5" font-weight="700" fill="${col}">${place}</text>
      </svg>
    `;
  }

  function renderStoryline(containerEl, stages, activeIdx, onSelectStage) {
    if (!containerEl) return;
    if (!Array.isArray(stages) || !stages.length) {
      containerEl.innerHTML = "";
      return;
    }
    const w = 520;
    const h = 196;
    const pad = 16;
    const bbox = computeBbox(stages);
    const coords = stages.map((st) => projectPoint(Number(st.latitude || 31.78), Number(st.longitude || 35.23), bbox, w, h, pad));

    const arrows = [];
    for (let i = 0; i < coords.length - 1; i++) {
      const [x1, y1] = coords[i];
      const [x2, y2] = coords[i + 1];
      if (Math.hypot(x2 - x1, y2 - y1) < 3) continue;
      const mx = (x1 + x2) * 0.5;
      const my = (y1 + y2) * 0.5 - Math.min(22, Math.abs(x2 - x1) * 0.14 + 6);
      arrows.push(
        `<path d="M${x1.toFixed(1)},${y1.toFixed(1)} Q${mx.toFixed(1)},${my.toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)}" fill="none" stroke="var(--accent, #2563eb)" stroke-width="1.6" stroke-dasharray="4 3" opacity="0.65" marker-end="url(#ctxStoryArrow)"/>`
      );
    }

    const pins = stages
      .map((st, idx) => {
        const [px, py] = coords[idx];
        const col = escHtml(st.era_color || "#2563eb");
        const isSel = idx === activeIdx;
        const r = isSel ? 9.5 : 7.5;
        return `<g class="ctx-stage-pin ${isSel ? "is-active" : ""}" data-stage-idx="${idx}" style="cursor:pointer">
          <title>${escHtml(`${st.stage_order}. ${st.place_label_fr} (${st.date_start}..${st.date_end})`)}</title>
          ${isSel ? `<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="14" fill="${col}" opacity="0.22"/>` : ""}
          <circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="${r}" fill="${col}" stroke="#ffffff" stroke-width="1.5"/>
          <text x="${px.toFixed(1)}" y="${(py + 3.2).toFixed(1)}" text-anchor="middle" font-size="8.5" font-weight="700" fill="#ffffff">${st.stage_order}</text>
        </g>`;
      })
      .join("");

    containerEl.innerHTML = `
      <svg xmlns="${SVG_NS}" viewBox="0 0 ${w} ${h}" class="ctx-geo-svg ctx-geo-svg-wide" role="img" aria-label="Trajectoire historique et géographique du concept">
        ${buildBaseSvg(bbox, w, h, pad)}
        ${arrows.join("")}
        ${pins}
      </svg>
    `;

    if (typeof onSelectStage === "function") {
      containerEl.querySelectorAll("[data-stage-idx]").forEach((el) => {
        el.addEventListener("click", () => {
          const idx = Number(el.getAttribute("data-stage-idx"));
          if (Number.isFinite(idx)) onSelectStage(idx);
        });
      });
    }
  }

  window.ContextGeoMap = {
    renderChapter,
    renderStoryline,
  };
})();
