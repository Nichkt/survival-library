(function () {
  "use strict";

  const data = window.SURVIVAL_DATA;
  const index = window.SURVIVAL_INDEX || {};
  const library = window.SurvivalLibrary;
  const storageKey = "fieldnotes.saved.v1";
  const $ = (selector) => document.querySelector(selector);
  const $$ = (selector) => [...document.querySelectorAll(selector)];
  const cards = $("#cards");
  const detailDialog = $("#detail-dialog");
  const aboutDialog = $("#about-dialog");
  const search = $("#search");
  const searchClear = $("#search-clear");
  const format = $("#format");
  const sort = $("#sort");
  const section = $("#section");
  const series = $("#series");
  const availability = $("#availability");
  const results = $(".results");
  const cache = new Map();
  let storageAvailable = true;
  let toastTimer;
  let searchTimer;
  let lastFocus;
  let currentDetail = null;
  let visible = 12;

  if (!data || !library) {
    $("#result-status").textContent = "The catalog could not load. Rebuild it with build_library.py and reopen this page.";
    return;
  }

  function readSaved() {
    try {
      const saved = JSON.parse(localStorage.getItem(storageKey) || "[]");
      return new Set(Array.isArray(saved) ? saved.filter((id) => typeof id === "string") : []);
    } catch {
      storageAvailable = false;
      return new Set();
    }
  }

  const state = {
    view: "library",
    category: "all",
    section: "all",
    series: "all",
    availability: "all",
    query: "",
    format: "all",
    sort: "recommended",
    featured: false,
    saved: readSaved(),
    edition: data.edition || "local",
  };

  const publicEdition = state.edition !== "local";
  const categoryMap = new Map(data.categories.map((category) => [category.id, category]));
  const categoryCounts = library.categoryCounts(data.documents);
  const documentsById = new Map(data.documents.map((document) => [document.id, document]));
  const escape = library.escapeHTML;

  function icon(name) {
    return `<svg aria-hidden="true"><use href="#i-${escape(name)}"></use></svg>`;
  }

  function notify(message) {
    const toast = $("#toast");
    toast.textContent = message;
    toast.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { toast.hidden = true; }, 2800);
  }

  function persistSaved() {
    try {
      localStorage.setItem(storageKey, JSON.stringify([...state.saved]));
      storageAvailable = true;
    } catch {
      storageAvailable = false;
      notify("Saved for this session; browser storage is unavailable.");
    }
  }

  function setMenu(open) {
    const sidebar = $("#sidebar");
    const button = $("#menu-toggle");
    const backdrop = $("#sidebar-backdrop");
    sidebar.classList.toggle("open", open);
    backdrop.hidden = !open;
    button.setAttribute("aria-expanded", String(open));
    button.setAttribute("aria-label", open ? "Close navigation" : "Open navigation");
  }

  function resetFilters() {
    state.category = "all";
    state.section = "all";
    state.series = "all";
    state.availability = "all";
    state.query = "";
    state.format = "all";
    state.featured = false;
    search.value = "";
    format.value = "all";
    section.value = "all";
    series.value = "all";
    availability.value = "all";
    visible = 12;
  }

  function setHash(value) {
    const next = value ? `#${value}` : location.href.split("#")[0];
    try {
      history.replaceState(null, "", next);
    } catch {
      location.hash = value ? `#${value}` : "";
    }
  }

  function renderNavigation() {
    const nav = $("#category-nav");
    nav.innerHTML = data.categories.map((category) => `
      <button class="nav-item${state.category === category.id ? " active" : ""}" type="button" data-category="${escape(category.id)}" aria-pressed="${state.category === category.id}">
        ${icon(category.icon)}<span>${escape(category.name)}</span><span class="nav-count">${library.formatCount(categoryCounts[category.id] || 0)}</span>
      </button>`).join("");
    $$("[data-view]").forEach((button) => {
      const active = button.dataset.view === state.view && (state.view !== "library" || state.category === "all");
      button.classList.toggle("active", active);
      if (active) button.setAttribute("aria-current", "page");
      else button.removeAttribute("aria-current");
    });
    $("#nav-total").textContent = library.formatCount(data.documents.length);
    $("#nav-saved").textContent = library.formatCount(state.saved.size);
  }

  function card(document) {
    const category = categoryMap.get(document.category);
    const saved = state.saved.has(document.id);
    const localOnly = publicEdition && document.availability === "local";
    const meta = document.availability === "online" ? document.offlineType === "summary" ? "Offline summary" :
      document.offlineType === "pdf" ? "Offline PDF" : document.offline ? "Offline copy" : "Online" :
      localOnly ? "Local copy only" :
      document.pages != null ? `${library.formatCount(document.pages)} pages` : library.formatLabel(document.format);
    const size = document.availability === "online" ? document.publisher :
      localOnly ? (document.pages != null ? `${library.formatCount(document.pages)} pages` : "Catalog entry") :
      library.humanSize(document.size);
    const subtitle = document.subtitle || document.description;
    return `<article class="card" data-document="${escape(document.id)}" data-category="${escape(document.category)}" data-availability="${escape(document.availability || "local")}" aria-labelledby="title-${escape(document.id)}">
      <div class="card-top">
        <div class="card-topic"><span class="card-icon">${icon(category ? category.icon : "file")}</span><span>${escape(category ? category.short : "Reference")}</span></div>
        <button class="bookmark${saved ? " active" : ""}" type="button" data-save="${escape(document.id)}" aria-label="${saved ? "Remove from saved" : "Save reference"}: ${escape(document.title)}" aria-pressed="${saved}" title="${saved ? "Remove from saved" : "Save reference"}">${icon("bookmark")}</button>
      </div>
      <button class="card-title" id="title-${escape(document.id)}" type="button" data-open="${escape(document.id)}">${escape(document.title)}</button>
      <p class="card-description${document.subtitle ? " card-subtitle" : ""}">${escape(subtitle)}</p>
      <p class="card-section" title="${escape(document.series || document.section)}">${escape(document.series || document.section)}</p>
      <div class="card-footer"><span class="format-badge${document.format === "PDF" ? " pdf" : document.availability === "online" ? " web" : ""}">${escape(document.format)}</span><span class="dot">/</span><span>${escape(meta)}</span><span class="dot">/</span><span class="card-size" title="${escape(size)}">${escape(size)}</span><svg class="card-arrow" aria-hidden="true"><use href="#i-arrow"></use></svg></div>
    </article>`;
  }

  function renderFilterOptions() {
    const available = [...new Set(data.documents.filter((document) => state.category === "all" || document.category === state.category).map((document) => document.section))].sort((a, b) => a.localeCompare(b));
    section.innerHTML = `<option value="all">All sections</option>${available.map((value) => `<option value="${escape(value)}">${escape(value)}</option>`).join("")}`;
    section.value = state.section;
    $("#section-wrap").hidden = state.category === "all";
    series.innerHTML = `<option value="all">All collections</option>${(data.series || []).map((value) => `<option value="${escape(value)}">${escape(value)}</option>`).join("")}`;
    series.value = state.series;
    if (publicEdition) {
      availability.querySelector('[value="local"]').textContent = "Local catalog only";
    } else {
      availability.querySelector('[value="accessible"]').hidden = true;
    }
  }

  function render() {
    const filtered = library.filterDocuments(data.documents, index, state, cache);
    const count = filtered.length;
    const title = state.view === "saved" ? "Saved references" :
      state.featured ? "Emergency essentials" :
      state.query.trim() ? "Search results" :
      state.series !== "all" ? state.series :
      state.section !== "all" ? state.section :
      state.category !== "all" ? categoryMap.get(state.category).name : "All references";

    $("#results-title").innerHTML = `${escape(title)}<span>.</span>`;
    $("#result-status").textContent = count ? `Showing ${library.formatCount(Math.min(visible, count))} of ${library.formatCount(count)} ${count === 1 ? "reference" : "references"}` : "0 references found";
    searchClear.hidden = !state.query;
    $("#search-shortcut").hidden = Boolean(state.query);
    cards.innerHTML = filtered.slice(0, visible).map(card).join("");
    const empty = $("#empty");
    empty.hidden = count !== 0;
    $("#load-more-wrap").hidden = count <= visible;
    $("#load-more").innerHTML = `Show ${Math.min(24, count - visible)} more ${count - visible === 1 ? "reference" : "references"} ${icon("chevron")}`;
    const active = Boolean(state.query.trim() || state.category !== "all" || state.format !== "all" || state.featured ||
      state.section !== "all" || state.series !== "all" || state.availability !== "all");
    $("#active-filters").hidden = !active;
    const descriptions = [];
    if (state.query.trim()) descriptions.push(`Search: "${state.query.trim()}"`);
    if (state.category !== "all") descriptions.push(`Topic: ${categoryMap.get(state.category).name}`);
    if (state.section !== "all") descriptions.push(`Section: ${state.section}`);
    if (state.series !== "all") descriptions.push(`Collection: ${state.series}`);
    if (state.availability !== "all") descriptions.push(`Source: ${availability.options[availability.selectedIndex].text}`);
    if (state.format !== "all") descriptions.push(`Format: ${format.options[format.selectedIndex].text}`);
    if (state.featured) descriptions.push("Emergency essentials");
    $("#active-description").textContent = descriptions.join(" / ");

    if (!count) {
      const noSaved = state.view === "saved" && state.saved.size === 0;
      $("#empty-title").textContent = noSaved ? "Nothing saved yet." : "No references found.";
      $("#empty-description").textContent = noSaved ? "Save a reference with the bookmark icon and it will appear here." : "Try a broader term or clear your filters.";
      $("#empty-action").textContent = noSaved ? "Browse all references" : "Clear filters";
    }

    $$("[data-quick]").forEach((button) => {
      const quick = button.dataset.quick;
      const active = quick === "essentials" ? state.featured :
        quick === "water" || quick === "shelter" ? state.category === quick :
        quick === "online" ? state.availability === "online" :
        state.query.toLowerCase().trim() === "first aid";
      button.classList.toggle("active", active);
      button.setAttribute("aria-pressed", String(active));
    });

    renderFilterOptions();
    renderNavigation();
  }

  function renderStats() {
    $("#stat-documents").textContent = library.formatCount(data.stats.documents);
    $("#stat-pages").textContent = library.formatCount(publicEdition ? data.stats.accessible : data.stats.pages);
    $("#stat-pages-label").textContent = publicEdition ? "online & hosted" : "PDF pages";
    $("#stat-topics").textContent = library.formatCount(data.categories.length);
    $("#edition-label").textContent = state.edition === "offline" ? "Offline edition" : state.edition === "public" ? "Public edition" : "Offline ready";
    $("#offline-download").hidden = state.edition !== "public";
    if (state.edition === "public") {
      $("#offline-download-note").textContent = `Includes the website, catalog, ${library.formatCount(data.stats.hosted)} public PDFs, and ${library.formatCount(data.stats.offlineResources)} offline page copies or summaries. Other external links need internet.`;
    }
    if (state.edition === "public") {
      $("#privacy-title").textContent = "Public catalog. Private saves.";
      $("#privacy-description").textContent = "Browse public references. Bookmarks stay on this device; local originals are not hosted.";
      $("#hero-description").textContent = "A searchable collection of survival references. Find official resources, explore the catalog, and save useful links.";
    } else if (state.edition === "offline") {
      $("#privacy-title").textContent = "Offline copy. Private saves.";
      $("#privacy-description").textContent = "Bundled files work without internet. Bookmarks stay on this device; other external links need a connection.";
      $("#hero-description").textContent = "Your downloaded library includes the website, catalog, public PDFs, and offline copies or summaries of linked pages.";
    }
  }

  function renderArchives() {
    const list = $("#archive-list");
    list.innerHTML = data.archives.map((archive) => {
      const status = archive.status === "included" ? `${library.formatCount(archive.count)} references` :
        archive.status === "missing" ? "Not found" :
        archive.status === "duplicate" ? "Duplicate - not imported" :
        archive.status === "online" ? `${library.formatCount(archive.count)} official links` :
        `Not indexed${archive.originalCount ? ` (${archive.originalCount})` : ""}`;
      return `<li><div><span>${escape(archive.name)}</span><span>${escape(status)}</span></div>${archive.note ? `<p>${escape(archive.note)}</p>` : ""}</li>`;
    }).join("");
    $("#licenses-note").hidden = !publicEdition;
    if (publicEdition) {
      $("#edition-note").textContent = state.edition === "offline" ?
        "This downloaded edition includes the website, catalog, public PDFs, and offline copies or independently written summaries of linked resources. Other external links still require internet. Local-only originals are not bundled." :
        "This public edition includes a searchable catalog, official online resources, and verified redistributable PDFs. The download button packages the website and bundled files for offline use. Local-only originals are not hosted.";
      $("#about-catalog-note").textContent = "The public edition searches titles, subtitles, topics, and short headings; it does not reproduce PDF text or snippets. Local-only entries are catalog records, not downloadable files. Government pages are copied when permitted; Red Cross and Hesperian entries have independent offline summaries, not copies of their websites or books.";
      $("#about-index").textContent = `All titles, subtitles, and topics are searchable. ${library.formatCount(data.stats.hosted)} public PDFs and ${library.formatCount(data.stats.offlineResources)} offline page copies or summaries are bundled. Catalog generated ${data.generated}.`;
    } else {
      $("#about-index").textContent = `Searchable words were indexed from ${library.formatCount(data.stats.indexed)} references; all titles, subtitles, and topics are searchable. ${library.formatCount(data.stats.online)} official online references are also included. Catalog generated ${data.generated}.`;
    }
  }

  function detailFile(document) {
    const category = categoryMap.get(document.category);
    const saved = state.saved.has(document.id);
    const localOnly = publicEdition && document.availability === "local";
    const open = !localOnly && (document.availability === "online" || library.viewable(document.format));
    const downloadIsArchive = /\.(zip|rar)$/i.test(document.download || "");
    const path = document.availability === "online" ? document.url : library.documentPath(document.path);
    const offline = library.offlinePath(document, state.edition);
    const download = !localOnly && document.download ? library.documentPath(document.download) :
      document.availability === "online" && document.offlineType === "pdf" ? offline : "";
    const fileFormat = document.format === "PDF" ? "PDF" : document.format === "TXT" ? "text" : "file";
    const downloadLabel = downloadIsArchive ? "Download archive" : document.availability === "online" && offline ? "Download offline PDF" : `Download ${fileFormat}`;
    const note = localOnly ? "This original is available only in the local edition. It is not hosted publicly because redistribution rights were not verified." :
      document.availability === "online" ? document.offlineType === "summary" ? "An independently written offline summary is bundled. The publisher's official page is linked and requires internet access." :
        document.offlineType === "pdf" ? "The official PDF is bundled and opens offline. The publisher's website link still requires internet." :
        offline ? "An offline copy is bundled. Links to other pages may still require internet access." :
        `This reference is hosted by ${document.publisher}. It opens on the publisher's official website.` :
      document.availability === "public" ? state.edition === "offline" ? "This redistributable PDF is included in the offline download and opens without internet." : "This redistributable PDF is hosted on GitHub Pages. No account is required to open or download it." :
      document.issue ? "The original PDF has a damaged page structure; some pages may not open. The file is preserved for download." :
      document.format === "PDF" && !document.text ? "This PDF may be scanned. It is available to open, but its contents may not be searchable." :
      document.containsHtml ? "This archive contains HTML and image assets. Download the original archive to view them safely outside the website." :
      "The original file is stored locally. No external website or service is required.";
    const outline = (document.outline || []).map((item) => {
      const label = `${escape(item.title)} <span>p. ${escape(item.page)}</span>`;
      return `<li>${!localOnly && document.path ? `<a href="${escape(library.documentPath(document.path))}#page=${escape(item.page)}" target="_blank" rel="noopener">${label}</a>` : label}</li>`;
    }).join("");
    const files = (document.files || []).map((file) => {
      const link = library.documentPath(file.path);
      return `<li><a href="${escape(link)}"${library.viewable(file.format) ? ' target="_blank" rel="noopener"' : " download"}>${icon(library.viewable(file.format) ? "external" : "download")}${escape(file.name)} <span>(${escape(file.format)})</span></a></li>`;
    }).join("");

    $("#detail-body").innerHTML = `
      <div class="detail-topic">${icon(category ? category.icon : "file")}${escape(category ? category.name : "Reference")}</div>
      <h2 id="detail-title">${escape(document.title)}</h2>
      ${document.subtitle ? `<p class="detail-subtitle">${escape(document.subtitle)}</p>` : ""}
      <p>${escape(document.description)}</p>
      <dl class="detail-meta">
        <div><dt>${document.availability === "online" ? "Publisher" : "Archive"}</dt><dd>${escape(document.publisher || document.archive)}</dd></div>
        <div><dt>Section</dt><dd>${escape(document.section)}</dd></div>
        <div><dt>Format</dt><dd>${escape(document.format)}</dd></div>
        <div><dt>${document.availability === "online" ? "Availability" : document.pages == null ? "File size" : "Pages / size"}</dt><dd>${document.availability === "online" ? "Official online source" : document.pages == null ? escape(library.humanSize(document.size)) : `${library.formatCount(document.pages)} pages / ${escape(library.humanSize(document.size))}`}</dd></div>
        <div><dt>Original filename</dt><dd>${escape(document.name)}</dd></div>
        <div><dt>Full-text search</dt><dd>${document.text && !localOnly ? "Indexed" : "Title, subtitle, and topic only"}</dd></div>
        ${document.series ? `<div><dt>Collection</dt><dd>${escape(document.series)}${document.chapter != null ? ` / Chapter ${escape(document.chapter)}` : ""}</dd></div>` : ""}
        ${document.license ? `<div><dt>Public use</dt><dd>${escape(document.license)}</dd></div>` : ""}
      </dl>
      <div class="detail-actions">
        ${offline ? `<a class="primary" href="${escape(offline)}" target="_blank" rel="noopener">${icon("external")}${document.offlineType === "summary" ? "Read offline summary" : document.offlineType === "pdf" ? "Open offline PDF" : "Open offline copy"}</a>` : ""}
        ${open ? `<a${offline ? "" : ' class="primary"'} href="${escape(path)}" target="_blank" rel="noopener${document.availability === "online" ? " noreferrer" : ""}">${icon("external")}${document.availability === "online" ? "Visit official source" : `Open ${escape(fileFormat)}`}</a>` : ""}
        ${download ? `<a href="${escape(download)}" download>${icon("download")}${escape(downloadLabel)}</a>` : ""}
        ${localOnly ? `<button type="button" data-alternatives="${escape(document.category)}">${icon("search")}Find online alternatives</button>` : ""}
        <button class="${saved ? "active" : ""}" type="button" data-detail-save="${escape(document.id)}" aria-pressed="${saved}">${icon("bookmark")}${saved ? "Saved" : "Save reference"}</button>
      </div>
      <div class="detail-note">${icon("info")}<span>${escape(note)}</span></div>
      ${outline ? `<div class="detail-files detail-outline"><h3>Contents</h3><ul>${outline}</ul></div>` : ""}
      ${files ? `<div class="detail-files"><h3>Included files</h3><ul>${files}</ul></div>` : ""}`;
  }

  function openDetail(id, updateHash = true) {
    const document = documentsById.get(id);
    if (!document) return;
    currentDetail = id;
    lastFocus = window.document.activeElement;
    detailFile(document);
    if (!detailDialog.open) detailDialog.showModal();
    if (updateHash) setHash(`doc=${id}`);
  }

  function closeDetail(clearHash = true) {
    if (detailDialog.open) detailDialog.close();
    currentDetail = null;
    if (clearHash && location.hash.startsWith("#doc=")) setHash("");
    if (lastFocus && lastFocus.isConnected) lastFocus.focus();
  }

  function toggleSaved(id, fromDetail = false) {
    const document = documentsById.get(id);
    if (!document) return;
    const wasSaved = state.saved.has(id);
    if (wasSaved) state.saved.delete(id);
    else state.saved.add(id);
    persistSaved();
    if (storageAvailable) notify(wasSaved ? "Reference removed from saved." : "Reference saved.");
    render();
    if (fromDetail && currentDetail === id) {
      detailFile(document);
      $("[data-detail-save]")?.focus();
    } else {
      $(`[data-save="${id}"]`)?.focus();
    }
  }

  function clearFilters() {
    resetFilters();
    if (state.view === "saved" && state.saved.size === 0) state.view = "library";
    render();
  }

  function applyQuick(quick) {
    resetFilters();
    state.view = "library";
    if (quick === "essentials") state.featured = true;
    if (quick === "water" || quick === "shelter") state.category = quick;
    if (quick === "online") state.availability = "online";
    if (quick === "first-aid") {
      state.category = "medical";
      state.query = "first aid";
      search.value = state.query;
    }
    render();
  }

  function handleHash() {
    const match = location.hash.match(/^#doc=([a-z0-9-]+)$/i);
    if (match && documentsById.has(match[1])) openDetail(match[1], false);
    else if (detailDialog.open) closeDetail(false);
  }

  $("#search-form").addEventListener("submit", (event) => {
    event.preventDefault();
    clearTimeout(searchTimer);
    state.query = search.value;
    visible = 12;
    render();
    if (window.matchMedia("(max-width: 680px)").matches) results.scrollIntoView({ behavior: "smooth", block: "start" });
  });

  search.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      state.query = search.value;
      state.featured = false;
      visible = 12;
      render();
    }, 90);
  });

  searchClear.addEventListener("click", () => {
    clearTimeout(searchTimer);
    search.value = "";
    state.query = "";
    visible = 12;
    render();
    search.focus();
  });

  format.addEventListener("change", () => {
    state.format = format.value;
    visible = 12;
    render();
  });

  section.addEventListener("change", () => {
    state.section = section.value;
    visible = 12;
    render();
  });

  series.addEventListener("change", () => {
    state.series = series.value;
    state.category = "all";
    state.section = "all";
    visible = 12;
    render();
  });

  availability.addEventListener("change", () => {
    state.availability = availability.value;
    visible = 12;
    render();
  });

  sort.addEventListener("change", () => {
    state.sort = sort.value;
    visible = 12;
    render();
  });

  $("#category-nav").addEventListener("click", (event) => {
    const button = event.target.closest("[data-category]");
    if (!button) return;
    state.view = "library";
    state.category = button.dataset.category;
    state.section = "all";
    state.series = "all";
    state.featured = false;
    visible = 12;
    setMenu(false);
    render();
  });

  $$("[data-view]").forEach((button) => button.addEventListener("click", () => {
    state.view = button.dataset.view;
    resetFilters();
    setMenu(false);
    render();
  }));

  $$("[data-quick]").forEach((button) => button.addEventListener("click", () => applyQuick(button.dataset.quick)));
  $("#clear-filters").addEventListener("click", clearFilters);
  $("#empty-action").addEventListener("click", clearFilters);
  $("#load-more").addEventListener("click", () => {
    visible += 24;
    render();
  });

  cards.addEventListener("click", (event) => {
    const save = event.target.closest("[data-save]");
    if (save) {
      toggleSaved(save.dataset.save);
      return;
    }
    const open = event.target.closest("[data-open]");
    const article = event.target.closest("[data-document]");
    if (open) openDetail(open.dataset.open);
    else if (article) openDetail(article.dataset.document);
  });

  $("#detail-body").addEventListener("click", (event) => {
    const save = event.target.closest("[data-detail-save]");
    if (save) toggleSaved(save.dataset.detailSave, true);
    const alternatives = event.target.closest("[data-alternatives]");
    if (alternatives) {
      resetFilters();
      state.view = "library";
      state.category = alternatives.dataset.alternatives;
      state.availability = "accessible";
      closeDetail();
      render();
    }
  });

  $$("[data-about]").forEach((button) => button.addEventListener("click", () => {
    setMenu(false);
    if (!aboutDialog.open) aboutDialog.showModal();
  }));

  $$("[data-close]").forEach((button) => button.addEventListener("click", () => {
    if (button.dataset.close === "detail-dialog") closeDetail();
    else aboutDialog.close();
  }));

  [detailDialog, aboutDialog].forEach((dialog) => {
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) {
        if (dialog === detailDialog) closeDetail();
        else dialog.close();
      }
    });
    dialog.addEventListener("cancel", (event) => {
      if (dialog === detailDialog) {
        event.preventDefault();
        closeDetail();
      }
    });
  });

  $("#brand-link").addEventListener("click", (event) => {
    event.preventDefault();
    state.view = "library";
    resetFilters();
    setHash("");
    setMenu(false);
    render();
    window.scrollTo({ top: 0, behavior: "smooth" });
  });

  $("#menu-toggle").addEventListener("click", () => setMenu(!$("#sidebar").classList.contains("open")));
  $("#sidebar-backdrop").addEventListener("click", () => setMenu(false));

  window.addEventListener("hashchange", handleHash);
  window.addEventListener("keydown", (event) => {
    const element = window.document.activeElement;
    const editable = element && (element.matches("input, textarea, select") || element.isContentEditable);
    if (event.key === "/" && !editable && !detailDialog.open && !aboutDialog.open) {
      event.preventDefault();
      search.focus();
    }
    if (event.key === "Escape" && $("#sidebar").classList.contains("open")) setMenu(false);
  });

  renderStats();
  renderArchives();
  render();
  handleHash();
})();
