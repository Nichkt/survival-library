(function () {
  "use strict";

  const bridge = window.FieldnotesAndroid;
  if (!bridge) return;

  const pathPrefix = "/assets/";
  const assetPath = (url) => {
    if (url.origin !== location.origin || !url.pathname.startsWith(pathPrefix)) return "";
    return decodeURIComponent(url.pathname.slice(pathPrefix.length));
  };

  document.addEventListener("click", (event) => {
    const link = event.target.closest && event.target.closest("a[href]");
    if (!link || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const href = link.getAttribute("href");
    if (!href || href.startsWith("#")) return;
    const url = new URL(href, location.href);
    if (url.protocol !== "https:" && url.protocol !== "http:") return;
    if (url.origin !== location.origin) {
      event.preventDefault();
      bridge.openExternal(url.href);
      return;
    }
    const path = assetPath(url);
    if (path.toLowerCase().endsWith(".pdf")) {
      event.preventDefault();
      const match = url.hash.match(/^#page=(\d+)$/i);
      const heading = link.closest("#detail-body") && document.querySelector("#detail-title");
      const title = ((heading && heading.textContent) || link.textContent || "").trim().replace(/\s+/g, " ");
      bridge.openPdf(path, title, match ? Number(match[1]) : 1);
    } else if (link.target === "_blank") {
      event.preventDefault();
      location.assign(url.href);
    }
  }, true);

  window.FieldnotesHandleBack = () => {
    const dialog = document.querySelector("dialog[open]");
    if (dialog) {
      dialog.querySelector("[data-close]").click();
      return true;
    }
    const backdrop = document.querySelector("#sidebar-backdrop");
    if (backdrop && !backdrop.hidden) {
      backdrop.click();
      return true;
    }
    return false;
  };

  const data = window.SURVIVAL_DATA;
  if (!data || data.platform !== "android") return;

  const set = (selector, text) => {
    const element = document.querySelector(selector);
    if (element) element.textContent = text;
  };

  const customize = () => {
    set("#edition-label", "Offline ready");
    set("#privacy-title", "Offline by design.");
    set("#privacy-description", "No account or connection needed for bundled guides. Bookmarks stay on this device.");
    set("#hero-description", "Search bundled survival guides and PDFs. Save useful references and keep them available without internet.");
    set("#stat-pages", data.stats.hosted);
    set("#stat-pages-label", "bundled PDFs");
    set("#edition-note", "Field notes: Offline survival guides includes bundled PDFs and offline copies or independently written summaries of linked resources. No account, advertising, analytics, or internet connection is required for bundled material. External official links open in your browser and need internet.");
    set("#about-catalog-note", "The Android edition includes only references with bundled content. Government pages are copied when permitted; Red Cross and Hesperian entries have independent offline summaries, not copies of their websites or books. Local-only originals are not bundled.");
    const local = document.querySelector('#availability option[value="local"]');
    if (local) local.hidden = true;
    const accessible = document.querySelector('#availability option[value="accessible"]');
    if (accessible) accessible.textContent = "All bundled references";
    const online = document.querySelector('#availability option[value="online"]');
    if (online) online.textContent = "Linked resources";
    const body = document.querySelector(".about-body");
    if (body && !document.querySelector(".android-privacy")) {
      const paragraph = document.createElement("p");
      paragraph.className = "android-privacy";
      const link = document.createElement("a");
      link.href = "privacy.html";
      link.textContent = "Read the privacy policy";
      paragraph.append(link);
      body.append(paragraph);
    }
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", customize, { once: true });
  else customize();
})();
