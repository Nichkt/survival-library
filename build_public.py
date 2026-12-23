"""Generate a public-safe GitHub Pages edition and its offline ZIP."""

import argparse
import json
import shutil
import zipfile
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path


ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "public"
STATIC = ["index.html", "styles.css", "library.js", "app.js", "favicon.svg"]
LAUNCHERS = ["serve.py", "Start Survival Library.cmd"]
PACKAGE = "fieldnotes-offline.zip"
PUBLIC_PDFS = {
    "Continuity.pdf": {"license": "U.S. Army Corps of Engineers; approved for public release, distribution unlimited.", "kind": "government"},
    "ETL 1110-3-498 CBR_Shelters.pdf": {"license": "U.S. Army Corps of Engineers; approved for public release, distribution unlimited.", "kind": "government"},
    "FM 3-25-26_MapReading_Navigation.pdf": {"license": "U.S. Department of the Army; approved for public release, distribution unlimited.", "kind": "government"},
    "FM4-25.11.pdf": {"license": "U.S. Department of the Army, Navy, and Air Force; approved for public release, distribution unlimited.", "kind": "government"},
    "first-aid-for-soldiers.pdf": {"license": "U.S. Department of the Army; approved for public release, distribution unlimited.", "kind": "government"},
    "f_web.pdf": {"license": "U.S. Federal Emergency Management Agency; official public federal publication available for free distribution.", "kind": "government", "target": "resources/fema-food-water.pdf", "licenseUrl": "https://www.fema.gov/pdf/library/f%26web.pdf"},
    "naturobs.pdf": {"license": "Rick Curtis, Outdoor Action Program, Princeton University; free nonprofit educational distribution with attribution; commercial use prohibited.", "kind": "permission", "attribution": "Rick Curtis, Outdoor Action Program, Princeton University."},
    "General_-_Pandemic_Flu_Citizens_Guide.pdf": {"license": "Creative Commons Attribution-ShareAlike 3.0 United States; unchanged copy.", "kind": "license", "attribution": "Sarah Booth and Kelsey Hills-Evans; Mid-Peninsula Citizen's Preparedness Committee.", "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0/us/"},
    "Geyelins_Poultry_Breeding.pdf": {"license": "No known U.S. copyright restrictions on the text; original publication 1867 (public domain).", "kind": "public-domain", "attribution": "George Kennedy Geyelin; Cornell University Library / Internet Archive digitization.", "licenseUrl": "https://archive.org/details/cu31924090115142"},
    "Poultry_Appliances_and_Handicraft.pdf": {"license": "No known U.S. copyright restrictions on the text; original publication 1902 (public domain).", "kind": "public-domain", "attribution": "George B. Fiske; Cornell University Library / Internet Archive digitization.", "licenseUrl": "https://archive.org/details/cu31924003144072"},
    "Canning_Preserving_and_Jelly_Making.pdf": {"license": "No known U.S. copyright restrictions on the text; original publication 1915 (public domain).", "kind": "public-domain", "attribution": "Janet McKenzie Hill; Cornell University Library / Internet Archive digitization.", "licenseUrl": "https://archive.org/details/cu31924001742059"},
    "Preserving_vegetables_by_salting__drying__and_storing.pdf": {"license": "U.S. Food Administration, 1918; public-domain federal work; no known U.S. copyright restrictions on the text.", "kind": "government", "attribution": "United States Food Administration, Division of Home Conservation; Cornell University Library / Internet Archive digitization.", "licenseUrl": "https://archive.org/details/cu31924003570318"},
    "Farm_Buildings.pdf": {"license": "No known U.S. copyright restrictions on the text; original publication 1905 (public domain).", "kind": "public-domain", "attribution": "Sanders Publishing Co.; Cornell University Library / Internet Archive digitization.", "licenseUrl": "https://archive.org/details/cu31924015223765"},
    "Modern_women_of_America_cookbook.pdf": {"license": "U.S. public-domain book; Google Books scan; original publication 1913.", "kind": "public-domain", "attribution": "Anna Claire Vangalder; Modern Woodmen of America; Google Books / Internet Archive digitization.", "licenseUrl": "https://archive.org/details/modernwomenamer00amergoog"},
    "Riverside_recipe_book___.pdf": {"license": "U.S. public-domain book; Google Books scan; original publication 1890.", "kind": "public-domain", "attribution": "Mrs. C. M. Lathrop; Google Books / Internet Archive digitization.", "licenseUrl": "https://www.loc.gov/item/08022862/"},
    "Second_Parish_cookbook.pdf": {"license": "U.S. public-domain book; Google Books scan; original publication 1886.", "kind": "public-domain", "attribution": "Parish Fair Committee; Google Books / Internet Archive digitization.", "licenseUrl": "https://archive.org/details/secondparishcoo00unkngoog"},
    "The_Belgian_cook_book.pdf": {"license": "U.S. public-domain book; Google Books scan; original publication 1915.", "kind": "public-domain", "attribution": "Mrs. Brian Luck; Google Books / Internet Archive digitization.", "licenseUrl": "https://archive.org/details/belgiancookbook00luckgoog"},
    "The_Kirmess_cook_book.pdf": {"license": "U.S. public-domain book; Google Books scan; original publication 1887.", "kind": "public-domain", "attribution": "Women's Educational and Industrial Union, Boston; Google Books digitization.", "licenseUrl": "https://books.google.com/books/about/The_Kirmess_Cook_book.html?id=eyQEAAAAYAAJ"},
    "The_Pleasantville_cook_book.pdf": {"license": "U.S. public-domain book; Google Books scan; original publication 1894.", "kind": "public-domain", "attribution": "Bertha M. Robbins, Mrs. J. H. Griffin, Lewis O. Clark; Google Books / Internet Archive digitization.", "licenseUrl": "https://archive.org/details/pleasantvilleco00clargoog"},
    "Westminster_cook_book.pdf": {"license": "U.S. public-domain book; Google Books scan; original publication 1876.", "kind": "public-domain", "attribution": "Hollowbush and Carey; Google Books / Internet Archive digitization.", "licenseUrl": "https://www.loc.gov/item/08028008/"},
    "Canning__preserving_and_pickling.pdf": {"license": "U.S. public-domain book; Google Books scan; original publication 1914.", "kind": "public-domain", "attribution": "Marion Harris Neil; Google Books / Internet Archive digitization.", "licenseUrl": "https://archive.org/details/canning-preserving-and-pickling-1914"},
    "Canning_and_preserving_2_.pdf": {"license": "U.S. public-domain book; Google Books scan; original publication 1912.", "kind": "public-domain", "attribution": "Sarah Tyson Heston Rorer; Google Books / Internet Archive digitization.", "licenseUrl": "https://archive.org/details/canningandprese00roregoog"},
}


def read_js(name, variable, base=ROOT):
    text = (base / name).read_text(encoding="utf-8")
    prefix = f"window.{variable} = "
    if not text.startswith(prefix):
        raise ValueError(f"{name} does not contain {variable}")
    return json.loads(text[len(prefix):].rstrip(";\n"))


def serialize_js(variable, payload):
    return f"window.{variable} = " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n"


def write_js(name, variable, payload):
    (PUBLIC / name).write_text(serialize_js(variable, payload), encoding="utf-8")


class TextParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def tokens(text):
    import re
    return {match.group().lower() for match in re.finditer(r"[a-z0-9]{3,24}", text.casefold(), re.ASCII)
            if not match.group().isdigit()}


def metadata_tokens(document):
    text = " ".join([
        document.get("title", ""), document.get("subtitle") or "", document.get("series") or "",
        document.get("section") or "", document.get("archive") or "", document.get("description") or "",
        document.get("publisher") or "", document.get("name") or "",
        " ".join(document.get("keywords") or []),
    ])
    return tokens(text)


def resource_text(path):
    parser = TextParser()
    parser.feed(path.read_text(encoding="utf-8"))
    return " ".join(parser.parts)


def licenses(data):
    lines = [
        "Fieldnotes: public redistribution and offline-use notes",
        "",
        "This is a free, noncommercial reference collection. The website code and catalog are separate from third-party documents.",
        "No endorsement by any agency or publisher is implied. Local-only catalog records are not included as files.",
        "",
        "Bundled PDFs (unchanged originals):",
    ]
    for document in data["documents"]:
        if document.get("availability") != "public":
            continue
        lines.append(f"- {document['title']} ({document['path']})")
        lines.append(f"  {document['license']}")
        if document.get("attribution"):
            lines.append(f"  Attribution: {document['attribution']}")
        if document.get("licenseUrl"):
            lines.append(f"  Rights / official source: {document['licenseUrl']}")
    lines.extend([
        "",
        "Offline copies of linked pages:",
        "- Government text snapshots are attributed to their agencies. Images, logos, scripts, and third-party assets are omitted.",
        "- CDC reuse policy: https://www.cdc.gov/other/agencymaterials.html",
        "- FEMA/Ready.gov publication terms: https://www.ready.gov/publications",
        "- NPS reuse policy: https://www.nps.gov/aboutus/disclaimer.htm",
        "- Red Cross and Hesperian offline pages are independently written summaries, not copies of their websites or books.",
        "- Red Cross terms: https://www.redcross.org/terms-of-use.html",
        "- Hesperian open copyright policy: https://hesperian.org/open-copyright-policy/",
    ])
    return "\n".join(lines) + "\n"


def offline_readme(data):
    return f"""Fieldnotes: Survival Library - offline edition

Open index.html in a modern browser. No server, account, or installation is needed.
On Windows, Start Survival Library.cmd optionally starts a local server using Python 3.

This archive contains the website, searchable catalog, {data['stats']['hosted']} bundled public PDFs,
and {data['stats']['offlineResources']} offline copies or independent summaries of linked resources.
External links still require internet access; not every linked page within a source is bundled.
Local-only catalog entries are metadata only. Their original files are not in this download.
Bookmarks are stored in your browser on this device.

Third-party documents retain their original copyright and redistribution notices.
Read LICENSES.txt for source and permission details. The collection is free and noncommercial.
Medical and construction references may be historical or require professional training.
For emergencies, follow current local guidance and seek qualified help.
"""


def archive_content(name, content):
    suffix = Path(name).suffix.lower()
    if suffix in {".html", ".js", ".css", ".svg", ".txt", ".py"}:
        return content.replace(b"\r\n", b"\n")
    if suffix == ".cmd":
        return content.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    return content


def package(data, index):
    for document in data["documents"]:
        if document.get("availability") == "online" and document.get("offline"):
            target = PUBLIC / document["offline"]
            if not target.is_file():
                raise FileNotFoundError(f"Offline resource is missing: {target}")
    for document in data["documents"]:
        if document.get("availability") == "public" and not (PUBLIC / document["path"]).is_file():
            raise FileNotFoundError(f"Public PDF is missing: {document['path']}")
    (PUBLIC / "LICENSES.txt").write_text(licenses(data), encoding="utf-8")
    (PUBLIC / "README-OFFLINE.txt").write_text(offline_readme(data), encoding="utf-8")
    files = {}
    for name in STATIC + ["search-index.js", "LICENSES.txt", "README-OFFLINE.txt"] + LAUNCHERS:
        source = PUBLIC / name if name in STATIC + ["search-index.js", "LICENSES.txt", "README-OFFLINE.txt"] else ROOT / name
        if not source.is_file():
            raise FileNotFoundError(source)
        files[name] = source.read_bytes()
    for path in sorted((PUBLIC / "resources").rglob("*")):
        if path.is_file():
            files[path.relative_to(PUBLIC).as_posix()] = path.read_bytes()
    for document in data["documents"]:
        if document.get("availability") == "public":
            for name in {document.get("path"), document.get("download")}:
                if name:
                    files[name] = (PUBLIC / name).read_bytes()
    offline_data = {**data, "edition": "offline"}
    files["data.js"] = serialize_js("SURVIVAL_DATA", offline_data).encode("utf-8")
    with zipfile.ZipFile(PUBLIC / PACKAGE, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, content in sorted(files.items()):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, archive_content(name, content))
    return len(files)


def build():
    data = read_js("data.js", "SURVIVAL_DATA")
    original_index = read_js("search-index.js", "SURVIVAL_INDEX")
    online_sources = {f"online-{source['id']}": source for source in json.loads((ROOT / "online_sources.json").read_text(encoding="utf-8"))}
    PUBLIC.mkdir(parents=True, exist_ok=True)
    for name in STATIC:
        shutil.copy2(ROOT / name, PUBLIC / name)

    public_documents = []
    hosted_positions = set()
    for position, document in enumerate(data["documents"]):
        public = dict(document)
        if document.get("availability") == "online":
            source = online_sources.get(document["id"])
            if source:
                for key in ("url", "subtitle", "description", "offline", "offlineType"):
                    if key in source:
                        public[key] = source[key]
            public_documents.append(public)
            continue
        if document.get("name") in PUBLIC_PDFS:
            source = ROOT / document["path"]
            if not source.exists():
                raise FileNotFoundError(source)
            rights = PUBLIC_PDFS[document["name"]]
            path = rights.get("target", document["path"])
            target = PUBLIC / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            public["availability"] = "public"
            public["path"] = path
            public["download"] = path
            for key in ("license", "kind", "attribution", "licenseUrl"):
                if key in rights:
                    public["rightsKind" if key == "kind" else key] = rights[key]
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
    for position, document in enumerate(public_documents):
        if document.get("availability") == "online" and document.get("offline"):
            path = PUBLIC / document["offline"]
            if not path.is_file():
                raise FileNotFoundError(path)
            if path.suffix.lower() == ".html":
                for token in tokens(resource_text(path)):
                    if position not in index[token]:
                        index[token].append(position)
            if path.suffix.lower() == ".pdf":
                for hosted_position in hosted_positions:
                    if public_documents[hosted_position]["path"] == document["offline"]:
                        for token, positions in original_index.items():
                            if hosted_position in positions and position not in index[token]:
                                index[token].append(position)

    stats = dict(data["stats"])
    stats["hosted"] = len(hosted_positions)
    stats["online"] = sum(document.get("availability") == "online" for document in public_documents)
    stats["offlineResources"] = sum(bool(document.get("offline")) for document in public_documents)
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
    package(public_data, index)
    return stats


def package_only():
    data = read_js("data.js", "SURVIVAL_DATA", PUBLIC)
    index = read_js("search-index.js", "SURVIVAL_INDEX", PUBLIC)
    return package(data, index)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-only", action="store_true", help="Regenerate the offline ZIP from committed public files.")
    args = parser.parse_args()
    print(json.dumps(package_only() if args.package_only else build(), indent=2))
