"""Generate a public-safe GitHub Pages edition from the local catalog."""

import json
import shutil
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "public"
STATIC = ["index.html", "styles.css", "library.js", "app.js", "favicon.svg"]
PUBLIC_PDFS = {
    "Continuity.pdf": "U.S. Army Corps of Engineers; approved for public release, distribution unlimited.",
    "ETL 1110-3-498 CBR_Shelters.pdf": "U.S. Army Corps of Engineers; approved for public release, distribution unlimited.",
    "FM 3-25-26_MapReading_Navigation.pdf": "U.S. Department of the Army; approved for public release, distribution unlimited.",
    "FM4-25.11.pdf": "U.S. Department of the Army, Navy, and Air Force; approved for public release, distribution unlimited.",
}


def read_js(name, variable):
    text = (ROOT / name).read_text(encoding="utf-8")
    prefix = f"window.{variable} = "
    if not text.startswith(prefix):
        raise ValueError(f"{name} does not contain {variable}")
    return json.loads(text[len(prefix):].rstrip(";\n"))


def write_js(name, variable, payload):
    (PUBLIC / name).write_text(
        f"window.{variable} = " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n",
        encoding="utf-8",
    )


def metadata_tokens(document):
    import re
    text = " ".join([
        document.get("title", ""), document.get("subtitle") or "", document.get("series") or "",
        document.get("section") or "", document.get("archive") or "", document.get("description") or "",
        document.get("publisher") or "", document.get("name") or "",
        " ".join(document.get("keywords") or []),
    ])
    return {match.group().lower() for match in re.finditer(r"[a-z0-9]{3,24}", text.casefold(), re.ASCII)
            if not match.group().isdigit()}


def build():
    data = read_js("data.js", "SURVIVAL_DATA")
    original_index = read_js("search-index.js", "SURVIVAL_INDEX")
    PUBLIC.mkdir(parents=True, exist_ok=True)
    for name in STATIC:
        shutil.copy2(ROOT / name, PUBLIC / name)

    public_documents = []
    hosted_positions = set()
    for position, document in enumerate(data["documents"]):
        public = dict(document)
        if document.get("availability") == "online":
            public_documents.append(public)
            continue
        if document.get("name") in PUBLIC_PDFS:
            source = ROOT / document["path"]
            if not source.exists():
                raise FileNotFoundError(source)
            target = PUBLIC / document["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            public["availability"] = "public"
            public["license"] = PUBLIC_PDFS[document["name"]]
            public["featured"] = 12 + len(hosted_positions)
            hosted_positions.add(position)
        else:
            public["availability"] = "local"
            public["path"] = None
            public["download"] = None
            public["files"] = []
            public["featured"] = 100 + public["featured"] if public.get("featured") else 0
        public["sources"] = []
        public_documents.append(public)

    if len(hosted_positions) != len(PUBLIC_PDFS):
        missing = PUBLIC_PDFS.keys() - {data["documents"][position]["name"] for position in hosted_positions}
        raise ValueError(f"Public-domain PDFs are missing from the local catalog: {', '.join(sorted(missing))}")

    index = defaultdict(list)
    for position, document in enumerate(public_documents):
        for token in metadata_tokens(document):
            index[token].append(position)
    for token, positions in original_index.items():
        for position in positions:
            if position in hosted_positions and position not in index[token]:
                index[token].append(position)

    stats = dict(data["stats"])
    stats["hosted"] = len(hosted_positions)
    stats["online"] = sum(document.get("availability") == "online" for document in public_documents)
    stats["accessible"] = stats["hosted"] + stats["online"]
    stats["tokens"] = len(index)
    public_data = {
        **data,
        "edition": "public",
        "documents": public_documents,
        "stats": stats,
        "issues": [],
    }
    write_js("data.js", "SURVIVAL_DATA", public_data)
    write_js("search-index.js", "SURVIVAL_INDEX", dict(sorted(index.items())))
    (PUBLIC / ".nojekyll").touch()
    return stats


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
