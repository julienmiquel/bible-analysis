(function () {
  const isMobileViewport = () => Boolean(window.matchMedia && window.matchMedia("(max-width: 860px)").matches);
  const isMobileInit = isMobileViewport();
  const VALID_TABS = new Set(["discover", "reader", "network", "space3d", "map", "divergences", "compare"]);
  const readInitialTab = () => {
    const m = (window.location.hash || "").match(/tab=([a-z0-9_]+)/i);
    if (m && VALID_TABS.has(m[1])) return m[1];
    return "discover";
  };

  const state = {
    uiLang: "fr",
    tradition: "all",
    testament: "all",
    bookId: "",
    personaId: "",
    personaScope: "propos",
    domainId: "",
    parallelLangs: isMobileInit ? ["fr"] : ["fr", "es", "el", "grc"],
    activeTab: readInitialTab(),
    maxNodes: 75,
    minEdge: 2,
    focusTopicId: null,
    pinnedTopics: [],
    readerBookId: 1,
    readerChapter: 1,
    readerMode: "chapter", // "chapter" | "chapter_filtered" | "bible_top" | "bible_both" | "persona" | "search"
    readerLayout: isMobileInit ? "fluid" : "parallel", // "fluid" | "parallel"
    readerFontPx: Number(localStorage.getItem("bibleReaderFontPx") || (isMobileInit ? 19 : 16)),
    showVerseTopics: !isMobileInit,
    prismBodyOpen: !isMobileInit,
    prismId: "",
    customPrism: "",
    prismsMeta: [],
    divCategory: "",
    divSeverity: "",
    divQuery: "",
    meta: null,
    graph: null,
    space3dMode: "verses_umap",
    space3dColorBy: "domain",
    space3dLimit: 320,
    space3dShowEdges: true,
    space3dQuery: "",
    space3dAutoRotate: false,
    space3dCanvas: null,
    space3dData: null,
    space3dSelected: null,
    interlinearOpen: false,
    interlinearByVerse: new Map(),
    interlinearLexicon: {},
    verseIlOpen: new Set(),
    a11yDyslexic: localStorage.getItem("bibleA11yDyslexic") === "1",
    a11yContrast: localStorage.getItem("bibleA11yContrast") === "1",
    networkTableOpen: false,
    space3dTableOpen: false,
    lastNetworkData: null,
    lastReaderVerses: [],
    ttsRunId: 0,
    modernProfile: localStorage.getItem("bibleModernProfile") || "",
    contextBannerOpen: false,
    space3dAlpha: 0.0,
    space3dPureKey: "",
    cmpMode: "theme",
    cmpAlpha: 1.0,
    cmpModernProfile: "",
    activeStorylineTopicId: null,
    storylineModernProfile: "",
    storylineActiveStageIdx: 0,
    parablesCategory: "",
    parablesQuery: "",
    parablesModernProfile: localStorage.getItem("bibleModernProfile") || "fr_2026",
    parablesCatalog: null,
    parablesSelectedId: "",
    parablesDetail: null,
    chapterParables: [],
    pendingScrollVerseId: null,
    pendingSpace3dFocus: null,
    personasMeta: null,
    activeUserPersonaKey: localStorage.getItem("bibleUserPersonaV2") || "",
    activeJourney: null, // { personaKey, journeyId, stepIdx }
    railCollapsed: localStorage.getItem("bibleRailCollapsedV2") === "1",
    traditionStripOpen: false,
    lastExploreTab: "network",
    cmdPaletteCat: "all",
    cmdPaletteItems: [],
    cmdPaletteIdx: 0,
    cmdPaletteParablesCache: null,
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
    if (state.tradition && state.tradition !== "all") params.set("tradition", state.tradition);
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

  function syncFontCssVar() {
    document.documentElement.style.setProperty("--reader-font-size", `${state.readerFontPx}px`);
    try {
      localStorage.setItem("bibleReaderFontPx", String(state.readerFontPx));
    } catch (_e) {
      // ignore storage errors
    }
  }

  function updateMobileFilterBadge() {
    const badge = document.getElementById("mobileFilterBadge");
    if (!badge) return;
    let count = 0;
    if (state.tradition && state.tradition !== "all") count++;
    if (state.testament !== "all") count++;
    if (state.bookId) count++;
    if (state.personaId) count++;
    if (state.domainId) count++;
    if (state.focusTopicId) count++;
    badge.textContent = String(count);
    badge.classList.toggle("hidden", count === 0);
  }

  function syncA11yState() {
    document.documentElement.setAttribute("data-a11y-font", state.a11yDyslexic ? "dyslexic" : "default");
    document.documentElement.setAttribute("data-contrast", state.a11yContrast ? "high" : "normal");
    const dysBtn = document.getElementById("btnToggleDyslexic");
    if (dysBtn) {
      dysBtn.classList.toggle("active", state.a11yDyslexic);
      dysBtn.setAttribute("aria-pressed", String(state.a11yDyslexic));
    }
    const hcBtn = document.getElementById("btnToggleHighContrast");
    if (hcBtn) {
      hcBtn.classList.toggle("active", state.a11yContrast);
      hcBtn.setAttribute("aria-pressed", String(state.a11yContrast));
    }
    const a11yBtn = document.getElementById("btnA11y");
    if (a11yBtn) a11yBtn.classList.toggle("active", state.a11yDyslexic || state.a11yContrast);
    try {
      localStorage.setItem("bibleA11yDyslexic", state.a11yDyslexic ? "1" : "0");
      localStorage.setItem("bibleA11yContrast", state.a11yContrast ? "1" : "0");
    } catch (_e) {
      // ignore storage errors
    }
  }

  function renderReaderQuickLangs() {
    const wrap = document.getElementById("readerQuickLangs");
    if (!wrap || !state.meta) return;
    const priorityOrder = ["fr", "es", "el", "grc", "grc_sbl", "he", "en"];
    const byCode = new Map((state.meta.languages || []).map((l) => [l.lang_code, l]));
    wrap.innerHTML = priorityOrder
      .filter((lc) => byCode.has(lc))
      .map((lc) => {
        const meta = byCode.get(lc);
        const active = state.parallelLangs.includes(lc);
        const shortLbl = lc === "grc_sbl" ? "SBLGNT" : lc.toUpperCase();
        return `<button type="button" class="chip-btn lang-chip ${active ? "active" : ""}" data-quick-lang="${lc}" title="${esc(meta.edition_title)}">${esc(shortLbl)}</button>`;
      })
      .join("");
  }

  function syncReaderToolbarControls() {
    const layoutBtn = document.getElementById("btnReaderLayout");
    if (layoutBtn) {
      const isFluid = state.readerLayout === "fluid";
      layoutBtn.classList.toggle("active", isFluid);
      layoutBtn.textContent = isFluid ? t("modeFluid") : t("modeParallel");
    }
    const ilBtn = document.getElementById("btnToggleInterlinear");
    if (ilBtn) {
      ilBtn.classList.toggle("active", Boolean(state.interlinearOpen));
      ilBtn.setAttribute("aria-pressed", String(Boolean(state.interlinearOpen)));
    }
    const topicsBtn = document.getElementById("btnToggleTopics");
    if (topicsBtn) {
      topicsBtn.classList.toggle("active", Boolean(state.showVerseTopics));
    }
    const prismBody = document.getElementById("prismCollapsibleBody");
    const togglePrismBtn = document.getElementById("btnTogglePrismPanel");
    const open = Boolean(state.prismBodyOpen);
    if (prismBody) prismBody.classList.toggle("open", open);
    if (togglePrismBtn) togglePrismBtn.textContent = open ? "▴ Masquer" : "▾ Choisir un prisme";
  }

  function getActiveBooks() {
    if (!state.meta) return [];
    let list = state.meta.books || [];
    const btMap = state.meta.book_traditions || {};
    if (state.tradition && state.tradition !== "all" && btMap[state.tradition]) {
      const allowed = new Set(btMap[state.tradition]);
      list = list.filter((b) => allowed.has(b.book_id));
    }
    return list;
  }

  function renderTraditionBar() {
    if (!state.meta) return;
    const traditions = state.meta.traditions || [];
    const chipsEl = document.getElementById("traditionChips");
    const selEl = document.getElementById("traditionSelect");

    if (chipsEl) {
      let html = `<button type="button" class="chip-btn tradition-chip ${state.tradition === "all" ? "active" : ""}" data-tradition="all">${esc(t("allTraditions"))}</button>`;
      html += traditions
        .map((tr) => {
          const active = state.tradition === tr.tradition_id;
          const label = localized(tr, "name") || tr.name_fr;
          const styleAttr = active ? `style="background:${tr.color_hex};border-color:${tr.color_hex};color:#fff;"` : "";
          return `<button type="button" class="chip-btn tradition-chip ${active ? "active" : ""}" data-tradition="${esc(tr.tradition_id)}" title="${esc(tr.description_fr || label)}" ${styleAttr}>
            <span>${esc(tr.icon)}</span>
            <span>${esc(label)}</span>
            <span class="trad-cnt">${tr.book_count || ""}</span>
          </button>`;
        })
        .join("");
      chipsEl.innerHTML = html;
    }

    if (selEl) {
      selEl.innerHTML =
        `<option value="all">${esc(t("allTraditions"))}</option>` +
        traditions
          .map(
            (tr) =>
              `<option value="${esc(tr.tradition_id)}">${esc(tr.icon)} ${esc(localized(tr, "name") || tr.name_fr)} (${tr.book_count || 0})</option>`
          )
          .join("");
      selEl.value = state.tradition;
    }
  }

  function setTradition(tradId) {
    state.tradition = tradId || "all";
    state.focusTopicId = null;
    const activeBooks = getActiveBooks();
    const allowedIds = new Set(activeBooks.map((b) => b.book_id));
    if (state.bookId && !allowedIds.has(Number(state.bookId))) {
      state.bookId = "";
    }
    if (!allowedIds.has(Number(state.readerBookId))) {
      const trMeta = (state.meta?.traditions || []).find((tr) => tr.tradition_id === state.tradition);
      const fallbackId = trMeta && allowedIds.has(trMeta.default_book_id)
        ? trMeta.default_book_id
        : (activeBooks[0]?.book_id || 1);
      state.readerBookId = fallbackId;
      state.readerChapter = 1;
      if (state.readerMode === "bible_top" || state.readerMode === "bible_both" || state.readerMode === "persona") {
        state.readerMode = "chapter";
      }
    }
    renderTraditionBar();
    populateSelects();
    refreshActiveView();
  }

  function applyUiLanguage() {
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const k = el.getAttribute("data-i18n");
      if (k) el.textContent = t(k);
    });
    document.querySelectorAll("[data-i18n-ph]").forEach((el) => {
      const k = el.getAttribute("data-i18n-ph");
      if (k) el.placeholder = t(k);
    });
    document.getElementById("topicSearchInput").placeholder = t("searchTopicPlaceholder");
    const customPrismEl = document.getElementById("customPrismInput");
    if (customPrismEl) customPrismEl.placeholder = t("customPrismPlaceholder");
    const parSearchEl = document.getElementById("parablesSearchInput");
    if (parSearchEl) parSearchEl.placeholder = t("parablesSearchPh");
    const cmdInp = document.getElementById("cmdPaletteInput");
    if (cmdInp) cmdInp.placeholder = t("cmdPalettePh");
    updatePersonaChrome();
    renderActiveFilterPills();
    renderActiveJourneyBar();
    renderSubpoleSwitch();
    if (state.activeTab === "discover") renderDiscoverHub();
    renderTraditionBar();
    populateSelects();
    renderPrismChips();
    renderReaderQuickLangs();
    syncReaderToolbarControls();
    if (state.graph) state.graph.setUiLang(state.uiLang);
    if (state.space3dCanvas) state.space3dCanvas.setUiLang(state.uiLang);
    refreshActiveView();
  }

  function populateSelects() {
    if (!state.meta) return;

    // Livres groupés par section / courant de pensée (filtrés selon la tradition active)
    const bookSelect = document.getElementById("bookSelect");
    const readerBookSelect = document.getElementById("readerBookSelect");
    const currentBookVal = state.bookId;
    const activeBooks = getActiveBooks();
    const cats = state.meta.book_categories || {};

    const sectionTitle = (sectionKey) => {
      if (sectionKey === "OT") return t("oldTestament");
      if (sectionKey === "NT") return t("newTestament");
      const mapKey = {
        DEUT: "deuterocanon",
        JUDAIC: "rabbinic",
        TOLTEC: "toltec_wisdom",
        GREEK_MYTH: "greek_myth",
        GREEK_PHIL: "greek_phil",
        WORLD_THOUGHT: "eastern_wisdom",
      }[sectionKey];
      const cat = mapKey && cats[mapKey];
      if (sectionKey === "WORLD_THOUGHT") {
        return {
          fr: "Courants du Monde (Asie, Islam, Philo)",
          es: "Corrientes del Mundo",
          el: "Παγκόσμια Ρεύματα",
          en: "World Thought Traditions",
        }[state.uiLang] || "Courants du Monde";
      }
      return (cat && (cat[state.uiLang] || cat.fr || cat.en)) || sectionKey;
    };

    const buildBookOpts = (includeAll) => {
      let html = includeAll ? `<option value="">${esc(t("allBooks"))}</option>` : "";
      const sectionsOrder = ["OT", "DEUT", "NT", "JUDAIC", "TOLTEC", "GREEK_MYTH", "GREEK_PHIL", "WORLD_THOUGHT"];
      sectionsOrder.forEach((sec) => {
        const sub = activeBooks.filter((b) => b.testament === sec);
        if (!sub.length) return;
        html += `<optgroup label="${esc(sectionTitle(sec))}">`;
        sub.forEach((b) => {
          html += `<option value="${b.book_id}">${esc(b.usfm_code)} · ${esc(localized(b, "name"))}</option>`;
        });
        html += "</optgroup>";
      });
      return html;
    };

    bookSelect.innerHTML = buildBookOpts(true);
    bookSelect.value = currentBookVal;
    readerBookSelect.innerHTML = buildBookOpts(false);
    if (!activeBooks.some((b) => b.book_id === Number(state.readerBookId)) && activeBooks.length) {
      state.readerBookId = activeBooks[0].book_id;
    }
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
    const tradGroupOpts = (state.meta.traditions || []).length
      ? `<optgroup label="${esc(t("compareTraditionGroup"))}">` +
        state.meta.traditions
          .map((tr) => `<option value="tradition:${esc(tr.tradition_id)}">${esc(tr.icon)} ${esc(localized(tr, "name") || tr.name_fr)}</option>`)
          .join("") +
        "</optgroup>"
      : "";
    const eraGroupOpts = (state.meta.eras || []).length
      ? `<optgroup label="${esc(t("cmpEraGroup"))}">` +
        state.meta.eras
          .map((er) => `<option value="era:${esc(er.era_slug)}">${esc(localized(er, "label") || er.label_fr)} (${esc(er.date_range_str)})</option>`)
          .join("") +
        "</optgroup>"
      : "";
    const regGroupOpts = (state.meta.regions || []).length
      ? `<optgroup label="${esc(t("cmpRegionGroup"))}">` +
        state.meta.regions
          .map((rg) => `<option value="region:${esc(rg.region_slug)}">${esc(localized(rg, "label") || rg.label_fr)}</option>`)
          .join("") +
        "</optgroup>"
      : "";
    const cmpOpts =
      tradGroupOpts +
      eraGroupOpts +
      regGroupOpts +
      `<optgroup label="${esc(t("filterTestament"))}">
        <option value="testament:OT">${esc(t("oldTestament"))}</option>
        <option value="testament:NT">${esc(t("newTestament"))}</option>
      </optgroup>` +
      `<optgroup label="${esc(t("filterPersona"))}">` +
      state.meta.personas
        .slice(0, 35)
        .map((p) => `<option value="persona:${p.persona_id}">${esc(localized(p, "name"))}</option>`)
        .join("") +
      "</optgroup>" +
      `<optgroup label="${esc(t("filterBook"))}">` +
      state.meta.books
        .map((b) => `<option value="book:${b.book_id}">${esc(b.usfm_code)} · ${esc(localized(b, "name"))}</option>`)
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

    // Horizon 2026 sélecteurs (Lecteur, Comparateur, Storyline)
    if ((state.meta.modern_profiles_2026 || []).length) {
      const profOpts = state.meta.modern_profiles_2026
        .map((m) => `<option value="${esc(m.profile_id)}">${esc(m.flag_emoji)} ${esc(localized(m, "label") || m.label_fr)}</option>`)
        .join("");
      const readerMp = document.getElementById("modernProfileSelect");
      if (readerMp) {
        readerMp.innerHTML = `<option value="">${esc(t("modernProfileOriginal"))}</option>${profOpts}`;
        readerMp.value = state.modernProfile || "";
      }
      const cmpMp = document.getElementById("cmpModernSelect");
      if (cmpMp) {
        cmpMp.innerHTML = `<option value="">🌐 2026</option>${profOpts}`;
        cmpMp.value = state.cmpModernProfile || "";
      }
      const stMp = document.getElementById("storylineModernSelect");
      if (stMp) {
        stMp.innerHTML = `<option value="">${esc(t("modernProfileOriginal"))}</option>${profOpts}`;
        stMp.value = state.storylineModernProfile || "";
      }
      const parMp = document.getElementById("parablesModernSelect");
      if (parMp) {
        parMp.innerHTML = profOpts;
        parMp.value = state.parablesModernProfile || "fr_2026";
      }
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

  function mergeNonOverlappingSpans(rawSpans, maxLen) {
    const valid = (rawSpans || [])
      .map((sp) => {
        const pole = String(sp.pole || "").toLowerCase();
        const isDiv = Boolean(sp.extraction_class || sp.divergence_id);
        const className =
          sp.className ||
          (pole === "a" ? "lx-mark lx-pole-a" : pole === "b" ? "lx-mark lx-pole-b" : isDiv ? "lx-mark lx-div" : "lx-mark");
        const title =
          sp.title ||
          (sp.note_fr
            ? `${sp.label || sp.extraction_class || ""}: ${sp.note_fr}`.replace(/^:\s*/, "")
            : sp.label || sp.extraction_class || sp.analysis_fr || sp.text || sp.extraction_text || "");
        return {
          start_pos: Number(sp.start_pos),
          end_pos: Number(sp.end_pos),
          pole,
          className,
          title,
        };
      })
      .filter((sp) => Number.isFinite(sp.start_pos) && Number.isFinite(sp.end_pos) && sp.start_pos >= 0 && sp.end_pos > sp.start_pos && sp.end_pos <= maxLen)
      .sort((a, b) => a.start_pos - b.start_pos || (b.end_pos - b.start_pos) - (a.end_pos - a.start_pos));

    const kept = [];
    let cursor = 0;
    for (const sp of valid) {
      if (sp.start_pos < cursor) continue;
      kept.push(sp);
      cursor = sp.end_pos;
    }
    return kept;
  }

  function renderTextWithSpans(text, spans) {
    const str = String(text ?? "");
    const cleanSpans = mergeNonOverlappingSpans(spans, str.length);
    if (!cleanSpans.length) return esc(str);

    let out = "";
    let cursor = 0;
    for (const sp of cleanSpans) {
      if (sp.start_pos > cursor) out += esc(str.slice(cursor, sp.start_pos));
      out += `<mark class="${esc(sp.className)}" title="${esc(sp.title)}">${esc(str.slice(sp.start_pos, sp.end_pos))}</mark>`;
      cursor = sp.end_pos;
    }
    if (cursor < str.length) out += esc(str.slice(cursor));
    return out;
  }

  const TTS_LANG_MAP = {
    fr: "fr-FR",
    es: "es-ES",
    el: "el-GR",
    grc: "el-GR",
    grc_sbl: "el-GR",
    en: "en-US",
    de: "de-DE",
    it: "it-IT",
    pt: "pt-PT",
    ru: "ru-RU",
    ar: "ar-SA",
    he: "he-IL",
  };

  function pickReadableTextForVerse(v) {
    const texts = (v && v.texts) || {};
    const pref = state.parallelLangs.find((lc) => texts[lc] && ["fr", "es", "en", "de", "it", "pt", "el"].includes(lc))
      || state.parallelLangs.find((lc) => texts[lc])
      || (texts.fr ? "fr" : Object.keys(texts)[0]);
    if (!pref || !texts[pref]) return null;
    return { langCode: pref, bcp47: TTS_LANG_MAP[pref] || pref, text: texts[pref] };
  }

  function stopTts() {
    state.ttsRunId += 1;
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    document.querySelectorAll(".tts-speaking").forEach((el) => el.classList.remove("tts-speaking"));
    document.getElementById("btnTtsStop")?.classList.add("hidden");
    document.getElementById("btnTtsPlay")?.classList.remove("active");
  }

  function speakVerseSequence(versesList) {
    if (!("speechSynthesis" in window)) {
      const st = document.getElementById("readerStatus");
      if (st) st.textContent = "Synthèse vocale (Web Speech API) non prise en charge sur ce navigateur.";
      return;
    }
    const items = (versesList || [])
      .map((v) => ({ v, picked: pickReadableTextForVerse(v) }))
      .filter((x) => x.picked && x.picked.text);
    if (!items.length) return;

    stopTts();
    const runId = state.ttsRunId;
    const rate = Number(document.getElementById("ttsRateSelect")?.value || 1);
    document.getElementById("btnTtsStop")?.classList.remove("hidden");
    document.getElementById("btnTtsPlay")?.classList.add("active");

    let idx = 0;
    const speakNext = () => {
      if (runId !== state.ttsRunId) return;
      document.querySelectorAll(".tts-speaking").forEach((el) => el.classList.remove("tts-speaking"));
      if (idx >= items.length) {
        document.getElementById("btnTtsStop")?.classList.add("hidden");
        document.getElementById("btnTtsPlay")?.classList.remove("active");
        return;
      }
      const { v, picked } = items[idx];
      idx += 1;
      const cardEl = document.querySelector(`[data-verse-id="${v.verse_id}"]`);
      if (cardEl) {
        cardEl.classList.add("tts-speaking");
        cardEl.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
      const utter = new SpeechSynthesisUtterance(picked.text);
      utter.lang = picked.bcp47;
      utter.rate = rate;
      utter.onend = speakNext;
      utter.onerror = () => {
        if (runId === state.ttsRunId) stopTts();
      };
      window.speechSynthesis.speak(utter);
    };
    speakNext();
  }

  async function ensureChapterInterlinear(bookId, chapter) {
    if (!bookId || !chapter || Number(bookId) > 66) return;
    const data = await apiGet(`/api/interlinear?book_id=${Number(bookId)}&chapter=${Number(chapter)}`);
    Object.assign(state.interlinearLexicon, data.lexicon || {});
    for (const mv of data.verses || []) {
      state.interlinearByVerse.set(Number(mv.verse_id), mv);
    }
  }

  async function ensureVerseInterlinear(verseId) {
    const vid = Number(verseId);
    if (!vid || state.interlinearByVerse.has(vid)) return;
    const data = await apiGet(`/api/interlinear?verse_id=${vid}`);
    Object.assign(state.interlinearLexicon, data.lexicon || {});
    for (const mv of data.verses || []) {
      state.interlinearByVerse.set(Number(mv.verse_id), mv);
    }
  }

  function renderInterlinearRibbon(verseId) {
    const mv = state.interlinearByVerse.get(Number(verseId));
    if (!mv || !(mv.tokens || []).length) return "";
    const dir = mv.src_lang === "he" ? "rtl" : "ltr";
    const tokensHtml = mv.tokens
      .map((tk) => {
        const lex = tk.strong_id ? state.interlinearLexicon[tk.strong_id] : null;
        const shortGloss = lex ? String(lex.translit || lex.strongs_def || "").slice(0, 26) : "";
        const titleHint = lex ? `${lex.lemma || ""} (${lex.translit || ""}) — ${lex.strongs_def || lex.kjv_def || ""}` : tk.strong_id || "";
        const strongBtn = tk.strong_id
          ? `<button type="button" class="il-strong-btn" data-open-strongs="${esc(tk.strong_id)}" title="${esc(titleHint)}">${esc(tk.strong_id)}${shortGloss ? " · " + esc(shortGloss) : ""}</button>`
          : "";
        const lemmaHtml = tk.lemma && tk.lemma !== tk.surface ? `<span class="il-lemma">${esc(tk.lemma)}</span>` : "";
        return `<div class="il-token">
          <span class="il-surface">${esc(tk.surface)}</span>
          ${lemmaHtml}
          ${strongBtn}
          <span class="il-morph">${esc(tk.morph_label_fr || tk.morph_fr || tk.morph || "")}</span>
        </div>`;
      })
      .join("");
    const variantHtml = mv.tr_sbl_diff
      ? `<div class="variant-banner">⚖️ <strong>TR ↔ SBLGNT :</strong> ${esc(mv.tr_sbl_diff)}</div>`
      : "";
    return `<div class="interlinear-ribbon" dir="${dir}">${tokensHtml}</div>${variantHtml}`;
  }

  async function openStrongsModal(strongId) {
    const sid = String(strongId || "").trim().toUpperCase();
    if (!sid) return;
    const data = await apiGet(`/api/strongs?id=${encodeURIComponent(sid)}`);
    document.getElementById("strongsModalTitle").textContent =
      `${data.strong_id} — ${data.lemma || ""}${data.translit ? ` (${data.translit})` : ""}`;
    const occHtml = (data.occurrences_sample || []).length
      ? `<div class="quick-topic-list">${data.occurrences_sample
          .map(
            (s) =>
              `<button type="button" class="peak-chip" data-open-book-chap="${s.book_id}:${s.chapter}" title="${esc(s.preview || "")}">📖 ${esc(s.usfm_ref)}</button>`
          )
          .join("")}</div>`
      : '<span class="muted">—</span>';
    document.getElementById("strongsModalBody").innerHTML = `
      <div class="multilang-box">
        <div><strong>Langue :</strong> ${data.lang === "he" ? "Hébreu biblique (WLC)" : "Grec Koinè (NT)"} ${data.pron ? `· <strong>Prononciation :</strong> /${esc(data.pron)}/` : ""}</div>
        ${data.derivation ? `<div><strong>Étymologie :</strong> ${esc(data.derivation)}</div>` : ""}
        ${data.strongs_def ? `<div><strong>Définition Strong :</strong> ${esc(data.strongs_def)}</div>` : ""}
        ${data.kjv_def ? `<div><strong>Usages KJV :</strong> <span class="muted">${esc(data.kjv_def)}</span></div>` : ""}
      </div>
      <div>
        <h4 style="margin:0 0 0.35rem;">Occurrences bibliques</h4>
        ${occHtml}
      </div>
    `;
    document.getElementById("strongsModal").classList.remove("hidden");
  }

  function renderActualizedBox(v) {
    const act = v && v.actualized;
    if (!act) return "";
    const markers = (act.detected_markers || [])
      .map(
        (m) =>
          `<span class="term-pill" title="${esc(m.ancient_role_fr)}">« ${esc(m.matched_text)} » → ${esc(m.modern_equivalent)}</span>`
      )
      .join("");
    return `<div class="actualized-2026-box">
      <div class="actualized-head">
        <strong>${esc(act.flag_emoji)} ${esc(t("actualizedReadingLabel"))} · ${esc(act.profile_label_fr)}</strong>
        <div class="actualized-badges">
          <span class="ctx-meter-pill">${esc(t("ctxLoadBadge"))} ${Number(act.ctx_load_pct || 0).toFixed(0)}%</span>
          <span class="ctx-meter-pill res">${esc(t("resonanceBadge"))} ${Number(act.resonance_2026_pct || 0).toFixed(0)}%</span>
        </div>
      </div>
      <div class="actualized-principle"><strong>${esc(t("invariantPrincipleLabel"))} :</strong> ${esc(act.invariant_principle_fr)}</div>
      <div class="actualized-text">${esc(act.actualized_text_fr)}</div>
      ${markers ? `<div class="actualized-markers">${markers}</div>` : ""}
    </div>`;
  }

  function renderVerseCard(v) {
    const langMeta = new Map((state.meta?.languages || []).map((l) => [l.lang_code, l]));
    const bookObj = (state.meta?.books || []).find((b) => b.book_id === v.book_id);
    const refLabel = bookObj ? `${localized(bookObj, "name")} ${v.chapter}:${v.verse}` : v.usfm_ref;
    const prismActive = Boolean(state.prismId || state.customPrism);
    const pMatched = Boolean(v.prism && v.prism.matched);
    const pPoles = (v.prism && v.prism.poles) || [];

    const cardClasses = ["verse-card"];
    if (prismActive && v.prism) {
      if (pMatched) cardClasses.push(pPoles.length > 1 ? "prism-both" : "prism-hit");
      else if (state.readerMode === "chapter") cardClasses.push("dimmed");
    }

    const colsHtml = state.parallelLangs
      .filter((lc) => v.texts && v.texts[lc])
      .map((lc) => {
        const meta = langMeta.get(lc);
        const dir = meta && meta.direction === "RTL" ? "rtl" : "ltr";
        const prismSpans = (v.prism && v.prism.spans && v.prism.spans[lc]) || [];
        const divSpans = (v.lx_spans_by_lang && v.lx_spans_by_lang[lc]) || [];
        const combinedSpans = prismActive && prismSpans.length ? [...prismSpans, ...divSpans] : divSpans;
        return `<div class="parallel-col" dir="${dir}">
          <div class="parallel-col-head">${esc(lc.toUpperCase())} · ${esc(meta ? meta.edition_code : lc)}</div>
          <div>${renderTextWithSpans(v.texts[lc], combinedSpans)}</div>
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

    const divAlertsHtml = (v.divergences || []).length
      ? `<div class="verse-div-alerts">${v.divergences
          .map(
            (d) => `<div class="verse-div-alert">
              <div>
                <span class="severity-badge sev-${esc(d.severity)}">${esc(d.severity)}</span>
                <span class="term-pill">${esc(d.source_lang.toUpperCase())}: ${esc(d.source_term)}</span>
                <strong>${esc(d.title_fr)}</strong>
                <span class="muted"> — ${esc((d.analysis_fr || "").slice(0, 140))}${(d.analysis_fr || "").length > 140 ? "…" : ""}</span>
              </div>
              <div style="display:flex;gap:6px;flex-wrap:wrap;">
                ${d.related_loc ? `<button type="button" class="peak-chip" data-open-book-chap="${d.related_loc.book_id}:${d.related_loc.chapter}">→ ${esc(d.related_usfm)}</button>` : ""}
                <button type="button" class="peak-chip" data-inspect-divergences="${esc(v.usfm_ref)}">🔍 Analyser</button>
              </div>
            </div>`
          )
          .join("")}</div>`
      : "";

    const ilActive = (state.interlinearOpen || state.verseIlOpen.has(Number(v.verse_id))) && Number(v.book_id) <= 66;
    const ilBtnHtml = Number(v.book_id) <= 66
      ? `<button type="button" class="peak-chip verse-mini-actions ${ilActive ? "active" : ""}" data-toggle-verse-il="${v.verse_id}" title="Interlinéaire hébreu / grec">🔤</button>`
      : "";
    const speakBtnHtml = `<button type="button" class="peak-chip verse-mini-actions" data-speak-verse="${v.verse_id}" title="Écouter ce verset">🔊</button>`;

    return `<article class="${cardClasses.join(" ")}" data-verse-id="${v.verse_id}">
      <div class="verse-header">
        <span class="verse-ref">${esc(refLabel)} <span class="muted">(${esc(v.usfm_ref)})</span></span>
        <div class="verse-badges">${speakBtnHtml}${ilBtnHtml}${speakersHtml}</div>
      </div>
      <div class="parallel-grid">${colsHtml || '<span class="muted">Aucune traduction active pour ce verset.</span>'}</div>
      ${renderActualizedBox(v)}
      <div id="il-slot-${v.verse_id}">${ilActive ? renderInterlinearRibbon(v.verse_id) : ""}</div>
      ${divAlertsHtml}
      ${state.showVerseTopics && topicsHtml ? `<div class="verse-topics-row">${topicsHtml}</div>` : ""}
    </article>`;
  }

  function renderFluidChapter(verses, showRefHeaders = false) {
    if (!verses || !verses.length) return "";
    const langMeta = new Map((state.meta?.languages || []).map((l) => [l.lang_code, l]));
    const bookById = new Map((state.meta?.books || []).map((b) => [b.book_id, b]));
    let lc = state.parallelLangs[0] || "fr";
    if (!verses.some((v) => v.texts && v.texts[lc])) {
      lc = verses[0]?.texts?.fr ? "fr" : Object.keys(verses[0]?.texts || {})[0] || "fr";
    }
    const meta = langMeta.get(lc);
    const dir = meta && meta.direction === "RTL" ? "rtl" : "ltr";
    const prismActive = Boolean(state.prismId || state.customPrism);

    const blocks = verses
      .map((v) => {
        const txt = v.texts && v.texts[lc];
        if (!txt) return "";
        const bookObj = bookById.get(v.book_id);
        const refLabel = bookObj ? `${localized(bookObj, "name")} ${v.chapter}:${v.verse}` : v.usfm_ref;
        const pMatched = Boolean(v.prism && v.prism.matched);
        const pPoles = (v.prism && v.prism.poles) || [];
        const vClasses = ["fluid-verse"];
        if (prismActive && v.prism) {
          if (pMatched) vClasses.push(pPoles.length > 1 ? "prism-both" : "prism-hit");
          else if (state.readerMode === "chapter") vClasses.push("dimmed");
        }

        const prismSpans = (v.prism && v.prism.spans && v.prism.spans[lc]) || [];
        const divSpans = (v.lx_spans_by_lang && v.lx_spans_by_lang[lc]) || [];
        const combinedSpans = prismActive && prismSpans.length ? [...prismSpans, ...divSpans] : divSpans;

        const spoken = (v.personas || []).filter((p) => p.role === "spoken").slice(0, 2);
        const spokenHtml = spoken
          .map((p) => `<button type="button" class="speaker-badge fluid-speaker" data-jump-persona="${p.persona_id}">🗣️ ${esc(localized(p, "name").split(" ")[0])}</button>`)
          .join("");

        const topicsHtml =
          state.showVerseTopics && (v.topics || []).length
            ? `<div class="verse-topics-row" style="margin-top:4px;">${v.topics
                .map((tp) => `<button type="button" class="topic-pill" data-inspect-topic="${tp.topic_id}"><span>${esc(localized(tp, "label"))}</span></button>`)
                .join("")}</div>`
            : "";

        const divAlertsHtml = (v.divergences || []).length
          ? `<div class="verse-div-alerts">${v.divergences
              .map(
                (d) => `<div class="verse-div-alert">
                  <div>
                    <span class="severity-badge sev-${esc(d.severity)}">${esc(d.severity)}</span>
                    <span class="term-pill">${esc(d.source_lang.toUpperCase())}: ${esc(d.source_term)}</span>
                    <strong>${esc(d.title_fr)}</strong>
                  </div>
                  <button type="button" class="peak-chip" data-inspect-divergences="${esc(v.usfm_ref)}">🔍 Analyser</button>
                </div>`
              )
              .join("")}</div>`
          : "";

        const prefixHtml = showRefHeaders
          ? `<button type="button" class="fluid-ref-chip" data-open-book-chap="${v.book_id}:${v.chapter}">📖 ${esc(refLabel)}</button> `
          : `<sup class="verse-num">${v.verse}</sup>`;
        const ilActive = (state.interlinearOpen || state.verseIlOpen.has(Number(v.verse_id))) && Number(v.book_id) <= 66;
        const inlineBtns = `<button type="button" class="peak-chip verse-mini-actions" data-speak-verse="${v.verse_id}" title="Écouter">🔊</button>`
          + (Number(v.book_id) <= 66 ? `<button type="button" class="peak-chip verse-mini-actions" data-toggle-verse-il="${v.verse_id}" title="Interlinéaire">🔤</button>` : "");

        return `<div class="${vClasses.join(" ")}" data-verse-id="${v.verse_id}">
          ${prefixHtml}${spokenHtml ? spokenHtml + " " : ""}<span class="fluid-verse-text">${renderTextWithSpans(txt, combinedSpans)}</span> ${inlineBtns}
          ${renderActualizedBox(v)}
          <div id="il-slot-${v.verse_id}">${ilActive ? renderInterlinearRibbon(v.verse_id) : ""}</div>
          ${divAlertsHtml}
          ${topicsHtml}
        </div>`;
      })
      .join("");

    return `<div class="card fluid-chapter-sheet" dir="${dir}">
      <div class="fluid-sheet-head muted">${esc(lc.toUpperCase())} · ${esc(meta ? meta.edition_title : lc)}</div>
      ${blocks}
    </div>`;
  }

  function renderVersesListHtml(verses, showRefHeaders = false) {
    if (!verses || !verses.length) return "";
    if (state.readerLayout === "fluid" && state.parallelLangs.length === 1) {
      return renderFluidChapter(verses, showRefHeaders);
    }
    return verses.map(renderVerseCard).join("");
  }

  function renderNetworkA11yTable() {
    const wrap = document.getElementById("networkA11yTableWrap");
    if (!wrap) return;
    wrap.classList.toggle("hidden", !state.networkTableOpen);
    const btn = document.getElementById("btnNetworkTable");
    if (btn) {
      btn.classList.toggle("active", state.networkTableOpen);
      btn.setAttribute("aria-expanded", String(state.networkTableOpen));
    }
    if (!state.networkTableOpen || !state.lastNetworkData) return;

    const nodes = [...(state.lastNetworkData.nodes || [])]
      .sort((a, b) => (b.filtered_verse_count || 0) - (a.filtered_verse_count || 0))
      .slice(0, 80);
    const edgeDeg = new Map();
    for (const e of state.lastNetworkData.edges || []) {
      edgeDeg.set(e.source, (edgeDeg.get(e.source) || 0) + 1);
      edgeDeg.set(e.target, (edgeDeg.get(e.target) || 0) + 1);
    }
    const domMap = new Map((state.meta?.domains || []).map((d) => [d.domain_id, localized(d, "name")]));

    wrap.innerHTML = `
      <table class="a11y-table">
        <caption class="muted" style="text-align:left;padding:0.4rem 0.6rem;">Sujets du graphe actif (${nodes.length} affichés)</caption>
        <thead><tr><th>Sujet</th><th>Domaine</th><th>Versets</th><th>Liens</th><th>Action</th></tr></thead>
        <tbody>
          ${nodes
            .map(
              (n) => `<tr>
                <td><strong>${esc(localized(n, "label"))}</strong></td>
                <td>${esc(domMap.get(n.domain_id) || n.domain_id || "—")}</td>
                <td>${(n.filtered_verse_count || 0).toLocaleString()}</td>
                <td>${edgeDeg.get(n.topic_id) || 0}</td>
                <td><button type="button" class="peak-chip" data-inspect-topic="${n.topic_id}">Inspecter</button></td>
              </tr>`
            )
            .join("")}
        </tbody>
      </table>
    `;
  }

  async function refreshNetwork() {
    const q = buildFilterQuery({
      max_nodes: state.maxNodes,
      min_edge_shared: state.minEdge,
      focus_topic_id: state.focusTopicId || "",
    });
    const data = await apiGet(`/api/network?${q}`);
    state.lastNetworkData = data;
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
    renderNetworkA11yTable();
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
        <button type="button" class="primary-btn" data-open-storyline="${tp.topic_id}">${esc(t("storylineBtn"))}</button>
        <button type="button" class="chip-btn" data-focus-ego="${tp.topic_id}">${esc(t("focusEgo"))}</button>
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
    if (isMobileViewport()) {
      document.getElementById("inspectorDrawer")?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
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
    if (isMobileViewport()) {
      document.getElementById("inspectorDrawer")?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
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

  function renderPrismChips() {
    const wrap = document.getElementById("prismChips");
    if (!wrap) return;
    wrap.innerHTML = (state.prismsMeta || [])
      .map((p) => {
        const active = state.prismId === p.prism_id;
        const dot = p.is_dual
          ? `<span class="prism-dot-dual" style="background:linear-gradient(90deg, ${p.color_hex} 50%, ${p.secondary_color_hex} 50%)"></span>`
          : `<span class="prism-dot" style="background:${p.color_hex}"></span>`;
        const name = localized(p, "name") || p.name_fr;
        return `<button type="button" class="chip-btn prism-chip ${active ? "active" : ""}" data-select-prism="${esc(p.prism_id)}">${dot}<span>${esc(name)}</span></button>`;
      })
      .join("");
  }

  function updatePrismModeButtons(isDual = false) {
    const bothBtn = document.getElementById("btnPrismBothMode");
    if (bothBtn) bothBtn.classList.toggle("hidden", !isDual);
    document.querySelectorAll("#prismModeRow [data-prism-mode]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.prismMode === state.readerMode);
    });
  }

  async function refreshPrismPanel() {
    const summaryEl = document.getElementById("prismSummaryCard");
    const clearBtn = document.getElementById("btnClearPrism");
    const hasPrism = Boolean(state.prismId || state.customPrism);
    if (!summaryEl || !clearBtn) return;

    clearBtn.classList.toggle("hidden", !hasPrism);
    if (!hasPrism) {
      summaryEl.classList.add("hidden");
      return;
    }

    const q = buildFilterQuery({
      prism_id: state.prismId,
      custom_prism: state.customPrism,
      mode: state.readerMode === "bible_both" ? "both" : "all",
      limit: 12,
      offset: 0,
    });
    const data = await apiGet(`/api/prism-scan?${q}`);
    const p = data.prism;
    summaryEl.classList.remove("hidden");
    updatePrismModeButtons(Boolean(p.is_dual));

    const descEl = document.getElementById("prismDescription");
    const dualLegend = p.is_dual
      ? `<div style="margin-top:4px;font-size:0.82rem;">
          <span class="prism-dot" style="background:${p.color_hex}"></span> <strong>${esc(p.pole_a_label_fr || "Pôle A")}</strong>
          &nbsp;↔&nbsp;
          <span class="prism-dot" style="background:${p.secondary_color_hex}"></span> <strong>${esc(p.pole_b_label_fr || "Pôle B")}</strong>
        </div>`
      : "";
    descEl.innerHTML = `<strong>${esc(localized(p, "name") || p.name_fr)}</strong> — ${esc(p.description_fr || "")}${dualLegend}`;

    const badgesEl = document.getElementById("prismStatsBadges");
    badgesEl.innerHTML = p.is_dual
      ? `<span class="prism-badge">${data.all_total.toLocaleString()} versets</span>
         <span class="prism-badge" style="border-color:${p.color_hex}">${data.pole_a_total.toLocaleString()} ${esc(p.pole_a_label_fr || "Pôle A")}</span>
         <span class="prism-badge" style="border-color:${p.secondary_color_hex}">${data.pole_b_total.toLocaleString()} ${esc(p.pole_b_label_fr || "Pôle B")}</span>
         <span class="prism-badge" style="border-color:#d97706">${data.both_total.toLocaleString()} en tension duale</span>`
      : `<span class="prism-badge">${data.all_total.toLocaleString()} versets correspondants</span>`;

    const books = data.books || [];
    const maxHits = Math.max(1, ...books.map((b) => b.total_hits));
    const stripEl = document.getElementById("prismBookStrip");
    stripEl.style.gridTemplateColumns = `repeat(${Math.max(1, books.length)}, minmax(4px, 1fr))`;
    stripEl.style.minWidth = `${Math.max(220, books.length * 6)}px`;
    stripEl.innerHTML = books
      .map((b, idx) => {
        const isSectionBoundary = idx > 0 && books[idx - 1].testament !== b.testament;
        const cls = `prism-book-cell${isSectionBoundary ? " nt-start" : ""}`;
        const label = localized(b, "name") || b.name_fr;
        if (p.is_dual) {
          const ha = b.pole_a > 0 ? Math.max(3, Math.round((b.pole_a / maxHits) * 34)) : 0;
          const hb = b.pole_b > 0 ? Math.max(3, Math.round((b.pole_b / maxHits) * 34)) : 0;
          const tip = `${label}: ${b.total_hits} (${b.pole_a} vs ${b.pole_b}, dual:${b.both})`;
          return `<button type="button" class="${cls}" data-open-book="${b.book_id}" title="${esc(tip)}">
            ${hb ? `<span class="prism-bar-b" style="height:${hb}px;background:${p.secondary_color_hex}"></span>` : ""}
            ${ha ? `<span class="prism-bar-a" style="height:${ha}px;background:${p.color_hex}"></span>` : ""}
          </button>`;
        }
        const h = b.total_hits > 0 ? Math.max(3, Math.round((b.total_hits / maxHits) * 36)) : 0;
        return `<button type="button" class="${cls}" data-open-book="${b.book_id}" title="${esc(`${label}: ${b.total_hits} versets`)}">
          ${h ? `<span class="prism-bar-single" style="height:${h}px;background:${p.color_hex || "var(--accent)"}"></span>` : ""}
        </button>`;
      })
      .join("");

    const peaksEl = document.getElementById("prismPeakChapters");
    const peaks = data.top_chapters || [];
    peaksEl.innerHTML = peaks.length
      ? `<span class="muted small-note">Chapitres clés :</span>` +
        peaks
          .slice(0, 10)
          .map((ch) => {
            const bName = localized(ch, "name") || ch.name_fr;
            const info = p.is_dual ? `${ch.pole_a}/${ch.pole_b}` : `${ch.total_hits}`;
            return `<button type="button" class="peak-chip" data-open-book-chap="${ch.book_id}:${ch.chapter}">${esc(bName)} ${ch.chapter} (${info})</button>`;
          })
          .join("")
      : "";
  }

  function activatePrism(prismId, customQuery = "") {
    state.prismId = prismId;
    state.customPrism = customQuery;
    if (prismId || customQuery) state.prismBodyOpen = true;
    else if (isMobileViewport()) state.prismBodyOpen = false;
    if (!prismId && !customQuery && (state.readerMode === "chapter_filtered" || state.readerMode === "bible_top" || state.readerMode === "bible_both")) {
      state.readerMode = "chapter";
    }
    renderPrismChips();
    syncReaderToolbarControls();
    refreshPrismPanel();
    refreshReader();
  }

  function updateBottomChapterNav(isChapterView, bookObj) {
    const navEl = document.getElementById("readerBottomNav");
    const lblEl = document.getElementById("bottomChapLabel");
    if (!navEl || !lblEl) return;
    navEl.classList.toggle("hidden", !isChapterView);
    if (isChapterView) {
      lblEl.textContent = `${bookObj ? localized(bookObj, "name") : ""} ${state.readerChapter}`;
    }
  }

  function formatDateSpan(d0, d1) {
    const fmt = (y) => (y < 0 ? `${Math.abs(y)} av. J.-C.` : `${y} apr. J.-C.`);
    return d0 === d1 ? fmt(d0) : `${fmt(d0)} → ${fmt(d1)}`;
  }

  async function loadAndRenderReaderContext(bookId, chapter) {
    const card = document.getElementById("readerContextCard");
    if (!card || !bookId) {
      card?.classList.add("hidden");
      return;
    }
    try {
      const data = await apiGet(`/api/context?book_id=${bookId}&chapter=${chapter}`);
      const ctx = data.historical_context;
      if (!ctx) {
        card.classList.add("hidden");
        return;
      }
      card.classList.remove("hidden");
      const eraBadge = document.getElementById("ctxEraBadge");
      if (eraBadge) {
        eraBadge.textContent = ctx.era_label_fr || "";
        eraBadge.style.borderColor = ctx.era_color || "var(--accent)";
      }
      const dateBadge = document.getElementById("ctxDateBadge");
      if (dateBadge) dateBadge.textContent = `⏳ ${formatDateSpan(ctx.date_start, ctx.date_end)}`;
      const placeBadge = document.getElementById("ctxPlaceBadge");
      if (placeBadge) placeBadge.textContent = `📍 ${ctx.place_label_fr || ""}`;
      const quickSum = document.getElementById("ctxQuickSummary");
      if (quickSum) quickSum.textContent = ctx.historical_crisis_fr || ctx.political_regime_fr || "";

      const bodyEl = document.getElementById("readerContextBody");
      bodyEl?.classList.toggle("hidden", !state.contextBannerOpen);
      const toggleBtn = document.getElementById("btnToggleContextBanner");
      if (toggleBtn) {
        toggleBtn.setAttribute("aria-expanded", String(state.contextBannerOpen));
        toggleBtn.textContent = state.contextBannerOpen ? "▴ Masquer contexte" : "▾ Contexte & Carte";
      }

      const metaGrid = document.getElementById("readerCtxMetaGrid");
      if (metaGrid) {
        metaGrid.innerHTML = `
          <div class="context-meta-cell"><strong>Régime / Milieu</strong><div>${esc(ctx.political_regime_fr || "—")}</div></div>
          <div class="context-meta-cell"><strong>Auditoire</strong><div>${esc(ctx.audience_fr || "—")}</div></div>
          <div class="context-meta-cell"><strong>Enjeu historique</strong><div>${esc(ctx.historical_crisis_fr || "—")}</div></div>
        `;
      }
      const wikiBox = document.getElementById("readerCtxWiki");
      if (wikiBox) {
        wikiBox.innerHTML = `
          <div>${esc(ctx.wiki_extract_fr || "")}</div>
          <div class="muted small-note" style="margin-top:4px;">
            Source : <a href="${esc(ctx.wiki_url_fr || "#")}" target="_blank" rel="noopener">${esc(ctx.wiki_title_fr || "Wikipédia")}</a> · ${esc(ctx.license_note || "CC BY-SA 4.0")}
          </div>
        `;
      }
      const linksRow = document.getElementById("readerCtxLinksRow");
      if (linksRow) {
        const conv = (data.convergent_chapters || []).slice(0, 3)
          .map((c) => `<button type="button" class="peak-chip" data-open-book-chap="${c.book_id}:${c.chapter}" title="${esc(c.era_label_fr || "")}">🤝 Convergence pur ${Math.round((c.pure_sim || 0) * 100)}% · ${esc(c.label_fr)}</button>`)
          .join("");
        const opp = (data.opposing_targets || []).slice(0, 2)
          .map((c) => `<button type="button" class="peak-chip" ${c.book_id > 0 ? `data-open-book-chap="${c.book_id}:${c.chapter}"` : ""}>⚡ Tension · ${esc(c.label_fr)} (${esc(c.axis_label_fr || "")})</button>`)
          .join("");
        linksRow.innerHTML = conv + opp;
      }
      const mapEl = document.getElementById("readerCtxMap");
      if (mapEl && window.ContextGeoMap) {
        window.ContextGeoMap.renderChapter(mapEl, ctx);
      }
    } catch (_e) {
      card.classList.add("hidden");
    }
  }

  async function refreshReader() {
    stopTts();
    const streamEl = document.getElementById("readerVersesList");
    const statusEl = document.getElementById("readerStatus");
    const hasPrism = Boolean(state.prismId || state.customPrism);
    syncReaderToolbarControls();
    updatePrismModeButtons(Boolean((state.prismsMeta || []).find((p) => p.prism_id === state.prismId)?.is_dual || state.customPrism.includes("vs")));

    if (hasPrism && (state.readerMode === "bible_top" || state.readerMode === "bible_both")) {
      document.getElementById("readerContextCard")?.classList.add("hidden");
      state.chapterParables = [];
      renderReaderParablesStrip([]);
      updateBottomChapterNav(false, null);
      const q = buildFilterQuery({
        prism_id: state.prismId,
        custom_prism: state.customPrism,
        mode: state.readerMode === "bible_both" ? "both" : "all",
        limit: 40,
        offset: 0,
      });
      const data = await apiGet(`/api/prism-scan?${q}`);
      const verses = data.verses || [];
      state.lastReaderVerses = verses;
      if (state.interlinearOpen) {
        await Promise.all(verses.filter((v) => Number(v.book_id) <= 66).slice(0, 25).map((v) => ensureVerseInterlinear(v.verse_id)));
      }
      statusEl.textContent = `Prisme « ${data.prism.name_fr} » : ${data.total_matched} passages trouvés (${verses.length} affichés, ${data.elapsed_ms} ms)`;
      streamEl.innerHTML = renderVersesListHtml(verses, true);
      return;
    }

    if (state.readerMode === "persona" && state.personaId) {
      document.getElementById("readerContextCard")?.classList.add("hidden");
      state.chapterParables = [];
      renderReaderParablesStrip([]);
      updateBottomChapterNav(false, null);
      const q = buildFilterQuery({
        limit: 80,
        offset: 0,
        prism_id: state.prismId,
        custom_prism: state.customPrism,
        modern_profile: state.modernProfile,
      });
      const data = await apiGet(`/api/passage?${q}`);
      const verses = data.verses || [];
      state.lastReaderVerses = verses;
      if (state.interlinearOpen) {
        await Promise.all(verses.filter((v) => Number(v.book_id) <= 66).slice(0, 25).map((v) => ensureVerseInterlinear(v.verse_id)));
      }
      statusEl.textContent = `${data.total} versets trouvés pour le personnage filtré (affichage des 80 premiers).`;
      streamEl.innerHTML = renderVersesListHtml(verses, true);
      return;
    }

    const q = buildFilterQuery({
      book_id: state.readerBookId,
      chapter: state.readerChapter,
      prism_id: state.prismId,
      custom_prism: state.customPrism,
      modern_profile: state.modernProfile,
      limit: 180,
    });
    loadAndRenderReaderContext(state.readerBookId, state.readerChapter);
    const data = await apiGet(`/api/passage?${q}`);
    const book = state.meta.books.find((b) => b.book_id === Number(state.readerBookId));
    const verses =
      hasPrism && state.readerMode === "chapter_filtered"
        ? (data.verses || []).filter((v) => v.prism && v.prism.matched)
        : data.verses || [];
    state.lastReaderVerses = verses;
    state.chapterParables = data.chapter_parables || [];
    renderReaderParablesStrip(state.chapterParables);
    if (state.interlinearOpen && Number(state.readerBookId) <= 66) {
      await ensureChapterInterlinear(state.readerBookId, state.readerChapter);
    }
    const hitCount = (data.verses || []).filter((v) => v.prism && v.prism.matched).length;
    const prismNote = hasPrism ? ` · ${hitCount} versets du prisme` : "";
    statusEl.textContent = `${book ? localized(book, "name") : ""} ${state.readerChapter} · ${verses.length}/${data.total} ${t("versesUnit")}${prismNote} (${data.elapsed_ms} ms)`;
    updateBottomChapterNav(true, book);
    streamEl.innerHTML =
      renderVersesListHtml(verses, false) ||
      '<div class="card muted">Aucun verset ne correspond à ce prisme dans ce chapitre.</div>';

    if (state.pendingScrollVerseId) {
      const targetVid = state.pendingScrollVerseId;
      state.pendingScrollVerseId = null;
      requestAnimationFrame(() => {
        const el = streamEl.querySelector(`[data-verse-id="${targetVid}"]`);
        if (el) {
          el.scrollIntoView({ behavior: "smooth", block: "center" });
          el.classList.add("parable-highlight-flash");
          setTimeout(() => el.classList.remove("parable-highlight-flash"), 2600);
        }
      });
    }
  }

  async function refreshDivergences() {
    const listEl = document.getElementById("divergencesList");
    const statsEl = document.getElementById("divStatsBar");
    if (!listEl || !statsEl) return;

    const q = buildFilterQuery({
      div_category: state.divCategory,
      severity: state.divSeverity,
      q: state.divQuery,
      limit: 40,
      offset: 0,
    });
    const data = await apiGet(`/api/divergences?${q}`);
    const langMeta = new Map((state.meta?.languages || []).map((l) => [l.lang_code, l]));

    const sevCounts = data.by_severity || {};
    statsEl.innerHTML = `<span class="prism-badge">${data.total} divergences filtrées</span>
      <span class="severity-badge sev-major">major: ${sevCounts.major || 0}</span>
      <span class="severity-badge sev-notable">notable: ${sevCounts.notable || 0}</span>
      <span class="severity-badge sev-nuance">nuance: ${sevCounts.nuance || 0}</span>
      <span class="prism-badge">${Object.entries(data.by_category || {}).map(([k, v]) => `${t("divCat_" + k)}: ${v}`).join(" · ")}</span>`;

    if (!(data.items || []).length) {
      listEl.innerHTML = '<div class="card muted">Aucune divergence ne correspond aux filtres sélectionnés.</div>';
      return;
    }

    listEl.innerHTML = data.items
      .map((it) => {
        const displayLangs = Array.from(new Set([it.source_lang, ...state.parallelLangs])).filter((lc) => it.texts && it.texts[lc]);
        const colsHtml = displayLangs
          .map((lc) => {
            const meta = langMeta.get(lc);
            const dir = (meta && meta.direction === "RTL") || lc === "he" || lc === "ar" ? "rtl" : "ltr";
            const spans = ((it.spans_by_lang && it.spans_by_lang[lc]) || []).map((sp) => ({
              ...sp,
              className: "lx-mark lx-div",
              title: `${sp.extraction_class}: ${sp.text || ""}${sp.note_fr ? " — " + sp.note_fr : ""}`,
            }));
            return `<div class="parallel-col" dir="${dir}">
              <div class="parallel-col-head">${esc(lc.toUpperCase())} · ${esc(meta ? meta.edition_code : lc)}</div>
              <div>${renderTextWithSpans(it.texts[lc], spans)}</div>
            </div>`;
          })
          .join("");

        return `<article class="card divergence-card">
          <div class="divergence-card-head">
            <div class="divergence-badges">
              <button type="button" class="peak-chip" data-open-book-chap="${it.book_id}:${it.chapter}">📖 ${esc(it.usfm_ref)}</button>
              <span class="severity-badge sev-${esc(it.severity)}">${esc(it.severity)}</span>
              <span class="category-badge">${esc(t(`divCat_${it.category}`))}</span>
              <span class="term-pill">${esc(it.source_lang.toUpperCase())}: ${esc(it.source_term)}${it.source_gloss ? ` ≈ ${esc(it.source_gloss)}` : ""}</span>
            </div>
            ${it.related_loc ? `<button type="button" class="peak-chip" data-open-book-chap="${it.related_loc.book_id}:${it.related_loc.chapter}">→ Comparer ${esc(it.related_usfm)}</button>` : ""}
          </div>
          <div>
            <strong>${esc(it.title_fr)}</strong>
            <p class="divergence-analysis">${esc(it.analysis_fr)}</p>
          </div>
          <div class="divergence-cols">${colsHtml}</div>
        </article>`;
      })
      .join("");
  }

  async function runFtsSearch(queryText) {
    if (!queryText.trim()) return;
    state.readerMode = "search";
    updateBottomChapterNav(false, null);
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
    state.lastReaderVerses = data.verses || [];
    document.getElementById("readerVersesList").innerHTML =
      topicsBar + (data.verses || []).map(renderVerseCard).join("");
  }

  async function refreshCompare() {
    const left = document.getElementById("compareLeftSelect").value || "persona:moses";
    const right = document.getElementById("compareRightSelect").value || "persona:jesus";
    const isLab = state.cmpMode === "lab";
    document.getElementById("btnCmpModeTheme")?.classList.toggle("active", !isLab);
    document.getElementById("btnCmpModeLab")?.classList.toggle("active", isLab);
    document.getElementById("cmpAlphaWrap")?.classList.toggle("hidden", !isLab);
    document.getElementById("cmpModernSelect")?.classList.toggle("hidden", !isLab);

    if (isLab) {
      const data = await apiGet(
        `/api/compare/decontextualized?left=${encodeURIComponent(left)}&right=${encodeURIComponent(right)}&persona_scope=${state.personaScope}&alpha=${state.cmpAlpha}&modern_profile=${encodeURIComponent(state.cmpModernProfile)}`
      );
      const rawPct = Math.round((data.raw_similarity || 0) * 100);
      const purePct = Math.round((data.pure_similarity || 0) * 100);
      const gainPct = Math.round((data.context_gain || 0) * 100);
      const gainSign = gainPct >= 0 ? "+" : "";

      const polarRows = (data.polar_profile || [])
        .map((ax) => {
          const lPos = Math.max(4, Math.min(96, 50 + (ax.left_score || 0) * 120));
          const rPos = Math.max(4, Math.min(96, 50 + (ax.right_score || 0) * 120));
          return `<div class="polar-axis-row">
            <div><strong>${esc(localized(ax, "label"))}</strong><div class="muted small-note">${esc(ax.pole_neg_fr.split(" ").slice(0, 3).join(" "))} ↔ ${esc(ax.pole_pos_fr.split(" ").slice(0, 3).join(" "))}</div></div>
            <div class="polar-track" title="A=${ax.left_score} · B=${ax.right_score}">
              <div class="polar-mid"></div>
              <div class="polar-dot left" style="left:${lPos}%" title="Profil A (${ax.left_score})"></div>
              <div class="polar-dot right" style="left:${rPos}%" title="Profil B (${ax.right_score})"></div>
            </div>
            <div class="muted small-note">Δ ${(ax.delta >= 0 ? "+" : "") + Number(ax.delta || 0).toFixed(2)}</div>
          </div>`;
        })
        .join("");

      const convHtml = (data.convergences || [])
        .map(
          (c) => `<button type="button" class="topic-pill" data-open-storyline="${c.topic_id}">
            <span>${esc(localized(c, "label"))}</span>
            <span class="sim-badge">${Math.round((c.pure_alignment || 0) * 100)}%</span>
          </button>`
        )
        .join("");

      const oppHtml = (data.oppositions || [])
        .map(
          (o) => `<div class="neighbor-item">
            <div class="neighbor-row-top">
              <strong>${esc(o.left_label_fr)} ⚡ ${esc(o.right_label_fr)}</strong>
              <span class="severity-badge sev-major">${esc(o.axis_label_fr || o.axis_key)}</span>
            </div>
            <div class="muted small-note">Polarité ${Number(o.polarity || 0).toFixed(2)} · Brut ${Math.round((o.raw_sim || 0) * 100)}% → Pur ${Math.round((o.pure_sim || 0) * 100)}%</div>
          </div>`
        )
        .join("");

      const sampL = ((data.samples_2026 || {}).left || []).map(renderVerseCard).join("");
      const sampR = ((data.samples_2026 || {}).right || []).map(renderVerseCard).join("");
      const samplesHtml = (sampL || sampR)
        ? `<div class="storyline-split-grid" style="margin-top:0.85rem;">
            <div class="card"><h3>${esc(t("actualizedBadge"))} · A</h3>${sampL || '<span class="muted">—</span>'}</div>
            <div class="card"><h3>${esc(t("actualizedBadge"))} · B</h3>${sampR || '<span class="muted">—</span>'}</div>
          </div>`
        : "";

      document.getElementById("compareResult").innerHTML = `
        <div class="lab-kpi-grid">
          <div class="lab-kpi-card"><div class="muted small-note">Similarité brute (avec décor)</div><div class="lab-kpi-val">${rawPct}%</div><div class="muted small-note">A: ${data.left_verse_count} v. (ctx ${data.left_ctx_load_pct}%)</div></div>
          <div class="lab-kpi-card"><div class="muted small-note">Similarité pure (α=${Math.round((data.alpha || 1) * 100)}%)</div><div class="lab-kpi-val">${purePct}%</div><div class="muted small-note">B: ${data.right_verse_count} v. (ctx ${data.right_ctx_load_pct}%)</div></div>
          <div class="lab-kpi-card"><div class="muted small-note">Écart révélé par décontextualisation</div><div class="lab-kpi-val">${gainSign}${gainPct}%</div><div class="muted small-note">${gainPct >= 0 ? "Convergence masquée par les contextes" : "Divergence structurelle confirmée"}</div></div>
        </div>
        <div class="card" style="margin-bottom:0.85rem;">
          <div class="card-head"><h3>${esc(t("cmpPolarAxesTitle"))}</h3><span class="muted small-note"><span style="color:#2563eb;">● A</span> · <span style="color:#e11d48;">● B</span></span></div>
          ${polarRows}
        </div>
        <div class="storyline-split-grid">
          <div class="card"><h3>🤝 ${esc(t("cmpConvergencesTitle"))}</h3><div class="quick-topic-list">${convHtml || '<span class="muted">—</span>'}</div></div>
          <div class="card"><h3>⚡ ${esc(t("cmpOppositionsTitle"))}</h3><div class="neighbor-list">${oppHtml || '<span class="muted">—</span>'}</div></div>
        </div>
        ${samplesHtml}
      `;
      return;
    }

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

  async function inspectSpace3dPoint(entityType, entityId) {
    if (!entityType || !entityId) return;
    state.space3dSelected = { entity_type: entityType, id: entityId };
    if (state.space3dCanvas) state.space3dCanvas.setSelected(entityType, entityId);
    const data = await apiGet(
      `/api/embeddings/neighbors?${buildFilterQuery({ type: entityType, id: entityId })}`
    );
    const e = data.entity;
    const typeBadges = { topic: "Concept", chapter: "Chapitre", book: "Livre", persona: "Penseur" };
    const modelName = state.space3dData?.meta?.model_name || "gemini-embedding-001";

    let actionBtns = "";
    if (e.entity_type === "topic") {
      actionBtns = `
        <button type="button" class="primary-btn" data-open-storyline="${esc(e.id)}">${esc(t("storylineBtn"))}</button>
        <button type="button" class="chip-btn" data-inspect-topic="${esc(e.id)}">🕸️ Graphe</button>
        <button type="button" class="ghost-btn" data-pin-topic="${esc(e.id)}">📌 Carte</button>`;
    } else if (e.entity_type === "chapter") {
      actionBtns = `<button type="button" class="primary-btn" data-open-book-chap="${e.book_id}:${e.chapter}">${esc(t("space3dReadChapter"))}</button>`;
    } else if (e.entity_type === "book") {
      actionBtns = `<button type="button" class="primary-btn" data-open-book="${e.book_id}">${esc(t("space3dReadChapter"))}</button>`;
    } else if (e.entity_type === "persona") {
      actionBtns = `<button type="button" class="primary-btn" data-jump-persona="${esc(e.id)}">🗣️ Filtrer ses propos</button>`;
    }

    const renderNeighborList = (items, showPreview = false) =>
      items && items.length
        ? `<div class="neighbor-list">${items
            .map((n) => {
              const simPct = Math.round((n.cosine_sim || 0) * 100);
              const subTag = n.tradition_id ? `<span class="muted">${esc(n.tradition_id)}</span>` : "";
              const readBtn =
                n.entity_type === "chapter"
                  ? `<button type="button" class="peak-chip" data-open-book-chap="${n.book_id}:${n.chapter}">📖</button>`
                  : n.entity_type === "topic"
                    ? `<button type="button" class="peak-chip" data-inspect-topic="${esc(n.id)}">🕸️</button>`
                    : "";
              return `<div class="neighbor-item" data-jump-space3d="${esc(n.entity_type)}:${esc(n.id)}">
                <div class="neighbor-row-top">
                  <strong>${esc(localized(n, "label"))}</strong>
                  <div class="neighbor-actions">
                    ${subTag}
                    <span class="sim-badge">${simPct}%</span>
                    ${readBtn}
                  </div>
                </div>
                ${showPreview && n.preview_fr ? `<div class="neighbor-preview">« ${esc(n.preview_fr)}… »</div>` : ""}
              </div>`;
            })
            .join("")}</div>`
        : '<span class="muted">—</span>';

    document.getElementById("space3dInspectorEmpty").classList.add("hidden");
    const box = document.getElementById("space3dInspectorContent");
    box.classList.remove("hidden");
    const ctxInfoHtml = data.historical_context
      ? `<div class="context-wiki-box" style="margin-bottom:0.65rem;">
          <strong>📍 ${esc(data.historical_context.place_label_fr)}</strong> · ${esc(data.historical_context.era_label_fr)} (${formatDateSpan(data.historical_context.date_start, data.historical_context.date_end)})
          <div class="muted small-note">${esc(data.historical_context.historical_crisis_fr || "")}</div>
        </div>`
      : "";
    const convCrossHtml = (data.convergent_cross_era || []).length
      ? `<div class="insp-section"><h4>🤝 ${esc(t("convergentCrossEraTitle"))}</h4><div class="neighbor-list">${data.convergent_cross_era
          .slice(0, 4)
          .map(
            (c) => `<div class="neighbor-item" data-jump-space3d="${esc(c.entity_type)}:${esc(c.id)}">
              <div class="neighbor-row-top"><strong>${esc(c.label_fr)}</strong><span class="sim-badge">${Math.round((c.pure_sim || 0) * 100)}% pur</span></div>
            </div>`
          )
          .join("")}</div></div>`
      : "";
    const oppTargetsHtml = (data.opposing_targets || []).length
      ? `<div class="insp-section"><h4>⚡ ${esc(t("opposingVersesTitle"))}</h4><div class="neighbor-list">${data.opposing_targets
          .slice(0, 4)
          .map(
            (c) => `<div class="neighbor-item" data-jump-space3d="${esc(c.entity_type)}:${esc(c.id)}">
              <div class="neighbor-row-top"><strong>${esc(c.label_fr)}</strong><span class="severity-badge sev-notable">${esc(c.axis_label_fr || "")}</span></div>
            </div>`
          )
          .join("")}</div></div>`
      : "";

    box.innerHTML = `
      <div class="insp-head">
        <div>
          <span class="domain-badge">${esc(typeBadges[e.entity_type] || e.entity_type)} · ${esc(modelName)} · 256D→3D</span>
          <h2>${esc(localized(e, "label"))}</h2>
          <p class="muted" style="margin:0.25rem 0;font-size:0.8rem;">
            ${esc(e.label_fr)} · ${esc(e.label_es)} · ${esc(e.label_el)}<br/>
            (${e.x.toFixed(2)}, ${e.y.toFixed(2)}, ${e.z.toFixed(2)}) · cluster #${e.cluster_id} · ${e.weight} ${esc(t("versesUnit"))}
          </p>
        </div>
        <button type="button" class="ghost-btn" id="btnCloseSpace3dInspector">✕</button>
      </div>
      <div class="insp-actions">${actionBtns}</div>
      ${ctxInfoHtml}
      ${convCrossHtml}
      ${oppTargetsHtml}
      <div class="insp-section">
        <h4>${esc(t("space3dSimilarTopics"))}</h4>
        ${renderNeighborList((data.similar_topics || []).slice(0, 8), false)}
      </div>
      <div class="insp-section">
        <h4>${esc(t("space3dSimilarChapters"))}</h4>
        ${renderNeighborList((data.similar_chapters || []).slice(0, 8), true)}
      </div>
      <div class="insp-section">
        <h4>${esc(t("space3dSimilarBooks"))}</h4>
        ${renderNeighborList((data.similar_books || []).slice(0, 5), false)}
      </div>
      <div class="insp-section">
        <h4>${esc(t("space3dSimilarPersonas"))}</h4>
        ${renderNeighborList((data.similar_personas || []).slice(0, 5), false)}
      </div>
    `;
  }

  async function inspectVerseUmapPoint(verseId, searchHits = null) {
    if (!verseId) return;
    state.space3dSelected = { entity_type: "verse", id: verseId };
    if (state.space3dCanvas) state.space3dCanvas.setSelected("verse", verseId);
    const data = await apiGet(
      `/api/embeddings/verse-neighbors?${buildFilterQuery({
        verse_id: verseId,
        alpha: state.space3dAlpha,
        modern_profile: state.modernProfile,
      })}`
    );
    const v = data.verse;
    const bookObj = (state.meta?.books || []).find((b) => b.book_id === v.book_id);
    const title = bookObj ? `${localized(bookObj, "name")} ${v.chapter}:${v.verse}` : v.usfm_ref || `#${verseId}`;
    const modelName = state.space3dData?.meta?.model_name || "gemini-embedding-001";

    const textsHtml = state.parallelLangs
      .filter((lc) => v.texts && v.texts[lc])
      .map(
        (lc) =>
          `<div class="multilang-row"><span class="lang-badge">${esc(lc === "grc_sbl" ? "SBLGNT" : lc.toUpperCase())}</span><span>${esc(v.texts[lc])}</span></div>`
      )
      .join("")
      || Object.entries(v.texts || {})
        .slice(0, 3)
        .map(
          ([lc, txt]) =>
            `<div class="multilang-row"><span class="lang-badge">${esc(lc.toUpperCase())}</span><span>${esc(txt)}</span></div>`
        )
        .join("");

    const hitsHtml =
      searchHits && searchHits.length
        ? `<div class="insp-section">
            <h4>${esc(t("space3dSemanticHits"))}</h4>
            <div class="neighbor-list">${searchHits
              .slice(0, 12)
              .map(
                (h) => `<div class="neighbor-item" data-jump-umap-verse="${h.verse_id}" data-umap-xyz="${h.x},${h.y},${h.z}">
                  <div class="neighbor-row-top">
                    <strong>${esc(h.usfm_ref)}</strong>
                    <div class="neighbor-actions">
                      <span class="sim-badge">${Math.round((h.cosine_sim || 0) * 100)}%</span>
                      <button type="button" class="peak-chip" data-open-book-chap="${h.book_id}:${h.chapter}">📖</button>
                    </div>
                  </div>
                  ${h.preview ? `<div class="neighbor-preview">« ${esc(h.preview)}… »</div>` : ""}
                </div>`
              )
              .join("")}</div>
          </div>`
        : "";

    const simHtml = (data.similar_verses || []).length
      ? `<div class="neighbor-list">${data.similar_verses
          .map(
            (n) => `<div class="neighbor-item" data-jump-umap-verse="${n.verse_id}" data-umap-xyz="${n.x},${n.y},${n.z}">
              <div class="neighbor-row-top">
                <strong>${esc(n.book_name_fr ? `${n.book_name_fr} ${n.chapter}:${n.verse}` : n.usfm_ref)}</strong>
                <div class="neighbor-actions">
                  ${n.tradition_id ? `<span class="muted">${esc(n.tradition_id)}</span>` : ""}
                  <span class="sim-badge">${Math.round((n.cosine_sim || 0) * 100)}%</span>
                  <button type="button" class="peak-chip" data-open-book-chap="${n.book_id}:${n.chapter}">📖</button>
                </div>
              </div>
              ${n.preview_fr ? `<div class="neighbor-preview">« ${esc(n.preview_fr)}… »</div>` : ""}
            </div>`
          )
          .join("")}</div>`
      : '<span class="muted">—</span>';

    document.getElementById("space3dInspectorEmpty").classList.add("hidden");
    const box = document.getElementById("space3dInspectorContent");
    box.classList.remove("hidden");
    const vCtxHtml = data.historical_context
      ? `<div class="context-wiki-box" style="margin:0.5rem 0;">
          <strong>📍 ${esc(data.historical_context.place_label_fr)}</strong> · ${esc(data.historical_context.era_label_fr)} · <span class="ctx-meter-pill">${esc(t("ctxLoadBadge"))} ${Number(v.ctx_load_pct || 0).toFixed(0)}%</span>
          <div class="muted small-note">${esc(data.historical_context.historical_crisis_fr || "")}</div>
        </div>`
      : "";
    const convHtml = (data.convergent_cross_era || []).length
      ? `<div class="insp-section">
          <h4>🤝 ${esc(t("convergentCrossEraTitle"))}</h4>
          <div class="neighbor-list">${data.convergent_cross_era
            .map(
              (c) => `<div class="neighbor-item" data-jump-umap-verse="${c.verse_id}">
                <div class="neighbor-row-top">
                  <strong>${esc(c.usfm_ref)}</strong>
                  <span class="sim-badge">${Math.round((c.pure_sim || 0) * 100)}% pur</span>
                </div>
                <div class="muted small-note">${esc(c.era_label_fr)} · ${esc(c.preview_fr || "")}</div>
              </div>`
            )
            .join("")}</div>
        </div>`
      : "";
    const oppHtml = (data.opposing_verses || []).length
      ? `<div class="insp-section">
          <h4>⚡ ${esc(t("opposingVersesTitle"))}</h4>
          <div class="neighbor-list">${data.opposing_verses
            .map(
              (o) => `<div class="neighbor-item" data-jump-umap-verse="${o.verse_id}">
                <div class="neighbor-row-top">
                  <strong>${esc(o.usfm_ref)}</strong>
                  <span class="severity-badge sev-notable">${esc(o.axis_label_fr || "")}</span>
                </div>
                <div class="muted small-note">${esc(o.era_label_fr)} · ${esc(o.preview_fr || "")}</div>
              </div>`
            )
            .join("")}</div>
        </div>`
      : "";

    box.innerHTML = `
      <div class="insp-head">
        <div>
          <span class="domain-badge">Verset UMAP · ${esc(modelName)} · 64D→3D (α=${Math.round((state.space3dAlpha || 0) * 100)}%)</span>
          <h2>${esc(title)}</h2>
          <p class="muted" style="margin:0.25rem 0;font-size:0.8rem;">
            ${esc(v.usfm_ref || "")} · (${Number(v.x || 0).toFixed(2)}, ${Number(v.y || 0).toFixed(2)}, ${Number(v.z || 0).toFixed(2)}) · cluster #${v.cluster_id ?? 0}
          </p>
        </div>
        <button type="button" class="ghost-btn" id="btnCloseSpace3dInspector">✕</button>
      </div>
      <div class="insp-actions" style="display:flex;gap:0.45rem;flex-wrap:wrap;">
        <button type="button" class="primary-btn" data-open-book-chap="${v.book_id}:${v.chapter}">${esc(t("space3dReadChapter"))}</button>
        ${Number(v.book_id) <= 66 ? `<button type="button" class="ghost-btn" data-open-reader-il="${v.book_id}:${v.chapter}:${v.verse_id}">${esc(t("interlinearBtn"))}</button>` : ""}
      </div>
      ${vCtxHtml}
      <div class="multilang-box">${textsHtml}</div>
      ${renderActualizedBox(v)}
      ${hitsHtml}
      <div class="insp-section">
        <h4>${esc(t("space3dSimilarVerses"))}</h4>
        ${simHtml}
      </div>
      ${convHtml}
      ${oppHtml}
    `;
  }

  function renderSpace3dA11yTable() {
    const wrap = document.getElementById("space3dA11yTableWrap");
    if (!wrap) return;
    wrap.classList.toggle("hidden", !state.space3dTableOpen);
    const btn = document.getElementById("btnSpace3dTable");
    if (btn) {
      btn.classList.toggle("active", state.space3dTableOpen);
      btn.setAttribute("aria-expanded", String(state.space3dTableOpen));
    }
    if (!state.space3dTableOpen || !state.space3dData) return;

    if (state.space3dMode === "verses_umap") {
      const hits = state.space3dData.semantic_hits || [];
      if (hits.length) {
        wrap.innerHTML = `
          <table class="a11y-table">
            <caption class="muted" style="text-align:left;padding:0.4rem 0.6rem;">Top résultats sémantiques (${hits.length})</caption>
            <thead><tr><th>Référence</th><th>Score</th><th>Extrait</th><th>Action</th></tr></thead>
            <tbody>
              ${hits
                .map(
                  (h) => `<tr>
                    <td><strong>${esc(h.usfm_ref)}</strong></td>
                    <td>${Math.round((h.cosine_sim || 0) * 100)}%</td>
                    <td>${esc((h.preview || "").slice(0, 120))}</td>
                    <td><button type="button" class="peak-chip" data-jump-umap-verse="${h.verse_id}" data-umap-xyz="${h.x},${h.y},${h.z}">3D</button> <button type="button" class="peak-chip" data-open-book-chap="${h.book_id}:${h.chapter}">📖</button></td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
        `;
        return;
      }
      const clusters = [...(state.space3dData.clusters || [])].sort((a, b) => (b.verse_count || 0) - (a.verse_count || 0));
      wrap.innerHTML = `
        <table class="a11y-table">
          <caption class="muted" style="text-align:left;padding:0.4rem 0.6rem;">${clusters.length} constellations UMAP (${(state.space3dData.point_count || 0).toLocaleString()} versets)</caption>
          <thead><tr><th>#</th><th>Constellation</th><th>Versets</th><th>Position (x, y, z)</th><th>Action</th></tr></thead>
          <tbody>
            ${clusters
              .map(
                (cl) => `<tr>
                  <td>#${cl.cluster_id}</td>
                  <td><strong>${esc(localized(cl, "label"))}</strong></td>
                  <td>${(cl.verse_count || cl.count || 0).toLocaleString()}</td>
                  <td>(${Number(cl.x).toFixed(2)}, ${Number(cl.y).toFixed(2)}, ${Number(cl.z).toFixed(2)})</td>
                  <td><button type="button" class="peak-chip" data-focus-cluster="${cl.cluster_id}">Centrer</button></td>
                </tr>`
              )
              .join("")}
          </tbody>
        </table>
      `;
      return;
    }

    const pts = [...(state.space3dData.points || [])].sort((a, b) => (b.weight || 0) - (a.weight || 0)).slice(0, 80);
    wrap.innerHTML = `
      <table class="a11y-table">
        <caption class="muted" style="text-align:left;padding:0.4rem 0.6rem;">Entités 3D (${pts.length} affichées)</caption>
        <thead><tr><th>Entité</th><th>Type</th><th>Versets</th><th>Cluster</th><th>Action</th></tr></thead>
        <tbody>
          ${pts
            .map(
              (p) => `<tr>
                <td><strong>${esc(localized(p, "label"))}</strong></td>
                <td>${esc(p.entity_type)}</td>
                <td>${p.weight || 0}</td>
                <td>#${p.cluster_id}</td>
                <td><button type="button" class="peak-chip" data-jump-space3d="${esc(p.entity_type)}:${esc(p.id)}">Inspecter</button></td>
              </tr>`
            )
            .join("")}
        </tbody>
      </table>
    `;
  }

  async function ensurePureUmapLoaded(forceQuery = false) {
    if (!state.space3dCanvas || state.space3dMode !== "verses_umap") return;
    const fKey = buildFilterQuery({});
    if (!forceQuery && state.space3dPureKey === fKey && state.space3dCanvas.umapPureCoords) return;
    const pureData = await apiGet(
      `/api/embeddings/verses-umap-pure?${buildFilterQuery({
        q: state.space3dQuery,
        alpha: state.space3dAlpha,
        modern_profile: state.modernProfile,
      })}`
    );
    state.space3dPureKey = fKey;
    state.space3dCanvas.setVerseUmapPureData(pureData);
  }

  async function openTopicStorylineModal(topicId) {
    if (!topicId) return;
    state.activeStorylineTopicId = Number(topicId);
    const modal = document.getElementById("storylineModal");
    const bodyEl = document.getElementById("storylineModalBody");
    const titleEl = document.getElementById("storylineModalTitle");
    const subEl = document.getElementById("storylineModalSubtitle");
    if (!modal || !bodyEl) return;
    modal.classList.remove("hidden");
    bodyEl.innerHTML = '<div class="muted">Construction du récit chrono-géographique et de l’anatomie conceptuelle…</div>';

    const data = await apiGet(
      `/api/topic/${topicId}/storyline?${buildFilterQuery({ modern_profile: state.storylineModernProfile })}`
    );
    const tp = data.topic || {};
    if (titleEl) titleEl.textContent = `🧭 ${localized(tp, "label") || tp.label_fr}`;
    if (subEl) subEl.textContent = `${data.total_filtered_verses || 0} versets analysés · ${(data.stages || []).length} étapes chrono-géographiques`;

    const renderFacet = (title, items) => `
      <div class="anatomy-card">
        <h4>${esc(title)}</h4>
        <div class="quick-topic-list">${
          items && items.length
            ? items
                .map(
                  (it) => `<button type="button" class="topic-pill" data-open-storyline="${it.topic_id}" title="${esc(it.rationale_fr || it.relation_type)}">
                    <span class="legend-dot" style="background:${it.color_hex || "#2563eb"}"></span>
                    <span>${esc(localized(it, "label"))}</span>
                  </button>`
                )
                .join("")
            : '<span class="muted small-note">—</span>'
        }</div>
      </div>
    `;

    const anat = data.anatomy || {};
    const anatomyHtml = `
      <div class="storyline-anatomy-grid">
        ${renderFacet(t("anatomyFoundations"), anat.foundations)}
        ${renderFacet(t("anatomyPractices"), anat.practices)}
        ${renderFacet(t("anatomyFulfillments"), anat.fulfillments)}
        ${renderFacet(t("anatomyTensions"), anat.tensions)}
      </div>
    `;

    const stages = data.stages || [];
    const stagesHtml = stages
      .map(
        (st, idx) => `<div class="storyline-stage-card ${idx === state.storylineActiveStageIdx ? "is-active" : ""}" id="story-stage-${idx}" style="border-left-color:${esc(st.era_color || "#2563eb")}">
          <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px;margin-bottom:4px;">
            <strong>${st.stage_order}. ${esc(st.place_label_fr)} · ${esc(st.era_label_fr)}</strong>
            <span class="context-pill subtle">⏳ ${esc(formatDateSpan(st.date_start, st.date_end))} · ${st.verse_count} v.</span>
          </div>
          <div class="muted small-note" style="margin-bottom:4px;"><em>${esc(st.role_in_story_fr)}</em> — ${esc(st.historical_crisis_fr)}</div>
          <div class="small-note" style="margin-bottom:6px;">${esc((st.wiki_extract_fr || "").slice(0, 220))}${(st.wiki_extract_fr || "").length > 220 ? "…" : ""} <a href="${esc(st.wiki_url_fr || "#")}" target="_blank" rel="noopener">Wikipédia</a></div>
          <div class="verses-stream">${(st.sample_verses || []).map(renderVerseCard).join("")}</div>
        </div>`
      )
      .join("");

    const invHtml = (data.invariant_verses || []).map(renderVerseCard).join("") || '<span class="muted">—</span>';
    const sitHtml = (data.situated_verses || [])
      .map((v) => `${renderVerseCard(v)}${v.historical_context ? `<div class="muted small-note" style="margin:-4px 0 8px 8px;">↳ Contexte : ${esc(v.historical_context.place_label_fr)} (${esc(v.historical_context.historical_crisis_fr)})</div>` : ""}`)
      .join("") || '<span class="muted">—</span>';

    bodyEl.innerHTML = `
      ${anatomyHtml}
      <div class="card">
        <div class="card-head"><h3>🗺️ ${esc(t("chronologicalStagesTitle"))}</h3><span class="muted small-note">Cliquez un repère numéroté</span></div>
        <div id="storylineGeoMapSlot"></div>
      </div>
      <div class="storyline-split-grid">
        <div class="card"><h3>💎 ${esc(t("invariantCoreTitle"))}</h3><div class="verses-stream">${invHtml}</div></div>
        <div class="card"><h3>🏛️ ${esc(t("situatedTextsTitle"))}</h3><div class="verses-stream">${sitHtml}</div></div>
      </div>
      <div class="storyline-timeline">${stagesHtml}</div>
    `;

    const mapSlot = document.getElementById("storylineGeoMapSlot");
    if (mapSlot && window.ContextGeoMap) {
      window.ContextGeoMap.renderStoryline(mapSlot, stages, state.storylineActiveStageIdx, (idx) => {
        state.storylineActiveStageIdx = idx;
        bodyEl.querySelectorAll(".storyline-stage-card").forEach((el, j) => el.classList.toggle("is-active", j === idx));
        document.getElementById(`story-stage-${idx}`)?.scrollIntoView({ behavior: "smooth", block: "nearest" });
        window.ContextGeoMap.renderStoryline(mapSlot, stages, idx, null);
      });
    }
  }

  async function refreshSpace3d() {
    if (!state.space3dCanvas) return;
    const isUmap = state.space3dMode === "verses_umap";
    document.getElementById("space3dLimitWrap")?.classList.toggle("hidden", isUmap);
    document.getElementById("btnSpace3dEdges")?.classList.toggle("hidden", isUmap);

    const badge = document.getElementById("space3dStatsBadge");
    if (badge) badge.textContent = "Chargement 3D…";

    const data = isUmap
      ? await apiGet(`/api/embeddings/verses-umap?${buildFilterQuery({ q: state.space3dQuery })}`)
      : await apiGet(
          `/api/embeddings/space?${buildFilterQuery({
            mode: state.space3dMode,
            limit: state.space3dLimit,
            min_sim: 0.56,
            q: state.space3dQuery,
          })}`
        );

    state.space3dData = data;
    state.space3dPureKey = "";
    state.space3dCanvas.setColorBy(state.space3dColorBy);
    state.space3dCanvas.setSearchQuery(state.space3dQuery);
    state.space3dCanvas.setDecontextualizeAlpha(state.space3dAlpha);

    if (isUmap) {
      state.space3dCanvas.setVerseUmapData(data);
      if (state.space3dAlpha > 0 || state.space3dColorBy === "era" || state.space3dColorBy === "region") {
        await ensurePureUmapLoaded(true);
      }
      if (badge) {
        const glLbl = state.space3dCanvas.isWebGLActive() ? "WebGL" : "Canvas 2D";
        const m = data.meta?.model_name || "64D";
        badge.textContent = `${glLbl} · ${(data.point_count || 0).toLocaleString()} versets UMAP (${m}, ${data.elapsed_ms} ms)`;
      }
    } else {
      state.space3dCanvas.setShowEdges(state.space3dShowEdges);
      state.space3dCanvas.setData(data);
      if (badge) {
        const m = data.meta?.model_name || "256D";
        badge.textContent = `${data.point_count} points · ${data.edge_count} liens (${m}, ${data.elapsed_ms} ms)`;
      }
    }

    const clusters = data.clusters || [];
    const quickWrap = document.getElementById("space3dQuickClusters");
    if (quickWrap) {
      quickWrap.innerHTML = clusters
        .slice(0, 12)
        .map((cl) => {
          const cnt = cl.verse_count ?? cl.count ?? 0;
          return `<button type="button" class="topic-pill" data-focus-cluster="${cl.cluster_id}">
            <span class="legend-dot" style="background:${cl.color_hex}"></span>
            <span>${esc(localized(cl, "label"))}</span>
            <span class="muted">${cnt.toLocaleString()}</span>
          </button>`;
        })
        .join("");
    }
    const legWrap = document.getElementById("space3dClusterLegend");
    if (legWrap) {
      legWrap.innerHTML = clusters
        .slice(0, 12)
        .map((cl) => {
          const cnt = cl.verse_count ?? cl.count ?? 0;
          return `<button type="button" class="legend-pill" data-focus-cluster="${cl.cluster_id}">
            <span class="legend-dot" style="background:${cl.color_hex}"></span>
            <span>${esc(localized(cl, "label"))} (${cnt.toLocaleString()})</span>
          </button>`;
        })
        .join("");
    }
    renderSpace3dA11yTable();
    if (isUmap && state.pendingSpace3dFocus) {
      const pf = state.pendingSpace3dFocus;
      state.pendingSpace3dFocus = null;
      const targetPt = state.space3dAlpha > 0.5 && pf.coords_pure ? pf.coords_pure : (pf.coords_raw || pf.coords_pure);
      if (pf.verse_id) {
        state.space3dCanvas.selectedKey = `verse:${pf.verse_id}`;
        inspectVerseUmapPoint(pf.verse_id);
      }
      if (targetPt) {
        state.space3dCanvas.flyToPoint(targetPt);
      }
    } else if (isUmap && data.semantic_hits && data.semantic_hits.length) {
      inspectVerseUmapPoint(data.semantic_hits[0].verse_id, data.semantic_hits);
    } else if (!isUmap && data.query_seed) {
      inspectSpace3dPoint(data.query_seed.entity_type, data.query_seed.id);
    }
  }

  function renderReaderParablesStrip(items) {
    const strip = document.getElementById("readerParablesStrip");
    if (!strip) return;
    if (!items || !items.length) {
      strip.classList.add("hidden");
      strip.innerHTML = "";
      return;
    }
    const chips = items
      .map((p) => {
        const title = localized(p, "title") || p.title_fr;
        const parTag = p.is_parallel ? ' <span class="muted small-note">(parallèle)</span>' : "";
        return `<button type="button" class="parables-strip-chip" data-open-parable="${esc(p.parable_id)}" style="border-left:3px solid ${esc(p.color_hex || "#d97706")}">
          <span>${esc(p.emoji || "🌾")}</span>
          <span>${esc(title)}</span>
          <span class="muted small-note">${esc(p.matched_span)}</span>${parTag}
        </button>`;
      })
      .join("");
    strip.innerHTML = `<span class="parables-strip-title">🌾 ${esc(t("parablesChapterBanner"))}</span><div class="parables-strip-chips">${chips}</div>`;
    strip.classList.remove("hidden");
  }

  async function refreshParablesCatalog(openTargetId = "") {
    const statsEl = document.getElementById("parablesStatsBar");
    const chipsEl = document.getElementById("parablesCategoryChips");
    const listEl = document.getElementById("parablesCatalogList");
    const mpSel = document.getElementById("parablesModernSelect");
    const effMp = state.parablesModernProfile || "fr_2026";
    if (mpSel) mpSel.value = effMp;

    if (listEl) listEl.innerHTML = '<div class="muted">Chargement des paraboles et calculs 64-D…</div>';
    const qStr = buildFilterQuery({
      category: state.parablesCategory,
      q: state.parablesQuery,
      modern_profile: effMp,
    });
    const catData = await apiGet(`/api/parables?${qStr}`);
    state.parablesCatalog = catData;

    const st = catData.stats || {};
    const byC = st.by_corpus || {};
    if (statsEl) {
      statsEl.innerHTML = `<span class="prism-badge">${st.filtered_count ?? 0}/${st.total_parables ?? 39} paraboles</span>
        <span class="prism-badge">AT: ${byC.ot ?? 0} · Synoptiques: ${byC.synoptic ?? 0} · Jean: ${byC.johannine ?? 0} · Sagesses: ${byC.world ?? 0}</span>
        <span class="context-pill subtle">Charge contextuelle moy. ${st.avg_ctx_load_pct ?? 0}% (${catData.elapsed_ms} ms)</span>`;
    }

    if (chipsEl) {
      const allBtn = `<button type="button" class="chip-btn ${state.parablesCategory === "" ? "active" : ""}" data-parable-cat="">${esc(t("parablesAllCats"))}</button>`;
      const catBtns = (catData.categories || [])
        .map(
          (c) => `<button type="button" class="chip-btn ${state.parablesCategory === c.category_id ? "active" : ""}" data-parable-cat="${esc(c.category_id)}" style="border-color:${esc(c.color_hex)}">
            ${esc(c.emoji)} ${esc(localized(c, "label") || c.label_fr)} (${c.count})
          </button>`
        )
        .join("");
      chipsEl.innerHTML = allBtn + catBtns;
    }

    const items = catData.items || [];
    if (!items.length) {
      if (listEl) listEl.innerHTML = '<div class="card muted">Aucune parabole ne correspond aux filtres actifs.</div>';
      const detailEl = document.getElementById("parablesDetailPane");
      if (detailEl) detailEl.innerHTML = '<div class="card muted">Modifiez la recherche ou les filtres globaux pour afficher une parabole.</div>';
      return;
    }

    let chosenId = openTargetId || state.parablesSelectedId;
    if (!chosenId || !items.some((it) => it.parable_id === chosenId)) {
      chosenId = items[0].parable_id;
    }
    state.parablesSelectedId = chosenId;

    if (listEl) {
      listEl.innerHTML = items
        .map((it) => {
          const isSel = it.parable_id === state.parablesSelectedId;
          const axLbl = it.dominant_polar_axis ? it.dominant_polar_axis.label_fr : "";
          return `<button type="button" class="parable-cat-card ${isSel ? "is-selected" : ""}" data-select-parable="${esc(it.parable_id)}" style="border-left-color:${esc(it.color_hex || "#d97706")}">
            <div class="parable-cat-head">
              <span>${esc(it.emoji)} ${esc(localized(it, "title") || it.title_fr)}</span>
              <span class="muted small-note">${esc(it.usfm_span)}</span>
            </div>
            <div class="parable-cat-meta">
              <span>${esc(localized(it, "category_label") || it.category_label_fr)}</span>
              <span>· Résonance 2026: ${it.resonance_2026_pct}%</span>
              ${axLbl ? `<span>· ${esc(axLbl)}</span>` : ""}
            </div>
          </button>`;
        })
        .join("");
    }

    await loadAndRenderParableDetail(state.parablesSelectedId);
  }

  async function loadAndRenderParableDetail(parableId) {
    const detailEl = document.getElementById("parablesDetailPane");
    if (!detailEl || !parableId) return;
    state.parablesSelectedId = parableId;
    document.querySelectorAll("#parablesCatalogList .parable-cat-card").forEach((el) => {
      el.classList.toggle("is-selected", el.dataset.selectParable === parableId);
    });
    detailEl.innerHTML = '<div class="muted">Analyse herméneutique, vecteurs 64-D et échos en cours…</div>';
    const effMp = state.parablesModernProfile || "fr_2026";
    const det = await apiGet(`/api/parables/${encodeURIComponent(parableId)}?${buildFilterQuery({ modern_profile: effMp })}`);
    state.parablesDetail = det;
    renderParableDetailPane(det);
  }

  function renderParableDetailPane(det) {
    const detailEl = document.getElementById("parablesDetailPane");
    if (!detailEl || !det) return;
    const analytics = det.analytics || {};
    const hctx = det.historical_context || {};
    const activeMpId = det.modern_profile || state.parablesModernProfile || "fr_2026";
    const mMatrix = det.readings_2026_matrix || {};
    const activeMpRow = mMatrix[activeMpId] || { flag_emoji: "🌐", label_fr: activeMpId, text: det.reading_2026 };

    const parChips = (det.synoptic_parallels || [])
      .map((p) => `<button type="button" class="peak-chip" data-parable-jump-chap="${p.book_id}:${p.chapter}:0">↔ ${esc(p.usfm_span)}</button>`)
      .join("");

    const firstVid = det.verses && det.verses.length ? det.verses[0].verse_id : 0;
    const hasCoords = Boolean(analytics.coords_raw || analytics.coords_pure);

    const compareKeys = ["fr_2026", "us_2026", "cn_2026", "neutral_2026"].filter((k) => mMatrix[k]);
    const compareGridHtml = compareKeys
      .map((k) => {
        const m = mMatrix[k];
        return `<button type="button" class="parable-horizon-mini ${k === activeMpId ? "is-active" : ""}" data-switch-parable-profile="${esc(k)}" style="text-align:left;cursor:pointer;">
          <div style="font-weight:700;margin-bottom:3px;">${esc(m.flag_emoji)} ${esc(m.label_fr)} · ${m.resonance_2026_pct ?? 62}%</div>
          <div>${esc(m.text)}</div>
        </button>`;
      })
      .join("");

    const metaphorsHtml = (det.key_metaphors || []).length
      ? `<div class="card" style="margin-bottom:12px;">
          <h4 style="margin:0 0 6px;">🔑 ${esc(t("parablesMetaphorsTitle"))}</h4>
          <table class="metaphor-decode-table">
            <thead><tr><th>Symbole du récit</th><th>Réalité antique</th><th>Équivalent 2026</th></tr></thead>
            <tbody>${det.key_metaphors
              .map(
                (m) => `<tr>
                  <td><strong>${esc(m.symbol)}</strong></td>
                  <td>${esc(m.ancient_reality)}</td>
                  <td>${esc(m.modern_2026)}</td>
                </tr>`
              )
              .join("")}</tbody>
          </table>
        </div>`
      : "";

    const polarTop = [...(analytics.polar_profile || [])]
      .sort((a, b) => Math.abs(b.score || 0) - Math.abs(a.score || 0))
      .slice(0, 6);
    const polarHtml = polarTop
      .map((ax) => {
        const pct = Number(ax.pct ?? 50);
        return `<div style="margin-bottom:6px;">
          <div style="display:flex;justify-content:space-between;font-size:0.79rem;gap:6px;">
            <strong>${esc(localized(ax, "label") || ax.label_fr)}</strong>
            <span class="muted">${ax.score >= 0 ? "+" : ""}${ax.score}</span>
          </div>
          <div style="height:6px;background:var(--border);border-radius:999px;overflow:hidden;margin:2px 0;">
            <div style="height:100%;width:${pct}%;background:var(--accent);"></div>
          </div>
          <div style="display:flex;justify-content:space-between;font-size:0.72rem;" class="muted">
            <span>${esc(ax.pole_neg_fr)}</span><span>${esc(ax.pole_pos_fr)}</span>
          </div>
        </div>`;
      })
      .join("");

    const sistersHtml = (det.similar_parables || [])
      .map((s) => {
        const purePct = Math.round((s.pure_sim || 0) * 100);
        const gainPts = Math.round((s.context_gain || 0) * 100);
        const gainStr = `${gainPts >= 0 ? "+" : ""}${gainPts} pts contexte soustrait`;
        return `<button type="button" class="parable-sister-btn" data-select-parable="${esc(s.parable_id)}">
          <div style="display:flex;justify-content:space-between;gap:6px;font-weight:700;">
            <span>${esc(s.emoji)} ${esc(localized(s, "title") || s.title_fr)}</span>
            <span class="muted small-note">${esc(s.usfm_span)}</span>
          </div>
          <div class="muted small-note">Proximité pure 64-D : ${purePct}% · ${esc(gainStr)}${s.cross_book ? " · Inter-corpus" : ""}</div>
        </button>`;
      })
      .join("");

    const echoesHtml = (det.teaching_echoes || []).length
      ? `<div class="card" style="margin-bottom:12px;">
          <h4 style="margin:0 0 6px;">🔗 ${esc(t("parablesEchoesTitle"))}</h4>
          <div class="parable-echo-grid">${det.teaching_echoes
            .map(
              (ec) => `<div class="parable-echo-card">
                <div style="display:flex;justify-content:space-between;gap:6px;align-items:center;">
                  <button type="button" class="peak-chip" data-parable-jump-chap="${ec.book_id}:${ec.chapter}:${ec.verse_id}">📖 ${esc(ec.usfm_ref)} (${esc(ec.book_name_fr)})</button>
                  <span class="muted small-note">${(ec.shared_topics || []).slice(0, 2).join(" · ")}</span>
                </div>
                <div>${esc(ec.preview_fr || "")}</div>
              </div>`
            )
            .join("")}</div>
        </div>`
      : "";

    const versesHtml = (det.verses || []).length
      ? `<div class="card">
          <h4 style="margin:0 0 8px;">📜 Texte source &amp; traductions (${esc(det.usfm_span)})</h4>
          <div class="verses-stream">${det.verses.map(renderVerseCard).join("")}</div>
        </div>`
      : "";

    detailEl.innerHTML = `
      <div class="parable-mobile-back-row">
        <button type="button" class="ghost-btn" id="btnParablesMobileBack">${esc(t("parablesBackToList"))}</button>
      </div>
      <div class="parable-detail-header">
        <div>
          <h3 style="margin:0 0 4px;">${esc(det.emoji)} ${esc(localized(det, "title") || det.title_fr)}</h3>
          <div class="parable-cat-meta">
            <span><strong>${esc(det.usfm_span)}</strong></span>
            <span>· ${esc(det.source_term)}</span>
            <span>· ${esc(t("ctxLoadBadge"))} ${analytics.ctx_load_pct ?? 38}%</span>
            <span>· ${esc(hctx.era_label_fr || "")} (${esc(hctx.place_label_fr || "")})</span>
          </div>
          ${parChips ? `<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:6px;">${parChips}</div>` : ""}
        </div>
        <div class="parable-detail-actions">
          <button type="button" class="primary-btn" data-parable-jump-chap="${det.book_id}:${det.chapter}:${firstVid}">${esc(t("parablesReadInChapter"))}</button>
          ${hasCoords ? `<button type="button" class="ghost-btn" id="btnParableLocate3d">${esc(t("parablesLocate3d"))}</button>` : ""}
        </div>
      </div>

      <div class="parable-triptych">
        <div class="parable-layer-card layer-image">
          <h4>🏺 ${esc(t("parablesLayerImage"))}</h4>
          <p>${esc(det.material_image_fr)}</p>
        </div>
        <div class="parable-layer-card layer-shock">
          <h4>⚡ ${esc(t("parablesLayerShock"))}</h4>
          <p>${esc(det.audience_shock_fr)}</p>
        </div>
        <div class="parable-layer-card layer-invariant">
          <h4>💎 ${esc(t("parablesLayerInvariant"))}</h4>
          <p>${esc(det.invariant_kernel_fr)}</p>
        </div>
      </div>

      <div class="parable-horizon-card">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
          <strong>🌐 ${esc(t("parablesHorizon2026"))} — ${esc(activeMpRow.flag_emoji)} ${esc(activeMpRow.label_fr)}</strong>
          <span class="context-pill subtle">Résonance 64-D : ${analytics.resonance_2026_pct ?? 62}%</span>
        </div>
        <p style="margin:6px 0 8px;font-size:0.93rem;line-height:1.5;">${esc(det.reading_2026)}</p>
        <div class="parable-horizon-compare-grid">${compareGridHtml}</div>
      </div>

      ${metaphorsHtml}

      <div class="parable-split-cards">
        <div class="card">
          <h4 style="margin:0 0 8px;">🧭 ${esc(t("parablesPolarTitle"))}</h4>
          ${polarHtml || '<span class="muted small-note">—</span>'}
        </div>
        <div class="card">
          <h4 style="margin:0 0 8px;">🕊️ ${esc(t("parablesSistersTitle"))}</h4>
          ${sistersHtml || '<span class="muted small-note">—</span>'}
        </div>
      </div>

      ${echoesHtml}
      ${versesHtml}
    `;
  }

  async function openParablesModal(initialParableId = "", jumpDetailMobile = false) {
    const modal = document.getElementById("parablesModal");
    const grid = document.getElementById("parablesWorkspaceGrid");
    if (!modal) return;
    if (state.modernProfile) {
      state.parablesModernProfile = state.modernProfile;
    }
    modal.classList.remove("hidden");
    const targetId = initialParableId || state.chapterParables?.[0]?.parable_id || state.parablesSelectedId || "good_samaritan";
    if (grid) {
      grid.classList.toggle("mobile-detail-open", Boolean(jumpDetailMobile));
    }
    await refreshParablesCatalog(targetId);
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
    if (!VALID_TABS.has(tabName)) tabName = "discover";
    if (tabName !== "reader") stopTts();
    state.activeTab = tabName;
    if (tabName === "network" || tabName === "space3d" || tabName === "map") {
      state.lastExploreTab = tabName;
    }
    document.querySelectorAll(".tab-btn").forEach((b) => {
      if (b.dataset.mobilePole === "explore") {
        b.classList.toggle("active", tabName === "network" || tabName === "space3d" || tabName === "map");
      } else {
        b.classList.toggle("active", b.dataset.tab === tabName);
      }
    });
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));
    try {
      window.history.replaceState(null, "", `#tab=${tabName}`);
      if (tabName !== "discover") {
        localStorage.setItem(
          "bibleLastResumeV2",
          JSON.stringify({ tab: tabName, bookId: state.readerBookId, chapter: state.readerChapter })
        );
      }
    } catch (_e) {
      // ignore storage/history errors
    }
    renderSubpoleSwitch();
    refreshActiveView();
  }

  function refreshActiveView() {
    if (!state.meta) return;
    updateMobileFilterBadge();
    renderActiveFilterPills();
    renderSubpoleSwitch();
    if (state.activeTab === "discover") {
      renderDiscoverHub();
    } else if (state.activeTab === "network") {
      refreshNetwork().then(() => {
        requestAnimationFrame(() => {
          if (state.graph) {
            state.graph._resize();
            state.graph.fitToScreen();
          }
        });
      });
    } else if (state.activeTab === "space3d") {
      refreshSpace3d().then(() => {
        requestAnimationFrame(() => {
          if (state.space3dCanvas) {
            state.space3dCanvas._resize();
            state.space3dCanvas.requestDraw();
          }
        });
      });
    } else if (state.activeTab === "map") refreshBibleMap();
    else if (state.activeTab === "reader") {
      refreshPrismPanel();
      refreshReader();
    } else if (state.activeTab === "divergences") refreshDivergences();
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
    syncFontCssVar();
    syncA11yState();
    state.graph = new window.TopicGraphCanvas(
      document.getElementById("networkCanvas"),
      document.getElementById("graphTooltip"),
      {
        onSelectNode: (node) => inspectTopic(node.topic_id),
        onSelectEdge: (edge) => inspectEdge(edge.source, edge.target),
      }
    );
    if (window.ConceptSpace3DCanvas) {
      state.space3dCanvas = new window.ConceptSpace3DCanvas(
        document.getElementById("space3dCanvas"),
        document.getElementById("space3dTooltip"),
        {
          onSelectPoint: (pt) => {
            if (pt.entity_type === "verse") inspectVerseUmapPoint(pt.verse_id || pt.id);
            else inspectSpace3dPoint(pt.entity_type, pt.id);
          },
        }
      );
    }

    const [metaData, prismsData, navData] = await Promise.all([
      apiGet("/api/meta"),
      apiGet("/api/prisms"),
      apiGet("/api/navigation/personas").catch(() => null),
    ]);
    state.meta = metaData;
    state.prismsMeta = prismsData.prisms || [];
    state.personasMeta = navData;
    state.graph.setDomainNames(state.meta.domains || []);
    if (state.meta?.stats) {
      document.getElementById("activeSummaryPill").textContent =
        `${state.meta.stats.total_verses.toLocaleString()} ${t("versesUnit")} · ${state.meta.stats.total_topics.toLocaleString()} ${t("topicsUnit")} · v2`;
    }
    syncNavRailCollapsed();
    updatePersonaChrome();
    renderTraditionBar();
    populateSelects();
    renderPrismChips();
    renderReaderQuickLangs();
    syncReaderToolbarControls();
    renderCorpusModal();
    switchTab(state.activeTab);
  }

  // --- NAVIGATION V2 : RAIL, FILTRES ACTIFS, PERSONAS, PARCOURS & PALETTE ⌘K ---
  function syncNavRailCollapsed() {
    const shell = document.getElementById("v2Shell");
    const btn = document.getElementById("btnToggleNavRail");
    if (shell) shell.classList.toggle("rail-collapsed", Boolean(state.railCollapsed));
    if (btn) btn.setAttribute("aria-expanded", String(!state.railCollapsed));
    requestAnimationFrame(() => {
      if (state.activeTab === "network" && state.graph) {
        state.graph._resize();
        state.graph.fitToScreen();
      } else if (state.activeTab === "space3d" && state.space3dCanvas) {
        state.space3dCanvas._resize();
        state.space3dCanvas.requestDraw();
      }
    });
  }

  function getActiveUserPersona() {
    const list = state.personasMeta?.personas || [];
    return list.find((p) => p.persona_key === state.activeUserPersonaKey) || null;
  }

  function updatePersonaChrome() {
    const p = getActiveUserPersona();
    const emoEl = document.getElementById("activePersonaEmoji");
    const lblEl = document.getElementById("activePersonaLabel");
    if (p) {
      if (emoEl) emoEl.textContent = p.emoji;
      if (lblEl) lblEl.textContent = localized(p, "name") || p.name_fr;
    } else {
      if (emoEl) emoEl.textContent = "🧭";
      if (lblEl) lblEl.textContent = t("personaActiveDefault");
    }
    const rec = new Set(p?.recommended_views || []);
    document.querySelectorAll("#v2NavRail [data-view-key]").forEach((el) => {
      el.classList.toggle("is-recommended", rec.has(el.dataset.viewKey));
    });
  }

  function renderActiveFilterPills() {
    const wrap = document.getElementById("v2ActiveFilterPills");
    if (!wrap || !state.meta) return;
    const pills = [];
    if (state.tradition && state.tradition !== "all") {
      const tr = (state.meta.traditions || []).find((x) => x.tradition_id === state.tradition);
      pills.push({ key: "tradition", label: `${tr?.icon || "🌍"} ${tr ? localized(tr, "name") : state.tradition}` });
    }
    if (state.testament && state.testament !== "all") {
      pills.push({ key: "testament", label: state.testament === "OT" ? t("oldTestament") : t("newTestament") });
    }
    if (state.bookId) {
      const bk = (state.meta.books || []).find((b) => String(b.book_id) === String(state.bookId));
      pills.push({ key: "bookId", label: `📘 ${bk ? localized(bk, "name") : state.bookId}` });
    }
    if (state.personaId) {
      const pr = (state.meta.personas || []).find((x) => x.persona_id === state.personaId);
      pills.push({ key: "personaId", label: `🗣️ ${pr ? localized(pr, "name") : state.personaId}` });
    }
    if (state.domainId) {
      const dm = (state.meta.domains || []).find((x) => x.domain_id === state.domainId);
      pills.push({ key: "domainId", label: `🏷️ ${dm ? localized(dm, "name") : state.domainId}` });
    }
    if (state.focusTopicId) {
      pills.push({ key: "focusTopicId", label: "🎯 Ego-réseau" });
    }
    wrap.innerHTML = pills
      .map((pl) => `<button type="button" class="v2-filter-pill" data-clear-filter="${esc(pl.key)}" title="Retirer ce filtre">${esc(pl.label)} <span aria-hidden="true">×</span></button>`)
      .join("");
  }

  function renderSubpoleSwitch() {
    const wrap = document.getElementById("v2SubpoleSwitch");
    if (!wrap) return;
    const tab = state.activeTab;
    if (tab === "network" || tab === "space3d" || tab === "map") {
      wrap.classList.remove("hidden");
      wrap.innerHTML = [
        `<button type="button" class="chip-btn ${tab === "network" ? "active" : ""}" data-subtab="network">🕸️ ${esc(t("tabNetworkShortV2"))}</button>`,
        `<button type="button" class="chip-btn ${tab === "space3d" ? "active" : ""}" data-subtab="space3d">🌌 ${esc(t("tabSpace3dShortV2"))}</button>`,
        `<button type="button" class="chip-btn ${tab === "map" ? "active" : ""}" data-subtab="map">🗺️ ${esc(t("tabMapShortV2"))}</button>`,
      ].join("");
    } else if (tab === "divergences" || tab === "compare") {
      wrap.classList.remove("hidden");
      wrap.innerHTML = [
        `<button type="button" class="chip-btn ${tab === "compare" ? "active" : ""}" data-subtab="compare">⚖️ ${esc(t("tabCompareShortV2"))}</button>`,
        `<button type="button" class="chip-btn ${tab === "divergences" ? "active" : ""}" data-subtab="divergences">🔍 ${esc(t("tabDivShortV2"))}</button>`,
        `<button type="button" class="chip-btn" data-subaction="parables">🌾 ${esc(t("parablesRailBtn"))}</button>`,
        `<button type="button" class="chip-btn" data-subaction="corpus">📜 MT-TR-66</button>`,
      ].join("");
    } else {
      wrap.classList.add("hidden");
      wrap.innerHTML = "";
    }
  }

  function renderDiscoverHub() {
    const polesEl = document.getElementById("v2HeroPolesSummary");
    const personasEl = document.getElementById("v2PersonasGrid");
    const doorsEl = document.getElementById("v2EntryDoorsGrid");
    const resumeBtn = document.getElementById("btnHeroResume");

    if (resumeBtn) {
      let saved = null;
      try {
        saved = JSON.parse(localStorage.getItem("bibleLastResumeV2") || "null");
      } catch (_e) {
        saved = null;
      }
      if (saved && saved.tab && VALID_TABS.has(saved.tab) && saved.tab !== "discover") {
        const labelMap = { reader: "Lecteur", network: "Graphe 2D", space3d: "Univers 3D", map: "Fresque", compare: "Comparateur", divergences: "Audit" };
        resumeBtn.textContent = `↪ Reprendre : ${labelMap[saved.tab] || saved.tab}`;
        resumeBtn.classList.remove("hidden");
      } else {
        resumeBtn.classList.add("hidden");
      }
    }

    const poles = state.personasMeta?.nav_poles || [];
    if (polesEl) {
      polesEl.innerHTML = poles
        .map((pl) => {
          const target = pl.pole_id === "read" ? "reader" : pl.pole_id === "explore" ? "space3d" : pl.pole_id === "analyze" ? "compare" : "discover";
          return `<button type="button" class="v2-pole-tile" data-pole-jump="${esc(target)}">
            <strong>${esc(pl.emoji)} ${esc(localized(pl, "label") || pl.label_fr)}</strong>
            <span>${esc(pl.description_fr)}</span>
          </button>`;
        })
        .join("");
    }

    const personas = state.personasMeta?.personas || [];
    if (personasEl) {
      personasEl.innerHTML = personas
        .map((p) => {
          const isActive = p.persona_key === state.activeUserPersonaKey;
          const qHtml = (p.questions_fr || []).slice(0, 2).map((q) => `<li>${esc(q)}</li>`).join("");
          const jHtml = (p.journeys || [])
            .map(
              (j) => `<button type="button" class="v2-journey-btn" data-start-journey="${esc(p.persona_key)}:${esc(j.journey_id)}">
                <span>▶ ${esc(localized(j, "title") || j.title_fr)}</span>
                <span class="muted small-note">${esc(j.duration_label)}</span>
              </button>`
            )
            .join("");
          return `<article class="card v2-persona-card ${isActive ? "is-active" : ""}" style="border-top-color:${esc(p.color_hex || "#2563eb")}">
            <div class="v2-persona-head">
              <span class="v2-persona-ico" aria-hidden="true">${esc(p.emoji)}</span>
              <div>
                <h4 class="v2-persona-title">${esc(localized(p, "name") || p.name_fr)}</h4>
                <div class="v2-persona-arch">${esc(p.archetype_fr)}</div>
              </div>
            </div>
            <p class="muted small-note" style="margin:0;">${esc(p.profile_fr)}</p>
            <ul class="v2-persona-questions">${qHtml}</ul>
            <div class="v2-persona-cta-row">
              <button type="button" class="primary-btn" data-apply-persona="${esc(p.persona_key)}">${isActive ? "✓ Posture active" : "Activer cette posture"}</button>
            </div>
            <div class="v2-persona-journeys">${jHtml}</div>
          </article>`;
        })
        .join("");
    }

    const doors = state.personasMeta?.entry_doors || [];
    if (doorsEl) {
      doorsEl.innerHTML = doors
        .map(
          (d) => `<button type="button" class="card v2-door-card" style="border-left-color:${esc(d.color_hex || "#2563eb")}" data-open-door="${esc(d.persona_hint)}:${esc(d.journey_id)}">
            <div class="v2-door-title">${esc(d.emoji)} ${esc(localized(d, "title") || d.title_fr)}</div>
            <div class="muted small-note">${esc(d.subtitle_fr)}</div>
          </button>`
        )
        .join("");
    }
  }

  function applyUserPersona(personaKey, opts = {}) {
    const p = (state.personasMeta?.personas || []).find((x) => x.persona_key === personaKey);
    if (!p) return;
    state.activeUserPersonaKey = p.persona_key;
    try {
      localStorage.setItem("bibleUserPersonaV2", p.persona_key);
    } catch (_e) {
      // ignore storage errors
    }
    const cfg = p.default_config || {};
    if (cfg.tradition) state.tradition = cfg.tradition;
    if (cfg.testament) state.testament = cfg.testament;
    if (Array.isArray(cfg.langs) && cfg.langs.length) {
      state.parallelLangs = [...cfg.langs];
    }
    if (cfg.reader_layout) state.readerLayout = cfg.reader_layout;
    if (typeof cfg.interlinear === "boolean") state.interlinearOpen = cfg.interlinear;
    if (typeof cfg.show_topics === "boolean") state.showVerseTopics = cfg.show_topics;
    if (cfg.modern_profile !== undefined) {
      state.modernProfile = cfg.modern_profile;
      try {
        localStorage.setItem("bibleModernProfile", state.modernProfile);
      } catch (_e) {}
    }
    if (cfg.prism_id !== undefined) state.prismId = cfg.prism_id;
    if (typeof cfg.context_banner_open === "boolean") state.contextBannerOpen = cfg.context_banner_open;
    if (typeof cfg.space3d_alpha === "number") {
      state.space3dAlpha = cfg.space3d_alpha;
      const ar = document.getElementById("spaceAlphaRange");
      const av = document.getElementById("spaceAlphaVal");
      if (ar) ar.value = String(cfg.space3d_alpha);
      if (av) av.textContent = `${Math.round(cfg.space3d_alpha * 100)}%`;
    }
    if (cfg.space3d_color) {
      state.space3dColorBy = cfg.space3d_color;
      const cs = document.getElementById("space3dColorSelect");
      if (cs) cs.value = cfg.space3d_color;
    }
    if (cfg.cmp_mode) state.cmpMode = cfg.cmp_mode;
    if (typeof cfg.cmp_alpha === "number") {
      state.cmpAlpha = cfg.cmp_alpha;
      const cr = document.getElementById("cmpAlphaRange");
      const cv = document.getElementById("cmpAlphaVal");
      if (cr) cr.value = String(cfg.cmp_alpha);
      if (cv) cv.textContent = `${Math.round(cfg.cmp_alpha * 100)}%`;
    }
    if (typeof cfg.font_px === "number") {
      state.readerFontPx = cfg.font_px;
      syncFontCssVar();
    }

    document.querySelectorAll("[data-testament]").forEach((b) => b.classList.toggle("active", b.dataset.testament === state.testament));
    renderTraditionBar();
    populateSelects();
    renderReaderQuickLangs();
    syncReaderToolbarControls();
    updatePersonaChrome();
    if (opts.launchTab) {
      const targetTab = cfg.recommended_start_tab || (p.recommended_views || ["reader"]).find((v) => VALID_TABS.has(v)) || "reader";
      switchTab(targetTab);
    } else if (state.activeTab === "discover") {
      renderDiscoverHub();
    } else {
      refreshActiveView();
    }
  }

  function findJourney(personaKey, journeyId) {
    const p = (state.personasMeta?.personas || []).find((x) => x.persona_key === personaKey);
    if (!p) return null;
    const j = (p.journeys || []).find((x) => x.journey_id === journeyId);
    if (!j) return null;
    return { persona: p, journey: j };
  }

  function renderActiveJourneyBar() {
    const bar = document.getElementById("activeJourneyBar");
    if (!bar) return;
    if (!state.activeJourney) {
      bar.classList.add("hidden");
      bar.innerHTML = "";
      return;
    }
    const found = findJourney(state.activeJourney.personaKey, state.activeJourney.journeyId);
    if (!found) {
      bar.classList.add("hidden");
      return;
    }
    const { persona, journey } = found;
    const idx = Math.max(0, Math.min(journey.steps.length - 1, state.activeJourney.stepIdx));
    const cur = journey.steps[idx];
    const stepChips = journey.steps
      .map(
        (st, i) => `<button type="button" class="v2-step-chip ${i < idx ? "is-done" : ""} ${i === idx ? "is-current" : ""}" data-journey-step="${i}">${i + 1}. ${esc(st.title_fr)}</button>`
      )
      .join("");
    bar.innerHTML = `
      <div class="v2-journey-top">
        <div>
          <strong>${esc(persona.emoji)} ${esc(localized(journey, "title") || journey.title_fr)}</strong>
          <span class="muted small-note"> · Étape ${idx + 1}/${journey.steps.length}</span>
        </div>
        <div class="v2-journey-actions">
          <button type="button" class="ghost-btn" data-journey-nav="prev" ${idx === 0 ? "disabled" : ""}>${esc(t("journeyPrev"))}</button>
          <button type="button" class="primary-btn" data-journey-nav="next" ${idx >= journey.steps.length - 1 ? "disabled" : ""}>${esc(t("journeyNext"))}</button>
          <button type="button" class="ghost-btn" data-journey-nav="exit">${esc(t("journeyExit"))}</button>
        </div>
      </div>
      <div class="v2-journey-steps">${stepChips}</div>
      <div class="v2-journey-instruction"><strong>${esc(cur.title_fr)} :</strong> ${esc(cur.instruction_fr)}</div>
    `;
    bar.classList.remove("hidden");
  }

  async function executeJourneyStep(step) {
    if (!step) return;
    const ap = step.action_payload || {};
    if (ap.close_modals) {
      document.getElementById("parablesModal")?.classList.add("hidden");
      document.getElementById("storylineModal")?.classList.add("hidden");
      document.getElementById("corpusModal")?.classList.add("hidden");
    }
    if (Array.isArray(ap.langs) && ap.langs.length) {
      state.parallelLangs = [...ap.langs];
      renderReaderQuickLangs();
    }
    if (ap.modern_profile !== undefined) {
      state.modernProfile = ap.modern_profile;
      const mpEl = document.getElementById("modernProfileSelect");
      if (mpEl) mpEl.value = state.modernProfile;
    }
    if (ap.reader_layout) state.readerLayout = ap.reader_layout;
    if (typeof ap.interlinear === "boolean") state.interlinearOpen = ap.interlinear;
    if (typeof ap.context_banner_open === "boolean") state.contextBannerOpen = ap.context_banner_open;
    if (ap.prism_id !== undefined) {
      state.prismId = ap.prism_id;
      state.customPrism = "";
      renderPrismChips();
    }
    if (ap.reader_mode) state.readerMode = ap.reader_mode;
    if (ap.book_id) {
      state.readerBookId = Number(ap.book_id);
      state.readerChapter = Number(ap.chapter || 1);
      const rb = document.getElementById("readerBookSelect");
      if (rb) rb.value = String(state.readerBookId);
      updateChapterOptions();
    }
    if (ap.space3d_mode) {
      state.space3dMode = ap.space3d_mode;
      const sm = document.getElementById("space3dModeSelect");
      if (sm) sm.value = ap.space3d_mode;
    }
    if (typeof ap.space3d_alpha === "number") {
      state.space3dAlpha = ap.space3d_alpha;
      const ar = document.getElementById("spaceAlphaRange");
      const av = document.getElementById("spaceAlphaVal");
      if (ar) ar.value = String(ap.space3d_alpha);
      if (av) av.textContent = `${Math.round(ap.space3d_alpha * 100)}%`;
    }
    if (ap.space3d_color) {
      state.space3dColorBy = ap.space3d_color;
      const cs = document.getElementById("space3dColorSelect");
      if (cs) cs.value = ap.space3d_color;
    }
    if (ap.space3d_query !== undefined) {
      state.space3dQuery = ap.space3d_query;
      const sq = document.getElementById("space3dSearchInput");
      if (sq) sq.value = ap.space3d_query;
    }
    if (ap.cmp_mode) state.cmpMode = ap.cmp_mode;
    if (typeof ap.cmp_alpha === "number") {
      state.cmpAlpha = ap.cmp_alpha;
      const cr = document.getElementById("cmpAlphaRange");
      const cv = document.getElementById("cmpAlphaVal");
      if (cr) cr.value = String(ap.cmp_alpha);
      if (cv) cv.textContent = `${Math.round(ap.cmp_alpha * 100)}%`;
    }
    if (ap.cmp_left) {
      const cl = document.getElementById("compareLeftSelect");
      if (cl) cl.value = ap.cmp_left;
    }
    if (ap.cmp_right) {
      const crSel = document.getElementById("compareRightSelect");
      if (crSel) crSel.value = ap.cmp_right;
    }
    if (ap.div_category !== undefined) {
      state.divCategory = ap.div_category;
      const dc = document.getElementById("divCategorySelect");
      if (dc) dc.value = ap.div_category;
    }
    if (ap.div_severity !== undefined) {
      state.divSeverity = ap.div_severity;
      const ds = document.getElementById("divSeveritySelect");
      if (ds) ds.value = ap.div_severity;
    }
    if (ap.resolved_topic_id) {
      state.focusTopicId = Number(ap.resolved_topic_id);
    }

    syncReaderToolbarControls();
    switchTab(step.target_tab || "reader");

    if (ap.map_preset && typeof loadPresetTopics === "function") {
      loadPresetTopics(ap.map_preset);
    }
    if (ap.open_parable) {
      openParablesModal(ap.open_parable, true);
    }
    if (ap.open_storyline && ap.resolved_topic_id) {
      if (ap.storyline_profile) state.storylineModernProfile = ap.storyline_profile;
      openTopicStorylineModal(Number(ap.resolved_topic_id));
    }
    if (ap.open_corpus_modal) {
      document.getElementById("corpusModal")?.classList.remove("hidden");
    }
  }

  function startUserJourney(personaKey, journeyId, stepIdx = 0) {
    const found = findJourney(personaKey, journeyId);
    if (!found) return;
    if (state.activeUserPersonaKey !== personaKey) {
      applyUserPersona(personaKey, { launchTab: false });
    }
    state.activeJourney = { personaKey, journeyId, stepIdx };
    renderActiveJourneyBar();
    executeJourneyStep(found.journey.steps[stepIdx]);
  }

  function goToJourneyStep(nextIdx) {
    if (!state.activeJourney) return;
    const found = findJourney(state.activeJourney.personaKey, state.activeJourney.journeyId);
    if (!found) return;
    const bounded = Math.max(0, Math.min(found.journey.steps.length - 1, nextIdx));
    state.activeJourney.stepIdx = bounded;
    renderActiveJourneyBar();
    executeJourneyStep(found.journey.steps[bounded]);
  }

  async function ensureCmdParablesLoaded() {
    if (state.cmdPaletteParablesCache) return state.cmdPaletteParablesCache;
    try {
      const data = await apiGet("/api/parables?modern_profile=fr_2026");
      state.cmdPaletteParablesCache = data.items || [];
    } catch (_e) {
      state.cmdPaletteParablesCache = [];
    }
    return state.cmdPaletteParablesCache;
  }

  function openCommandPalette() {
    const modal = document.getElementById("commandPaletteModal");
    const inp = document.getElementById("cmdPaletteInput");
    if (!modal || !inp) return;
    modal.classList.remove("hidden");
    inp.value = "";
    state.cmdPaletteIdx = 0;
    ensureCmdParablesLoaded().then(() => refreshCommandPaletteResults(""));
    refreshCommandPaletteResults("");
    setTimeout(() => inp.focus(), 30);
  }

  function closeCommandPalette() {
    document.getElementById("commandPaletteModal")?.classList.add("hidden");
  }

  async function refreshCommandPaletteResults(rawQuery) {
    const wrap = document.getElementById("cmdPaletteResults");
    if (!wrap) return;
    const q = (rawQuery || "").trim().toLowerCase();
    const cat = state.cmdPaletteCat || "all";
    const items = [];

    if (cat === "all" || cat === "view") {
      [
        { type: "view", emoji: "🧭", title: "Parcours & Personas (Accueil)", meta: "Vue", action: () => switchTab("discover") },
        { type: "view", emoji: "📖", title: "Lecteur & Contextes", meta: "Vue", action: () => switchTab("reader") },
        { type: "view", emoji: "🌾", title: "Atelier des 39 Paraboles", meta: "Modale", action: () => openParablesModal("", false) },
        { type: "view", emoji: "🕸️", title: "Graphe Thématique 2D", meta: "Vue", action: () => switchTab("network") },
        { type: "view", emoji: "🌌", title: "Univers 3D UMAP (36 812 versets)", meta: "Vue", action: () => switchTab("space3d") },
        { type: "view", emoji: "🗺️", title: "Fresque des Livres", meta: "Vue", action: () => switchTab("map") },
        { type: "view", emoji: "⚖️", title: "Labo Comparatif Hors-Contexte", meta: "Vue", action: () => switchTab("compare") },
        { type: "view", emoji: "🔍", title: "Audit Philologique (LangExtract)", meta: "Vue", action: () => switchTab("divergences") },
      ].forEach((v) => {
        if (!q || v.title.toLowerCase().includes(q)) items.push(v);
      });
    }

    if (cat === "all" || cat === "journey") {
      (state.personasMeta?.personas || []).forEach((p) => {
        (p.journeys || []).forEach((j) => {
          const ttl = localized(j, "title") || j.title_fr;
          const hay = `${p.name_fr} ${ttl} ${j.goal_fr}`.toLowerCase();
          if (!q || hay.includes(q)) {
            items.push({
              type: "journey",
              emoji: p.emoji,
              title: ttl,
              meta: `Parcours · ${p.name_fr}`,
              action: () => startUserJourney(p.persona_key, j.journey_id, 0),
            });
          }
        });
      });
    }

    if (cat === "all" || cat === "parable") {
      (state.cmdPaletteParablesCache || []).forEach((pb) => {
        const ttl = localized(pb, "title") || pb.title_fr;
        const hay = `${ttl} ${pb.usfm_span} ${pb.invariant_kernel_fr || ""}`.toLowerCase();
        if (!q || hay.includes(q)) {
          items.push({
            type: "parable",
            emoji: pb.emoji || "🌾",
            title: `${ttl} (${pb.usfm_span})`,
            meta: "Parabole",
            action: () => openParablesModal(pb.parable_id, true),
          });
        }
      });
    }

    if (cat === "all" || cat === "book") {
      (state.meta?.books || []).forEach((bk) => {
        const ttl = localized(bk, "name") || bk.name_fr;
        const hay = `${ttl} ${bk.name_en || ""} ${bk.usfm_code}`.toLowerCase();
        if (q && hay.includes(q)) {
          items.push({
            type: "book",
            emoji: "📘",
            title: `${ttl} (${bk.usfm_code})`,
            meta: `${bk.chapter_count} ch.`,
            action: () => openBookInReader(bk.book_id, 1),
          });
        }
      });
    }

    if ((cat === "all" || cat === "topic") && q.length >= 2) {
      try {
        const td = await apiGet(`/api/topics?${buildFilterQuery({ q, limit: 8 })}`);
        (td.topics || []).forEach((tp) => {
          items.push({
            type: "topic",
            emoji: "🏷️",
            title: `${localized(tp, "label") || tp.label_fr}`,
            meta: `${tp.filtered_verse_count} v.`,
            action: () => {
              state.focusTopicId = tp.topic_id;
              switchTab("network");
              inspectTopic(tp.topic_id);
            },
          });
        });
      } catch (_e) {
        // ignore search error
      }
    }

    state.cmdPaletteItems = items.slice(0, 28);
    state.cmdPaletteIdx = 0;
    if (!state.cmdPaletteItems.length) {
      wrap.innerHTML = '<div class="muted" style="padding:12px;">Aucun résultat. Essayez « pardon », « Samaritain », « Jean », « Platon »…</div>';
      return;
    }
    wrap.innerHTML = state.cmdPaletteItems
      .map(
        (it, i) => `<button type="button" class="v2-cmd-item ${i === state.cmdPaletteIdx ? "is-selected" : ""}" data-cmd-idx="${i}" role="option">
          <span>${esc(it.emoji)} <strong>${esc(it.title)}</strong></span>
          <span class="muted small-note">${esc(it.meta)}</span>
        </button>`
      )
      .join("");
  }

  function executeCommandPaletteItem(idx) {
    const it = state.cmdPaletteItems[idx];
    if (!it) return;
    closeCommandPalette();
    it.action();
  }

  // --- EVENT WIRING ---
  document.getElementById("traditionChips").addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-tradition]");
    if (!btn) return;
    setTradition(btn.dataset.tradition);
  });

  document.getElementById("traditionSelect").addEventListener("change", (ev) => {
    setTradition(ev.target.value);
  });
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
    if (state.space3dCanvas) state.space3dCanvas.requestDraw();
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
    if (state.parallelLangs.length >= 2) state.readerLayout = "parallel";
    btn.classList.toggle("active", state.parallelLangs.includes(lc));
    renderReaderQuickLangs();
    syncReaderToolbarControls();
    if (state.activeTab === "reader") refreshReader();
  });

  document.getElementById("btnToggleMobileFilters").addEventListener("click", () => {
    const drawer = document.getElementById("collapsibleHeaderDrawer");
    const open = drawer.classList.toggle("open");
    document.getElementById("btnToggleMobileFilters")?.setAttribute("aria-expanded", String(open));
  });
  document.getElementById("btnCloseMobileFilters").addEventListener("click", () => {
    document.getElementById("collapsibleHeaderDrawer").classList.remove("open");
    document.getElementById("btnToggleMobileFilters")?.setAttribute("aria-expanded", "false");
  });

  // Contrôles Navigation v2
  document.getElementById("btnToggleNavRail")?.addEventListener("click", () => {
    state.railCollapsed = !state.railCollapsed;
    try {
      localStorage.setItem("bibleRailCollapsedV2", state.railCollapsed ? "1" : "0");
    } catch (_e) {}
    syncNavRailCollapsed();
  });
  document.getElementById("btnBrandHome")?.addEventListener("click", () => switchTab("discover"));
  document.getElementById("btnActivePersonaPill")?.addEventListener("click", () => switchTab("discover"));
  document.getElementById("btnToggleTraditionStrip")?.addEventListener("click", () => {
    state.traditionStripOpen = !state.traditionStripOpen;
    document.getElementById("traditionBar")?.classList.toggle("hidden", !state.traditionStripOpen);
    document.getElementById("btnToggleTraditionStrip")?.setAttribute("aria-expanded", String(state.traditionStripOpen));
  });
  document.getElementById("v2ActiveFilterPills")?.addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-clear-filter]");
    if (!btn) return;
    const k = btn.dataset.clearFilter;
    if (k === "tradition") state.tradition = "all";
    else if (k === "testament") state.testament = "all";
    else if (k === "bookId") state.bookId = "";
    else if (k === "personaId") state.personaId = "";
    else if (k === "domainId") state.domainId = "";
    else if (k === "focusTopicId") state.focusTopicId = null;
    renderTraditionBar();
    populateSelects();
    refreshActiveView();
  });
  document.getElementById("v2SubpoleSwitch")?.addEventListener("click", (ev) => {
    const st = ev.target.closest("[data-subtab]");
    if (st) {
      switchTab(st.dataset.subtab);
      return;
    }
    const sa = ev.target.closest("[data-subaction]");
    if (sa?.dataset.subaction === "parables") openParablesModal("", false);
    if (sa?.dataset.subaction === "corpus") document.getElementById("corpusModal")?.classList.remove("hidden");
  });
  document.getElementById("tab-discover")?.addEventListener("click", (ev) => {
    const pJump = ev.target.closest("[data-pole-jump]");
    if (pJump) {
      switchTab(pJump.dataset.poleJump);
      return;
    }
    const appPersona = ev.target.closest("[data-apply-persona]");
    if (appPersona) {
      applyUserPersona(appPersona.dataset.applyPersona, { launchTab: true });
      return;
    }
    const stJ = ev.target.closest("[data-start-journey]");
    if (stJ) {
      const [pk, jid] = stJ.dataset.startJourney.split(":");
      startUserJourney(pk, jid, 0);
      return;
    }
    const door = ev.target.closest("[data-open-door]");
    if (door) {
      const [pk, jid] = door.dataset.openDoor.split(":");
      startUserJourney(pk, jid, 0);
      return;
    }
  });
  document.getElementById("btnHeroCmdPalette")?.addEventListener("click", openCommandPalette);
  document.getElementById("btnOpenCmdPalette")?.addEventListener("click", openCommandPalette);
  document.getElementById("btnHeroOpenParables")?.addEventListener("click", () => openParablesModal("", false));
  document.getElementById("btnHeroResume")?.addEventListener("click", () => {
    try {
      const saved = JSON.parse(localStorage.getItem("bibleLastResumeV2") || "null");
      if (saved?.bookId) {
        state.readerBookId = Number(saved.bookId);
        state.readerChapter = Number(saved.chapter || 1);
      }
      if (saved?.tab && VALID_TABS.has(saved.tab)) switchTab(saved.tab);
    } catch (_e) {
      switchTab("reader");
    }
  });
  document.getElementById("activeJourneyBar")?.addEventListener("click", (ev) => {
    const stBtn = ev.target.closest("[data-journey-step]");
    if (stBtn) {
      goToJourneyStep(Number(stBtn.dataset.journeyStep));
      return;
    }
    const navBtn = ev.target.closest("[data-journey-nav]");
    if (!navBtn) return;
    if (navBtn.dataset.journeyNav === "prev") goToJourneyStep((state.activeJourney?.stepIdx || 0) - 1);
    if (navBtn.dataset.journeyNav === "next") goToJourneyStep((state.activeJourney?.stepIdx || 0) + 1);
    if (navBtn.dataset.journeyNav === "exit") {
      state.activeJourney = null;
      renderActiveJourneyBar();
    }
  });

  // Palette de commande ⌘K / Ctrl+K
  let cmdTimer = null;
  document.getElementById("btnCloseCmdPalette")?.addEventListener("click", closeCommandPalette);
  document.getElementById("cmdPaletteBackdrop")?.addEventListener("click", closeCommandPalette);
  document.getElementById("cmdPaletteInput")?.addEventListener("input", (ev) => {
    const val = ev.target.value;
    clearTimeout(cmdTimer);
    cmdTimer = setTimeout(() => refreshCommandPaletteResults(val), 120);
  });
  document.getElementById("cmdPaletteCats")?.addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-cmd-cat]");
    if (!b) return;
    state.cmdPaletteCat = b.dataset.cmdCat || "all";
    document.querySelectorAll("#cmdPaletteCats .chip-btn").forEach((el) => el.classList.toggle("active", el === b));
    refreshCommandPaletteResults(document.getElementById("cmdPaletteInput")?.value || "");
  });
  document.getElementById("cmdPaletteResults")?.addEventListener("click", (ev) => {
    const item = ev.target.closest("[data-cmd-idx]");
    if (item) executeCommandPaletteItem(Number(item.dataset.cmdIdx));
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
    state.tradition = "all";
    state.testament = "all";
    state.bookId = "";
    state.personaId = "";
    state.personaScope = "propos";
    state.domainId = "";
    state.focusTopicId = null;
    document.querySelectorAll("[data-testament]").forEach((b) => b.classList.toggle("active", b.dataset.testament === "all"));
    renderTraditionBar();
    populateSelects();
    document.getElementById("bookSelect").value = "";
    document.getElementById("personaSelect").value = "";
    document.getElementById("personaScopeSelect").value = "propos";
    document.getElementById("domainSelect").value = "";
    document.querySelectorAll("#featuredPersonaChips .chip-btn").forEach((b) => b.classList.toggle("active", b.dataset.persona === ""));
    document.querySelectorAll("#domainLegend .legend-pill").forEach((b) => b.classList.remove("active"));
    refreshActiveView();
  });

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.dataset.mobilePole === "explore") {
        switchTab(state.lastExploreTab || "network");
      } else if (btn.dataset.tab) {
        switchTab(btn.dataset.tab);
      }
    });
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
  document.getElementById("btnResetZoom").addEventListener("click", () => {
    if (state.graph) {
      if (typeof state.graph.fitToScreen === "function") state.graph.fitToScreen();
      else state.graph.resetTransform();
    }
  });
  document.getElementById("btnZoomIn").addEventListener("click", () => state.graph && state.graph.zoomBy && state.graph.zoomBy(1.22));
  document.getElementById("btnZoomOut").addEventListener("click", () => state.graph && state.graph.zoomBy && state.graph.zoomBy(0.82));
  document.getElementById("graphLayoutSelect").addEventListener("change", (ev) => {
    if (state.graph && state.graph.setLayoutMode) state.graph.setLayoutMode(ev.target.value);
  });
  document.getElementById("graphEdgeSelect").addEventListener("change", (ev) => {
    if (state.graph && state.graph.setEdgeMode) state.graph.setEdgeMode(ev.target.value);
  });
  document.getElementById("graphFilterInput").addEventListener("input", (ev) => {
    if (state.graph && state.graph.setSearchFilter) state.graph.setSearchFilter(ev.target.value);
  });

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
    const openBookChap = ev.target.closest("[data-open-book-chap]");
    if (openBookChap) {
      document.getElementById("strongsModal")?.classList.add("hidden");
      const [bid, chap] = openBookChap.dataset.openBookChap.split(":").map(Number);
      if (state.readerMode === "bible_top" || state.readerMode === "bible_both" || state.readerMode === "search" || state.readerMode === "persona") {
        state.readerMode = "chapter";
      }
      openBookInReader(bid, chap || 1);
      return;
    }
    const selectPrism = ev.target.closest("[data-select-prism]");
    if (selectPrism) {
      const pid = selectPrism.dataset.selectPrism;
      activatePrism(state.prismId === pid ? "" : pid, "");
      return;
    }
    const prismModeBtn = ev.target.closest("[data-prism-mode]");
    if (prismModeBtn) {
      state.readerMode = prismModeBtn.dataset.prismMode;
      updatePrismModeButtons(Boolean((state.prismsMeta || []).find((p) => p.prism_id === state.prismId)?.is_dual || state.customPrism.includes("vs")));
      refreshReader();
      return;
    }
    const inspectDiv = ev.target.closest("[data-inspect-divergences]");
    if (inspectDiv) {
      const qVal = inspectDiv.dataset.inspectDivergences || "";
      state.divQuery = qVal;
      const inp = document.getElementById("divSearchInput");
      if (inp) inp.value = qVal;
      switchTab("divergences");
      return;
    }
    if (ev.target.closest("#btnCloseInspector")) {
      document.getElementById("inspectorContent").classList.add("hidden");
      document.getElementById("inspectorEmpty").classList.remove("hidden");
      return;
    }
    const jump3d = ev.target.closest("[data-jump-space3d]");
    if (jump3d && !ev.target.closest("button.peak-chip")) {
      const idx = jump3d.dataset.jumpSpace3d.indexOf(":");
      if (idx > 0) {
        const etype = jump3d.dataset.jumpSpace3d.slice(0, idx);
        const eid = jump3d.dataset.jumpSpace3d.slice(idx + 1);
        const pt = state.space3dCanvas?.pointByKey?.get(`${etype}:${eid}`);
        if (pt) state.space3dCanvas.flyToPoint(pt);
        inspectSpace3dPoint(etype, eid);
      }
      return;
    }
    const focCluster = ev.target.closest("[data-focus-cluster]");
    if (focCluster) {
      const cid = Number(focCluster.dataset.focusCluster);
      const cl = (state.space3dData?.clusters || []).find((c) => c.cluster_id === cid);
      if (cl && state.space3dCanvas) state.space3dCanvas.flyToPoint(cl);
      return;
    }
    const jumpUmap = ev.target.closest("[data-jump-umap-verse]");
    if (jumpUmap && !ev.target.closest("button.peak-chip")) {
      const vid = Number(jumpUmap.dataset.jumpUmapVerse);
      const rawXyz = jumpUmap.dataset.umapXyz || "";
      if (rawXyz && state.space3dCanvas) {
        const [px, py, pz] = rawXyz.split(",").map(Number);
        if (Number.isFinite(px) && Number.isFinite(py) && Number.isFinite(pz)) {
          state.space3dCanvas.flyToPoint({ x: px, y: py, z: pz });
        }
      }
      inspectVerseUmapPoint(vid);
      return;
    }
    const openReaderIl = ev.target.closest("[data-open-reader-il]");
    if (openReaderIl) {
      const [bid, chap, vid] = openReaderIl.dataset.openReaderIl.split(":").map(Number);
      state.interlinearOpen = true;
      if (vid) state.verseIlOpen.add(vid);
      syncReaderToolbarControls();
      openBookInReader(bid, chap || 1);
      return;
    }
    const toggleVerseIl = ev.target.closest("[data-toggle-verse-il]");
    if (toggleVerseIl) {
      const vid = Number(toggleVerseIl.dataset.toggleVerseIl);
      const slot = document.getElementById(`il-slot-${vid}`);
      if (state.verseIlOpen.has(vid) && !state.interlinearOpen) {
        state.verseIlOpen.delete(vid);
        toggleVerseIl.classList.remove("active");
        if (slot) slot.innerHTML = "";
      } else {
        state.verseIlOpen.add(vid);
        toggleVerseIl.classList.add("active");
        if (slot) {
          slot.innerHTML = '<div class="muted small-note">Chargement interlinéaire…</div>';
          ensureVerseInterlinear(vid).then(() => {
            slot.innerHTML = renderInterlinearRibbon(vid) || '<div class="muted small-note">Pas d’analyse morphologique pour ce verset.</div>';
          });
        }
      }
      return;
    }
    const openStrongs = ev.target.closest("[data-open-strongs]");
    if (openStrongs) {
      openStrongsModal(openStrongs.dataset.openStrongs);
      return;
    }
    const speakBtn = ev.target.closest("[data-speak-verse]");
    if (speakBtn) {
      const vid = Number(speakBtn.dataset.speakVerse);
      const vObj = (state.lastReaderVerses || []).find((x) => Number(x.verse_id) === vid);
      if (vObj) speakVerseSequence([vObj]);
      return;
    }
    if (ev.target.closest("#btnCloseSpace3dInspector")) {
      document.getElementById("space3dInspectorContent").classList.add("hidden");
      document.getElementById("space3dInspectorEmpty").classList.remove("hidden");
      return;
    }
    const openStory = ev.target.closest("[data-open-storyline]");
    if (openStory) {
      openTopicStorylineModal(Number(openStory.dataset.openStoryline));
      return;
    }
  });

  // Contrôles Espace 3D
  document.getElementById("space3dModeSelect").addEventListener("change", (ev) => {
    state.space3dMode = ev.target.value;
    refreshSpace3d();
  });
  document.getElementById("space3dColorSelect").addEventListener("change", async (ev) => {
    state.space3dColorBy = ev.target.value;
    if ((state.space3dColorBy === "era" || state.space3dColorBy === "region") && state.space3dMode === "verses_umap") {
      await ensurePureUmapLoaded(false);
    }
    if (state.space3dCanvas) state.space3dCanvas.setColorBy(state.space3dColorBy);
  });
  document.getElementById("spaceAlphaRange")?.addEventListener("input", (ev) => {
    const val = Number(ev.target.value);
    state.space3dAlpha = val;
    document.getElementById("spaceAlphaVal").textContent = `${Math.round(val * 100)}%`;
    if (val > 0 && state.space3dMode === "verses_umap" && !state.space3dCanvas?.umapPureCoords) {
      ensurePureUmapLoaded(false);
    }
    state.space3dCanvas?.setDecontextualizeAlpha(val);
  });
  document.getElementById("spaceAlphaRange")?.addEventListener("change", async () => {
    if (state.space3dMode === "verses_umap") {
      await ensurePureUmapLoaded(Boolean(state.space3dQuery));
    }
    if (state.space3dSelected?.entity_type === "verse") {
      inspectVerseUmapPoint(state.space3dSelected.id);
    }
  });
  document.getElementById("space3dLimitSlider").addEventListener("input", (ev) => {
    state.space3dLimit = Number(ev.target.value);
    document.getElementById("space3dLimitVal").textContent = ev.target.value;
  });
  document.getElementById("space3dLimitSlider").addEventListener("change", refreshSpace3d);
  document.getElementById("btnSpace3dEdges").addEventListener("click", (ev) => {
    state.space3dShowEdges = !state.space3dShowEdges;
    ev.currentTarget.classList.toggle("active", state.space3dShowEdges);
    if (state.space3dCanvas) state.space3dCanvas.setShowEdges(state.space3dShowEdges);
  });
  let space3dTimer = null;
  document.getElementById("space3dSearchInput").addEventListener("input", (ev) => {
    state.space3dQuery = ev.target.value.trim();
    if (state.space3dCanvas) state.space3dCanvas.setSearchQuery(state.space3dQuery);
    clearTimeout(space3dTimer);
    space3dTimer = setTimeout(refreshSpace3d, 280);
  });
  document.getElementById("btnSpace3dAutoRotate").addEventListener("click", (ev) => {
    state.space3dAutoRotate = !state.space3dAutoRotate;
    ev.currentTarget.classList.toggle("active", state.space3dAutoRotate);
    if (state.space3dCanvas) state.space3dCanvas.setAutoRotate(state.space3dAutoRotate);
  });
  document.getElementById("btnSpace3dZoomIn").addEventListener("click", () => state.space3dCanvas?.zoomBy(1.22));
  document.getElementById("btnSpace3dZoomOut").addEventListener("click", () => state.space3dCanvas?.zoomBy(0.82));
  document.getElementById("btnSpace3dReset").addEventListener("click", () => state.space3dCanvas?.fitToScreen());

  document.querySelectorAll(".preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => loadPresetTopics(btn.dataset.preset));
  });

  // Lecteur parallèle & Prismes
  document.getElementById("btnClearPrism").addEventListener("click", () => {
    document.getElementById("customPrismInput").value = "";
    activatePrism("", "");
  });
  document.getElementById("customPrismForm").addEventListener("submit", (ev) => {
    ev.preventDefault();
    const val = document.getElementById("customPrismInput").value.trim();
    if (val) activatePrism("", val);
    else activatePrism("", "");
  });

  document.getElementById("readerBookSelect").addEventListener("change", (ev) => {
    state.readerBookId = Number(ev.target.value);
    state.readerChapter = 1;
    state.readerMode = state.readerMode === "chapter_filtered" ? "chapter_filtered" : "chapter";
    updateChapterOptions();
    refreshReader();
  });
  document.getElementById("readerChapterSelect").addEventListener("change", (ev) => {
    state.readerChapter = Number(ev.target.value);
    state.readerMode = state.readerMode === "chapter_filtered" ? "chapter_filtered" : "chapter";
    refreshReader();
  });
  function stepChapter(delta, scrollTop = false) {
    state.readerMode = state.readerMode === "chapter_filtered" ? "chapter_filtered" : "chapter";
    const activeBooks = getActiveBooks();
    const curIdx = activeBooks.findIndex((b) => b.book_id === Number(state.readerBookId));
    const curBook = curIdx >= 0 ? activeBooks[curIdx] : state.meta.books.find((b) => b.book_id === state.readerBookId);
    if (delta < 0) {
      if (state.readerChapter > 1) state.readerChapter--;
      else if (curIdx > 0) {
        const prevBook = activeBooks[curIdx - 1];
        state.readerBookId = prevBook.book_id;
        state.readerChapter = prevBook.chapter_count || 1;
        document.getElementById("readerBookSelect").value = String(state.readerBookId);
        updateChapterOptions();
      }
    } else {
      if (curBook && state.readerChapter < curBook.chapter_count) state.readerChapter++;
      else if (curIdx >= 0 && curIdx + 1 < activeBooks.length) {
        const nextBook = activeBooks[curIdx + 1];
        state.readerBookId = nextBook.book_id;
        state.readerChapter = 1;
        document.getElementById("readerBookSelect").value = String(state.readerBookId);
        updateChapterOptions();
      }
    }
    document.getElementById("readerChapterSelect").value = String(state.readerChapter);
    refreshReader();
    if (scrollTop) window.scrollTo({ top: 0, behavior: "smooth" });
  }

  document.getElementById("btnPrevChapter").addEventListener("click", () => stepChapter(-1, false));
  document.getElementById("btnNextChapter").addEventListener("click", () => stepChapter(1, false));
  document.getElementById("btnBottomPrevChap").addEventListener("click", () => stepChapter(-1, true));
  document.getElementById("btnBottomNextChap").addEventListener("click", () => stepChapter(1, true));

  document.getElementById("btnReaderLayout").addEventListener("click", () => {
    if (state.readerLayout === "fluid") {
      state.readerLayout = "parallel";
      if (state.parallelLangs.length < 2) {
        state.parallelLangs = isMobileViewport() ? ["fr", "grc"] : ["fr", "es", "el", "grc"];
      }
    } else {
      state.readerLayout = "fluid";
      state.parallelLangs = [state.parallelLangs[0] || "fr"];
    }
    populateSelects();
    renderReaderQuickLangs();
    syncReaderToolbarControls();
    refreshReader();
  });

  document.getElementById("readerQuickLangs").addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-quick-lang]");
    if (!btn) return;
    const lc = btn.dataset.quickLang;
    if (state.readerLayout === "fluid") {
      state.parallelLangs = [lc];
    } else {
      const idx = state.parallelLangs.indexOf(lc);
      if (idx >= 0 && state.parallelLangs.length > 1) state.parallelLangs.splice(idx, 1);
      else if (idx < 0) state.parallelLangs.push(lc);
    }
    populateSelects();
    renderReaderQuickLangs();
    syncReaderToolbarControls();
    refreshReader();
  });

  document.getElementById("btnFontMinus").addEventListener("click", () => {
    state.readerFontPx = Math.max(14, state.readerFontPx - 2);
    syncFontCssVar();
  });
  document.getElementById("btnFontPlus").addEventListener("click", () => {
    state.readerFontPx = Math.min(26, state.readerFontPx + 2);
    syncFontCssVar();
  });
  document.getElementById("btnToggleTopics").addEventListener("click", () => {
    state.showVerseTopics = !state.showVerseTopics;
    syncReaderToolbarControls();
    refreshReader();
  });
  document.getElementById("btnTogglePrismPanel").addEventListener("click", () => {
    state.prismBodyOpen = !state.prismBodyOpen;
    syncReaderToolbarControls();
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

  // Onglet Divergences & Modal LangExtract
  document.getElementById("divCategorySelect").addEventListener("change", (ev) => {
    state.divCategory = ev.target.value;
    refreshDivergences();
  });
  document.getElementById("divSeveritySelect").addEventListener("change", (ev) => {
    state.divSeverity = ev.target.value;
    refreshDivergences();
  });
  let divTimer = null;
  document.getElementById("divSearchInput").addEventListener("input", (ev) => {
    state.divQuery = ev.target.value.trim();
    clearTimeout(divTimer);
    divTimer = setTimeout(refreshDivergences, 220);
  });
  document.getElementById("btnOpenLxModal").addEventListener("click", () => {
    const modal = document.getElementById("lxVizModal");
    const box = document.getElementById("lxVizContainer");
    modal.classList.remove("hidden");
    if (!box.querySelector("iframe")) {
      box.innerHTML = '<iframe class="lx-viz-frame" src="/api/langextract/visualize" title="LangExtract Audit"></iframe>';
    }
  });
  document.getElementById("btnCloseLxModal").addEventListener("click", () => {
    document.getElementById("lxVizModal").classList.add("hidden");
  });
  document.getElementById("lxVizModal").addEventListener("click", (ev) => {
    if (ev.target.id === "lxVizModal") document.getElementById("lxVizModal").classList.add("hidden");
  });

  // Contexte historique & Horizon 2026 Lecteur + Modale Storyline + Labo Comparateur
  document.getElementById("readerCtxToggleHead")?.addEventListener("click", () => {
    state.contextBannerOpen = !state.contextBannerOpen;
    document.getElementById("readerContextBody")?.classList.toggle("hidden", !state.contextBannerOpen);
    const btn = document.getElementById("btnToggleContextBanner");
    if (btn) {
      btn.setAttribute("aria-expanded", String(state.contextBannerOpen));
      btn.textContent = state.contextBannerOpen ? "▴ Masquer contexte" : "▾ Contexte & Carte";
    }
  });
  document.getElementById("modernProfileSelect")?.addEventListener("change", (ev) => {
    state.modernProfile = ev.target.value || "";
    localStorage.setItem("bibleModernProfile", state.modernProfile);
    refreshReader();
  });
  document.getElementById("storylineModernSelect")?.addEventListener("change", (ev) => {
    state.storylineModernProfile = ev.target.value || "";
    if (state.activeStorylineTopicId) openTopicStorylineModal(state.activeStorylineTopicId);
  });
  document.getElementById("btnCloseStorylineModal")?.addEventListener("click", () => {
    document.getElementById("storylineModal")?.classList.add("hidden");
  });
  document.getElementById("storylineModalBackdrop")?.addEventListener("click", () => {
    document.getElementById("storylineModal")?.classList.add("hidden");
  });

  // Atelier & Atlas des Paraboles
  document.getElementById("btnOpenParablesTop")?.addEventListener("click", () => openParablesModal("", false));
  document.getElementById("btnOpenParablesReader")?.addEventListener("click", () => openParablesModal("", false));
  document.getElementById("btnCloseParablesModal")?.addEventListener("click", () => {
    document.getElementById("parablesModal")?.classList.add("hidden");
  });
  document.getElementById("parablesModalBackdrop")?.addEventListener("click", () => {
    document.getElementById("parablesModal")?.classList.add("hidden");
  });
  document.getElementById("readerParablesStrip")?.addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-open-parable]");
    if (btn) openParablesModal(btn.dataset.openParable || "", true);
  });
  document.getElementById("parablesModernSelect")?.addEventListener("change", (ev) => {
    state.parablesModernProfile = ev.target.value || "fr_2026";
    refreshParablesCatalog(state.parablesSelectedId);
  });
  let parablesSearchTimer = null;
  document.getElementById("parablesSearchInput")?.addEventListener("input", (ev) => {
    state.parablesQuery = ev.target.value.trim();
    clearTimeout(parablesSearchTimer);
    parablesSearchTimer = setTimeout(() => refreshParablesCatalog(state.parablesSelectedId), 200);
  });
  document.getElementById("parablesModal")?.addEventListener("click", (ev) => {
    const catBtn = ev.target.closest("[data-parable-cat]");
    if (catBtn) {
      state.parablesCategory = catBtn.dataset.parableCat || "";
      refreshParablesCatalog("");
      return;
    }
    const selBtn = ev.target.closest("[data-select-parable]");
    if (selBtn) {
      const pid = selBtn.dataset.selectParable;
      if (pid) {
        document.getElementById("parablesWorkspaceGrid")?.classList.add("mobile-detail-open");
        loadAndRenderParableDetail(pid);
      }
      return;
    }
    if (ev.target.closest("#btnParablesMobileBack")) {
      document.getElementById("parablesWorkspaceGrid")?.classList.remove("mobile-detail-open");
      return;
    }
    const swMp = ev.target.closest("[data-switch-parable-profile]");
    if (swMp) {
      state.parablesModernProfile = swMp.dataset.switchParableProfile || "fr_2026";
      const mpSel = document.getElementById("parablesModernSelect");
      if (mpSel) mpSel.value = state.parablesModernProfile;
      if (state.parablesSelectedId) loadAndRenderParableDetail(state.parablesSelectedId);
      return;
    }
    const jumpChap = ev.target.closest("[data-parable-jump-chap]");
    if (jumpChap) {
      const [bid, chap, vid] = jumpChap.dataset.parableJumpChap.split(":").map(Number);
      document.getElementById("parablesModal")?.classList.add("hidden");
      state.pendingScrollVerseId = vid > 0 ? vid : null;
      openBookInReader(bid || 42, chap || 1);
      return;
    }
    if (ev.target.closest("#btnParableLocate3d")) {
      const det = state.parablesDetail;
      document.getElementById("parablesModal")?.classList.add("hidden");
      if (det?.analytics) {
        const firstVid = det.verses && det.verses.length ? det.verses[0].verse_id : 0;
        state.space3dMode = "verses_umap";
        const modeSel = document.getElementById("space3dModeSelect");
        if (modeSel) modeSel.value = "verses_umap";
        state.pendingSpace3dFocus = {
          coords_raw: det.analytics.coords_raw,
          coords_pure: det.analytics.coords_pure,
          verse_id: firstVid,
          usfm_span: det.usfm_span,
        };
        switchTab("space3d");
      }
      return;
    }
  });

  // Comparateur
  document.getElementById("btnCmpModeTheme")?.addEventListener("click", () => {
    state.cmpMode = "theme";
    refreshCompare();
  });
  document.getElementById("btnCmpModeLab")?.addEventListener("click", () => {
    state.cmpMode = "lab";
    refreshCompare();
  });
  document.getElementById("cmpAlphaRange")?.addEventListener("input", (ev) => {
    state.cmpAlpha = Number(ev.target.value);
    document.getElementById("cmpAlphaVal").textContent = `${Math.round(state.cmpAlpha * 100)}%`;
  });
  document.getElementById("cmpAlphaRange")?.addEventListener("change", refreshCompare);
  document.getElementById("cmpModernSelect")?.addEventListener("change", (ev) => {
    state.cmpModernProfile = ev.target.value || "";
    refreshCompare();
  });
  document.getElementById("btnRunCompare").addEventListener("click", refreshCompare);
  document.querySelectorAll(".cmp-preset").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("compareLeftSelect").value = btn.dataset.left;
      document.getElementById("compareRightSelect").value = btn.dataset.right;
      if (btn.dataset.forceLab === "1") state.cmpMode = "lab";
      refreshCompare();
    });
  });

  // Accessibilité, Tables ARIA, Interlinéaire, TTS & Exports
  document.getElementById("btnA11y").addEventListener("click", (ev) => {
    ev.stopPropagation();
    const pop = document.getElementById("a11yPopover");
    const isHidden = pop.classList.toggle("hidden");
    ev.currentTarget.setAttribute("aria-expanded", String(!isHidden));
  });
  document.addEventListener("click", (ev) => {
    if (!ev.target.closest(".a11y-menu-wrap")) {
      const pop = document.getElementById("a11yPopover");
      if (pop && !pop.classList.contains("hidden")) {
        pop.classList.add("hidden");
        document.getElementById("btnA11y")?.setAttribute("aria-expanded", "false");
      }
    }
  });
  document.getElementById("btnToggleDyslexic").addEventListener("click", () => {
    state.a11yDyslexic = !state.a11yDyslexic;
    syncA11yState();
  });
  document.getElementById("btnToggleHighContrast").addEventListener("click", () => {
    state.a11yContrast = !state.a11yContrast;
    syncA11yState();
  });
  document.getElementById("btnNetworkTable").addEventListener("click", () => {
    state.networkTableOpen = !state.networkTableOpen;
    renderNetworkA11yTable();
  });
  document.getElementById("btnSpace3dTable").addEventListener("click", () => {
    state.space3dTableOpen = !state.space3dTableOpen;
    renderSpace3dA11yTable();
  });
  document.getElementById("btnToggleInterlinear").addEventListener("click", () => {
    state.interlinearOpen = !state.interlinearOpen;
    syncReaderToolbarControls();
    refreshReader();
  });
  document.getElementById("btnTtsPlay").addEventListener("click", () => {
    speakVerseSequence(state.lastReaderVerses || []);
  });
  document.getElementById("btnTtsStop").addEventListener("click", stopTts);
  document.getElementById("btnExportMd").addEventListener("click", () => {
    const q = buildFilterQuery({
      book_id: state.readerBookId,
      chapter: state.readerChapter,
      prism_id: state.prismId,
      custom_prism: state.customPrism,
      modern_profile: state.modernProfile,
    });
    window.location.href = `/api/export/markdown?${q}`;
  });
  document.getElementById("btnPrintPdf").addEventListener("click", () => {
    window.print();
  });

  // Modales Strong's, storyline & corpus
  document.getElementById("btnCloseStrongsModal").addEventListener("click", () => {
    document.getElementById("strongsModal").classList.add("hidden");
  });
  document.getElementById("strongsModalBackdrop").addEventListener("click", () => {
    document.getElementById("strongsModal").classList.add("hidden");
  });
  document.addEventListener("keydown", (ev) => {
    if ((ev.metaKey || ev.ctrlKey) && ev.key.toLowerCase() === "k") {
      ev.preventDefault();
      openCommandPalette();
      return;
    }
    const cmdOpen = !document.getElementById("commandPaletteModal")?.classList.contains("hidden");
    if (cmdOpen) {
      if (ev.key === "ArrowDown") {
        ev.preventDefault();
        state.cmdPaletteIdx = Math.min(state.cmdPaletteItems.length - 1, state.cmdPaletteIdx + 1);
        document.querySelectorAll("#cmdPaletteResults .v2-cmd-item").forEach((el, i) => el.classList.toggle("is-selected", i === state.cmdPaletteIdx));
        return;
      }
      if (ev.key === "ArrowUp") {
        ev.preventDefault();
        state.cmdPaletteIdx = Math.max(0, state.cmdPaletteIdx - 1);
        document.querySelectorAll("#cmdPaletteResults .v2-cmd-item").forEach((el, i) => el.classList.toggle("is-selected", i === state.cmdPaletteIdx));
        return;
      }
      if (ev.key === "Enter" && state.cmdPaletteItems.length) {
        ev.preventDefault();
        executeCommandPaletteItem(state.cmdPaletteIdx);
        return;
      }
    }
    if (ev.key === "Escape") {
      document.getElementById("strongsModal")?.classList.add("hidden");
      document.getElementById("storylineModal")?.classList.add("hidden");
      document.getElementById("parablesModal")?.classList.add("hidden");
      document.getElementById("commandPaletteModal")?.classList.add("hidden");
      document.getElementById("corpusModal")?.classList.add("hidden");
      document.getElementById("lxVizModal")?.classList.add("hidden");
      document.getElementById("a11yPopover")?.classList.add("hidden");
    }
  });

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
