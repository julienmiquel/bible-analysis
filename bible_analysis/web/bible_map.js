(function () {
  const PIN_PALETTE = ["#2563eb", "#e11d48", "#059669"];

  const SECTION_COLORS = {
    OT: "#3b82f6",
    NT: "#10b981",
    DEUT: "#8b5cf6",
    JUDAIC: "#0284c7",
    TOLTEC: "#d97706",
    GREEK_MYTH: "#e11d48",
    GREEK_PHIL: "#0d9488",
    WORLD_THOUGHT: "#4f46e5",
  };

  function renderBibleArcViz(containerEl, mapData, booksMeta, uiLang, onSelectBook) {
    const books = mapData.books || [];
    const pinned = mapData.pinned_topics || [];
    const arcs = mapData.cross_book_arcs || [];
    const bookById = new Map(booksMeta.map((b) => [b.book_id, b]));
    const posByBookId = new Map(books.map((b, idx) => [b.book_id, idx]));

    const W = 1120;
    const H = 310;
    const marginX = 24;
    const usableW = W - marginX * 2;
    const slotW = usableW / Math.max(1, books.length);
    const baselineY = 235;
    const maxBarH = 125;

    let maxVal = 1;
    books.forEach((b) => {
      if (pinned.length > 0) {
        pinned.forEach((pt) => {
          const c = b.pinned_counts[String(pt.topic_id)] || 0;
          if (c > maxVal) maxVal = c;
        });
      } else if (b.active_verses > maxVal) {
        maxVal = b.active_verses;
      }
    });

    const svgNS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);

    // Séparateurs entre ensembles (AT | NT | Deutérocanoniques | Courants...)
    for (let idx = 1; idx < books.length; idx++) {
      if (books[idx].testament !== books[idx - 1].testament) {
        const splitX = marginX + idx * slotW;
        const sep = document.createElementNS(svgNS, "line");
        sep.setAttribute("x1", splitX);
        sep.setAttribute("x2", splitX);
        sep.setAttribute("y1", 12);
        sep.setAttribute("y2", baselineY + 42);
        sep.setAttribute("stroke", "#94a3b8");
        sep.setAttribute("stroke-dasharray", "4 4");
        svg.appendChild(sep);
      }
    }

    // Arcs inter-livres en haut
    arcs.forEach((arc) => {
      const i1 = posByBookId.get(arc.book_a);
      const i2 = posByBookId.get(arc.book_b);
      if (i1 === undefined || i2 === undefined) return;
      const x1 = marginX + (i1 + 0.5) * slotW;
      const x2 = marginX + (i2 + 0.5) * slotW;
      const span = Math.abs(x2 - x1);
      const ctrlY = Math.max(14, baselineY - 40 - span * 0.21);
      const path = document.createElementNS(svgNS, "path");
      path.setAttribute("d", `M ${x1} ${baselineY - 4} Q ${(x1 + x2) / 2} ${ctrlY} ${x2} ${baselineY - 4}`);
      path.setAttribute("fill", "none");
      path.setAttribute("stroke", arc.cross_testament ? "rgba(217, 119, 6, 0.42)" : "rgba(37, 99, 235, 0.25)");
      path.setAttribute("stroke-width", String(Math.min(3.5, 0.8 + arc.shared_topic_count * 0.45)));

      const title = document.createElementNS(svgNS, "title");
      const b1 = bookById.get(arc.book_a);
      const b2 = bookById.get(arc.book_b);
      const sharedNames = (arc.shared_topics || [])
        .map((t) => t[`label_${uiLang}`] || t.label_fr)
        .join(", ");
      title.textContent = `${b1 ? b1[`name_${uiLang}`] : arc.book_a} ⇄ ${b2 ? b2[`name_${uiLang}`] : arc.book_b} (${arc.shared_topic_count} sujets: ${sharedNames})`;
      path.appendChild(title);
      svg.appendChild(path);
    });

    // Barres par livre
    books.forEach((b, idx) => {
      const meta = bookById.get(b.book_id);
      const x = marginX + idx * slotW + 1.5;
      const bw = Math.max(4, slotW - 3);

      const g = document.createElementNS(svgNS, "g");
      g.style.cursor = "pointer";
      g.addEventListener("click", () => onSelectBook(b.book_id));

      if (pinned.length > 0) {
        const subW = bw / pinned.length;
        pinned.forEach((pt, pIdx) => {
          const val = b.pinned_counts[String(pt.topic_id)] || 0;
          if (val <= 0) return;
          const bh = Math.max(4, (val / maxVal) * maxBarH);
          const rect = document.createElementNS(svgNS, "rect");
          rect.setAttribute("x", String(x + pIdx * subW));
          rect.setAttribute("y", String(baselineY - bh));
          rect.setAttribute("width", String(Math.max(2, subW - 0.5)));
          rect.setAttribute("height", String(bh));
          rect.setAttribute("rx", "1.5");
          rect.setAttribute("fill", PIN_PALETTE[pIdx % PIN_PALETTE.length]);
          g.appendChild(rect);
        });
        if (b.overlap_verses > 0) {
          const dot = document.createElementNS(svgNS, "circle");
          dot.setAttribute("cx", String(x + bw / 2));
          dot.setAttribute("cy", String(baselineY + 8));
          dot.setAttribute("r", "3.5");
          dot.setAttribute("fill", "#f59e0b");
          g.appendChild(dot);
        }
      } else if (b.active_verses > 0) {
        const bh = Math.max(4, (b.active_verses / maxVal) * maxBarH);
        const rect = document.createElementNS(svgNS, "rect");
        rect.setAttribute("x", String(x));
        rect.setAttribute("y", String(baselineY - bh));
        rect.setAttribute("width", String(bw));
        rect.setAttribute("height", String(bh));
        rect.setAttribute("rx", "2");
        rect.setAttribute("fill", SECTION_COLORS[b.testament] || "#6366f1");
        rect.setAttribute("opacity", "0.85");
        g.appendChild(rect);
      }

      const lbl = document.createElementNS(svgNS, "text");
      lbl.setAttribute("x", String(x + bw / 2));
      lbl.setAttribute("y", String(baselineY + 22));
      lbl.setAttribute("font-size", "8.2");
      lbl.setAttribute("fill", "currentColor");
      lbl.setAttribute("text-anchor", "end");
      lbl.setAttribute("transform", `rotate(-60 ${x + bw / 2} ${baselineY + 22})`);
      lbl.textContent = meta ? meta[`abbrev_${uiLang}`] || b.usfm_code : b.usfm_code;
      g.appendChild(lbl);

      const title = document.createElementNS(svgNS, "title");
      const bName = meta ? meta[`name_${uiLang}`] : b.usfm_code;
      title.textContent = `${bName} — ${b.active_verses} versets actifs` + (b.overlap_verses ? ` · ${b.overlap_verses} superpositions` : "");
      g.appendChild(title);
      svg.appendChild(g);
    });

    containerEl.innerHTML = "";
    containerEl.appendChild(svg);
  }

  function renderHeatmap(containerEl, mapData, booksMeta, uiLang, onSelectTopic, onSelectBook) {
    const heatmap = mapData.heatmap || {};
    const topics = heatmap.topics || [];
    const matrix = heatmap.matrix || [];
    if (topics.length === 0) {
      containerEl.innerHTML = `<p class="muted">Aucune donnée thématique dans ce filtre.</p>`;
      return;
    }

    const bookById = new Map(booksMeta.map((b) => [b.book_id, b]));
    const colBooks = (mapData.books || []).length
      ? mapData.books.map((mb) => bookById.get(mb.book_id) || mb)
      : booksMeta;

    let maxCell = 1;
    matrix.forEach((row) => row.forEach((v) => { if (v > maxCell) maxCell = v; }));

    const table = document.createElement("table");
    table.className = "heatmap-table";

    const thead = document.createElement("thead");
    const hr = document.createElement("tr");
    const corner = document.createElement("th");
    corner.className = "topic-col";
    corner.textContent = "Sujet \\ Livre";
    hr.appendChild(corner);
    colBooks.forEach((b) => {
      const th = document.createElement("th");
      th.title = b[`name_${uiLang}`] || b.name_fr || b.usfm_code;
      th.textContent = b[`abbrev_${uiLang}`] || b.usfm_code;
      th.style.cursor = "pointer";
      th.addEventListener("click", () => onSelectBook(b.book_id));
      hr.appendChild(th);
    });
    thead.appendChild(hr);
    table.appendChild(thead);

    const tbody = document.createElement("tbody");
    topics.forEach((t, rIdx) => {
      const tr = document.createElement("tr");
      const th = document.createElement("th");
      th.className = "topic-col";
      th.textContent = t[`label_${uiLang}`] || t.label_fr;
      th.style.borderLeft = `4px solid ${t.color_hex}`;
      th.addEventListener("click", () => onSelectTopic(t.topic_id));
      tr.appendChild(th);

      const vals = matrix[rIdx] || [];
      vals.forEach((val, bIdx) => {
        const td = document.createElement("td");
        td.className = "heatmap-cell";
        const colB = colBooks[bIdx];
        if (val > 0 && colB) {
          const alpha = 0.18 + 0.82 * Math.min(1, Math.sqrt(val / maxCell));
          td.style.background = t.color_hex;
          td.style.opacity = alpha.toFixed(2);
          const bName = colB[`name_${uiLang}`] || colB.name_fr || colB.usfm_code;
          td.title = `${t[`label_${uiLang}`]} × ${bName}: ${val} versets`;
        }
        if (colB) td.addEventListener("click", () => onSelectBook(colB.book_id));
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });

    table.appendChild(tbody);
    containerEl.innerHTML = "";
    containerEl.appendChild(table);
  }

  window.BibleMapView = {
    PIN_PALETTE,
    renderBibleArcViz,
    renderHeatmap,
  };
})();
