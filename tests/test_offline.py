import json
import posixpath
import unittest
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from build_public import archive_content


ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "public"


def data_from(text):
    return json.loads(text.split(" = ", 1)[1].rstrip(";\n"))


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.external_assets = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])
        if tag in {"img", "script", "iframe", "object", "embed", "link"} and (attrs.get("src") or attrs.get("href")):
            self.external_assets.append(tag)


class OfflineArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = data_from((PUBLIC / "data.js").read_text(encoding="utf-8"))
        cls.archive = zipfile.ZipFile(PUBLIC / "fieldnotes-offline.zip")
        cls.names = set(cls.archive.namelist())

    @classmethod
    def tearDownClass(cls):
        cls.archive.close()

    def test_archive_contains_site_and_every_public_pdf(self):
        for name in ("index.html", "styles.css", "library.js", "app.js", "favicon.svg", "data.js",
                     "search-index.js", "LICENSES.txt", "README-OFFLINE.txt", "serve.py", "Start Survival Library.cmd"):
            self.assertIn(name, self.names)
        for document in self.data["documents"]:
            if document.get("availability") == "public":
                self.assertIn(document["path"], self.names)
                self.assertEqual(self.archive.read(document["path"]), (PUBLIC / document["path"]).read_bytes())
            if document.get("availability") == "online":
                self.assertIn(document["offline"], self.names)
        for name in ("ready-kit-checklist.pdf", "ready-family-plan.pdf", "ready-general.pdf"):
            self.assertIn(f"resources/{name}", self.names)
        self.assertNotIn("fieldnotes-offline.zip", self.names)
        self.assertLess((PUBLIC / "fieldnotes-offline.zip").stat().st_size, 100 * 1024 * 1024)
        self.assertIsNone(self.archive.testzip())

    def test_archive_does_not_include_restricted_originals(self):
        allowed = {document["path"] for document in self.data["documents"] if document.get("availability") == "public"}
        for name in self.names:
            if name.startswith("documents/"):
                self.assertIn(name, allowed)
        offline = data_from(self.archive.read("data.js").decode("utf-8"))
        self.assertEqual(offline["edition"], "offline")
        self.assertEqual(len(offline["documents"]), len(self.data["documents"]))
        for document in offline["documents"]:
            if document.get("availability") == "local":
                self.assertIsNone(document["path"])
                self.assertIsNone(document["download"])
                self.assertEqual(document["files"], [])
        self.assertEqual(self.archive.read("search-index.js"),
                         archive_content("search-index.js", (PUBLIC / "search-index.js").read_bytes()))

    def test_all_offline_pages_work_without_external_assets(self):
        for document in self.data["documents"]:
            if document.get("availability") != "online" or document["offlineType"] == "pdf":
                continue
            name = document["offline"]
            parser = Links()
            parser.feed(self.archive.read(name).decode("utf-8"))
            self.assertEqual(parser.external_assets, [], name)
            for link in parser.links:
                parts = urlsplit(link)
                if parts.scheme or parts.netloc or not parts.path:
                    continue
                target = posixpath.normpath(posixpath.join(posixpath.dirname(name), parts.path))
                self.assertIn(target, self.names, f"{name}: {link}")
        cdc = self.archive.read("resources/cdc-water.html").decode("utf-8")
        self.assertIn("rolling boil", cdc)
        self.assertIn("6,500", cdc)
        self.assertIn("does not imply endorsement by CDC", cdc)
        redcross = self.archive.read("resources/redcross-first-aid.html").decode("utf-8")
        self.assertIn("independently written overview", redcross)
        self.assertNotIn("store.hesperian.org", self.archive.read("data.js").decode("utf-8"))

    def test_archive_is_deterministic(self):
        self.assertEqual(self.archive.namelist(), sorted(self.names))
        for info in self.archive.infolist():
            self.assertEqual(info.date_time, (1980, 1, 1, 0, 0, 0))
            self.assertEqual(info.create_system, 3)
            self.assertEqual(info.compress_type, zipfile.ZIP_STORED)
            self.assertEqual(info.compress_size, info.file_size)
            self.assertEqual(info.external_attr, 0o100644 << 16)

    def test_archive_normalizes_text_but_preserves_binaries(self):
        for name in ("index.html", "styles.css", "library.js", "app.js", "favicon.svg", "search-index.js",
                     "LICENSES.txt", "README-OFFLINE.txt", "serve.py", "Start Survival Library.cmd"):
            source = (ROOT if name in {"serve.py", "Start Survival Library.cmd"} else PUBLIC) / name
            self.assertEqual(self.archive.read(name), archive_content(name, source.read_bytes()), name)
        for name in ("index.html", "styles.css", "library.js", "app.js", "favicon.svg", "search-index.js",
                     "LICENSES.txt", "README-OFFLINE.txt", "serve.py"):
            self.assertEqual(archive_content(name, b"a\r\nb\n"), b"a\nb\n", name)
        self.assertEqual(archive_content("Start Survival Library.cmd", b"a\r\nb\n"), b"a\r\nb\r\n")
        self.assertEqual(archive_content("documents/example.pdf", b"a\r\nb\n"), b"a\r\nb\n")
        for name in self.names:
            if name.startswith("resources/") and name.endswith(".html"):
                self.assertEqual(self.archive.read(name), archive_content(name, (PUBLIC / name).read_bytes()), name)


if __name__ == "__main__":
    unittest.main()
