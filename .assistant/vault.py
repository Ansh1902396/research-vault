"""The vault: notes, the search index, connections, and the checks a note must pass."""

from __future__ import annotations

import contextlib
import datetime as dt
import json
import os
import re
import shutil
import sqlite3
from collections import Counter
from pathlib import Path

import yaml

import arxiv

ROOT = Path(os.environ.get("RESEARCH_VAULT") or Path(__file__).resolve().parent.parent)
FILES = "Files"  # PDFs, videos and templates: everything that isn't a note
FOLDERS = {"paper": "Papers", "concept": "Concepts", "build": "Builds", "inbox": "Inbox"}
SECTIONS = {
    "paper": ["The problem", "How it works", "Worked example", "The maths, symbol by symbol", "See it move",
              "Results that matter", "Nuances", "Connections", "What you could build", "Check yourself", "Reading guide", "Words to know", "My take"],
    "concept": ["Intuition", "Worked example", "Where it breaks", "Papers that use it", "Related ideas", "My take"],
    "build": ["What each paper gives", "Where they join", "Milestones", "What could go wrong", "Start it", "My take"],
}
MINE = "My take"
LATER = "Read later.md"  # in Inbox: what the user set aside from Discover, not papers waiting to be explained
MARKS = "Highlights"  # what the user marked while reading; theirs, like "My take"
LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
STOP = set("a an and are as at be by can do does for from has have how i in into is it its me my not of on or our so than that the "
           "their them then there these they this to use used uses using was we were what when where which why with would you your "
           "paper papers model models method methods results show shows propose proposed based also such".split())


class VaultError(RuntimeError):
    pass


# ---- notes -------------------------------------------------------------------


def split(text: str) -> tuple[dict, str]:
    if m := re.match(r"---\n(.*?)\n---\n?", text, re.S):
        try:
            return yaml.safe_load(m.group(1)) or {}, text[m.end():]
        except yaml.YAMLError:
            pass
    return {}, text


def join(props: dict, body: str) -> str:
    return "---\n" + yaml.safe_dump(props, sort_keys=False, allow_unicode=True, width=10_000) + "---\n" + body.strip("\n") + "\n"


def section(body: str, name: str) -> str:
    m = re.search(rf"^## {re.escape(name)}[ \t]*\n(.*?)(?=^## |\Z)", body, re.S | re.M)
    return m.group(1).strip() if m else ""


def links(text: str) -> list[str]:
    return list(dict.fromkeys(Path(t.strip()).name.removesuffix(".md") for t in LINK.findall(text)))


def notes() -> list[Path]:
    return [p for p in ROOT.rglob("*.md")
            if not any(part.startswith(".") for part in p.relative_to(ROOT).parts) and p.relative_to(ROOT).parts[0] != FILES]


def find(name: str) -> Path | None:
    """A note by name, vault path, alias or arXiv id."""
    wanted = name.strip().strip("[]").removesuffix(".md")
    every = notes()
    for p in every:
        if wanted.casefold() in (p.stem.casefold(), str(p.relative_to(ROOT).with_suffix("")).casefold()):
            return p
    arxiv_id = arxiv.parse_id(name)
    for p in every:
        props, _ = split(p.read_text())
        if arxiv_id and str(props.get("arxiv")) == arxiv_id:
            return p
        if wanted.casefold() in [str(a).casefold() for a in props.get("aliases") or []]:
            return p
    return None


def paper_notes() -> dict[str, Path]:
    """Paper key (arXiv id or local key) -> its note."""
    out = {}
    for p in (ROOT / "Papers").glob("**/*.md"):
        props, _ = split(p.read_text())
        if key := props.get("arxiv") or props.get("key"):
            out[str(key)] = p
    return out


def topics() -> dict[str, dict[str, list[Path]]]:
    """Topic -> its papers and concepts. Notes without one are under ""."""
    out: dict[str, dict[str, list[Path]]] = {}
    for folder in ("Papers", "Concepts"):
        for p in sorted((ROOT / folder).glob("**/*.md")):
            name = str(split(p.read_text())[0].get("topic") or "").strip()
            out.setdefault(name, {"Papers": [], "Concepts": []})[folder].append(p)
    return dict(sorted(out.items(), key=lambda t: (t[0] == "Foundations", not t[1]["Papers"], t[0].casefold())))


def capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def topic_name(raw: object) -> str:
    """A topic as it is already spelled in the vault, or a tidy new one."""
    name = re.sub(r"\s+", " ", str(raw or "")).strip(" .[]")
    if len(name) > 40:
        raise VaultError("A topic is the name of a field, two or three words long.")
    return next((t for t in topics() if t and plain(t) == plain(name)), capital(name))


def clean_name(title: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r'[\\/:*?"<>|#^\[\]]', " ", title)).strip(" .")[:90]


def short_name(title: str) -> str:
    head = title.split(":")[0].strip()
    return clean_name(head if ":" in title and 2 <= len(head) <= 45 else title)


def write_note(kind: str, title: str, content: str, overwrite: bool = False) -> Path:
    if kind not in FOLDERS:
        raise VaultError(f"kind must be one of {', '.join(FOLDERS)}.")
    title = clean_name(title)
    if not title:
        raise VaultError("The note needs a title.")
    path = ROOT / FOLDERS[kind] / f"{title}.md"
    existing = path if path.exists() else (find(title) if kind != "inbox" else None)
    props, body = split(content)
    if "topic" in props:
        props["topic"] = topic_name(props["topic"])
    if existing and existing.parent.name == FOLDERS[kind]:
        path = existing
        if not overwrite:
            raise VaultError(f"{path.relative_to(ROOT)} already exists. Read it first, then save again with overwrite=true.")
        old_props, old_body = split(path.read_text())
        props = {**old_props, **props, **({"topic": old_props["topic"]} if old_props.get("topic") else {})}  # the user may have filed it
        body = keep_mine(body, old_body)
    elif kind != "inbox":
        body = keep_mine(body, "")
    if kind != "inbox":
        props = {"type": kind, **props}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(join(props, body) if props else body.strip("\n") + "\n")
    return path


def keep_mine(body: str, old: str) -> str:
    """The new text with the user's own sections exactly as they were."""
    for name in (MARKS, MINE):
        body = re.sub(rf"^## {name}[ \t]*\n.*?(?=^## |\Z)", "", body, flags=re.S | re.M).rstrip("\n") + "\n"
    marks = section(old, MARKS)
    return body + (f"\n## {MARKS}\n{marks}\n" if marks else "") + f"\n## {MINE}\n{section(old, MINE)}\n"


def put_section(body: str, name: str, text: str) -> str:
    fresh = f"## {name}\n{text}\n"
    pattern = re.compile(rf"^## {re.escape(name)}[ \t]*\n.*?(?=^## |\Z)", re.S | re.M)
    return pattern.sub(lambda _: fresh, body, count=1) if pattern.search(body) else body.rstrip("\n") + "\n\n" + fresh


def set_props(path: Path, changes: dict) -> dict:
    props, body = split(path.read_text())
    if "topic" in changes:
        changes["topic"] = topic_name(changes["topic"]) or None
    props.update(changes)
    path.write_text(join({k: v for k, v in props.items() if v is not None}, body))
    return props


# ---- papers ------------------------------------------------------------------


class Papers:
    def __init__(self, root: Path = ROOT):
        self.root, self.cache = root, root / ".assistant" / "cache"
        self.client = arxiv.Client(self.cache)
        (root / FILES).mkdir(exist_ok=True)

    def key(self, ref: str) -> str:
        """The key of a paper given an arXiv id or link, a note name, or a key."""
        if arxiv_id := arxiv.parse_id(ref):
            return arxiv_id
        if ref in paper_notes():
            return ref
        if note := find(ref):
            props, _ = split(note.read_text())
            if key := props.get("arxiv") or props.get("key"):
                return str(key)
        raise VaultError(f"No paper called {ref!r} here. Give an arXiv id or link, or the name of a paper note.")

    def pdf(self, key: str) -> Path:
        """The PDF: the vault's copy if there is one, else a cached download that stays out of the vault."""
        name = f"{arxiv.key_for(key)}.pdf"
        kept = self.root / FILES / name
        if kept.exists():
            return kept
        if not arxiv.parse_id(key):
            raise VaultError(f"{FILES}/{name} is missing.")
        return self.client.pdf(key, self.cache / name)

    def pages(self, key: str) -> list[str]:
        path = self.cache / f"{arxiv.key_for(key)}.pages.json"
        if not path.exists():
            path.write_text(json.dumps(arxiv.pdf_pages(self.pdf(key)), ensure_ascii=False))
        return json.loads(path.read_text())

    def pages_at_hand(self, key: str) -> list[str]:
        """The pages if the PDF is already on this machine, else nothing: a lookup shouldn't wait for a download."""
        name = arxiv.key_for(key)
        ready = [self.cache / f"{name}.pages.json", self.root / FILES / f"{name}.pdf", self.cache / f"{name}.pdf"]
        return self.pages(key) if any(p.exists() for p in ready) else []

    def text(self, key: str) -> str:
        if arxiv.parse_id(key) and (html := self.client.html_text(key)):
            return html
        return "\n\n".join(f"## Page {i}\n\n{t}" for i, t in enumerate(self.pages(key), 1))

    def add(self, source: str) -> tuple[Path, bool]:
        """File a paper in the vault and start its note. Returns the note and whether it is new."""
        file = Path(source).expanduser()
        file = file if file.is_absolute() else self.root / file
        is_file = file.suffix.lower() == ".pdf" and file.is_file()
        if is_file:
            key, meta = self._identify(file)
        elif arxiv_id := arxiv.parse_id(source):
            key, meta = arxiv_id, self.client.metadata(arxiv_id)
        else:
            raise VaultError("Give an arXiv id, an arXiv link, or the path of a PDF.")

        kept = self.root / FILES / f"{arxiv.key_for(key)}.pdf"
        if is_file and file.resolve() != kept.resolve():
            # Your own copy may carry highlights, so it is always kept, never replaced.
            dest = kept if not kept.exists() else kept.with_name(f"{kept.stem} (your copy).pdf")
            if file.resolve().is_relative_to(self.root.resolve()) and not dest.exists():
                shutil.move(file, dest)
            elif not dest.exists():
                shutil.copy2(file, dest)
        elif not is_file:
            self.client.pdf(key, kept)

        if note := paper_notes().get(key):
            return note, False
        name = short_name(meta["title"])
        path = self.root / "Papers" / f"{name}.md"
        if path.exists():
            path = path.with_name(f"{name} ({arxiv.key_for(key)}).md")
        today = dt.date.today()
        props = {
            "type": "paper", "title": meta["title"], "aliases": [meta["title"]] if meta["title"] != path.stem else [],
            **({"arxiv": key, "url": f"https://arxiv.org/abs/{key}"} if arxiv.parse_id(key) else {"key": key}),
            "authors": meta["authors"], "year": meta["year"], "venue": meta.get("venue") or meta.get("comment") or "",
            "one_line": "", "topic": "", "status": "new", "added": today, "concepts": [], "pdf": f"[[{kept.name}]]",
        }
        template = self.root / FILES / "Templates" / "Paper.md"
        body = template.read_text() if template.exists() else "\n".join(f"## {s}\n" for s in SECTIONS["paper"])
        path.write_text(join(props, body))
        return path, True

    def _identify(self, file: Path) -> tuple[str, dict]:
        pages = arxiv.pdf_pages(file)
        first = pages[0] if pages else ""
        arxiv_id = arxiv.parse_id(file.name) or next(iter(re.findall(arxiv.STAMP_RE, first)), None)
        if arxiv_id:
            with contextlib.suppress(arxiv.ArxivError):
                return arxiv_id, self.client.metadata(arxiv_id)
        import pymupdf
        with pymupdf.open(file) as doc:
            info = doc.metadata or {}
        lines = [l.strip() for l in first.splitlines() if len(l.strip()) > 8]
        title = (info.get("title") or "").strip()
        title = title if len(title) > 8 and not title.lower().endswith((".dvi", ".doc", ".docx", ".tex")) else (lines[0] if lines else file.stem)
        year = re.search(r"D:(\d{4})", info.get("creationDate") or "")
        authors = [a.strip() for a in re.split(r"[;,]", info.get("author") or "") if a.strip()]
        key = "local-" + re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60]
        return key, {"title": title, "authors": authors, "year": int(year.group(1)) if year else None}

    def waiting(self) -> list[dict]:
        """Papers added to the vault that have no explained note yet."""
        out, have = [], paper_notes()
        for key, path in have.items():
            if split(path.read_text())[0].get("status") == "new":
                out.append({"paper": path.stem, "source": key, "why": "note started, not explained"})
        for pdf in self.root.rglob("*.[pP][dD][fF]"):
            rel = pdf.relative_to(self.root)
            if any(part.startswith(".") for part in rel.parts) or pdf.stem.endswith("(your copy)"):
                continue
            if rel.parts[0] == FILES and pdf.stem in {arxiv.key_for(k) for k in have}:
                continue
            out.append({"paper": pdf.stem, "source": str(rel), "why": "PDF without a note"})
        for md in (self.root / "Inbox").glob("**/*.md"):
            if md.name == LATER:
                continue
            for arxiv_id in dict.fromkeys(arxiv.LINK_RE.findall(md.read_text())):
                if arxiv_id not in have:
                    out.append({"paper": arxiv_id, "source": arxiv_id, "why": f"link in {md.relative_to(self.root)}"})
        return out


# ---- search ------------------------------------------------------------------


def words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9][a-z0-9\-]+", text.lower()) if w not in STOP]


class Index:
    """Full-text search over every note and every paper in the vault, refreshed as files change."""

    def __init__(self, papers: Papers):
        self.papers = papers
        self.path = papers.cache / "index.db"

    @contextlib.contextmanager
    def db(self):
        con = sqlite3.connect(self.path, timeout=20)
        try:
            con.execute("create table if not exists files(path text primary key, stamp real)")
            con.execute("create virtual table if not exists chunks using fts5(path unindexed, kind unindexed, title, heading, body, tokenize='porter unicode61')")
            yield con
            con.commit()
        finally:
            con.close()

    def refresh(self) -> None:
        want: dict[str, tuple[float, str, str, Path | None]] = {}
        for p in notes():
            want[str(p.relative_to(ROOT))] = (p.stat().st_mtime, "note", p.stem, p)
        for key, note in paper_notes().items():
            want[f"paper:{key}"] = (1.0, "paper", note.stem, None)
        with self.db() as con:
            con.execute("begin immediate")
            have = dict(con.execute("select path, stamp from files"))
            for path in have.keys() - want.keys():
                con.execute("delete from chunks where path=?", (path,))
                con.execute("delete from files where path=?", (path,))
            for path, (stamp, kind, title, file) in want.items():
                if have.get(path) == stamp:
                    continue
                try:
                    text = split(file.read_text())[1] if file else self.papers.text(path.removeprefix("paper:"))
                except (arxiv.ArxivError, VaultError, OSError):
                    continue  # offline or file gone: try again next time
                con.execute("delete from chunks where path=?", (path,))
                con.executemany("insert into chunks values(?,?,?,?,?)", [(path, kind, title, h, b) for h, b in chunks(text)])
                con.execute("insert or replace into files values(?,?)", (path, stamp))

    def search(self, query: str, where: str = "all", limit: int = 8, skip: str = "") -> list[dict]:
        self.refresh()
        terms = list(dict.fromkeys(words(query)))[:24]
        if not terms:
            return []
        match = " OR ".join(f'"{t}"' for t in terms)
        sql = ("select path, kind, title, heading, snippet(chunks, 4, '', '', ' … ', 60), bm25(chunks, 0, 0, 8, 4, 1) s from chunks "
               "where chunks match ? and title != ? " + ("and kind = ? " if where != "all" else "") + "order by s limit ?")
        args = [match, skip, *([where.rstrip("s")] if where != "all" else []), limit * 4]
        with self.db() as con:
            rows = con.execute(sql, args).fetchall()
        out, per = [], Counter()
        for path, kind, title, heading, snip, score in rows:
            if per[path] < 3 and len(out) < limit:  # don't let one paper fill the page
                per[path] += 1
                out.append({"in": path, "kind": kind, "title": title, "heading": heading, "text": re.sub(r"\s+", " ", snip), "score": round(-score, 2)})
        return out


def chunks(text: str, size: int = 1600) -> list[tuple[str, str]]:
    out, heading = [], ""
    for part in re.split(r"(?m)^(?=#{1,6} )", text):
        if m := re.match(r"#{1,6} (.+)", part):
            heading, part = m.group(1).strip(), part[m.end():]
        block = ""
        for para in part.split("\n\n"):
            if block and len(block) + len(para) > size:
                out.append((heading, block.strip()))
                block = ""
            block += para + "\n\n"
        if block.strip():
            out.append((heading, block.strip()))
    return out


# ---- connections -------------------------------------------------------------


def connections(name: str, index: Index) -> dict:
    path = find(name)
    if not path:
        raise VaultError(f"No note called {name!r}.")
    texts = {p.stem: p.read_text() for p in notes()}
    folder = {p.stem: p.parent.name for p in notes()}
    out_links = {stem: {l for l in links(t) if l in texts} for stem, t in texts.items()}
    me = path.stem
    mine = out_links[me]
    back = sorted(s for s, ls in out_links.items() if me in ls and folder[s] != ROOT.name)
    shared = {}
    for other, ls in out_links.items():
        common = {c for c in mine & ls if folder.get(c) == "Concepts"}
        if other != me and folder[other] == "Papers" and common:
            shared[other] = sorted(common)
    counts = Counter(words(split(texts[me])[1]))
    probe = " ".join([me] + [w for w, _ in counts.most_common(20)])
    alike = []
    for hit in index.search(probe, limit=20, skip=me):
        if hit["title"] not in alike and folder.get(hit["title"]) in ("Papers", "Concepts", "Builds"):
            alike.append(hit["title"])
    return {
        "links_to": sorted(mine), "linked_from": back, "papers_sharing_concepts": shared,
        "similar_but_not_linked": [t for t in alike if t not in mine and t not in back][:6],
        "links_to_missing_notes": [l for l in links(texts[me]) if l not in texts and not Path(l).suffix],
    }


# ---- checks ------------------------------------------------------------------


def numbers(text: str) -> set[str]:
    text = re.sub(r"\[\[.*?\]\]|\(https?://\S+\)|`[^`]*`|\b\d{4}\.\d{4,5}\b", " ", text)  # not in links, code marks or arXiv ids
    found = re.findall(r"(?<![\w.])\d[\d,]*(?:\.\d+)?", text)
    return {n.rstrip(",").replace(",", "") for n in found if "." in n or len(n.replace(",", "")) >= 3}


def check(path: Path, papers: Papers) -> list[str]:
    """What still needs fixing in a note. An empty list means it passes."""
    props, body = split(path.read_text())
    kind = props.get("type")
    if kind not in SECTIONS:
        return []
    problems = []
    for name in SECTIONS[kind]:
        if not re.search(rf"^## {re.escape(name)}[ \t]*$", body, re.M):
            problems.append(f"Missing section: ## {name}")
        elif name != MINE and not section(body, name):
            problems.append(f"Empty section: ## {name}")
    if not str(props.get("one_line") or "").strip():
        problems.append("Property one_line is empty.")
    if kind != "build" and not str(props.get("topic") or "").strip():
        problems.append(f"Property topic is empty. In use: {', '.join(t for t in topics() if t) or 'none yet'}. Pick the one that fits, or name a new field.")
    if body.replace("\\$", "").replace("$$", "").count("$") % 2:
        problems.append("An equation is not closed: odd number of $ signs.")
    stems = {p.stem for p in notes()}
    if missing := [l for l in links(body + str(props.get("concepts") or "")) if l not in stems and not Path(l).suffix]:
        problems.append("Links to notes that don't exist yet (create them or unlink): " + ", ".join(dict.fromkeys(missing)))
    for name in re.findall(r"```explainer[ \t]*\n(.+)", body):
        if not (ROOT / ".assistant" / "built" / f"{name.strip()}.html").is_file():
            problems.append(f"Explainer not found: {name.strip()}. The block holds just the explainer's name.")
    if kind == "paper":
        try:
            key = papers.key(path.stem)
            source = papers.text(key) + "\n" + "\n".join(papers.pages(key))
            known = numbers(source) | {str(props.get("year"))}
            for name in ("Results that matter", "Nuances", "Reading guide"):
                if strange := sorted(n for n in numbers(section(body, name)) if n not in known):
                    problems.append(f"In '{name}', numbers that are not in the paper: {', '.join(strange)}. Fix them, or say how you worked them out in `code` marks.")
        except (arxiv.ArxivError, VaultError) as e:
            problems.append(f"Could not check numbers against the paper: {e}")
        for name in ("How it works", "Results that matter", "Nuances"):
            if section(body, name) and not re.search(r"§|\bp\. ?\d|Table \d|Fig(?:ure|\.) ?\d|Appendix|Eq\. ?\(?\d", section(body, name)):
                problems.append(f"'{name}' never says where in the paper to look (§, Table, Figure or page).")
        problems += guide_faults(section(body, "Reading guide"), path.stem, papers)
        if not props.get("concepts"):
            problems.append("Property concepts is empty: link at least one idea.")
    return problems


def guide_faults(text: str, name: str, papers: Papers) -> list[str]:
    """Reading-guide headings must name real sections, or the guide never shows up beside the paper."""
    import reader
    if not text:
        return []
    try:
        sections = json.loads(reader.build(papers, papers.key(name)).read_text())["sections"]
    except (arxiv.ArxivError, VaultError, OSError) as e:
        return [f"Could not check the reading guide against the paper: {e}"]
    label = lambda s: re.sub(r"<[^>]+>|&\w+;", "", f"{s['n']} {s['title']}").strip()
    names = {k for s in sections for k in (s["n"], plain(s["title"])) if k}
    heads = re.findall(r"(?m)^### (.+)$", text)
    found = {k for h in heads for k in (h.split()[0].rstrip("."), plain(h), plain(h.partition(" ")[2])) if k in names}
    out = []
    if lost := [h for h in heads if not {h.split()[0].rstrip("."), plain(h)} & names]:
        out.append(f"Reading guide headings that match no section: {', '.join(lost)}. The paper has: {'; '.join(label(s) for s in sections)}")
    bare = [label(s) for s in sections if s["n"] and s["n"][0].isdigit() and s["level"] <= 2 and len(s.get("html", "x" * 999)) > 900
            and s["n"] not in found and plain(s["title"]) not in found]
    if bare:
        out.append(f"Sections with no reading guide: {'; '.join(bare)}")
    return out


def plain(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", re.sub(r"<[^>]+>", "", title).lower()).strip()
