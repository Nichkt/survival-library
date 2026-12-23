const test = require("node:test");
const assert = require("node:assert/strict");
const library = require("../library.js");

const documents = [
  { id: "water", title: "Water Purification", section: "Storage", archive: "Food", description: "Treatment", name: "water.pdf", format: "PDF", category: "water", pages: 8, size: 2000, featured: 1, keywords: ["safe water"] },
  { id: "medical", title: "First Aid", section: "Emergency", archive: "Medical", description: "Basic care", name: "first.pdf", format: "PDF", category: "medical", pages: 3, size: 800, featured: 0, keywords: ["trauma"] },
  { id: "food", title: "Bread Recipes", section: "Cooking", archive: "Food", description: "Bread", name: "bread.zip", format: "TXT", category: "food", pages: null, size: 100, featured: 0, keywords: [], download: "documents/bread.zip" },
  { id: "shelter", title: "Making Camp", section: "Shelter", archive: "Construction", description: "Outdoor shelter", name: "camp.pdf", format: "PDF", category: "shelter", pages: 20, size: 3000, featured: 2, keywords: [] },
];

const index = { filtration: [0], treatment: [0], trauma: [1], emergency: [1], bread: [2], camp: [3] };

function search(state = {}) {
  return library.filterDocuments(documents, index, { sort: "recommended", ...state }, new Map());
}

test("searches titles, full-text tokens and their prefixes", () => {
  assert.deepEqual(search({ query: "purif" }).map((item) => item.id), ["water"]);
  assert.deepEqual(search({ query: "filtration" }).map((item) => item.id), ["water"]);
  assert.deepEqual(search({ query: "trauma" }).map((item) => item.id), ["medical"]);
  assert.deepEqual(search({ query: "first aid" }).map((item) => item.id), ["medical"]);
  assert.deepEqual(search({ query: "missing" }), []);
});

test("combines topic, format, saved state and search filters", () => {
  assert.deepEqual(search({ category: "water", format: "pdf", query: "water" }).map((item) => item.id), ["water"]);
  assert.deepEqual(search({ category: "medical", format: "text" }), []);
  assert.deepEqual(search({ view: "saved", saved: new Set(["medical"]) }).map((item) => item.id), ["medical"]);
  assert.deepEqual(search({ featured: true }).map((item) => item.id), ["water", "shelter"]);
  assert.deepEqual(search({ format: "archive" }).map((item) => item.id), ["food"]);
});

test("sorts by recommendation, title, shortest pages and file size", () => {
  assert.deepEqual(search().map((item) => item.id), ["water", "shelter", "food", "medical"]);
  assert.deepEqual(search({ sort: "title" }).map((item) => item.id), ["food", "medical", "shelter", "water"]);
  assert.deepEqual(search({ sort: "pages" }).map((item) => item.id), ["medical", "water", "shelter", "food"]);
  assert.deepEqual(search({ sort: "size" }).map((item) => item.id), ["food", "medical", "water", "shelter"]);
});

test("ranks title matches ahead of a full-text-only match", () => {
  const indexWithBread = { bread: [0, 2] };
  const results = library.filterDocuments(documents, indexWithBread, { query: "bread", sort: "recommended" }, new Map());
  assert.deepEqual(results.map((item) => item.id), ["food", "water"]);
});

test("formats values and safely escapes source names and paths", () => {
  assert.equal(library.humanSize(0), "0 B");
  assert.equal(library.humanSize(1536), "2 KB");
  assert.equal(library.humanSize(1572864), "1.5 MB");
  assert.equal(library.escapeHTML(`<a title="x">&'</a>`), "&lt;a title=&quot;x&quot;&gt;&amp;&#39;&lt;/a&gt;");
  assert.equal(library.documentPath("documents/a#b?.pdf"), "documents/a%23b%3F.pdf");
  assert.equal(library.viewable("PDF"), true);
  assert.equal(library.viewable("RAR"), false);
  assert.deepEqual(library.categoryCounts(documents), { water: 1, medical: 1, food: 1, shelter: 1 });
});

test("filters collections, sections and source availability", () => {
  const grouped = [
    { ...documents[0], id: "chapter-2", title: "Chapter 2", section: "First Aid", series: "Field Series", chapter: 2, availability: "local" },
    { ...documents[1], id: "chapter-1", title: "Chapter 1", section: "First Aid", series: "Field Series", chapter: 1, availability: "local" },
    { ...documents[2], id: "online", title: "Official Guide", section: "Online reference", series: null, availability: "online", format: "WEB" },
  ];
  assert.deepEqual(library.filterDocuments(grouped, {}, { series: "Field Series", sort: "recommended" }, new Map()).map((item) => item.id), ["chapter-1", "chapter-2"]);
  assert.deepEqual(library.filterDocuments(grouped, {}, { section: "First Aid" }, new Map()).map((item) => item.id), ["chapter-2", "chapter-1"]);
  assert.deepEqual(library.filterDocuments(grouped, {}, { availability: "online", edition: "public" }, new Map()).map((item) => item.id), ["online"]);
  assert.equal(library.availabilityMatches(grouped[0], "accessible", "public"), false);
  assert.equal(library.availabilityMatches(grouped[2], "accessible", "public"), true);
  assert.equal(library.viewable("WEB"), true);
});

test("finds bundled offline copies and resolves their paths in each edition", () => {
  const snapshot = { ...documents[0], id: "snapshot", availability: "online", offline: "resources/cdc-water.html" };
  const hosted = { ...documents[1], id: "hosted", availability: "public" };
  const local = { ...documents[2], id: "local", availability: "local" };
  assert.equal(library.availabilityMatches(snapshot, "offline", "public"), true);
  assert.equal(library.availabilityMatches(hosted, "offline", "offline"), true);
  assert.equal(library.availabilityMatches(local, "offline", "public"), false);
  assert.equal(library.availabilityMatches(local, "offline", "local"), true);
  assert.equal(library.offlinePath(snapshot, "public"), "resources/cdc-water.html");
  assert.equal(library.offlinePath(snapshot, "offline"), "resources/cdc-water.html");
  assert.equal(library.offlinePath(snapshot, "local"), "public/resources/cdc-water.html");
  assert.equal(library.offlinePath(local, "local"), "");
});
