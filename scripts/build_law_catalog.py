#!/usr/bin/env python3
"""Build an OSCAL catalog from the consolidated text of a regulation, word for word.

    python3 scripts/build_law_catalog.py gdpr [--check]

The text comes from the Publications Office of the European Union. One control for each
paragraph; points and subparagraphs are parts of it. Nothing is rewritten, so nothing here
says who an obligation applies to: a profile does. --check fails if the committed catalog
differs from what the official text gives.
"""

from __future__ import annotations

import json
import re
import sys
import urllib.request
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
X = "{http://www.w3.org/1999/xhtml}"
NS = "https://github.com/cocreiamo/eu-ai-act-oscal/ns/law"

LAWS = {
    "gdpr": {
        "celex": "02016R0679-20160504",
        "regulation": "Regulation (EU) 2016/679",
        "title": "General Data Protection Regulation",
        "modified": "2016-05-04T00:00:00Z",
        "eli": "https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng",
        "articles": 99,
    },
    "cra": {
        "celex": "02024R2847-20241120",
        "regulation": "Regulation (EU) 2024/2847",
        "title": "Cyber Resilience Act",
        "modified": "2024-11-20T00:00:00Z",
        "eli": "https://eur-lex.europa.eu/eli/reg/2024/2847/oj/eng",
        "articles": 71,
    },
}


def classes(node: ET.Element) -> list[str]:
    return (node.get("class") or "").split()


def noise(node: ET.Element) -> bool:
    """Marks of the consolidation and footnote numbers: not the text of the law."""
    if {"modref", "arrow", "footnote", "superscript"} & set(classes(node)):
        return True
    return node.tag == X + "a" and "oj-note" in "".join(c for n in node.iter() for c in classes(n))


def text(node: ET.Element, skip: tuple[ET.Element, ...] = ()) -> str:
    out = [node.text or ""]
    for child in node:
        if child not in skip and not noise(child):
            out.append(text(child, skip))
        out.append(child.tail or "")
    return "".join(out)


def clean(value: str) -> str:
    value = re.sub(r"\s+", " ", value.replace("\xa0", " ")).strip()
    return re.sub(r"\s*\( \)", "", value)


def blocks(node: ET.Element) -> list[tuple[str, str, list]]:
    """The content of a node in order, as (label, text, children)."""
    found: list[tuple[str, str, list]] = []
    loose = clean(node.text or "")

    def flush() -> None:
        nonlocal loose
        if loose:
            found.append(("", loose, []))
        loose = ""

    for child in node:
        if noise(child):
            pass
        elif "grid-container" in classes(child):
            flush()
            label, body = list(child)[:2]
            inner = blocks(body)
            head = inner.pop(0)[1] if inner and not inner[0][0] and not inner[0][2] else ""
            found.append((clean(text(label)), head, inner))
        elif child.tag in (X + "div", X + "p") and any(
            "grid-container" in classes(n) or n.tag in (X + "p", X + "table") for n in child.iter() if n is not child
        ):
            flush()
            found.extend(blocks(child))
        elif child.tag in (X + "div", X + "p", X + "table"):
            flush()
            value = clean(text(child))
            if value:
                found.append(("", value, []))
        else:
            loose = clean(f"{loose} {text(child)}")
        loose = clean(f"{loose} {child.tail or ''}")
    flush()
    return found


def token(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", label.lower())


def parts(items: list, prefix: str) -> list[dict]:
    result = []
    used: set[str] = set()
    for index, (label, prose, children) in enumerate(items, 1):
        key = token(label) or f"p{index}"
        while key in used:
            key += "x"
        used.add(key)
        part: dict = {"id": f"{prefix}.{key}", "name": "item"}
        if label:
            part["props"] = [{"name": "label", "value": label}]
        if prose:
            part["prose"] = prose
        if children:
            part["parts"] = parts(children, part["id"])
        result.append(part)
    return result


def control(identifier: str, title: str, label: str, items: list) -> dict:
    statement: dict = {"id": f"{identifier}_smt", "name": "statement"}
    if items and not items[0][0] and not items[0][2]:
        statement["prose"] = items[0][1]
        items = items[1:]
    if items:
        statement["parts"] = parts(items, statement["id"])
    return {
        "id": identifier,
        "title": title,
        "props": [{"name": "label", "value": label}],
        "parts": [statement],
    }


def article(law: str, node: ET.Element) -> dict:
    number = node.get("id", "").removeprefix("art_")
    title = clean(" ".join(text(n) for n in node.iter(X + "p") if "stitle-article-norm" in classes(n)))
    paragraphs: list[tuple[str, list]] = []
    rest: list = []
    for child in node:
        if noise(child) or "title-article-norm" in classes(child) or "eli-title" in classes(child):
            continue
        number_span = next((n for n in child if "no-parag" in classes(n)), None)
        if number_span is not None:
            body = [n for n in child if n is not number_span]
            items = [block for n in body for block in (blocks(n) or [("", clean(text(n)), [])])]
            paragraphs.append((clean(text(number_span)).rstrip("."), items))
        else:
            wrapper = ET.Element(X + "div")
            wrapper.append(child)
            target = paragraphs[-1][1] if paragraphs else rest
            target.extend(blocks(wrapper))
    controls = []
    if rest:
        controls.append(control(f"{law}-{number}", title, f"Article {number}", rest))
    for paragraph, items in paragraphs:
        controls.append(control(f"{law}-{number}.{paragraph}", title, f"Article {number}({paragraph})", items))
    return {"id": f"{law}-article-{number}", "title": f"Article {number} — {title}", "controls": controls}


def annex(law: str, node: ET.Element) -> dict:
    number = node.get("id", "").removeprefix("anx_")
    items = blocks(node)
    heading = " — ".join(item[1] for item in items[:2])
    name = f"{law}-annex-{number.lower()}"
    return {"id": f"{name}-group", "title": heading, "controls": [control(name, heading, f"Annex {number}", items[2:])]}


def fetch(celex: str) -> ET.Element:
    request = urllib.request.Request(
        f"http://publications.europa.eu/resource/celex/{celex}",
        headers={"Accept": "application/xhtml+xml", "Accept-Language": "eng"},
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        return ET.fromstring(response.read())


def words(value: str) -> list[str]:
    return re.findall(r"\w+", value)


def spoken(value) -> list[str]:
    """Every word a catalog part holds, labels included, in order."""
    out = []
    for prop in value.get("props", []):
        if value.get("name") == "item" and prop["name"] == "label":
            out += words(prop["value"])
    out += words(value.get("prose", ""))
    for part in value.get("parts", []):
        out += spoken(part)
    return out


def build(law: str) -> dict:
    facts = LAWS[law]
    root = fetch(facts["celex"])
    nodes = {node.get("id"): node for node in root.iter() if re.fullmatch(r"(art|anx)_[0-9IVXLC]+", node.get("id") or "")}
    articles = [article(law, node) for key, node in nodes.items() if key.startswith("art_")]
    annexes = [annex(law, node) for key, node in nodes.items() if key.startswith("anx_")]
    if len(articles) != facts["articles"]:
        raise SystemExit(f"FAIL: expected {facts['articles']} articles, found {len(articles)}")
    # Word for word: nothing lost, added or moved between the official text and the catalog.
    for node, group in zip(nodes.values(), articles + annexes):
        official = words(clean(text(node)))
        ours = words(group["title"])
        for each in group["controls"]:
            label = each["props"][0]["value"]
            if match := re.fullmatch(r"Article \d+\((\w+)\)", label):
                ours.append(match[1])
            for part in each["parts"]:
                ours += spoken(part)
        if official != ours:
            at = next((i for i, (a, b) in enumerate(zip(official, ours)) if a != b), min(len(official), len(ours)))
            raise SystemExit(f"FAIL: {group['title']}: official {official[at - 4:at + 8]} catalog {ours[at - 4:at + 8]}")
    return {
        "catalog": {
            "uuid": str(uuid.uuid5(uuid.NAMESPACE_URL, f"{NS}/{facts['celex']}")),
            "metadata": {
                "title": f"{facts['title']} — {facts['regulation']} — OSCAL Catalog",
                "last-modified": facts["modified"],
                "version": facts["celex"],
                "oscal-version": "1.1.2",
                "links": [{"href": facts["eli"], "rel": "canonical", "text": f"Official Journal version of {facts['regulation']}"}],
                "remarks": "Generated word for word from the consolidated text of the Publications Office of the European Union by scripts/build_law_catalog.py. Only the Official Journal is authentic. Not legal advice.",
            },
            "groups": articles + annexes,
        }
    }


def main() -> None:
    law = sys.argv[1]
    target = ROOT / f"catalogs/{law}/catalog.json"
    built = json.dumps(build(law), ensure_ascii=False, indent=2) + "\n"
    if "--check" in sys.argv:
        if target.read_text(encoding="utf-8") != built:
            raise SystemExit(f"FAIL: {target.relative_to(ROOT)} differs from the official text")
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(built, encoding="utf-8")
    groups = json.loads(built)["catalog"]["groups"]
    print(f"OK: {law}, {len(groups)} articles and annexes, {sum(len(g['controls']) for g in groups)} controls, word for word")


if __name__ == "__main__":
    main()
