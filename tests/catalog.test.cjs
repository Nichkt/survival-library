const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const root = path.resolve(__dirname, "..");

function load(name) {
  const context = { window: {} };
  vm.runInNewContext(fs.readFileSync(path.join(root, name), "utf8"), context);
  return context.window;
}

const data = load("data.js").SURVIVAL_DATA;
const index = load("search-index.js").SURVIVAL_INDEX;

test("catalog has unique documents, valid local paths, and correct archive notes", () => {
  assert.ok(data.documents.length > 400);
  assert.equal(data.stats.documents, data.documents.length);
  assert.equal(new Set(data.documents.map((item) => item.id)).size, data.documents.length);
  assert.ok(data.categories.length >= 6);
  assert.ok(data.stats.pages > 20000);
  assert.ok(data.stats.indexed > 400);
  assert.ok(data.archives.some((item) => item.id === "food-water-1" && item.status === "missing"));
  assert.ok(data.archives.some((item) => item.id === "medical-duplicate" && item.status === "duplicate"));
  assert.ok(data.archives.some((item) => item.id === "smuggling" && item.status === "omitted"));
  assert.ok(data.archives.some((item) => item.id === "online" && item.status === "online" && item.count === 15));
  assert.ok(data.series.includes("Emergency War Surgery"));
  assert.ok(data.series.includes("Pediatric Surgery and Medicine"));
  assert.ok(data.documents.some((item) => item.title === "Where There Is No Doctor" && item.subtitle === "A Village Health Care Handbook"));
  assert.ok(data.documents.some((item) => item.title === "A Book for Midwives" && item.subtitle));
  assert.ok(!data.documents.some((item) => /smuggling|weapons caching|urban guerilla|homemade traps/i.test(item.name)));
  for (const document of data.documents) {
    if (document.availability === "online") {
      assert.match(document.url, /^https:\/\//);
      continue;
    }
    assert.ok(fs.existsSync(path.join(root, document.path)), document.path);
    assert.ok(fs.existsSync(path.join(root, document.download)), document.download);
    if (document.format === "PDF") {
      const fd = fs.openSync(path.join(root, document.path), "r");
      const header = Buffer.alloc(4);
      fs.readSync(fd, header, 0, 4, 0);
      fs.closeSync(fd);
      assert.equal(header.toString(), "%PDF", document.path);
    }
    for (const file of document.files) assert.ok(fs.existsSync(path.join(root, file.path)), file.path);
  }
});

test("full-text index postings are valid and include useful survival terms", () => {
  assert.ok(index.water.length > 10);
  assert.ok(index.shelter.length > 10);
  assert.ok(index.medical.length > 10);
  for (const postings of Object.values(index)) {
    assert.ok(postings.every((position) => Number.isInteger(position) && position >= 0 && position < data.documents.length));
  }
});
