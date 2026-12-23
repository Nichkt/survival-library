"""Create sanitized, offline copies of public agency pages and independent summaries."""

import argparse
import json
from html import escape
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup, Comment


ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "public"
RESOURCES = PUBLIC / "resources"
SOURCES = json.loads((ROOT / "online_sources.json").read_text(encoding="utf-8"))

PDFS = {
    "ready-kit-checklist.pdf": "https://www.ready.gov/sites/default/files/2024-05/ready_supply-kit-checklist.pdf",
    "ready-family-plan.pdf": "https://www.ready.gov/sites/default/files/2025-06/family-communication-plan_fillable-card.pdf",
    "ready-general.pdf": "https://www.ready.gov/sites/default/files/2021-05/ready_preparing-makes-sense.pdf",
}

SUMMARIES = {
    "redcross-first-aid": {
        "intro": "This independently written overview is for general preparedness, not a copy of the American Red Cross page.",
        "sections": [
            ("Before approaching someone", [
                "Check for danger such as traffic, fire, electricity, or an unsafe structure. Do not put yourself in danger.",
                "Call your local emergency number, or ask another person to call. In the United States, call 911. Give the exact location and describe what happened.",
            ]),
            ("While help is coming", [
                "Follow the emergency dispatcher's instructions. If you are trained, provide basic assistance within your skills.",
                "Do not move someone unless staying there is more dangerous. Do not give food or drink to someone who is unconscious.",
                "The bundled U.S. Army first-aid manual is a reference, not a replacement for professional training or emergency services.",
            ]),
        ],
        "related": [("U.S. Army first-aid manual", "../documents/medical/fdef6fc19ab9-fm4-25-11.pdf")],
    },
    "redcross-kit": {
        "intro": "This independently written overview is not a copy of the American Red Cross page. It points to free federal preparedness resources for more detail.",
        "sections": [
            ("Basic supplies", [
                "Keep drinking water and shelf-stable food for several days. Follow current local guidance for quantities and household needs.",
                "Consider a flashlight, battery-powered or hand-crank radio, spare batteries, phone power, first-aid supplies, hygiene items, and copies of important documents.",
                "Plan for medication, medical equipment, children, pets, disabilities, and anyone who may need extra help.",
            ]),
            ("Keep it usable", [
                "Store supplies in easy-to-carry containers and make sure everyone knows where they are.",
                "Check expiration dates, rotate food and water, and revisit the kit when household needs change.",
            ]),
        ],
        "related": [
            ("Ready.gov: Build a Kit (offline copy)", "ready-kit.html"),
            ("Ready.gov emergency supply checklist (offline PDF)", "ready-kit-checklist.pdf"),
        ],
    },
    "hesperian-doctor": {
        "intro": "This independently written overview is not a copy of Hesperian's book or website. The official link is a free HealthWiki resource, not a purchase page.",
        "sections": [
            ("Community health reference", [
                "This reference is intended for community health workers and others in places where professional care is difficult to reach.",
                "Use the free HealthWiki for current information and chapter links. This summary does not reproduce the book.",
                "For serious symptoms, urgent injuries, or uncertainty about treatment, seek qualified medical help. A handbook does not replace training.",
            ]),
        ],
        "related": [("U.S. Army first-aid manual", "../documents/medical/fdef6fc19ab9-fm4-25-11.pdf")],
    },
    "hesperian-dentist": {
        "intro": "This independently written overview is not a copy of Hesperian's book or website. The official HealthWiki link is free; no purchase is needed.",
        "sections": [
            ("Community dental care", [
                "This reference addresses dental care where access to a dentist is limited.",
                "Dental pain with swelling, fever, or difficulty swallowing or breathing needs urgent professional attention.",
                "Do not attempt procedures without appropriate training. Use the official free HealthWiki for the full reference.",
            ]),
        ],
        "related": [],
    },
}

STYLE = """
body{margin:0;background:#f6f5ef;color:#192c27;font:16px/1.65 system-ui,Segoe UI,Arial,sans-serif}
main{max-width:850px;margin:0 auto;padding:28px 22px 60px}
header{margin-bottom:26px;padding-bottom:18px;border-bottom:1px solid #dbe3d1}
header a{display:inline-block;margin-bottom:12px;color:#245b48}
h1{font:700 2rem/1.15 Georgia,serif;margin:0 0 15px}
h2{font:700 1.35rem/1.25 Georgia,serif;margin:28px 0 10px}
h3{font-size:1.1rem;margin:22px 0 8px}
p{margin:10px 0}
ul,ol{padding-left:25px}
li{margin:5px 0}
a{color:#245b48;overflow-wrap:anywhere}
table{width:100%;border-collapse:collapse;margin:18px 0;font-size:.95rem}
th,td{border:1px solid #b9c8ad;padding:8px;text-align:left;vertical-align:top}
th{background:#e6eee5}
.notice{padding:12px 14px;background:#e6eee5;border-left:3px solid #245b48;font-size:.9rem}
.source{font-size:.9rem;color:#526253}
@media print{body{background:white}main{padding:0}header a{display:none}}
"""

ALLOWED = {
    "a", "abbr", "b", "blockquote", "br", "caption", "code", "dd", "dl", "dt", "em",
    "h1", "h2", "h3", "h4", "h5", "h6", "hr", "i", "li", "ol", "p", "pre", "small",
    "span", "strong", "sub", "sup", "table", "tbody", "td", "th", "thead", "tr", "u", "ul",
}
REMOVE = {
    "script", "style", "noscript", "img", "picture", "figure", "svg", "video", "audio",
    "iframe", "object", "embed", "canvas", "form", "input", "select", "textarea", "nav",
    "aside", "footer", "header", "link", "meta",
}
REMOVE_SELECTORS = [
    ".noindex", ".noprint", ".page-content-sources", ".related-pages", ".social", ".share",
    ".breadcrumbs", ".breadcrumb", ".gallery", ".modal", ".dload", ".numbertext",
    ".caption-container", ".prev", ".next", ".dot", "#aqi2", "article.media",
]


def read_source(source, capture_dir):
    if capture_dir:
        path = capture_dir / f"fieldnotes-capture-{source['id']}.html"
        if not path.is_file():
            raise FileNotFoundError(f"Missing browser capture for {source['id']}: {path}")
        return path.read_bytes()
    response = requests.get(source["url"], headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    response.raise_for_status()
    return response.content


def content_node(soup, source):
    source_id = source["id"]
    if source_id.startswith("cdc-"):
        return soup.select_one(".cdc-dfe-body")
    if source_id.startswith("ready-"):
        return soup.select_one("article[data-history-node-id]") or soup.select_one("main article")
    if source_id == "usda-food":
        return soup.select_one("main .l-sidebar__main")
    if source_id == "noaa-preparedness":
        return soup.select_one(".cms-content")
    if source_id == "nps-leave-no-trace":
        return soup.select_one(".Article__Content")
    raise ValueError(f"No article selector for {source_id}")


def local_link(url, source):
    for item in SOURCES:
        if not item.get("offline"):
            continue
        urls = {item["url"]}
        if item["id"] == "nps-leave-no-trace":
            urls.add("https://www.nps.gov/articles/leave-no-trace-seven-principles.htm")
        if urlsplit(url)._replace(fragment="").geturl() in urls:
            return Path(item["offline"]).name + (f"#{urlsplit(url).fragment}" if urlsplit(url).fragment else "")
    if "ready.gov" in urlsplit(url).netloc:
        if "emergency-supply-kit-checklist.pdf" in url:
            return "ready-kit-checklist.pdf"
        if "family-communication-plan_fillable-card.pdf" in url:
            return "ready-family-plan.pdf"
        if "ready_preparing-makes-sense.pdf" in url:
            return "ready-general.pdf"
    return None


def clean(node, source):
    node.attrs = {}
    for selector in REMOVE_SELECTORS:
        for item in node.select(selector):
            item.decompose()
    for item in list(node.find_all(True)):
        if item.parent is None or item.name is None:
            continue
        if item.name in REMOVE:
            item.decompose()
            continue
        if item.name not in ALLOWED:
            item.unwrap()
            continue
        attrs = {}
        if item.name in {"h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "section"} and item.get("id"):
            attrs["id"] = item["id"]
        if item.name == "a" and item.get("href"):
            href = item["href"].strip()
            absolute = urljoin(source["url"], href)
            target = local_link(absolute, source)
            if target:
                attrs["href"] = target
            elif href.startswith("#"):
                attrs["href"] = href
            elif urlsplit(absolute).scheme in {"http", "https"}:
                attrs["href"] = absolute
        if item.name in {"td", "th"}:
            for key in ("colspan", "rowspan", "scope"):
                if item.get(key):
                    attrs[key] = item[key]
        if item.name == "ol" and str(item.get("start", "")).isdigit():
            attrs["start"] = item["start"]
        item.attrs = attrs
        if item.name == "a" and not item.get("href"):
            item.unwrap()
    for item in node.find_all(string=lambda text: isinstance(text, Comment)):
        item.extract()
    return "".join(str(item) for item in node.children)


def template(source, content, summary=False):
    title = escape(source["title"])
    publisher = escape(source["publisher"])
    url = escape(source["url"], quote=True)
    if summary:
        notice = "Independent offline summary. This is not a copy of the publisher's website or book."
    else:
        notice = "Offline copy of public agency material. Original-site images, logos, and scripts are omitted; links to other pages may require internet."
    attribution = f"Source: {publisher}. This material is otherwise available for free at the official link."
    if source["id"].startswith("cdc-"):
        attribution += " Materials developed by CDC. This copy does not imply endorsement by CDC, HHS, or the U.S. Government."
    elif source["id"].startswith("ready-") or source["id"] in {"usda-food", "noaa-preparedness", "nps-leave-no-trace"}:
        attribution += " This copy does not imply endorsement by the agency or the U.S. Government."
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} | Fieldnotes offline</title><style>{STYLE}</style></head><body><main>
<header><a href="../index.html">Back to the Fieldnotes library</a><h1>{title}</h1>
<p class="source">{attribution} <a href="{url}">Official source</a></p><p class="notice">{notice}</p></header>
<article>{content}</article></main></body></html>
"""


def summary_content(source):
    summary = SUMMARIES[source["id"]]
    parts = [f"<p>{escape(summary['intro'])}</p>"]
    for title, items in summary["sections"]:
        parts.append(f"<h2>{escape(title)}</h2><ul>{''.join(f'<li>{escape(item)}</li>' for item in items)}</ul>")
    if summary["related"]:
        parts.append("<h2>Bundled offline resources</h2><ul>")
        parts.extend(f'<li><a href="{escape(path, quote=True)}">{escape(label)}</a></li>' for label, path in summary["related"])
        parts.append("</ul>")
    return "".join(parts)


def snapshot(source, capture_dir):
    soup = BeautifulSoup(read_source(source, capture_dir), "html.parser")
    node = content_node(soup, source)
    if node is None:
        raise ValueError(f"Could not locate article content for {source['id']}")
    text = node.get_text(" ", strip=True)
    if len(text) < 500:
        raise ValueError(f"Article content for {source['id']} is unexpectedly short: {len(text)}")
    for heading in node.find_all("h1"):
        heading.decompose()
    content = clean(node, source)
    return template(source, content)


def download_pdf(name, url, refresh):
    target = RESOURCES / name
    if target.exists() and not refresh:
        return
    response = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=45)
    response.raise_for_status()
    if not response.content.startswith(b"%PDF"):
        raise ValueError(f"{url} did not return a PDF")
    target.write_bytes(response.content)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture-dir", type=Path, help="Directory containing fieldnotes-capture-ID.html browser captures.")
    parser.add_argument("--refresh", action="store_true", help="Refetch existing PDF assets.")
    args = parser.parse_args()
    RESOURCES.mkdir(parents=True, exist_ok=True)
    for source in SOURCES:
        if source["offlineType"] == "summary":
            content = template(source, summary_content(source), summary=True)
        elif source["offlineType"] == "snapshot":
            content = snapshot(source, args.capture_dir)
        else:
            continue
        target = PUBLIC / source["offline"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("\n".join(line.rstrip() for line in content.splitlines()) + "\n", encoding="utf-8")
        print(f"{source['id']}: {target.relative_to(PUBLIC)}")
    for name, url in PDFS.items():
        download_pdf(name, url, args.refresh)
        print(f"PDF: {name}")


if __name__ == "__main__":
    main()
