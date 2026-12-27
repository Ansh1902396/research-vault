"""What's worth reading outside the vault: trending papers, new ones near the user's own, and good engineering blogs.

`sources.json` says what is followed, in sections. The latest fetch is kept in the cache, so the page opens at once
and a site that is down never empties its part.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import fcntl
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup
from lxml import etree

import arxiv
import vault

FRESH = 6 * 3600        # seconds before a look is worth repeating
POST_DAYS, PAPER_DAYS, TREND_DAYS = 45, 120, 12
PER_SOURCE, PER_TOPIC, TRENDING = 8, 12, 30
BIGGEST = 12_000_000    # bytes: some blogs put every post they ever wrote in one feed
GUESSES = ["feed", "rss.xml", "feed.xml", "atom.xml", "index.xml", "rss"]


def sources_path() -> Path:
    return vault.ROOT / ".assistant" / "sources.json"


def sections() -> list[dict]:
    try:
        return json.loads(sources_path().read_text())["sections"]
    except FileNotFoundError:
        return []
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        raise vault.VaultError(f".assistant/sources.json can't be read: {e}") from e


def replace(path: Path, data: dict, indent: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f"{path.name}.{os.getpid()}.part")
    part.write_text(json.dumps(data, ensure_ascii=False, indent=indent) + "\n")
    part.replace(path)


# ---- reading what sites send ---------------------------------------------------


def flat(text: str | None) -> str:
    """Plain text on one line, whatever markup it came with."""
    text = text or ""
    if "<" in text or "&" in text:
        text = BeautifulSoup(text, "html.parser").get_text(" ")
    return re.sub(r"\s+", " ", text).strip()


def short(text: str, most: int = 220) -> str:
    """The first sentence or two, never cut inside a word."""
    text = re.sub(r"\s*(The post .{0,200} appeared first on .*|Continue reading.*|Read more.*)$", "", flat(text))
    if len(text) <= most:
        return text
    ends = [m.end() for m in re.finditer(r"[.!?](?=\s)", text[:most])]
    if ends and ends[-1] > most * .35:
        return text[:ends[-1]]
    return text[:most].rsplit(" ", 1)[0].rstrip(",;:– ") + "…"


def tidy(text: str | None) -> str:
    """A paper's title or abstract without the bits of LaTeX that listings leave in."""
    text = flat(text)
    text = re.sub(r"\\(?:emph|text\w*|math\w+)\{([^{}]*)\}", r"\1", text)
    text = re.sub(r"\s*\^\s*\{?\\?circ\}?", "°", text)
    for mark, plain in (("\\times", "×"), ("\\sim", "~"), ("\\pm", "±"), ("\\%", "%"), ("\\&", "&"), ("---", "—"), ("--", "–"), ("``", "“"), ("''", "”")):
        text = text.replace(mark, plain)
    return re.sub(r"\$([^$]{1,60})\$", r"\1", text)


def when(text: str | None) -> str:
    """A date as 2026-12-23, or nothing."""
    text = (text or "").strip()
    with contextlib.suppress(ValueError):
        return dt.date.fromisoformat(text[:10]).isoformat()
    with contextlib.suppress(ValueError, TypeError, IndexError):
        return parsedate_to_datetime(text).date().isoformat()
    return ""


def web(url: str | None) -> str:
    """A web address, or nothing: feeds are other people's text, so any other kind of link is dropped."""
    url = (url or "").strip()
    if not re.match(r"https?://[^\s/]+\.[^\s/]+", url, re.I):
        return ""
    page, _, query = url.partition("?")
    kept = "&".join(q for q in query.split("&") if q and not re.match(r"utm_\w+=|source=rss", q))   # tags that only track the click
    return f"{page}?{kept}" if kept else page


def read_feed(content: bytes, base: str = "") -> tuple[str, list[dict]]:
    """An RSS or Atom feed as its name and its posts."""
    root = etree.fromstring(content, etree.XMLParser(recover=True, resolve_entities=False, no_network=True, huge_tree=False))
    if root is None:
        return "", []
    name = lambda e: etree.QName(e).localname if isinstance(e.tag, str) else ""
    text = lambda e, *tags: next((c.text for t in tags for c in e if name(c) == t and (c.text or "").strip()), "")
    posts = []
    for e in root.iter():
        if name(e) not in ("item", "entry"):
            continue
        links = [c for c in e if name(c) == "link"]
        link = next((c.get("href") for c in links if c.get("href") and c.get("rel", "alternate") == "alternate"), None) or text(e, "link", "guid", "id")
        url, title = web(urljoin(base, link.strip())), flat(text(e, "title"))
        if url and title:
            posts.append({"title": title[:200], "url": url, "date": when(text(e, "pubDate", "published", "date", "updated")),
                          "says": short(text(e, "description", "summary") or text(e, "encoded", "content")[:4000])})
    top = root if name(root) == "feed" else next((c for c in root.iter() if name(c) == "channel"), root)
    return flat(text(top, "title")), posts


def fetch(url: str) -> tuple[bytes, str]:
    with httpx.stream("GET", url, headers=arxiv.HEADERS, timeout=12, follow_redirects=True) as r:
        if r.status_code != 200:
            raise vault.VaultError(f"answered {r.status_code}")
        got = bytearray()
        for chunk in r.iter_bytes():
            got += chunk
            if len(got) > BIGGEST:
                raise vault.VaultError("sent far more than a feed should")
        return bytes(got), str(r.url)


# ---- the kinds of source ---------------------------------------------------------


def ago(days: int) -> str:
    return (dt.date.today() - dt.timedelta(days=days)).isoformat()


def posts(source: dict) -> list[dict]:
    _, found = read_feed(*fetch(source["feed"]))
    if not found:
        raise vault.VaultError("has no posts in its feed")
    today = dt.date.today().isoformat()
    dated = sorted((p for p in found if ago(365) <= (p["date"] or today) <= ago(-2)), key=lambda p: p["date"], reverse=True)
    recent = [p for p in dated if (p["date"] or today) >= ago(POST_DAYS)] or dated[:2]      # someone who writes rarely still shows
    return [{**p, "id": p["url"], "kind": "post", "source": source["name"]} for p in recent[:PER_SOURCE]]


def trending() -> list[dict]:
    """The papers people voted for on Hugging Face this week and last."""
    out = {}
    for back in (0, 7):
        year, week, _ = (dt.date.today() - dt.timedelta(days=back)).isocalendar()
        content, _ = fetch(f"https://huggingface.co/api/daily_papers?week={year}-W{week:02d}&limit=50")
        for row in json.loads(content):
            p = row["paper"]
            if (listed := when(p.get("submittedOnDailyAt") or row.get("publishedAt"))) < ago(TREND_DAYS) or not arxiv.parse_id(p["id"]):
                continue
            out[p["id"]] = {**paper(p["id"], p["title"], [a["name"] for a in p.get("authors") or []], listed, p.get("summary"), p.get("ai_summary")),
                            "source": (p.get("organization") or {}).get("fullname") or "", "votes": p.get("upvotes") or 0,
                            "stars": p.get("githubStars") or 0, "code": web(p.get("githubRepo"))}
    return sorted(out.values(), key=lambda p: -p["votes"])[:TRENDING]


def paper(key: str, title: str, authors: list, date: str, abstract: str | None, says: str | None = None) -> dict:
    return {"id": key, "kind": "paper", "title": tidy(title), "url": f"https://arxiv.org/abs/{key}", "date": date,
            "authors": authors[:12], "abstract": tidy(abstract), "says": short(tidy(says or abstract))}


def near(client: arxiv.Client, keys: list[str]) -> list[dict]:
    """Recent papers Semantic Scholar finds close to these ones."""
    out = []
    for p in client.near(keys):
        key = (p.get("externalIds") or {}).get("ArXiv")
        if key and p.get("title"):
            month = f"20{key[:2]}-{key[2:4]}-01" if re.match(r"\d{4}\.", key) else ""
            out.append(paper(key, p["title"], [a["name"] for a in p.get("authors") or []], when(p.get("publicationDate")) or month, p.get("abstract")))
    return out


def newest(client: arxiv.Client, words: str) -> list[dict]:
    """The newest arXiv papers that use these words in their title or abstract."""
    said = re.sub(r'["\\]', " ", words).strip()
    found = client._feed({"search_query": f'ti:"{said}" OR abs:"{said}"', "sortBy": "submittedDate", "sortOrder": "descending", "max_results": PER_TOPIC})
    return [paper(p["arxiv"], p["title"], p["authors"], p["published"], p["abstract"]) for p in found]


def in_topic(client: arxiv.Client, topic: str, keys: list[str], have: set[str]) -> list[dict]:
    """New papers for one of the library's topics: near its own papers first, then arXiv's newest under its name."""
    out, trouble = {}, None
    for look in (lambda: near(client, keys), lambda: newest(client, topic)):
        try:
            for p in look():
                if p["id"] not in have and p["date"] >= ago(PAPER_DAYS):
                    out.setdefault(p["id"], {**p, "topic": topic})
        except arxiv.ArxivError as e:
            trouble = e
        if len(out) >= PER_TOPIC:
            break
    if not out and trouble:
        raise trouble
    return sorted(list(out.values())[:PER_TOPIC], key=lambda p: p["date"], reverse=True)


# ---- keeping it ------------------------------------------------------------------


class Discover:
    def __init__(self, papers: vault.Papers | None = None):
        self.papers = papers or vault.Papers()
        self.path = self.papers.cache / "discover.json"

    def load(self) -> dict:
        with contextlib.suppress(FileNotFoundError, json.JSONDecodeError):
            return json.loads(self.path.read_text())
        return {"when": 0, "items": [], "failed": {}, "labels": {}, "picks": [], "shown": {}}

    @contextlib.contextmanager
    def alone(self):
        """One refresh at a time: Obsidian and any chat may ask at once."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path.with_suffix(".lock"), "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield

    def library(self) -> tuple[dict[str, list[str]], set[str]]:
        """The arXiv papers in each topic, and every one in the vault."""
        have, by = set(vault.paper_notes()), {}
        for key, path in vault.paper_notes().items():
            topic = vault.split(path.read_text())[0].get("topic")
            if topic and arxiv.parse_id(key):
                by.setdefault(topic, []).append(key)
        return by, have

    def refresh(self, older_than: float = FRESH, only: str = "") -> dict:
        """Fetches everything followed, unless that was done less than `older_than` seconds ago. `only` fetches one source and keeps the rest."""
        with self.alone():
            old = self.load()
            if not only and time.time() - old["when"] < older_than:
                return old
            by, have = self.library()
            jobs = []   # (section, source name, how to fetch it)
            for s in sections():
                if s.get("from") == "trending":
                    jobs.append((s["name"], "Hugging Face", trending))
                if s.get("from") == "library":
                    jobs += [(s["name"], t, lambda t=t, k=k: in_topic(self.papers.client, t, k, have)) for t, k in by.items() if t != "Foundations"]
                for src in s.get("sources") or []:
                    if src.get("feed"):
                        jobs.append((s["name"], src["name"], lambda src=src: posts(src)))
                    elif src.get("search"):
                        jobs.append((s["name"], src["name"], lambda src=src: [{**p, "topic": src["name"]} for p in newest(self.papers.client, src["search"])]))

            def one(job):
                if only and job[1] != only:
                    return None, old["failed"].get(job[1])
                try:
                    return job[2](), None
                except (httpx.HTTPError, vault.VaultError, arxiv.ArxivError, etree.XMLSyntaxError, ValueError, KeyError, TypeError) as e:
                    return None, str(e) or type(e).__name__

            with ThreadPoolExecutor(12) as pool:
                results = list(pool.map(one, jobs))
            now, before = int(time.time()), {i["id"]: i for i in old["items"]}
            items, failed = {}, {}
            for (part, name, _), (found, trouble) in zip(jobs, results):
                if found is None:                                 # keep what it gave last time
                    failed |= {name: trouble} if trouble else {}
                    found = [i for i in old["items"] if [part, name] in i["in"]]
                for i in found:
                    kept = items.setdefault(i["id"], {**i, "in": [], "seen": before.get(i["id"], {}).get("seen", now)})
                    if [part, name] not in kept["in"]:
                        kept["in"].append([part, name])
                    kept.update({k: v for k, v in i.items() if v and not kept.get(k)})
            if jobs and len(failed) == len(jobs):
                raise vault.VaultError("Couldn't reach any source. Check the internet connection.")
            new = {"when": old["when"] if only else time.time(), "items": list(items.values()), "failed": failed,
                   "labels": {k: v for k, v in old["labels"].items() if k in items},
                   "picks": [p for p in old["picks"] if p["id"] in items], "shown": {k: v for k, v in old["shown"].items() if v >= ago(60)}}
            replace(self.path, new)
            return new

    def sort(self, labels: dict[str, str], picks: list[dict]) -> dict:
        """Keeps Claude's sorting: a field for each item ("skip" hides it), and what to read first."""
        with self.alone():
            data, today = self.load(), dt.date.today().isoformat()
            known = {i["id"] for i in data["items"]}
            data["labels"] |= {k: flat(str(v))[:40] for k, v in labels.items() if k in known}
            picks = [{"id": p["id"], "why": flat(str(p.get("why", "")))[:200]} for p in picks if p.get("id") in known][:4]
            if picks:
                data["picks"] = picks
                data["shown"] |= {p["id"]: data["shown"].get(p["id"], today) for p in picks}
            replace(self.path, data)
            return data

    # ---- what is followed ----

    def follow(self, what: str, section: str = "") -> dict:
        """Follows a blog (its address or its feed), or a subject on arXiv (a few words)."""
        what = what.strip()
        if not what:
            raise vault.VaultError("Give a blog's address, or a few words to follow on arXiv.")
        with self.alone():
            every = sections()
            if web(what) or re.fullmatch(r"[\w-]+(\.[\w-]+)+(/\S*)?", what):
                source = find_feed(what if "://" in what else f"https://{what}")
                section = section or "How companies build"
            else:
                if len(what) > 60:
                    raise vault.VaultError("Keep the subject to a few words, such as: speech codecs")
                source, section = {"name": vault.capital(what), "search": what}, section or "New in your topics"
            for s in every:
                for x in s.get("sources") or []:
                    if x.get("feed", x.get("search")) == source.get("feed", source.get("search")):
                        raise vault.VaultError(f"You already follow {x['name']}, in {s['name']}.")
            taken = {x["name"] for s in every for x in s.get("sources") or []}
            if source["name"] in taken:
                source["name"] = f"{source['name']} ({urlsplit(source.get('feed', '')).hostname or 'arXiv'})"
            section = re.sub(r"\s+", " ", section).strip()[:40]
            home = next((s for s in every if s["name"].casefold() == section.casefold()), None)
            if not home:
                every.append(home := {"name": vault.capital(section), "sources": []})
            if home.get("from") == "trending":
                raise vault.VaultError("Trending papers has one source. Choose another section.")
            home.setdefault("sources", []).append(source)
            replace(sources_path(), {"sections": every}, indent=2)
        return {**source, "section": home["name"]}

    def unfollow(self, name: str) -> dict:
        """Stops following a source. A section the user made goes when its last source does."""
        with self.alone():
            every, gone = sections(), None
            for s in every:
                for x in s.get("sources") or []:
                    if x["name"].casefold() == name.strip().casefold():
                        gone = {**x, "section": s["name"]}
                        s["sources"].remove(x)
                        break
            if not gone:
                raise vault.VaultError(f"Nothing called {name!r} is followed.")
            replace(sources_path(), {"sections": [s for s in every if s.get("from") or s.get("sources")]}, indent=2)
            data = self.load()
            data["items"] = [{**i, "in": left} for i in data["items"] if (left := [p for p in i["in"] if p[1] != gone["name"]])]
            replace(self.path, data)
        return gone


def find_feed(url: str) -> dict:
    """The feed behind a blog's address, checked by reading it."""
    host = urlsplit(url).hostname or ""
    if not web(url) or re.fullmatch(r"[\d.]+|\[.*\]|.*\.(local|internal|localhost)", host):
        raise vault.VaultError(f"{url} isn't a web address.")
    try:
        content, at = fetch(url)
    except (httpx.HTTPError, vault.VaultError) as e:
        raise vault.VaultError(f"Couldn't open {host}: {e}") from e
    named = lambda title: re.split(r"\s+[-–—|·]\s+(?=Medium$)|\s[|–—]\s", title)[0].strip()[:40] or host.removeprefix("www.")
    page = BeautifulSoup(content, "lxml") if b"<html" in content[:5000].lower() else None
    if not page:
        with contextlib.suppress(etree.XMLSyntaxError):
            title, found = read_feed(content, at)
            if found:
                return {"name": named(title), "feed": at}
    tries = [urljoin(at, l["href"]) for l in (page.find_all("link", href=True) if page else [])
             if re.search(r"rss|atom", l.get("type") or "") and "comments" not in l["href"]]
    tries += [urljoin(at.rstrip("/") + "/", g) for g in GUESSES] + [urljoin(at, f"/{g}") for g in GUESSES]

    def look(address: str) -> dict | None:
        with contextlib.suppress(httpx.HTTPError, vault.VaultError, etree.XMLSyntaxError, ValueError):
            content, end = fetch(address)
            title, found = read_feed(content, end)
            return {"name": named(title), "feed": address} if found else None

    with ThreadPoolExecutor(6) as pool:
        for hit in pool.map(look, dict.fromkeys(filter(web, tries))):
            if hit:
                return hit
    raise vault.VaultError(f"{host} has no feed to follow. Some blogs don't publish one.")
