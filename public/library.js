(function (root) {
  "use strict";

  const formatGroups = {
    PDF: "pdf",
    TXT: "text",
    DOC: "text",
    DOCX: "text",
    RTF: "text",
    ZIP: "archive",
    RAR: "archive",
    JPG: "image",
    JPEG: "image",
    GIF: "image",
    PNG: "image",
    WEBP: "image",
    HTML: "archive",
    WEB: "web",
  };

  function normalize(value) {
    return String(value || "")
      .normalize("NFKD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, " ")
      .trim();
  }

  function queryTerms(query) {
    return [...new Set(normalize(query).split(" ").filter(Boolean))];
  }

  function metadata(document) {
    return normalize([
      document.title,
      document.subtitle,
      document.series,
      document.section,
      document.archive,
      document.description,
      document.name,
      document.publisher,
      ...(document.keywords || []),
      ...(document.sections || []),
      ...(document.files || []).map((file) => file.name),
    ].join(" "));
  }

  function postings(term, index, cache) {
    if (cache && cache.has(term)) return cache.get(term);
    const found = new Set(index[term] || []);
    if (term.length >= 3) {
      for (const token of Object.keys(index)) {
        if (token.startsWith(term)) {
          for (const position of index[token]) found.add(position);
        }
      }
    }
    const result = [...found];
    if (cache) cache.set(term, result);
    return result;
  }

  function formatMatches(document, format) {
    if (!format || format === "all") return true;
    if (formatGroups[document.format] === format) return true;
    return format === "archive" && /\.(zip|rar)$/i.test(document.download || "");
  }

  function availabilityMatches(document, availability, edition) {
    if (!availability || availability === "all") return true;
    if (availability === "accessible") {
      return ["online", "public"].includes(document.availability);
    }
    if (availability === "offline") {
      return Boolean(document.offline) || document.availability === "public" ||
        edition === "local" && document.availability === "local";
    }
    return document.availability === availability;
  }

  function filterDocuments(documents, index, state, cache) {
    const terms = queryTerms(state.query);
    const saved = state.saved instanceof Set ? state.saved : new Set(state.saved || []);
    const matches = terms.map((term) => new Set(postings(term, index, cache)));
    const byPosition = new Map(documents.map((document, position) => [document.id, position]));
    const collator = new Intl.Collator("en", { numeric: true, sensitivity: "base" });

    const filtered = documents.filter((document) => {
      if (state.category && state.category !== "all" && document.category !== state.category) return false;
      if (!formatMatches(document, state.format)) return false;
      if (state.section && state.section !== "all" && document.section !== state.section) return false;
      if (state.series && state.series !== "all" && document.series !== state.series) return false;
      if (!availabilityMatches(document, state.availability, state.edition)) return false;
      if (state.view === "saved" && !saved.has(document.id)) return false;
      if (state.featured && !document.featured) return false;
      if (!terms.length) return true;

      const haystack = metadata(document);
      const position = byPosition.get(document.id);
      return terms.every((term, termPosition) => {
        if (term.length < 2) return haystack.split(" ").some((word) => word === term);
        return haystack.includes(term) || matches[termPosition].has(position);
      });
    });

    filtered.sort((a, b) => {
      if (state.sort === "title") return collator.compare(a.title, b.title);
      if (state.sort === "pages") {
        const left = a.pages == null ? Infinity : a.pages;
        const right = b.pages == null ? Infinity : b.pages;
        return left - right || collator.compare(a.title, b.title);
      }
      if (state.sort === "size") return a.size - b.size || collator.compare(a.title, b.title);
      if (state.series && state.series !== "all") {
        const left = a.chapter == null ? Infinity : a.chapter;
        const right = b.chapter == null ? Infinity : b.chapter;
        return left - right || collator.compare(a.title, b.title);
      }
      if (terms.length) {
        const score = (document) => terms.reduce((total, term) => {
          const title = normalize(document.title);
          const keywords = normalize((document.keywords || []).join(" "));
          const section = normalize(document.section);
          if (title.includes(term)) return total + 8;
          if (keywords.includes(term)) return total + 4;
          if (section.includes(term)) return total + 2;
          return total;
        }, 0);
        const difference = score(b) - score(a);
        if (difference) return difference;
      }
      const aFeature = a.featured || Infinity;
      const bFeature = b.featured || Infinity;
      return (aFeature - bFeature) || collator.compare(a.title, b.title);
    });

    return filtered;
  }

  function categoryCounts(documents) {
    return documents.reduce((counts, document) => {
      counts[document.category] = (counts[document.category] || 0) + 1;
      return counts;
    }, {});
  }

  function formatLabel(format) {
    if (formatGroups[format] === "text") return "Text";
    if (formatGroups[format] === "archive") return "Archive";
    if (formatGroups[format] === "image") return "Image";
    if (formatGroups[format] === "web") return "Website";
    return format || "File";
  }

  function humanSize(bytes) {
    if (!Number.isFinite(bytes) || bytes < 0) return "Size unavailable";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  function formatCount(count) {
    return new Intl.NumberFormat("en-US").format(count);
  }

  function escapeHTML(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function viewable(format) {
    return ["PDF", "TXT", "JPG", "JPEG", "GIF", "PNG", "WEBP", "WEB"].includes(format);
  }

  function documentPath(path) {
    return encodeURI(path || "").replace(/#/g, "%23").replace(/\?/g, "%3F");
  }

  function offlinePath(document, edition) {
    if (!document.offline) return "";
    return documentPath(edition === "local" ? `public/${document.offline}` : document.offline);
  }

  const api = {
    normalize,
    queryTerms,
    postings,
    formatMatches,
    availabilityMatches,
    filterDocuments,
    categoryCounts,
    formatLabel,
    humanSize,
    formatCount,
    escapeHTML,
    viewable,
    documentPath,
    offlinePath,
  };

  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.SurvivalLibrary = api;
})(typeof globalThis !== "undefined" ? globalThis : window);
