# -*- coding: utf-8 -*-
"""常见参考文献文本、BibTeX 和 RIS 的轻量解析器。"""
from __future__ import annotations

import re


YEAR_RE = re.compile(r"(?:^|[,，]\s*|\s)(19\d{2}|20\d{2})(?=\s*[,，.])")
DOI_RE = re.compile(r"(?:https?://doi\.org/)?(10\.\d{4,9}/[-._;()/:A-Z0-9]+)", re.I)


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip(" \t\r\n,，;；。.")


def _parse_gbt(line: str) -> dict | None:
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    line = re.sub(r"^\s*\[\d+\]\s*", "", line)
    if not line:
        return None
    # 作者通常是第一个句号之前的部分
    m = re.match(r"^(?P<authors>.+?)\.\s*(?P<rest>.+)$", line)
    if not m:
        return None
    authors, rest = _clean(m.group("authors")), m.group("rest")
    doi_m = DOI_RE.search(rest)
    doi = doi_m.group(1).rstrip(".") if doi_m else ""
    kind_m = re.search(r"\s*\[([A-Z])\]\s*", rest)
    volume = issue = pages = ""
    if kind_m:
        before_kind = rest[:kind_m.start()]
        after_kind = rest[kind_m.end():]
        year_m = YEAR_RE.search(after_kind)
        if year_m:
            source = _clean(after_kind[:year_m.start()])
            title = _clean(before_kind)
            year = int(year_m.group(1))
            tail = after_kind[year_m.end():]
        else:
            title, source, year, tail = _clean(before_kind), _clean(after_kind), None, ''
    else:
        year_m = YEAR_RE.search(rest)
        if not year_m:
            return None
        year = int(year_m.group(1))
        before_year = _clean(rest[:year_m.start()])
        tail = rest[year_m.end():]
        parts = re.split(r"[,，]\s*", before_year)
        if len(parts) >= 2:
            source = _clean(parts[-1])
            title = _clean(",".join(parts[:-1]))
        else:
            title, source = before_year, ""
    if not title:
        return None
    detail = re.search(r"[,，]\s*(\d+)\s*(?:\(([^)]+)\))?\s*[:：]\s*([^\.]+)", tail)
    if detail:
        volume, issue, pages = detail.group(1), detail.group(2) or '', _clean(detail.group(3))
    return {
        "authors": authors, "year": year, "title": title, "source": source,
        "type": "J", "volume": volume, "issue": issue, "pages": pages,
        "doi": doi, "url": ("https://doi.org/" + doi if doi else ""),
        "note": "", "verified": False,
    }


def parse_text(text: str) -> list[dict]:
    """解析 GB/T 7714 单行文本，也兼容简单 BibTeX/RIS。"""
    text = text or ""
    if "@article{" in text.lower():
        return _parse_bib(text)
    if re.search(r"(?m)^\s*(TY|AU|TI|JO|PY|DO|ER)\s*-", text):
        return _parse_ris(text)
    out = []
    for line in re.split(r"\r?\n+", text):
        item = _parse_gbt(line)
        if item:
            out.append(item)
    return out


def _parse_bib(text: str) -> list[dict]:
    out = []
    for block in re.split(r"@\w+\s*\{", text, flags=re.I)[1:]:
        fields = dict((k.lower(), _clean(v)) for k, v in re.findall(r"(\w+)\s*=\s*[\{\"]([^\}\"]+)", block))
        title = fields.get("title", "")
        if title:
            out.append({"authors": fields.get("author", ""), "year": int(fields["year"]) if fields.get("year", "").isdigit() else None,
                        "title": title, "source": fields.get("journal", fields.get("publisher", "")), "type": "J", "volume": fields.get("volume", ""), "issue": fields.get("number", ""), "pages": fields.get("pages", ""),
                        "doi": fields.get("doi", ""), "url": fields.get("url", ""), "note": "", "verified": False})
    return out


def _parse_ris(text: str) -> list[dict]:
    records, current = [], {}
    for line in text.splitlines() + ["ER  -"]:
        m = re.match(r"^\s*([A-Z0-9]{2})\s*-\s*(.*)$", line)
        if not m:
            continue
        key, value = m.group(1), _clean(m.group(2))
        if key == "ER":
            if current.get("title"):
                records.append({"authors": "; ".join(current.get("authors", [])), "year": int(current["year"]) if current.get("year", "").isdigit() else None,
                                "title": current["title"], "source": current.get("source", ""), "type": "J", "volume": current.get("volume", ""), "issue": current.get("issue", ""), "pages": current.get("pages", ""), "doi": current.get("doi", ""),
                                "url": current.get("url", ""), "note": "", "verified": False})
            current = {}
        elif key == "AU": current.setdefault("authors", []).append(value)
        elif key == "TI": current["title"] = value
        elif key in {"PY", "Y1"}: current["year"] = value[:4]
        elif key in {"JO", "T2", "JF"}: current["source"] = value
        elif key == "DO": current["doi"] = value
        elif key == "UR": current["url"] = value
        elif key == "VL": current["volume"] = value
        elif key == "IS": current["issue"] = value
        elif key in {"SP", "EP"}: current["pages"] = (current.get("pages", "") + ("-" if key == "EP" and current.get("pages") else "") + value)
    return records
