"""Generate only the Android edition's bundled, redistributable assets."""

import argparse
import json
import shutil
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "public"
ANDROID = ROOT / "android"
DEFAULT_OUTPUT = ANDROID / "app" / "src" / "main" / "assets"
STATIC = ("styles.css", "library.js", "app.js", "favicon.svg", "LICENSES.txt", "privacy.html")


def read_js(path, variable):
    text = path.read_text(encoding="utf-8")
    prefix = f"window.{variable} = "
    if not text.startswith(prefix):
        raise ValueError(f"{path} does not contain {variable}")
    return json.loads(text[len(prefix):].rstrip(";\n"))


def serialize_js(variable, data):
    return "window." + variable + " = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n"


def safe_path(path):
    if not isinstance(path, str) or not path or path.startswith("/"):
        raise ValueError(f"Invalid bundled path: {path!r}")
    parts = path.split("/")
    if any(part in {"", ".", ".."} for part in parts) or "\\" in path or ":" in path:
        raise ValueError(f"Invalid bundled path: {path!r}")
    return Path(*parts)


def android_catalog(data, index):
    positions = {}
    documents = []
    for position, document in enumerate(data["documents"]):
        if document.get("availability") not in {"public", "online"}:
            continue
        if document["availability"] == "online" and not document.get("offline"):
            raise ValueError(f"Linked resource has no offline copy: {document['id']}")
        positions[position] = len(documents)
        documents.append(document)

    remapped = {}
    for token, postings in index.items():
        mapped = sorted({positions[position] for position in postings if position in positions})
        if mapped:
            remapped[token] = mapped

    categories = {document["category"] for document in documents}
    archives = []
    for archive in data.get("archives", []):
        if archive.get("status") == "online":
            archives.append({**archive, "count": sum(document["availability"] == "online" for document in documents)})
        elif archive.get("status") == "included":
            count = sum(document.get("archive") == archive["name"] and document["availability"] == "public" for document in documents)
            if count:
                archives.append({**archive, "count": count})

    hosted = [document for document in documents if document["availability"] == "public"]
    stats = {
        **data["stats"],
        "documents": len(documents),
        "pdfs": len(hosted),
        "pages": sum(document.get("pages") or 0 for document in hosted),
        "indexed": sum(bool(document.get("text")) for document in hosted),
        "online": sum(document["availability"] == "online" for document in documents),
        "accessible": len(documents),
        "hosted": len(hosted),
        "offlineResources": sum(bool(document.get("offline")) for document in documents),
        "tokens": len(remapped),
    }
    return {
        **data,
        "edition": "offline",
        "platform": "android",
        "documents": documents,
        "stats": stats,
        "categories": [category for category in data["categories"] if category["id"] in categories],
        "archives": archives,
        "series": sorted({document["series"] for document in documents if document.get("series")}),
        "issues": [],
    }, dict(sorted(remapped.items()))


def android_html(html):
    substitutions = (
        ("<title>Fieldnotes | Survival Library</title>", "<title>Field notes: Offline survival guides</title>"),
        ('aria-label="Fieldnotes home"', 'aria-label="Field notes: Offline survival guides home"'),
        ("<strong>fieldnotes<span>.</span></strong><small>SURVIVAL REFERENCE LIBRARY</small>",
         "<strong>field notes<span>.</span></strong><small>OFFLINE SURVIVAL GUIDES</small>"),
        ('<link rel="stylesheet" href="styles.css?v=2">', '<link rel="stylesheet" href="styles.css?v=2">\n  <link rel="stylesheet" href="android.css">'),
        ('<script src="app.js?v=3" defer></script>', '<script src="app.js?v=3" defer></script>\n  <script src="android.js" defer></script>'),
    )
    for original, replacement in substitutions:
        if original not in html:
            raise ValueError(f"Android HTML marker is missing: {original}")
        html = html.replace(original, replacement)
    return html


def copy(source, target):
    if not source.is_file():
        raise FileNotFoundError(source)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def sync(public=PUBLIC, output=DEFAULT_OUTPUT):
    output = Path(output)
    if output.is_symlink():
        raise ValueError(f"Refusing to replace a symlink: {output}")
    if output.exists() and not output.is_dir():
        raise ValueError(f"The generated assets path is not a directory: {output}")
    data = read_js(public / "data.js", "SURVIVAL_DATA")
    index = read_js(public / "search-index.js", "SURVIVAL_INDEX")
    data, index = android_catalog(data, index)
    if not data["documents"] or not data["stats"]["hosted"] or not data["stats"]["offlineResources"]:
        raise ValueError("The Android edition requires bundled PDFs and linked resources.")

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".fieldnotes-assets-", dir=output.parent) as temporary:
        staging = Path(temporary) / "assets"
        staging.mkdir()
        for name in STATIC:
            copy(public / name, staging / name)
        (staging / "index.html").write_text(android_html((public / "index.html").read_text(encoding="utf-8")), encoding="utf-8")
        (staging / "data.js").write_text(serialize_js("SURVIVAL_DATA", data), encoding="utf-8")
        (staging / "search-index.js").write_text(serialize_js("SURVIVAL_INDEX", index), encoding="utf-8")
        for name in ("android.css", "android.js"):
            copy(ANDROID / "web" / name, staging / name)
        for path in sorted((public / "resources").rglob("*")):
            if path.is_file():
                copy(path, staging / path.relative_to(public))
        for document in data["documents"]:
            if document["availability"] == "public":
                path = safe_path(document["path"])
                copy(public / path, staging / path)
            elif document["availability"] == "online":
                path = safe_path(document["offline"])
                if not (staging / path).is_file():
                    raise FileNotFoundError(staging / path)
        if output.exists():
            shutil.rmtree(output)
        staging.replace(output)
    return data["stats"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Override the generated assets directory.")
    parser.add_argument("--public", type=Path, default=PUBLIC, help="Override the public edition directory.")
    args = parser.parse_args()
    print(json.dumps(sync(args.public, args.output), indent=2))
