"""arXiv and citation lookups, and turning papers into readable text."""

from __future__ import annotations

import fcntl
import json
import re
import time
from pathlib import Path

import httpx
import pymupdf
from bs4 import BeautifulSoup, NavigableString, Tag

# A generic client name on purpose: nothing about the vault's owner leaves the machine.
HEADERS = {"User-Agent": "research-vault/0.1"}
ID = r"(?:\d{4}\.\d{4,5}|[a-z][a-z\-]+(?:\.[A-Z]{2})?/\d{7})"
ID_RE = re.compile(ID)
LINK_RE = re.compile(rf"(?:arxiv\.org/(?:abs|pdf|html)/|alphaxiv\.org/(?:abs|pdf|overview)/|arxiv:\s*)({ID})", re.I)
STAMP_RE = re.compile(rf"arXiv:({ID})(?:v\d+)?\s*\[")


class ArxivError(RuntimeError):
    pass


def parse_id(text: str) -> str | None:
    """The arXiv id in a bare id, a link or an 'arXiv:' reference, without its version."""
    text = text.strip()
    if m := LINK_RE.search(text):
        return m.group(1)
    m = re.fullmatch(rf"({ID})(?:v\d+)?(?:\.pdf)?", text)
    return m.group(1) if m else None


def key_for(arxiv_id: str) -> str:
    return arxiv_id.replace("/", "_")


class Client:
    def __init__(self, cache: Path):
        self.cache = cache
        cache.mkdir(parents=True, exist_ok=True)

    # arXiv asks for at most one request every three seconds. Several chats may each run
    # their own server, so the clock is a locked file they share.
    def _get(self, url: str, *, params: dict | None = None, body: dict | None = None, gap: float = 3.0, lane: str = "arxiv") -> httpx.Response:
        with open(self.cache / f"{lane}.clock", "a+") as clock:
            fcntl.flock(clock, fcntl.LOCK_EX)
            clock.seek(0)
            last = float(clock.read() or 0)
            time.sleep(min(gap, max(0.0, last + gap - time.time())))
            try:
                r = httpx.request("POST" if body else "GET", url, params=params, json=body, headers=HEADERS, timeout=60, follow_redirects=True)
            except httpx.HTTPError as e:
                raise ArxivError(f"Could not reach {httpx.URL(url).host}: {e}") from e
            finally:
                clock.seek(0)
                clock.truncate()
                clock.write(str(time.time()))
        return r

    # ---- arXiv ---------------------------------------------------------------

    def _feed(self, params: dict) -> list[dict]:
        r = self._get("https://export.arxiv.org/api/query", params=params)
        if r.status_code != 200:
            raise ArxivError(f"arXiv search answered {r.status_code}. Try again in a minute.")
        out = []
        for e in BeautifulSoup(r.content, "xml").find_all("entry"):
            text = lambda tag: re.sub(r"\s+", " ", e.find(tag).get_text()).strip() if e.find(tag) else ""
            arxiv_id = parse_id(text("id"))
            if not arxiv_id:
                continue
            out.append({
                "arxiv": arxiv_id,
                "title": text("title"),
                "authors": [a.find("name").get_text(strip=True) for a in e.find_all("author")],
                "year": int(text("published")[:4]),
                "published": text("published")[:10],
                "updated": text("updated")[:10],
                "abstract": text("summary"),
                "comment": text("comment"),
                "venue": text("journal_ref"),
                "categories": [c["term"] for c in e.find_all("category")],
            })
        return out

    def metadata(self, arxiv_id: str) -> dict:
        path = self.cache / f"{key_for(arxiv_id)}.meta.json"
        if path.exists():
            return json.loads(path.read_text())
        found = self._feed({"id_list": arxiv_id, "max_results": 1})
        if not found:
            raise ArxivError(f"arXiv has no paper {arxiv_id}.")
        path.write_text(json.dumps(found[0], ensure_ascii=False))
        return found[0]

    def search(self, query: str, limit: int = 10, newest: bool = False, category: str = "", since_year: int = 0) -> list[dict]:
        def run(joiner: str) -> list[dict]:
            if re.search(r"\b(ti|au|abs|cat|all|co|jr):", query):
                q = f"({query})"
            else:
                terms = re.findall(r'"[^"]+"|[\w\-]+', query)
                q = "(" + f" {joiner} ".join(f"all:{t}" for t in terms) + ")"
            if category:
                q += f" AND cat:{category}"
            if since_year:
                q += f" AND submittedDate:[{since_year}01010000 TO 299912312359]"
            return self._feed({
                "search_query": q, "max_results": max(1, min(limit, 50)),
                "sortBy": "submittedDate" if newest else "relevance", "sortOrder": "descending",
            })

        return run("AND") or run("OR")

    def pdf(self, arxiv_id: str, dest: Path) -> Path:
        if not dest.exists():
            r = self._get(f"https://arxiv.org/pdf/{arxiv_id}")
            if r.status_code != 200 or not r.content.startswith(b"%PDF"):
                raise ArxivError(f"arXiv did not return a PDF for {arxiv_id} (status {r.status_code}).")
            tmp = dest.with_suffix(".part")
            tmp.write_bytes(r.content)
            tmp.rename(dest)
        return dest

    def source(self, arxiv_id: str) -> dict | None:
        """The paper's web version and the address it came from, or None if arXiv has none."""
        path = self.cache / f"{key_for(arxiv_id)}.source.json"
        if path.exists():
            found = json.loads(path.read_text())
            return {**found, "html": circled(found["html"])} if found else None
        found, settled = {}, True
        for url in (f"https://arxiv.org/html/{arxiv_id}", f"https://ar5iv.labs.arxiv.org/html/{arxiv_id}"):
            r = self._get(url)
            if r.status_code == 200 and b"ltx_document" in r.content:
                found = {"url": str(r.url).rstrip("/") + "/", "html": r.text}
                break
            settled = settled and r.status_code in (200, 404)
        # Remember "no web version" only when the sites said so, not when they were down.
        if found or settled:
            path.write_text(json.dumps(found, ensure_ascii=False))
        return {**found, "html": circled(found["html"])} if found else None

    def html_text(self, arxiv_id: str) -> str | None:
        """The paper as markdown with LaTeX equations, or None if arXiv has no web version."""
        path = self.cache / f"{key_for(arxiv_id)}.md"
        if path.exists():
            return path.read_text() or None
        found = self.source(arxiv_id)
        if not found and not (self.cache / f"{key_for(arxiv_id)}.source.json").exists():
            return None
        text = html_to_markdown(found["html"]) if found else ""
        path.write_text(text)
        return text or None

    def image(self, url: str) -> bytes:
        r = self._get(url, gap=1.0, lane="images")
        return r.content if r.status_code == 200 else b""

    # ---- citations (Semantic Scholar) ----------------------------------------

    def _scholar(self, url: str, **kwargs) -> httpx.Response:
        """Semantic Scholar is free and shared, so "busy" is common and worth waiting out."""
        for wait in (0, 2, 5, 10):
            time.sleep(wait)
            r = self._get(url, gap=1.1, lane="s2", **kwargs)
            if r.status_code != 429:
                break
        return r

    def near(self, arxiv_ids: list[str], limit: int = 60) -> list[dict]:
        """Recent papers close to these ones, closest first."""
        r = self._scholar("https://api.semanticscholar.org/recommendations/v1/papers/", body={"positivePaperIds": [f"arXiv:{i}" for i in arxiv_ids[:20]]},
                          params={"limit": limit, "fields": "title,abstract,authors,publicationDate,externalIds"})
        if r.status_code != 200:
            raise ArxivError(f"Semantic Scholar answered {r.status_code}")
        return r.json().get("recommendedPapers") or []

    def citations(self, arxiv_id: str, direction: str) -> list[dict]:
        side = "citedPaper" if direction == "references" else "citingPaper"
        path = self.cache / f"{key_for(arxiv_id)}.{direction}.json"
        if path.exists() and time.time() - path.stat().st_mtime < 7 * 86400:
            return json.loads(path.read_text())
        url = f"https://api.semanticscholar.org/graph/v1/paper/arXiv:{arxiv_id}/{'references' if side == 'citedPaper' else 'citations'}"
        rows, offset = [], 0
        while offset is not None and offset < 4000:  # newest first, so go back far enough to find the big ones
            params = {"fields": "title,year,externalIds,citationCount,isInfluential,intents", "limit": 1000, "offset": offset}
            r = self._scholar(url, params=params)
            if r.status_code != 200:
                if rows:
                    break
                raise ArxivError(f"Semantic Scholar answered {r.status_code}" + (" (busy; it is shared and free)" if r.status_code == 429 else ""))
            rows += r.json().get("data") or []
            offset = r.json().get("next")
        out = []
        for row in rows:
            p = row.get(side) or {}
            if p.get("title"):
                out.append({
                    "title": p["title"], "year": p.get("year"),
                    "arxiv": (p.get("externalIds") or {}).get("ArXiv"),
                    "cited": p.get("citationCount") or 0,
                    "influential": bool(row.get("isInfluential")),
                    "intents": row.get("intents") or [],
                })
        path.write_text(json.dumps(out, ensure_ascii=False))
        return out


# ---- text extraction ---------------------------------------------------------


def _tex(math: Tag) -> str:
    return re.sub(r"\s+", " ", math.get("alttext") or math.get_text(" ", strip=True)).replace("\\displaystyle", "").strip()


def circled(html: str) -> str:
    """Numbers in circles, which arXiv's web versions leave as "\\small1" and a mark that few fonts can draw."""
    return re.sub(r"(?:\\(?:tiny|scriptsize|footnotesize|small|normalsize|large)\s*)?([1-9])\u20dd", lambda m: chr(0x245F + int(m[1])), html)


def html_to_markdown(html: bytes | str) -> str:
    soup = BeautifulSoup(html, "lxml")
    doc = soup.select_one("article.ltx_document") or soup.select_one(".ltx_document") or soup.body
    for junk in doc.select("script, style, nav, button, .ltx_page_footer, .ltx_ERROR, .ltx_note_mark, .ltx_tag_note"):
        junk.decompose()
    for math in doc.find_all("math"):
        tex = _tex(math)
        math.replace_with(NavigableString(f"\n\n$$ {tex} $$\n\n" if math.get("display") == "block" else f"${tex}$"))
    # Aligned equations are laid out as tables of cells: join each row into one line.
    for eq in doc.select("table.ltx_equation, table.ltx_equationgroup, table.ltx_eqn_table"):
        rows = []
        for tr in eq.find_all("tr"):
            row = re.sub(r"\s+", " ", tr.get_text(" ", strip=True)).replace("$$", " ").replace("$", " ")
            number = tr.select_one(".ltx_tag_equation")
            tag = number.get_text(strip=True) if number else ""
            row = row.replace(tag, "").strip() if tag else row.strip()
            if row:
                rows.append(f"$$ {re.sub(r' +', ' ', row)} $$ {tag}".strip())
        eq.replace_with(NavigableString("\n\n" + "\n\n".join(rows) + "\n\n"))
    for table in doc.select("table"):
        rows = [" | ".join(re.sub(r"\s+", " ", c.get_text(" ", strip=True)) for c in tr.find_all(["td", "th"])) for tr in table.find_all("tr")]
        table.replace_with(NavigableString("\n\n" + "\n".join(f"| {r} |" for r in rows if r.strip(" |")) + "\n\n"))
    for item in doc.select("li"):
        item.insert(0, NavigableString("\n- "))
    for cap in doc.select("figcaption"):
        cap.replace_with(NavigableString("\n\n[" + re.sub(r"\s+", " ", cap.get_text(" ", strip=True)) + "]\n\n"))
    for level in range(1, 7):
        for h in doc.find_all(f"h{level}"):
            title = re.sub(r"\s+", " ", h.get_text(" ", strip=True))
            h.replace_with(NavigableString(f"\n\n{'#' * level} {title}\n\n"))
    for block in doc.select("p, div, section, li"):
        block.append(NavigableString("\n\n"))
    text = doc.get_text("")
    text = re.sub(r"[ \t]*\n[ \t]*", "\n", text)
    lines, out = text.split("\n"), []
    for line in lines:  # unwrap hard line breaks inside paragraphs, keep tables, lists and headings
        plain = line and not re.match(r"(#|\||- |\$\$|\[)", line)
        if plain and out and out[-1] and not re.match(r"(#|\||\$\$)", out[-1]):
            out[-1] += " " + line
        else:
            out.append(line)
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]{2,}", " ", "\n".join(out))).strip()


def pdf_pages(pdf: Path) -> list[str]:
    with pymupdf.open(pdf) as doc:
        return [page.get_text("text", sort=False) for page in doc]


def pdf_png(pdf: Path, page: int, dpi: int = 130) -> bytes:
    with pymupdf.open(pdf) as doc:
        if not 1 <= page <= len(doc):
            raise ArxivError(f"This PDF has pages 1 to {len(doc)}.")
        return doc[page - 1].get_pixmap(dpi=dpi).tobytes("png")
