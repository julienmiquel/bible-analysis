(function () {
  const state = {
    uiLang: "fr",
    testament: "all",
    bookId: "",
    personaId: "",
    personaScope: "propos",
    domainId: "",
    parallelLangs: ["fr", "es", "el", "grc"],
    activeTab: "network",
    maxNodes: 75,
    minEdge: 2,
    focusTopicId: null,
    pinnedTopics: [],
    readerBookId: 1,
    readerChapter: 1,
    readerMode: "chapter", // "chapter" | "persona" | "search"
    meta: null,
    graph: null,
  };

  function t(key) {
    const dict = window.BIBLE_I18N[state.uiLang] || window.BIBLE_I18N.fr;
    return dict[key] || key;
  }

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function localized(obj, prefix = "label") {
    if (!obj) return "";
    return obj[`${prefix}_${state.uiLang}`] || obj[`${prefix}_fr`] || obj[`${prefix}_en`] || "";
  }

  function buildFilterQuery(extra = {}) {
    const params = new URLSearchParams();
    if (state.testament !== "all") params.set("testament", state.testament);
    if (state.bookId) params.set("book_id", state.bookId);
    if (state.personaId) {
      params.set("persona_id", state.personaId);
      params.set("persona_scope", state.personaScope);
    }
    if (state.domainId) params.set("domain_id", state.domainId);
    params.set("langs", state.parallelLangs.join(","));
    Object.entries(extra).forEach(([k, v]) => {
      if (v !== null && v !== undefined && v !== "") params.set(k, String(v));
    });
    return params.toString();
  }

  async function apiGet(url) {
    const res = await fetch(url);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.json();
  }

  function applyUiLanguage() {
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const k = el.getAttribute("data-i18n");
      if (k) el.textContent = t(k);
    });
    document.getElementById("topicSearchInput").placeholder = t("searchTopicPlaceholder");
    populateSelects();
    if (state.graph) state.graph.setUiLang(state.uiLang);
    refreshActiveView();
  }

  function populateSelects() {
    if (!state.meta) return;

    // Livres groupés par testament
    const bookSelect = document.getElementById("bookSelect");
    const readerBookSelect = document.getElementById("readerBookSelect");
    const currentBookVal = state.bookId;

    const buildBookOpts = (includeAll) => {
      let html = includeAll ? `<option value="">${esc(t("allBooks"))}</option>` : "";
      const ot = state.meta.books.filter((b) => b.testament === "OT");
      const nt = state.meta.books.filter((b) => b.testament === "NT");
      html += `<optgroup label="${esc(t("oldTestament"))}">`;
      ot.forEach((b) => {
        html += `<option value="${b.book_id}">${b.book_id}. ${esc(localized(b, "name"))}</option>`;
      });
      html += "</optgroup>";
      html += `<optgroup label="${esc(t("newTestament"))}">`;
      nt.forEach((b) => {
        html += `<option value="${b.book_id}">${b.book_id}. ${esc(localized(b, "name"))}</option>`;
      });
      html += "</optgroup>";
      return html;
    };

    bookSelect.innerHTML = buildBookOpts(true);
    bookSelect.value = currentBookVal;
    readerBookSelect.innerHTML = buildBookOpts(false);
    readerBookSelect.value = String(state.readerBookId);
    updateChapterOptions();

    // Personnages
    const chipsWrap = document.getElementById("featuredPersonaChips");
    const pSelect = document.getElementById("personaSelect");
    const featured = state.meta.personas.filter((p) => p.is_featured === 1).slice(0, 8);
    chipsWrap.innerHTML = `<button type="button" class="chip-btn ${state.personaId === "" ? "active" : ""}" data-persona="">${esc(t("allPersonas").split(" ")[0])}</button>` +
      featured
        .map(
          (p) =>
            `<button type="button" class="chip-btn ${state.personaId === p.persona_id ? "active" : ""}" data-persona="${p.persona_id}">${esc(localized(p, "name").split(" ")[0])}</button>`
        )
        .join("");

    pSelect.innerHTML =
      `<option value="">${esc(t("allPersonas"))}</option>` +
      state.meta.personas
        .map(
          (p) =>
            `<option value="${p.persona_id}">${esc(localized(p, "name"))} (${p.propos_verse_count})</option>`
        )
        .join("");
    pSelect.value = state.personaId;

    // Domaines
    const dSelect = document.getElementById("domainSelect");
    dSelect.innerHTML =
      `<option value="">${esc(t("allDomains"))}</option>` +
      state.meta.domains
        .map((d) => `<option value="${d.domain_id}">${esc(localized(d, "name"))}</option>`)
        .join("");
    dSelect.value = state.domainId;

    // Légende des 16 domaines sous le graphe
    const legend = document.getElementById("domainLegend");
    legend.innerHTML = state.meta.domains
      .map(
        (d) =>
          `<button type="button" class="legend-pill ${state.domainId === d.domain_id ? "active" : ""}" data-domain="${d.domain_id}">
            <span class="legend-dot" style="background:${d.color_hex}"></span>
            <span>${esc(localized(d, "name"))}</span>
          </button>`
      )
      .join("");

    // Puces langues parallèles
    const langWrap = document.getElementById("parallelLangChips");
    langWrap.innerHTML = state.meta.languages
      .map((l) => {
        const active = state.parallelLangs.includes(l.lang_code);
        return `<button type="button" class="chip-btn lang-chip ${l.priority_tier === 1 ? "tier1" : ""} ${active ? "active" : ""}" data-lang="${l.lang_code}" title="${esc(l.edition_title)}">${esc(l.lang_code.toUpperCase())} · ${esc(l.name_native)}</button>`;
      })
      .join("");

    // Comparateur selects
    const cmpOpts =
      `<optgroup label="${esc(t("filterTestament"))}">
        <option value="testament:OT">${esc(t("oldTestament"))}</option>
        <option value="testament:NT">${esc(t("newTestament"))}</option>
      </optgroup>` +
      `<optgroup label="${esc(t("filterPersona"))}">` +
      state.meta.personas
        .slice(0, 20)
        .map((p) => `<option value="persona:${p.persona_id}">${esc(localized(p, "name"))}</option>`)
        .join("") +
      "</optgroup>" +
      `<optgroup label="${esc(t("filterBook"))}">` +
      state.meta.books
        .map((b) => `<option value="book:${b.book_id}">${esc(localized(b, "name"))}</option>`)
        .join("") +
      "</optgroup>";

    const cmpL = document.getElementById("compareLeftSelect");
    const cmpR = document.getElementById("compareRightSelect");
    if (!cmpL.innerHTML) {
      cmpL.innerHTML = cmpOpts;
      cmpR.innerHTML = cmpOpts;
      cmpL.value = "persona:moses";
      cmpR.value = "persona:jesus";
    } else {
      const lv = cmpL.value;
      const rv = cmpR.value;
      cmpL.innerHTML = cmpOpts;
      cmpR.innerHTML = cmpOpts;
      cmpL.value = lv;
      cmpR.value = rv;
    }
  }

  function updateChapterOptions() {
    if (!state.meta) return;
    const book = state.meta.books.find((b) => b.book_id === Number(state.readerBookId)) || state.meta.books[0];
    const chapSel = document.getElementById("readerChapterSelect");
    let opts = "";
    for (let c = 1; c <= book.chapter_count; c++) {
      opts += `<option value="${c}">Ch. ${c}</option>`;
    }
    chapSel.innerHTML = opts;
    if (state.readerChapter > book.chapter_count) state.readerChapter = 1;
    chapSel.value = String(state.readerChapter);
  }

  function renderVerseCard(v) {
    const langMeta = new Map((state.meta?.languages || []).map((l) => [l.lang_code, l]));
    const bookObj = (state.meta?.books || []).find((b) => b.book_id === v.book_id);
    const refLabel = bookObj ? `${localized(bookObj, "name")} ${v.chapter}:${v.verse}` : v.usfm_ref;

    const colsHtml = state.parallelLangs
      .filter((lc) => v.texts && v.texts[lc])
      .map((lc) => {
        const meta = langMeta.get(lc);
        const dir = meta && meta.direction === "RTL" ? "rtl" : "ltr";
        return `<div class="parallel-col" dir="${dir}">
          <div class="parallel-col-head">${esc(lc.toUpperCase())} · ${esc(meta ? meta.edition_code : lc)}</div>
          <div>${esc(v.texts[lc])}</div>
        </div>`;
      })
      .join("");

    const speakersHtml = (v.personas || [])
      .slice(0, 4)
      .map((p) => {
        const icon = p.role === "spoken" ? "🗣️" : "✍️";
        return `<button type="button" class="speaker-badge" data-jump-persona="${p.persona_id}">${icon} ${esc(localized(p, "name"))}</button>`;
      })
      .join("");

    const topicsHtml = (v.topics || [])
      .map(
        (tp) =>
          `<button type="button" class="topic-pill" data-inspect-topic="${tp.topic_id}">
            <span>${esc(localized(tp, "label"))}</span>
          </button>`
      )
      .join("");

    return `<article class="verse-card">
      <div class="verse-header">
        <span class="verse-ref">${esc(refLabel)} <span class="muted">(${esc(v.usfm_ref)})</span></span>
        <div class="verse-badges">${speakersHtml}</div>
      </div>
      <div class="parallel-grid">${colsHtml || '<span class="muted">Aucune traduction active pour ce verset.</span>'}</div>
      <div class="verse-topics-row">${topicsHtml}</div>
    </article>`;
  }

  async function refreshNetwork() {
    const q = buildFilterQuery({
      max_nodes: state.maxNodes,
      min_edge_shared: state.minEdge,
      focus_topic_id: state.focusTopicId || "",
    });
    const data = await apiGet(`/api/network?${q}`);
    state.graph.setData(data.nodes || [], data.edges || []);

    const summary = document.getElementById("activeSummaryPill");
    summary.textContent = `${data.filtered_verse_count.toLocaleString()} ${t("versesUnit")} · ${data.active_topic_count.toLocaleString()} ${t("topicsUnit")} · MT-TR-66 (${data.elapsed_ms} ms)`;

    const quickList = document.getElementById("quickTopTopicsList");
    quickList.innerHTML = (data.nodes || [])
      .slice(0, 18)
      .map(
        (n) =>
          `<button type="button" class="topic-pill" data-inspect-topic="${n.topic_id}">
            <span class="legend-dot" style="background:${n.color_hex}"></span>
            <span>${esc(localized(n, "label"))} (${n.filtered_verse_count})</span>
          </button>`
      )
      .join("");

    const clearBtn = document.getElementById("btnClearFocus");
    clearBtn.classList.toggle("hidden", !state.focusTopicId);
  }

  async function inspectTopic(topicId) {
    const q = buildFilterQuery({ limit: 15, offset: 0 });
    const data = await apiGet(`/api/topic/${topicId}?${q}`);
    const tp = data.topic;

    document.getElementById("inspectorEmpty").classList.add("hidden");
    const box = document.getElementById("inspectorContent");
    box.classList.remove("hidden");

    const isPinned = state.pinnedTopics.some((p) => p.topic_id === tp.topic_id);
    const maxBookC = Math.max(1, ...(data.book_distribution || []).map((b) => b.verse_count));
    const distMap = new Map((data.book_distribution || []).map((b) => [b.book_id, b.verse_count]));
    const barsHtml = (state.meta?.books || [])
      .map((b) => {
        const c = distMap.get(b.book_id) || 0;
        const h = c > 0 ? Math.max(4, Math.round((c / maxBookC) * 40)) : 2;
        return `<div class="mini-bar" style="height:${h}px;background:${c > 0 ? tp.color_hex : "var(--border)"}" title="${esc(localized(b, "name"))}: ${c} ${t("versesUnit")}" data-open-book="${b.book_id}"></div>`;
      })
      .join("");

    const relatedHtml = (data.related_topics || [])
      .map(
        (rt) =>
          `<button type="button" class="topic-pill" data-inspect-edge="${tp.topic_id},${rt.topic_id}">
            <span class="legend-dot" style="background:${rt.color_hex}"></span>
            <span>${esc(localized(rt, "label"))} (${rt.shared_verses})</span>
          </button>`
      )
      .join("");

    const speakersHtml = (data.top_personas || [])
      .map(
        (p) =>
          `<button type="button" class="chip-btn" data-jump-persona="${p.persona_id}">
            ${esc(localized(p, "name"))} (${p.verse_count})
          </button>`
      )
      .join("");

    box.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.5rem;">
        <div>
          <span class="topic-pill" style="border-color:${tp.color_hex}">${esc(localized(tp, "domain"))}</span>
          <h2 style="margin:0.35rem 0 0.1rem;">${esc(localized(tp, "label"))}</h2>
          <div class="muted">${data.filtered_verse_count} ${t("versesUnit")} (global: ${tp.verse_count} · AT ${tp.ot_verse_count} / NT ${tp.nt_verse_count})</div>
        </div>
        <button type="button" class="ghost-btn" id="btnCloseInspector">✕</button>
      </div>

      <div class="multilang-box">
        <div class="multilang-row"><span class="lang-badge">FR</span><span><strong>${esc(tp.label_fr)}</strong> <span class="muted">${tp.keywords_fr ? "· " + esc(tp.keywords_fr) : ""}</span></span></div>
        <div class="multilang-row"><span class="lang-badge">ES</span><span><strong>${esc(tp.label_es)}</strong> <span class="muted">${tp.keywords_es ? "· " + esc(tp.keywords_es) : ""}</span></span></div>
        <div class="multilang-row"><span class="lang-badge">EL</span><span><strong>${esc(tp.label_el)}</strong> <span class="muted">${tp.keywords_el ? "· " + esc(tp.keywords_el) : ""}</span></span></div>
        ${tp.keywords_grc ? `<div class="multilang-row"><span class="lang-badge">GRC</span><span class="muted">${esc(tp.keywords_grc)}</span></div>` : ""}
        <div class="multilang-row"><span class="lang-badge">EN</span><span>${esc(tp.label_en)}</span></div>
      </div>

      ${tp.summary_fr ? `<p style="font-size:0.86rem;line-height:1.42;margin:0.5rem 0 0.25rem;">${esc(tp.summary_fr)}</p>` : ""}
      ${tp.nave_summary ? `<p class="muted" style="font-size:0.8rem;"><em>Nave's:</em> ${esc(tp.nave_summary)}</p>` : ""}

      <div class="inspector-actions">
        <button type="button" class="primary-btn" data-focus-ego="${tp.topic_id}">${esc(t("focusEgo"))}</button>
        <button type="button" class="chip-btn ${isPinned ? "active" : ""}" data-pin-topic="${tp.topic_id}">${esc(t("pinToMap"))}</button>
      </div>

      <h4 style="margin:0.65rem 0 0.2rem;">${esc(t("bookSpread"))}</h4>
      <div class="mini-bars">${barsHtml}</div>

      <h4 style="margin:0.75rem 0 0.3rem;">${esc(t("relatedTopics"))}</h4>
      <div class="quick-topic-list">${relatedHtml || '<span class="muted">—</span>'}</div>

      <h4 style="margin:0.75rem 0 0.3rem;">${esc(t("speakersInTopic"))}</h4>
      <div class="quick-topic-list">${speakersHtml || '<span class="muted">—</span>'}</div>

      <h4 style="margin:0.85rem 0 0.4rem;">${esc(t("sampleVerses"))}</h4>
      <div class="verses-stream">${(data.verses || []).map(renderVerseCard).join("")}</div>
    `;
  }

  async function inspectEdge(topicA, topicB) {
    const q = buildFilterQuery({ topic_a: topicA, topic_b: topicB, limit: 20, offset: 0 });
    const data = await apiGet(`/api/cooccurrence?${q}`);
    document.getElementById("inspectorEmpty").classList.add("hidden");
    const box = document.getElementById("inspectorContent");
    box.classList.remove("hidden");

    box.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <h3 style="margin:0;">${esc(t("cooccurrenceTitle"))}</h3>
        <button type="button" class="ghost-btn" id="btnCloseInspector">✕</button>
      </div>
      <div class="multilang-box">
        <p style="margin:0 0 0.35rem;">
          <button type="button" class="topic-pill" data-inspect-topic="${data.topic_a.topic_id}"><strong>${esc(localized(data.topic_a, "label"))}</strong> (${data.count_a})</button>
          ⇄
          <button type="button" class="topic-pill" data-inspect-topic="${data.topic_b.topic_id}"><strong>${esc(localized(data.topic_b, "label"))}</strong> (${data.count_b})</button>
        </p>
        <div><strong>${data.shared_count}</strong> ${esc(t("sharedVersesLabel"))} · Jaccard ${data.jaccard} · PMI ${data.pmi}</div>
        ${data.relation_type || data.rationale_fr ? `
          <div style="margin-top:0.45rem;padding-top:0.45rem;border-top:1px solid var(--border);font-size:0.84rem;line-height:1.4;">
            ${data.relation_type ? `<span class="topic-pill" style="margin-right:0.35rem;font-weight:600;">${esc(t("rel_" + data.relation_type) || data.relation_type)}</span>` : ""}
            ${data.rationale_fr ? `<span>${esc(data.rationale_fr)}</span>` : ""}
          </div>` : ""}
      </div>
      <div class="verses-stream">${(data.verses || []).map(renderVerseCard).join("") || '<p class="muted">Aucun verset partagé dans ce filtre.</p>'}</div>
    `;
  }

  async function refreshBibleMap() {
    if (state.pinnedTopics.length === 0 && state.meta) {
      // Charge les 3 grands sujets initiaux si rien épinglé ? Laisser optionnel ou charger vue globale propre
    }
    const q = buildFilterQuery({
      topic_ids: state.pinnedTopics.map((p) => p.topic_id).join(","),
    });
    const data = await apiGet(`/api/bible-map?${q}`);
    renderPinnedTopicsBar();
    window.BibleMapView.renderBibleArcViz(
      document.getElementById("bibleArcViz"),
      data,
      state.meta.books,
      state.uiLang,
      (bookId) => openBookInReader(bookId, 1)
    );
    window.BibleMapView.renderHeatmap(
      document.getElementById("bibleHeatmap"),
      data,
      state.meta.books,
      state.uiLang,
      (topicId) => {
        switchTab("network");
        inspectTopic(topicId);
      },
      (bookId) => openBookInReader(bookId, 1)
    );
  }

  function renderPinnedTopicsBar() {
    const bar = document.getElementById("pinnedTopicsBar");
    if (state.pinnedTopics.length === 0) {
      bar.innerHTML = `<span class="muted">Aucun sujet épinglé — affichage de la densité globale de vos filtres actifs. Utilisez « Chercher un sujet » ou les exemples ci-dessus.</span>`;
      return;
    }
    bar.innerHTML = state.pinnedTopics
      .map(
        (tp, idx) =>
          `<span class="pinned-chip" style="background:${window.BibleMapView.PIN_PALETTE[idx % 3]}">
            <span>${esc(localized(tp, "label"))}</span>
            <button type="button" data-unpin-topic="${tp.topic_id}" title="Retirer">×</button>
          </span>`
      )
      .join("");
  }

  async function pinTopicById(topicId) {
    if (state.pinnedTopics.some((p) => p.topic_id === topicId)) return;
    const data = await apiGet(`/api/topic/${topicId}?limit=1`);
    if (!data || !data.topic) return;
    if (state.pinnedTopics.length >= 3) state.pinnedTopics.shift();
    state.pinnedTopics.push(data.topic);
    if (state.activeTab === "map") refreshBibleMap();
    else renderPinnedTopicsBar();
  }

  async function loadPresetTopics(keysCsv) {
    const keys = keysCsv.split(",").map((k) => k.trim()).filter(Boolean);
    const loaded = [];
    for (const key of keys) {
      const res = await apiGet(`/api/topics?q=${encodeURIComponent(key)}&limit=5`);
      const exact = (res.topics || []).find((x) => x.topic_key === key) || (res.topics || [])[0];
      if (exact) loaded.push(exact);
    }
    state.pinnedTopics = loaded.slice(0, 3);
    refreshBibleMap();
  }

  async function refreshReader() {
    const streamEl = document.getElementById("readerVersesList");
    const statusEl = document.getElementById("readerStatus");

    if (state.readerMode === "persona" && state.personaId) {
      const q = buildFilterQuery({ limit: 80, offset: 0 });
      const data = await apiGet(`/api/passage?${q}`);
      statusEl.textContent = `${data.total} versets trouvés pour le personnage filtré (affichage des 80 premiers).`;
      streamEl.innerHTML = (data.verses || []).map(renderVerseCard).join("");
      return;
    }

    const q = buildFilterQuery({
      book_id: state.readerBookId,
      chapter: state.readerChapter,
      limit: 180,
    });
    const data = await apiGet(`/api/passage?${q}`);
    const book = state.meta.books.find((b) => b.book_id === Number(state.readerBookId));
    statusEl.textContent = `${book ? localized(book, "name") : ""} ${state.readerChapter} · ${data.total} ${t("versesUnit")} (${data.elapsed_ms} ms)`;
    streamEl.innerHTML = (data.verses || []).map(renderVerseCard).join("");
  }

  async function runFtsSearch(queryText) {
    if (!queryText.trim()) return;
    state.readerMode = "search";
    const sLang = document.getElementById("ftsLangSelect").value;
    const q = buildFilterQuery({ q: queryText, search_lang: sLang, limit: 35 });
    const data = await apiGet(`/api/search?${q}`);
    document.getElementById("readerStatus").textContent =
      `Recherche « ${queryText} » (${data.search_lang.toUpperCase()}) : ${(data.verses || []).length} versets, ${(data.topics || []).length} sujets (${data.elapsed_ms} ms)`;
    const topicsBar = (data.topics || []).length
      ? `<div class="card"><div class="quick-topic-list">${data.topics
          .map(
            (tp) =>
              `<button type="button" class="topic-pill" data-inspect-topic="${tp.topic_id}">${esc(localized(tp, "label"))} (${tp.filtered_verse_count})</button>`
          )
          .join("")}</div></div>`
      : "";
    document.getElementById("readerVersesList").innerHTML =
      topicsBar + (data.verses || []).map(renderVerseCard).join("");
  }

  async function refreshCompare() {
    const left = document.getElementById("compareLeftSelect").value || "persona:moses";
    const right = document.getElementById("compareRightSelect").value || "persona:jesus";
    const data = await apiGet(
      `/api/compare?left=${encodeURIComponent(left)}&right=${encodeURIComponent(right)}&persona_scope=${state.personaScope}`
    );

    const maxPct = Math.max(1, ...data.domain_comparison.flatMap((d) => [d.left_pct, d.right_pct]));
    const domRowsHtml = data.domain_comparison
      .map(
        (d) => `<div class="domain-cmp-row">
          <span><span class="legend-dot" style="background:${d.color_hex}"></span> ${esc(localized(d, "name"))}</span>
          <div class="bar-track" title="A: ${d.left_pct}% (${d.left_count})">
            <div class="bar-fill" style="width:${(d.left_pct / maxPct) * 100}%;background:#2563eb"></div>
            <span style="font-size:0.7rem;margin-left:4px;">${d.left_pct}%</span>
          </div>
          <div class="bar-track" title="B: ${d.right_pct}% (${d.right_count})">
            <div class="bar-fill" style="width:${(d.right_pct / maxPct) * 100}%;background:#e11d48"></div>
            <span style="font-size:0.7rem;margin-left:4px;">${d.right_pct}%</span>
          </div>
        </div>`
      )
      .join("");

    const renderList = (arr, mode) =>
      arr
        .map(
          (tp) => `<button type="button" class="topic-pill" data-inspect-topic="${tp.topic_id}">
            <span>${esc(localized(tp, "label"))}</span>
            <span class="muted">${mode === "left" ? tp.left_count : mode === "right" ? tp.right_count : `${tp.left_count}/${tp.right_count}`}</span>
          </button>`
        )
        .join("");

    document.getElementById("compareResult").innerHTML = `
      <div class="card" style="margin-bottom:0.85rem;">
        <div class="card-head">
          <h3>${esc(t("domainDistribution"))}</h3>
          <span class="muted">A: ${data.left_verse_count} ${t("versesUnit")} (${data.left_topic_count} ${t("topicsUnit")}) · B: ${data.right_verse_count} ${t("versesUnit")} (${data.right_topic_count} ${t("topicsUnit")}) · ${data.shared_topic_count} communs</span>
        </div>
        ${domRowsHtml}
      </div>
      <div class="compare-grid-3">
        <div class="card"><h3>${esc(t("exclusiveLeft"))}</h3><div class="quick-topic-list">${renderList(data.left_distinct, "left")}</div></div>
        <div class="card"><h3>${esc(t("sharedBridge"))}</h3><div class="quick-topic-list">${renderList(data.shared_bridge, "both")}</div></div>
        <div class="card"><h3>${esc(t("exclusiveRight"))}</h3><div class="quick-topic-list">${renderList(data.right_distinct, "right")}</div></div>
      </div>
    `;
  }

  function openBookInReader(bookId, chapter) {
    state.readerBookId = Number(bookId);
    state.readerChapter = Number(chapter || 1);
    state.readerMode = "chapter";
    document.getElementById("readerBookSelect").value = String(state.readerBookId);
    updateChapterOptions();
    switchTab("reader");
  }

  function switchTab(tabName) {
    state.activeTab = tabName;
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabName));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));
    refreshActiveView();
  }

  function refreshActiveView() {
    if (!state.meta) return;
    if (state.activeTab === "network") refreshNetwork();
    else if (state.activeTab === "map") refreshBibleMap();
    else if (state.activeTab === "reader") refreshReader();
    else if (state.activeTab === "compare") refreshCompare();
  }

  function renderCorpusModal() {
    if (!state.meta) return;
    const rows = state.meta.languages
      .map(
        (l) => `<tr>
          <td><strong>${esc(l.lang_code.toUpperCase())}</strong></td>
          <td>${esc(l.name_native)} (${esc(l.name_fr)})</td>
          <td>${esc(l.edition_title)}</td>
          <td>${esc(l.scope)}</td>
          <td>${l.verse_count.toLocaleString()}</td>
          <td><strong>${esc(l.tr_signature_score)}</strong></td>
        </tr>`
      )
      .join("");
    document.getElementById("corpusTableWrap").innerHTML = `
      <table class="corpus-table">
        <thead><tr><th>Code</th><th>Langue</th><th>Édition homogène MT-TR-66</th><th>Portée</th><th>Versets</th><th>Signature TR</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    `;
  }

  async function init() {
    state.graph = new window.TopicGraphCanvas(
      document.getElementById("networkCanvas"),
      document.getElementById("graphTooltip"),
      {
        onSelectNode: (node) => inspectTopic(node.topic_id),
        onSelectEdge: (edge) => inspectEdge(edge.source, edge.target),
      }
    );

    state.meta = await apiGet("/api/meta");
    populateSelects();
    renderCorpusModal();
    await refreshNetwork();
  }

  // --- EVENT WIRING ---
  document.querySelectorAll("[data-ui-lang]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.uiLang = btn.dataset.uiLang;
      document.querySelectorAll("[data-ui-lang]").forEach((b) => b.classList.toggle("active", b === btn));
      applyUiLanguage();
    });
  });

  document.getElementById("btnTheme").addEventListener("click", () => {
    const html = document.documentElement;
    html.setAttribute("data-theme", html.getAttribute("data-theme") === "dark" ? "light" : "dark");
    if (state.graph) state.graph._draw();
  });

  document.getElementById("testamentSwitch").addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-testament]");
    if (!btn) return;
    state.testament = btn.dataset.testament;
    if (state.testament === "OT" && Number(state.bookId) >= 40) state.bookId = "";
    if (state.testament === "NT" && state.bookId && Number(state.bookId) <= 39) state.bookId = "";
    document.getElementById("bookSelect").value = state.bookId;
    document.querySelectorAll("[data-testament]").forEach((b) => b.classList.toggle("active", b === btn));
    refreshActiveView();
  });

  document.getElementById("bookSelect").addEventListener("change", (ev) => {
    state.bookId = ev.target.value;
    if (state.bookId) {
      state.readerBookId = Number(state.bookId);
      state.readerChapter = 1;
      document.getElementById("readerBookSelect").value = state.bookId;
      updateChapterOptions();
    }
    refreshActiveView();
  });

  document.getElementById("featuredPersonaChips").addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-persona]");
    if (!btn) return;
    state.personaId = btn.dataset.persona;
    document.getElementById("personaSelect").value = state.personaId;
    document.querySelectorAll("#featuredPersonaChips .chip-btn").forEach((b) => b.classList.toggle("active", b === btn));
    refreshActiveView();
  });

  document.getElementById("personaSelect").addEventListener("change", (ev) => {
    state.personaId = ev.target.value;
    document.querySelectorAll("#featuredPersonaChips .chip-btn").forEach((b) =>
      b.classList.toggle("active", b.dataset.persona === state.personaId)
    );
    refreshActiveView();
  });

  document.getElementById("personaScopeSelect").addEventListener("change", (ev) => {
    state.personaScope = ev.target.value;
    if (state.personaId) refreshActiveView();
  });

  document.getElementById("domainSelect").addEventListener("change", (ev) => {
    state.domainId = ev.target.value;
    document.querySelectorAll("#domainLegend .legend-pill").forEach((b) =>
      b.classList.toggle("active", b.dataset.domain === state.domainId)
    );
    refreshActiveView();
  });

  document.getElementById("domainLegend").addEventListener("click", (ev) => {
    const pill = ev.target.closest("[data-domain]");
    if (!pill) return;
    state.domainId = state.domainId === pill.dataset.domain ? "" : pill.dataset.domain;
    document.getElementById("domainSelect").value = state.domainId;
    document.querySelectorAll("#domainLegend .legend-pill").forEach((b) =>
      b.classList.toggle("active", b.dataset.domain === state.domainId)
    );
    refreshActiveView();
  });

  document.getElementById("parallelLangChips").addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-lang]");
    if (!btn) return;
    const lc = btn.dataset.lang;
    const idx = state.parallelLangs.indexOf(lc);
    if (idx >= 0 && state.parallelLangs.length > 1) state.parallelLangs.splice(idx, 1);
    else if (idx < 0) state.parallelLangs.push(lc);
    btn.classList.toggle("active", state.parallelLangs.includes(lc));
    if (state.activeTab === "reader") refreshReader();
  });

  // Recherche instantanée de sujets
  let topicSearchTimer = null;
  const searchInput = document.getElementById("topicSearchInput");
  const searchDropdown = document.getElementById("topicSearchDropdown");

  searchInput.addEventListener("input", () => {
    clearTimeout(topicSearchTimer);
    const val = searchInput.value.trim();
    if (!val) {
      searchDropdown.classList.add("hidden");
      return;
    }
    topicSearchTimer = setTimeout(async () => {
      const q = buildFilterQuery({ q: val, limit: 14 });
      const data = await apiGet(`/api/topics?${q}`);
      if (!data.topics || data.topics.length === 0) {
        searchDropdown.innerHTML = `<div class="search-item muted">Aucun sujet trouvé</div>`;
      } else {
        searchDropdown.innerHTML = data.topics
          .map(
            (tp) => `<div class="search-item" data-pick-topic="${tp.topic_id}">
              <span><strong>${esc(localized(tp, "label"))}</strong> <span class="muted">(${esc(tp.label_fr)} · ${esc(tp.label_es)} · ${esc(tp.label_el)})</span></span>
              <span class="muted">${tp.filtered_verse_count}</span>
            </div>`
          )
          .join("");
      }
      searchDropdown.classList.remove("hidden");
    }, 180);
  });

  searchDropdown.addEventListener("click", (ev) => {
    const item = ev.target.closest("[data-pick-topic]");
    if (!item) return;
    const tid = Number(item.dataset.pickTopic);
    searchDropdown.classList.add("hidden");
    if (state.activeTab === "map") {
      pinTopicById(tid);
    } else {
      state.focusTopicId = tid;
      switchTab("network");
      inspectTopic(tid);
    }
  });

  searchInput.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter") {
      const first = searchDropdown.querySelector("[data-pick-topic]");
      if (first) {
        ev.preventDefault();
        first.click();
      }
    }
  });

  document.addEventListener("click", (ev) => {
    if (!ev.target.closest(".search-box")) searchDropdown.classList.add("hidden");
  });

  document.getElementById("btnResetFilters").addEventListener("click", () => {
    state.testament = "all";
    state.bookId = "";
    state.personaId = "";
    state.personaScope = "propos";
    state.domainId = "";
    state.focusTopicId = null;
    document.querySelectorAll("[data-testament]").forEach((b) => b.classList.toggle("active", b.dataset.testament === "all"));
    document.getElementById("bookSelect").value = "";
    document.getElementById("personaSelect").value = "";
    document.getElementById("personaScopeSelect").value = "propos";
    document.getElementById("domainSelect").value = "";
    document.querySelectorAll("#featuredPersonaChips .chip-btn").forEach((b) => b.classList.toggle("active", b.dataset.persona === ""));
    document.querySelectorAll("#domainLegend .legend-pill").forEach((b) => b.classList.remove("active"));
    refreshActiveView();
  });

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  document.getElementById("maxNodesSlider").addEventListener("input", (ev) => {
    state.maxNodes = Number(ev.target.value);
    document.getElementById("maxNodesVal").textContent = ev.target.value;
  });
  document.getElementById("maxNodesSlider").addEventListener("change", refreshNetwork);

  document.getElementById("minEdgeSlider").addEventListener("input", (ev) => {
    state.minEdge = Number(ev.target.value);
    document.getElementById("minEdgeVal").textContent = ev.target.value;
  });
  document.getElementById("minEdgeSlider").addEventListener("change", refreshNetwork);

  document.getElementById("btnClearFocus").addEventListener("click", () => {
    state.focusTopicId = null;
    refreshNetwork();
  });
  document.getElementById("btnResetZoom").addEventListener("click", () => state.graph && state.graph.resetTransform());

  // Délégation globale d'actions dans le DOM (inspecteurs, versets, lecteur, carte)
  document.addEventListener("click", (ev) => {
    const inspectBtn = ev.target.closest("[data-inspect-topic]");
    if (inspectBtn) {
      const tid = Number(inspectBtn.dataset.inspectTopic);
      if (state.activeTab !== "network") switchTab("network");
      inspectTopic(tid);
      return;
    }
    const edgeBtn = ev.target.closest("[data-inspect-edge]");
    if (edgeBtn) {
      const [ta, tb] = edgeBtn.dataset.inspectEdge.split(",").map(Number);
      inspectEdge(ta, tb);
      return;
    }
    const focusBtn = ev.target.closest("[data-focus-ego]");
    if (focusBtn) {
      state.focusTopicId = Number(focusBtn.dataset.focusEgo);
      refreshNetwork();
      return;
    }
    const pinBtn = ev.target.closest("[data-pin-topic]");
    if (pinBtn) {
      pinTopicById(Number(pinBtn.dataset.pinTopic));
      switchTab("map");
      return;
    }
    const unpinBtn = ev.target.closest("[data-unpin-topic]");
    if (unpinBtn) {
      const tid = Number(unpinBtn.dataset.unpinTopic);
      state.pinnedTopics = state.pinnedTopics.filter((p) => p.topic_id !== tid);
      refreshBibleMap();
      return;
    }
    const jumpPersona = ev.target.closest("[data-jump-persona]");
    if (jumpPersona) {
      state.personaId = jumpPersona.dataset.jumpPersona;
      document.getElementById("personaSelect").value = state.personaId;
      document.querySelectorAll("#featuredPersonaChips .chip-btn").forEach((b) =>
        b.classList.toggle("active", b.dataset.persona === state.personaId)
      );
      refreshActiveView();
      return;
    }
    const openBook = ev.target.closest("[data-open-book]");
    if (openBook) {
      openBookInReader(Number(openBook.dataset.openBook), 1);
      return;
    }
    if (ev.target.closest("#btnCloseInspector")) {
      document.getElementById("inspectorContent").classList.add("hidden");
      document.getElementById("inspectorEmpty").classList.remove("hidden");
    }
  });

  document.querySelectorAll(".preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => loadPresetTopics(btn.dataset.preset));
  });

  // Lecteur parallèle
  document.getElementById("readerBookSelect").addEventListener("change", (ev) => {
    state.readerBookId = Number(ev.target.value);
    state.readerChapter = 1;
    state.readerMode = "chapter";
    updateChapterOptions();
    refreshReader();
  });
  document.getElementById("readerChapterSelect").addEventListener("change", (ev) => {
    state.readerChapter = Number(ev.target.value);
    state.readerMode = "chapter";
    refreshReader();
  });
  document.getElementById("btnPrevChapter").addEventListener("click", () => {
    state.readerMode = "chapter";
    if (state.readerChapter > 1) state.readerChapter--;
    else if (state.readerBookId > 1) {
      state.readerBookId--;
      const prevBook = state.meta.books.find((b) => b.book_id === state.readerBookId);
      state.readerChapter = prevBook ? prevBook.chapter_count : 1;
      document.getElementById("readerBookSelect").value = String(state.readerBookId);
      updateChapterOptions();
    }
    document.getElementById("readerChapterSelect").value = String(state.readerChapter);
    refreshReader();
  });
  document.getElementById("btnNextChapter").addEventListener("click", () => {
    state.readerMode = "chapter";
    const curBook = state.meta.books.find((b) => b.book_id === state.readerBookId);
    if (curBook && state.readerChapter < curBook.chapter_count) state.readerChapter++;
    else if (state.readerBookId < 66) {
      state.readerBookId++;
      state.readerChapter = 1;
      document.getElementById("readerBookSelect").value = String(state.readerBookId);
      updateChapterOptions();
    }
    document.getElementById("readerChapterSelect").value = String(state.readerChapter);
    refreshReader();
  });
  document.getElementById("btnPersonaStream").addEventListener("click", () => {
    if (!state.personaId) {
      state.personaId = "jesus";
      document.getElementById("personaSelect").value = "jesus";
      document.querySelectorAll("#featuredPersonaChips .chip-btn").forEach((b) =>
        b.classList.toggle("active", b.dataset.persona === "jesus")
      );
    }
    state.readerMode = "persona";
    refreshReader();
  });
  document.getElementById("fullTextSearchForm").addEventListener("submit", (ev) => {
    ev.preventDefault();
    runFtsSearch(document.getElementById("ftsInput").value);
  });

  // Comparateur
  document.getElementById("btnRunCompare").addEventListener("click", refreshCompare);
  document.querySelectorAll(".cmp-preset").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("compareLeftSelect").value = btn.dataset.left;
      document.getElementById("compareRightSelect").value = btn.dataset.right;
      refreshCompare();
    });
  });

  // Modal corpus
  document.getElementById("btnCorpusInfo").addEventListener("click", () => {
    document.getElementById("corpusModal").classList.remove("hidden");
  });
  document.getElementById("btnCloseCorpusModal").addEventListener("click", () => {
    document.getElementById("corpusModal").classList.add("hidden");
  });
  document.getElementById("corpusModalBackdrop").addEventListener("click", () => {
    document.getElementById("corpusModal").classList.add("hidden");
  });

  init().catch((err) => {
    document.getElementById("activeSummaryPill").textContent = `Erreur: ${err.message}`;
  });
})();
