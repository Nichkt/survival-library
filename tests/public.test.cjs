const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const root = path.resolve(__dirname, "..");
const publicRoot = path.join(root, "public");

function load(name, variable) {
  const context = { window: {} };
  vm.runInNewContext(fs.readFileSync(path.join(publicRoot, name), "utf8"), context);
  return context.window[variable];
}

const data = load("data.js", "SURVIVAL_DATA");
const index = load("search-index.js", "SURVIVAL_INDEX");

test("public edition keeps metadata but never publishes copyrighted local originals", () => {
  assert.equal(data.edition, "public");
  assert.equal(data.stats.hosted, 22);
  assert.equal(data.stats.online, 15);
  assert.equal(data.stats.accessible, 37);
  assert.equal(data.stats.offlineResources, 15);
  assert.ok(data.documents.some((item) => item.availability === "local" && item.subtitle));
  for (const document of data.documents) {
    if (document.availability === "local") {
      assert.equal(document.path, null);
      assert.equal(document.download, null);
      assert.equal(document.files.length, 0);
    } else if (document.availability === "public") {
      assert.ok(document.license);
      assert.ok(["government", "permission", "license", "public-domain"].includes(document.rightsKind));
      assert.ok(fs.existsSync(path.join(publicRoot, document.path)));
    } else {
      assert.equal(document.availability, "online");
      assert.match(document.url, /^https:\/\//);
      assert.ok(document.offline);
      assert.ok(["snapshot", "summary", "pdf"].includes(document.offlineType));
      assert.ok(fs.existsSync(path.join(publicRoot, document.offline)));
      assert.doesNotMatch(document.url, /store\.hesperian|\/products\/|\/shop\/|checkout/i);
    }
  }
  assert.ok(!fs.readFileSync(path.join(publicRoot, "data.js"), "utf8").includes("nichkt@gmail.com"));
});

test("public static files and search index are present and current", () => {
  for (const name of ["index.html", "styles.css", "library.js", "app.js", "favicon.svg"]) {
    assert.equal(fs.readFileSync(path.join(publicRoot, name), "utf8"), fs.readFileSync(path.join(root, name), "utf8"));
  }
  assert.ok(index.water.length > 10);
  assert.ok(index.medical.length > 5);
  assert.ok(index.shelter.length > 5);
  assert.ok(fs.existsSync(path.join(publicRoot, ".nojekyll")));
  assert.ok(fs.existsSync(path.join(publicRoot, "fieldnotes-offline.zip")));
  assert.match(fs.readFileSync(path.join(publicRoot, "index.html"), "utf8"), /id="offline-download-link" href="fieldnotes-offline\.zip" download=/);
  assert.match(fs.readFileSync(path.join(publicRoot, "resources", "cdc-water.html"), "utf8"), /rolling boil/);
  assert.match(fs.readFileSync(path.join(publicRoot, "resources", "redcross-first-aid.html"), "utf8"), /independently written overview/);
  assert.match(fs.readFileSync(path.join(publicRoot, "resources", "hesperian-doctor.html"), "utf8"), /not a purchase page/);
});
