import json
import runpy
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parent.parent
ANDROID = ROOT / "android"
MODULE = runpy.run_path(str(ANDROID / "sync_assets.py"))


def js(path, variable, payload):
    path.write_text("window." + variable + " = " + json.dumps(payload) + ";\n", encoding="utf-8")


class AndroidAssetsTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.public = self.base / "public"
        self.public.mkdir()
        (self.public / "resources").mkdir()
        (self.public / "documents").mkdir()
        for name in ("styles.css", "library.js", "app.js", "favicon.svg", "LICENSES.txt", "privacy.html"):
            (self.public / name).write_text(name, encoding="utf-8")
        (self.public / "index.html").write_bytes((ROOT / "public" / "index.html").read_bytes())
        (self.public / "resources" / "guide.html").write_text("<html>Offline guide</html>", encoding="utf-8")
        (self.public / "resources" / "extra.pdf").write_bytes(b"%PDF-extra")
        (self.public / "documents" / "allowed.pdf").write_bytes(b"%PDF-public")
        (self.public / "fieldnotes-offline.zip").write_bytes(b"not an Android asset")
        self.data = {
            "edition": "public",
            "stats": {"documents": 3, "pdfs": 2, "pages": 40, "indexed": 2, "online": 1, "accessible": 2, "tokens": 3, "hosted": 1, "offlineResources": 1},
            "categories": [{"id": "medical"}, {"id": "water"}, {"id": "empty"}],
            "archives": [{"name": "Medical", "status": "included", "count": 2}, {"name": "Official online references", "status": "online", "count": 1}],
            "series": ["Private series"],
            "issues": [],
            "documents": [
                {"id": "local", "availability": "local", "category": "empty", "archive": "Medical", "path": None},
                {"id": "public", "availability": "public", "category": "medical", "archive": "Medical", "path": "documents/allowed.pdf", "pages": 8, "text": True},
                {"id": "online", "availability": "online", "category": "water", "offline": "resources/guide.html", "offlineType": "snapshot"},
            ],
        }
        self.index = {"private": [0], "shared": [0, 1, 2], "water": [2]}
        js(self.public / "data.js", "SURVIVAL_DATA", self.data)
        js(self.public / "search-index.js", "SURVIVAL_INDEX", self.index)

    def tearDown(self):
        self.temporary.cleanup()

    def test_sync_bundles_only_accessible_references_and_remaps_index(self):
        output = self.base / "assets"
        stats = MODULE["sync"](self.public, output)
        data = MODULE["read_js"](output / "data.js", "SURVIVAL_DATA")
        index = MODULE["read_js"](output / "search-index.js", "SURVIVAL_INDEX")
        self.assertEqual(data["edition"], "offline")
        self.assertEqual(data["platform"], "android")
        self.assertEqual([document["id"] for document in data["documents"]], ["public", "online"])
        self.assertEqual(index, {"shared": [0, 1], "water": [1]})
        self.assertEqual(stats["documents"], 2)
        self.assertEqual(stats["hosted"], 1)
        self.assertEqual(stats["offlineResources"], 1)
        self.assertEqual(stats["pages"], 8)
        self.assertEqual(data["categories"], [{"id": "medical"}, {"id": "water"}])
        self.assertEqual(data["archives"][0]["count"], 1)
        self.assertEqual(data["series"], [])
        self.assertEqual((output / "documents" / "allowed.pdf").read_bytes(), b"%PDF-public")
        self.assertEqual((output / "resources" / "extra.pdf").read_bytes(), b"%PDF-extra")
        self.assertTrue((output / "resources" / "guide.html").is_file())
        self.assertTrue((output / "android.js").is_file())
        self.assertTrue((output / "android.css").is_file())
        self.assertTrue((output / "privacy.html").is_file())
        self.assertFalse((output / "fieldnotes-offline.zip").exists())
        self.assertIn("Field notes: Offline survival guides", (output / "index.html").read_text(encoding="utf-8"))

    def test_online_reference_requires_bundled_copy(self):
        self.data["documents"][2].pop("offline")
        with self.assertRaisesRegex(ValueError, "no offline copy"):
            MODULE["android_catalog"](self.data, self.index)

    def test_rejects_unsafe_asset_paths(self):
        for path in ("../private.pdf", "/private.pdf", "documents/../private.pdf", "C:\\private.pdf", "documents//private.pdf", ""):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    MODULE["safe_path"](path)
        self.assertEqual(MODULE["safe_path"]("documents/allowed.pdf"), Path("documents") / "allowed.pdf")

    def test_manifest_uses_exact_name_and_no_network_permission(self):
        manifest = ElementTree.parse(ANDROID / "app" / "src" / "main" / "AndroidManifest.xml")
        self.assertFalse(any(permission.attrib.get("{http://schemas.android.com/apk/res/android}name") == "android.permission.INTERNET" for permission in manifest.findall("uses-permission")))
        strings = ElementTree.parse(ANDROID / "app" / "src" / "main" / "res" / "values" / "strings.xml")
        self.assertEqual(strings.find("string[@name='app_name']").text, "Field notes: Offline survival guides")


if __name__ == "__main__":
    unittest.main()
