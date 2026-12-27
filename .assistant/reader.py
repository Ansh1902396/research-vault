"""Turns a paper into a page that can be read inside Obsidian: clean text, equations, tables and sharp figures.

Papers with a web version become text. Papers that only exist as a PDF become page images with selectable words.
The result is rebuilt whenever VERSION changes, and lives in .assistant/cache/pages/<key>/.
"""

from __future__ import annotations

import html as H
import json
import re
from pathlib import Path
from urllib.parse import urljoin, urlparse

import pymupdf
from bs4 import BeautifulSoup, NavigableString, Tag

import arxiv
import vault

VERSION = 5
IMAGE_HOSTS = {"arxiv.org", "ar5iv.labs.arxiv.org", "ar5iv.org", "export.arxiv.org"}
IMAGE_TYPES = {b"\x89PNG": ".png", b"\xff\xd8\xff": ".jpg", b"GIF8": ".gif", b"RIFF": ".webp"}
SAME = {"p", "ul", "ol", "li", "sub", "sup", "blockquote", "pre", "code", "dl", "dt", "dd", "br"}
CAPTION = re.compile(r"\s*((?:Figure|Fig\.|Table|Algorithm)\s*[A-Z]?\.?\d+)\s*[:.]?\s*", re.I)


def folder(papers: vault.Papers, key: str) -> Path:
    return papers.cache / "pages" / arxiv.key_for(key)


def build(papers: vault.Papers, key: str, fresh: bool = False) -> Path:
    """The paper's page.json, made if it is missing or old."""
    out = folder(papers, key)
    page = out / "page.json"
    if page.exists() and not fresh and json.loads(page.read_text()).get("version") == VERSION:
        return page
    out.mkdir(parents=True, exist_ok=True)
    source = papers.client.source(key) if arxiv.parse_id(key) else None
    data = Web(papers, key, source, out).read() if source else {}
    if len(data.get("sections", [])) < 3:  # a broken conversion is worse than the real pages
        data = scan(papers.pdf(key), out)
    tmp = page.with_suffix(".part")
    tmp.write_text(json.dumps({"version": VERSION, "key": key, **data}, ensure_ascii=False))
    tmp.rename(page)
    return page


# ---- papers with a web version ------------------------------------------------


class Web:
    def __init__(self, papers: vault.Papers, key: str, source: dict, out: Path):
        self.papers, self.key, self.out = papers, key, out
        soup = BeautifulSoup(source["html"], "lxml")
        home = soup.find("base", href=True)
        self.url = urljoin(source["url"], home["href"]) if home else source["url"]
        self.doc = soup.select_one("article.ltx_document") or soup.select_one(".ltx_document")
        self.sections: list[dict] = []
        try:
            self.pdf = pymupdf.open(papers.pdf(key))
        except (arxiv.ArxivError, vault.VaultError, OSError):
            self.pdf = None

    def read(self) -> dict:
        if not self.doc:
            return {}
        for junk in self.doc.select("script, style, nav, button, .ltx_page_footer, .ltx_ERROR, .ltx_role_newpage, .ltx_authors"):
            junk.decompose()
        refs = {b["id"]: self.reference(b) for b in self.doc.select(".ltx_bibitem[id]")}
        if abstract := self.doc.select_one(".ltx_abstract"):
            for h in abstract.select(".ltx_title"):
                h.decompose()
            self.sections.append({"id": "abstract", "n": "", "title": "Abstract", "level": 1, "html": self.inside(abstract)})
        for section in self.doc.find_all("section", recursive=False):
            if "ltx_bibliography" not in section["class"]:
                self.section(section, 1)
        self.settle_links()
        return {"mode": "text", "sections": self.sections, "refs": refs, "pages": len(self.pdf) if self.pdf else 0}

    def settle_links(self) -> None:
        """Part (b) of a figure isn't a place of its own here, so links to it go to the figure."""
        places = {s["id"] for s in self.sections} | {i for s in self.sections for i in re.findall(r'data-id="([^"]+)"', s["html"])}
        def fix(m):
            to = m.group(1)
            while to not in places and "." in to:
                to = to.rpartition(".")[0]
            return f'data-to="{to if to in places else m.group(1)}"'
        for s in self.sections:
            s["html"] = re.sub(r'data-to="([^"]+)"', fix, s["html"])

    def reference(self, item: Tag) -> dict:
        blocks = [clean(b) for b in item.select(".ltx_bibblock")]
        text = " ".join(b for b in blocks if b) or clean(item)
        found = arxiv.LINK_RE.search(text)
        tag = item.select_one(".ltx_tag_bibitem")
        return {"tag": clean(tag) if tag else "", "text": text, "title": blocks[1].rstrip(".") if len(blocks) > 1 else "", "arxiv": found.group(1) if found else ""}

    def section(self, el: Tag, level: int) -> None:
        head = next((c for c in el.find_all(re.compile("^h[1-6]$"), recursive=False)), None)
        number, title = "", ""
        if head:
            if tag := head.select_one(".ltx_tag"):
                number = clean(tag).rstrip(".")
                tag.extract()
            title = self.inline(head).strip()
            head.extract()
        number = re.sub(r"^(Section|Appendix)\s+", "", number)
        if not number and (m := re.fullmatch(r"(?:Appendix\s+)?([A-Z](?:\.\d+)*)\.?(?:\s+(.+))?", title)) and (m.group(2) is None or "." in m.group(1)):
            number, title = m.group(1), m.group(2) or "Appendix"  # a number typed by hand
        entry = {"id": el.get("id", f"s{len(self.sections)}"), "n": number, "title": title, "level": level, "html": ""}
        self.sections.append(entry)
        for child in el.children:
            if isinstance(child, Tag) and child.name == "section":
                if "ltx_paragraph" in child.get("class", []) or "ltx_subparagraph" in child.get("class", []):
                    entry["html"] += self.paragraph(child)
                elif "ltx_bibliography" not in child.get("class", []):
                    self.section(child, level + 1)
            else:
                entry["html"] += self.node(child)

    def paragraph(self, el: Tag) -> str:
        head = el.find(re.compile("^h[1-6]$"), recursive=False)
        title = self.inline(head.extract()).strip() if head else ""
        body = self.inside(el)
        return body.replace("<p>", f'<p><b class="run">{title}</b> ', 1) if title and "<p>" in body else (f"<h4>{title}</h4>" if title else "") + body

    # Only these tags leave here, with only attributes written below. Everything else is text.
    def node(self, el) -> str:
        if isinstance(el, NavigableString):
            return H.escape(str(el), quote=False) if type(el) is NavigableString else ""
        cls = set(el.get("class", []))
        name = el.name
        if name == "math":
            return tex(el)
        if name in ("svg", "object", "iframe", "form", "input", "annotation"):
            return ""
        if name == "table" and cls & {"ltx_equation", "ltx_equationgroup", "ltx_eqn_table"}:
            return self.equation(el)
        if name == "figure" or "ltx_float" in cls:
            return self.figure(el)
        if name == "table" or "ltx_tabular" in cls:
            return self.table(el)
        if name == "img":
            return self.image(el)
        if name == "cite":
            return self.inline(el)
        if "ltx_note" in cls:
            content = el.select_one(".ltx_note_content") or el
            for mark in content.select(".ltx_note_mark, .ltx_tag_note, .ltx_note_type"):
                mark.extract()
            return f'<button class="note" data-id="{H.escape(el.get("id", ""))}">note</button><span class="note-text">{self.inline(content).strip()}</span>'
        if name == "a":
            return self.link(el)
        if "ltx_tag_item" in cls:
            return ""
        if re.fullmatch("h[1-6]", name):
            return f"<h4>{self.inline(el)}</h4>"
        inner = self.inside(el)
        if "ltx_font_typewriter" in cls and name == "span":
            return f"<code>{inner}</code>"
        if "ltx_font_bold" in cls or name in ("b", "strong"):
            return f"<b>{inner}</b>"
        if "ltx_font_italic" in cls or name in ("i", "em"):
            return f"<i>{inner}</i>"
        return f"<{name}>{inner}</{name}>" if name in SAME else inner

    def inside(self, el: Tag) -> str:
        return "".join(self.node(c) for c in el.children)

    def inline(self, el: Tag) -> str:
        return re.sub(r"</?(p|ul|ol|li|h4)>", " ", self.inside(el))

    def link(self, a: Tag) -> str:
        href, text = a.get("href", ""), self.inside(a)
        if m := re.search(r"#(bib\.[\w.\-]+)$", href):
            return f'<a class="cite" data-ref="{H.escape(m.group(1))}">{text}</a>'
        if m := re.search(r"#([\w.\-]+)$", href):
            return f'<a class="jump" data-to="{H.escape(m.group(1))}">{text}</a>'
        if urlparse(href).scheme in ("http", "https"):
            return f'<a class="external-link" href="{H.escape(href)}">{text}</a>'
        return text

    def equation(self, el: Tag) -> str:
        rows, number, ids = [], "", [el.get("id", "")]
        for tr in el.find_all("tr"):
            if tag := tr.select_one(".ltx_tag_equation"):
                number = clean(tag)
                tag.extract()
            ids.append(tr.parent.get("id", ""))
            cells = [" ".join(raw(m) for m in td.find_all("math")) or H.unescape(clean(td)) for td in tr.find_all("td")]
            cells = [c for c in cells if c.strip()]
            if cells:
                rows.append((cells, number, next((i for i in reversed(ids) if i), "")))
                number = ""
        if len(rows) > 1 and not any(n for _, n, _ in rows[:-1]):  # one equation set over several lines
            body = r" \\ ".join(" & ".join(c) for c, _, _ in rows)
            rows = [([rf"\begin{{aligned}} {body} \end{{aligned}}"], rows[-1][1], rows[0][2])]
        return "".join(block(" ".join(c), n, i) for c, n, i in rows)

    def table(self, el: Tag) -> str:
        head, body = "", ""
        for tr in el.select("tr, .ltx_tr") or []:
            cells, heads = "", 0
            for td in tr.find_all(["td", "th"]) or tr.select(".ltx_td"):
                cls = td.get("class", [])
                heads += "ltx_th_column" in cls
                span = "".join(f' {k}="{int(td[k])}"' for k in ("colspan", "rowspan") if str(td.get(k, "")).isdigit() and td[k] != "1")
                side = "l" if "ltx_align_left" in cls else "r" if "ltx_align_right" in cls else "c"
                kind = "th" if "ltx_th" in cls or td.name == "th" else "td"
                cells += f'<{kind} class="{side}"{span}>{self.inline(td).strip()}</{kind}>'
            if heads and not body:
                head += f"<tr>{cells}</tr>"
            elif cells:
                body += f"<tr>{cells}</tr>"
        return f'<div class="table"><table>{f"<thead>{head}</thead>" if head else ""}<tbody>{body}</tbody></table></div>'

    def figure(self, el: Tag) -> str:
        own = next((c for c in el.select("figcaption") if c.find_parent(["figure"]) in (el, None)), None)
        label = CAPTION.match(clean(own)) if own else None
        inner = [f for f in el.find_all("figure") if f.find_parent("figure") is el]
        if not label and inner:
            return f'<span data-id="{H.escape(el.get("id", ""))}"></span>' + "".join(self.figure(f) for f in inner)
        caption = self.caption(own) if own else ""
        name = re.sub(r"\s+", " ", label.group(1)) if label else ""
        where = self.locate(name) if name else None
        if not name.lower().startswith("table") and where and (crop := self.crop(*where)):
            content = crop
        else:
            if own:
                own.extract()
            content = self.inside(el)
        if not content.strip() and not caption:
            return ""
        page = f' data-page="{where[0] + 1}"' if where else ""
        kind = "table-figure" if name.lower().startswith("table") else "figure"
        return f'<figure data-id="{H.escape(el.get("id", ""))}" class="{kind}"{page}>{content}<figcaption>{caption}</figcaption></figure>'

    def caption(self, el: Tag) -> str:
        text = self.inline(el).strip()
        m = CAPTION.match(BeautifulSoup(text, "lxml").get_text())
        plain = re.sub(r"^\s*(?:<[^>]+>\s*)*", "", text) if m else text
        if m and plain.lower().startswith(m.group(1).lower()[:4]):
            rest = re.sub(rf"^{re.escape(m.group(1))}\s*(?:</\w+>)?\s*[:.]?\s*(?:</\w+>)?\s*", "", re.sub(r"\s+", " ", plain))
            return f"<b>{H.escape(m.group(1))}</b> {rest}"
        return text

    def image(self, el: Tag) -> str:
        src = el.get("src", "")
        named = re.match(rf"{re.escape(self.key)}(v\d+)?/", src)  # some papers name their own folder, others count from it
        url = urljoin(urljoin(self.url, "/html/") if named else self.url.rstrip("/") + "/", src)
        if urlparse(url).hostname not in IMAGE_HOSTS:
            return ""
        stem = re.sub(r"[^\w\-]+", "-", urlparse(url).path.rsplit("/", 1)[-1])[:60]
        if not (have := next(self.out.glob(f"web-{stem}.*"), None)):
            data = self.papers.client.image(url)
            kind = next((ext for magic, ext in IMAGE_TYPES.items() if data.startswith(magic)), None)
            if not kind:
                return ""
            have = self.out / f"web-{stem}{kind}"
            have.write_bytes(data)
        size = pymupdf.Pixmap(str(have))
        return f'<img data-file="{have.name}" width="{size.width}" height="{size.height}">'

    def locate(self, name: str) -> tuple[int, pymupdf.Rect] | None:
        """The page and place of a caption in the PDF."""
        want = re.compile(re.escape(name).replace(r"\ ", r"\s*") + r"\s*[:.|]", re.I)
        for i, page in enumerate(self.pdf or []):
            for b in page.get_text("blocks"):
                if want.match(b[4].strip()):
                    return i, pymupdf.Rect(b[:4])
        return None

    def crop(self, number: int, caption: pymupdf.Rect) -> str:
        page = self.pdf[number]
        rect = around(page, caption)
        if not rect:
            return ""
        file = f"fig-{number + 1}-{round(caption.y0)}.png"
        page.get_pixmap(dpi=250, clip=rect).save(self.out / file)
        return f'<img data-file="{file}" width="{round(rect.width * 1.45)}" height="{round(rect.height * 1.45)}">'


def around(page: pymupdf.Page, caption: pymupdf.Rect) -> pymupdf.Rect | None:
    """The drawing a caption belongs to: the artwork just above it (or just below), with its labels."""
    column = pymupdf.Rect(caption.x0 - 4, 0, caption.x1 + 4, page.rect.height)
    blocks = [(pymupdf.Rect(b[:4]), len(re.findall(r"[^\W\d_]{3,}", b[4])), b[4]) for b in page.get_text("blocks") if b[6] == 0]  # place, real words, text
    prose = [r for r, words, text in blocks if r != caption and (words > 18 or CAPTION.match(text))]  # what a drawing may not grow into
    margin = min((r.x0 for r, words, _ in blocks if words > 12), default=0)
    middle = page.rect.width / 2
    side = lambda r: -1 if r.x1 < middle else 1 if r.x0 > middle else 0
    pair = side(caption) and any(CAPTION.match(text) and side(r) == -side(caption) and abs(r.y0 - caption.y0) < 80 for r, _, text in blocks)
    drawn = page.get_drawings()
    if pair:                                                      # two figures side by side: only this one's drawing
        drawn = [d for d in drawn if side(d["rect"]) == side(caption)]
    art = [pymupdf.Rect(r) for r in page.cluster_drawings(drawings=drawn)]
    art += [r for img in page.get_images() for r in page.get_image_rects(img[0]) if not pair or side(r) == side(caption)]
    every = [r for r in art if r.width > 6 and r.height > 6 and r.height < page.rect.height * .9]
    for above in (True, False):
        edge = caption.y0 if above else caption.y1
        half = pymupdf.Rect(0, 0, page.rect.width, edge) if above else pymupdf.Rect(0, edge, page.rect.width, page.rect.height)
        art = [r & half for r in every if (r & half).height > 6]  # an invisible background may reach under the caption
        near = sorted((r for r in art if r.x0 < column.x1 and r.x1 > column.x0 and (r.y1 <= edge + 8 if above else r.y0 >= edge - 8)),
                      key=lambda r: abs((r.y1 if above else r.y0) - edge))
        if not near or abs((near[0].y1 if above else near[0].y0) - edge) > 60:
            continue
        box, grew = pymupdf.Rect(near[0]), True
        while grew:
            grew = False
            for r in art:
                gap = max(box.y0 - r.y1, r.y0 - box.y1, 0)
                side = max(box.x0 - r.x1, r.x0 - box.x1, 0)
                outside = r.y1 > edge + 8 if above else r.y0 < edge - 8
                beside = min(box.y1, r.y1) - max(box.y0, r.y0) > .5 * min(box.height, r.height)
                if r in box or outside or gap > 64 or side > (110 if beside else 60) or any(p.intersects(box | r) and not p.intersects(box) for p in prose):
                    continue
                box |= r
                grew = True
        if caption.height > 18 and any(p.intersects(box) for p in prose):  # text wraps around it: keep to the caption's column
            box = box & pymupdf.Rect(caption.x0, 0, caption.x1, page.rect.height)
        near_box = box + (-16, -16, 16, 16)
        for b in page.get_text("dict")["blocks"]:
            for line in b.get("lines", []):
                r = pymupdf.Rect(line["bbox"])
                middle = (r.x0 + r.x1) / 2
                label = box.x0 - 16 < middle < box.x1 + 16 and r.width < box.width + 60 and near_box.y0 < r.y0 and r.y1 <= (edge + 2 if above else near_box.y1)
                if (r in near_box or label) and not any(r in p for p in prose):
                    box |= r
        box = (box + (-4, -4, 4, 4)) & page.rect
        if above:
            box.y1 = min(box.y1, edge - 1)
            low = box.y0                                          # text and headings from the page's margin aren't part of the figure
            for r, words, _ in sorted(blocks, key=lambda b: b[0].y0):
                if abs(r.x0 - margin) < 3 and r.x1 > box.x0 + 8 and box.y0 <= r.y1 < edge - 40 and (words > 12 or (low > box.y0 and words > 1 and r.y0 - low < 40)):
                    low = r.y1 + 3
            box.y0 = low
        if box.width > 40 and box.height > 30:
            return box
    return None


def clean(el: Tag) -> str:
    return re.sub(r"\s+", " ", el.get_text(" " if el.name == "li" else "")).strip()


def raw(math: Tag) -> str:
    source = math.get("alttext") or math.get_text(" ", strip=True)
    source = re.sub(r"(?<!\\)%.*?(\n|$)", " ", source)  # LaTeXML leaves line comments in
    return re.sub(r"\s+", " ", source).replace(r"\displaystyle", "").strip()


def tex(math: Tag) -> str:
    source = raw(math)
    if math.get("display") == "block":
        return block(source)
    return f'<span class="tex" data-tex="{H.escape(source)}"></span>'


def block(source: str, number: str = "", anchor: str = "") -> str:
    return f'<div class="tex block" data-id="{H.escape(anchor)}" data-tex="{H.escape(source)}" data-n="{H.escape(number)}"></div>'


# ---- papers that are only a PDF -----------------------------------------------


def scan(pdf: Path, out: Path) -> dict:
    pages, sections = [], []
    with pymupdf.open(pdf) as doc:
        toc = [(level, title, page) for level, title, page in doc.get_toc() if page > 0]
        for i, page in enumerate(doc, 1):
            file = f"page-{i}.png"
            page.get_pixmap(dpi=170).save(out / file)
            words = page.get_text("dict")["blocks"]
            lines = [[*(round(v, 1) for v in l["bbox"]), "".join(s["text"] for s in l["spans"])] for b in words for l in b.get("lines", [])]
            lines = [l for l in lines if l[4].strip()]
            pages.append({"img": file, "w": page.rect.width, "h": page.rect.height, "lines": lines})
            if not toc:
                sections += [{**h, "page": i} for h in headings(words)]
        for level, title, number in toc:
            m = re.match(r"((?:\d+|[A-Z])(?:\.\d+)*)\.?\s+(.+)", title)
            sections.append({"id": f"s{len(sections)}", "n": m.group(1) if m else "", "title": H.escape(m.group(2) if m else title), "level": level, "page": number})
    first = next((i for i, s in enumerate(sections) if s["n"][:1].isdigit()), len(sections))
    if not toc:  # "A Study of Codecs" before section 1 is the paper's title, not Appendix A
        sections = [s for i, s in enumerate(sections) if i > first or not s["n"][:1].isalpha()]
    for i, s in enumerate(sections):
        s["id"] = f"s{i}"
    return {"mode": "pages", "sections": sections, "refs": {}, "pages": pages}


def headings(blocks: list) -> list[dict]:
    found = []
    for b in blocks:
        for l in b.get("lines", [])[:1]:
            text = re.sub(r"\s+", " ", " ".join(s["text"] for s in l["spans"])).strip()
            strong = all("bold" in s["font"].lower() or "medi" in s["font"].lower() or s["flags"] & 16 for s in l["spans"] if s["text"].strip())
            m = re.fullmatch(r"((?:\d{1,2}|[A-H])(?:\.\d{1,2}){0,2})\.?\s+([A-Z][^.]{2,80})", text)
            if m and strong:
                found.append({"n": m.group(1), "title": H.escape(m.group(2)), "level": m.group(1).count(".") + 1})
            elif strong and text.lower() in ("abstract", "introduction", "conclusion", "references", "appendix"):
                found.append({"n": "", "title": H.escape(text), "level": 1})
    return found
