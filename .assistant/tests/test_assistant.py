import importlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import arxiv  # noqa: E402

META = {"arxiv": "2401.00001", "title": "FlowTTS: Speech from Flows", "authors": ["A. Person"], "year": 2024, "published": "2024-01-01",
        "comment": "", "venue": "", "abstract": "We flow.", "categories": ["eess.AS"]}
TEXT = "## 1 Method\n\nThe spectrogram is made by normalizing flows.\n\n## 2 Results\n\nMOS is 4.12 against 3.90, with 1,250 steps."

WEB = """<article class="ltx_document"><div class="ltx_abstract"><h6 class="ltx_title">Abstract</h6><p>We flow.</p></div>
<section id="S1" class="ltx_section"><h2><span class="ltx_tag">1 </span>Method</h2>
  <p onclick="steal()">Uses flows <a href="#bib.bib1">[1]</a>, see <a href="#S2">Section 2</a> and <a href="javascript:steal()">this</a>.<script>steal()</script></p>
  <iframe src="https://evil.example"></iframe><img src="https://evil.example/x.png" onerror="steal()">
  <table class="ltx_equation"><tr id="E1"><td><math alttext="a &lt; b" display="block"></math></td><td><span class="ltx_tag_equation">(1)</span></td></tr></table>
  <section class="ltx_paragraph"><h5>Training.</h5><p>One GPU.</p></section></section>
<section id="S2" class="ltx_section"><h2><span class="ltx_tag">2 </span>Results</h2><figure id="S2.F1"><figure id="S2.F1.sf2"><figcaption>(b) Part</figcaption></figure><figcaption>Figure 1: All of it</figcaption></figure><p>See <a href="#S2.F1.sf2">1(b)</a> and <a href="#S2.F1.sf3">1(c)</a>. MOS is 4.12.<span class="ltx_note"><span class="ltx_note_content">Fifty raters.</span></span></p></section>
<section class="ltx_bibliography"><ul><li id="bib.bib1" class="ltx_bibitem"><span class="ltx_tag_bibitem">[1]</span><span class="ltx_bibblock">A. Person.</span>
  <span class="ltx_bibblock">Older flows.</span><span class="ltx_bibblock">arXiv:1234.56789</span></li></ul></section></article>"""


@pytest.fixture
def v(tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_VAULT", str(tmp_path))
    import vault
    importlib.reload(vault)
    for d in ("Inbox", "Papers", "Concepts", "Builds", "Files"):
        (tmp_path / d).mkdir()

    def pdf(self, arxiv_id, dest):
        import pymupdf
        with pymupdf.open() as doc:
            doc.new_page().insert_text((72, 72), "FlowTTS paper text")
            doc.save(dest)
        return dest

    monkeypatch.setattr(arxiv.Client, "metadata", lambda self, i: {**META, "arxiv": i})
    monkeypatch.setattr(arxiv.Client, "pdf", pdf)
    monkeypatch.setattr(arxiv.Client, "html_text", lambda self, i: TEXT)
    monkeypatch.setattr(arxiv.Client, "source", lambda self, i: {"html": WEB, "url": f"https://arxiv.org/html/{i}"})
    return vault


@pytest.mark.parametrize("text,want", [
    ("2006.04558", "2006.04558"), ("2006.04558v8", "2006.04558"), ("https://arxiv.org/pdf/2006.04558v2.pdf", "2006.04558"),
    ("arXiv:2010.05646", "2010.05646"), ("https://arxiv.org/abs/hep-th/9901001", "hep-th/9901001"), ("2010.05646v1.pdf", "2010.05646"),
    ("FastSpeech 2", None), ("see 2006.04558 and others", None),
])
def test_parse_id(text, want):
    assert arxiv.parse_id(text) == want


def test_html_keeps_equations_tables_and_headings():
    md = arxiv.html_to_markdown("""<article class="ltx_document"><h2>2 Loss</h2><p>Let <math alttext="x_{t}" display="inline"></math> be
      audio.</p><table class="ltx_equation"><tr><td><math alttext="L=\\|x\\|" display="block"></math></td><td><span class="ltx_tag_equation">(1)</span></td></tr></table>
      <table><tr><th>Model</th><th>MOS</th></tr><tr><td>Ours</td><td>4.1</td></tr></table><script>bad()</script></article>""")
    assert "## 2 Loss" in md and "Let $x_{t}$ be audio." in md and "$$ L=\\|x\\| $$ (1)" in md
    assert "| Model | MOS |" in md and "| Ours | 4.1 |" in md and "bad" not in md


def test_add_search_and_waiting(v):
    p = v.Papers(v.ROOT)
    (v.ROOT / "Inbox" / "Links.md").write_text("https://arxiv.org/abs/2401.00001\n")
    assert [w["source"] for w in p.waiting()] == ["2401.00001"]
    note, new = p.add("2401.00001")
    assert new and note.name == "FlowTTS.md" and v.split(note.read_text())[0]["status"] == "new"
    assert p.add("https://arxiv.org/abs/2401.00001v3") == (note, False)
    assert [w["why"] for w in p.waiting()] == ["note started, not explained"]
    v.set_props(note, {"status": "explained"})
    assert p.waiting() == []
    hits = v.Index(p).search("normalizing flow spectrograms")
    assert hits[0]["kind"] == "paper" and hits[0]["heading"] == "1 Method"


def test_dropped_pdf_is_filed_not_lost(v):
    import pymupdf
    file = v.ROOT / "Inbox" / "some download.pdf"
    with pymupdf.open() as doc:
        doc.new_page().insert_text((72, 72), "A Private Report About Codecs\nby someone")
        doc.save(file)
    size, p = file.stat().st_size, v.Papers(v.ROOT)
    assert p.waiting()[0]["source"] == "Inbox/some download.pdf"
    note, new = p.add("Inbox/some download.pdf")
    kept = list((v.ROOT / "Files").glob("local-*.pdf"))
    assert new and not file.exists() and len(kept) == 1 and kept[0].stat().st_size == size
    assert "Codecs" in v.Papers(v.ROOT).text(p.key(note.stem))
    assert [w["why"] for w in p.waiting()] == ["note started, not explained"]


def test_own_copy_never_replaces_or_disappears(v):
    p = v.Papers(v.ROOT)
    p.add("2401.00001")
    mine = v.ROOT / "Inbox" / "2401.00001.pdf"
    mine.write_bytes((v.ROOT / "Files" / "2401.00001.pdf").read_bytes() + b"\n% my highlights")
    p.add("Inbox/2401.00001.pdf")
    assert (v.ROOT / "Files" / "2401.00001 (your copy).pdf").read_bytes().endswith(b"my highlights")


def test_my_take_is_never_overwritten(v):
    path = v.write_note("concept", "Flows", "---\none_line: x\n---\n## Intuition\nold\n\n## My take\nsneaky\n")
    assert v.section(v.split(path.read_text())[1], "My take") == ""
    path.write_text(path.read_text().rstrip("\n") + "\nI think this is subtle.\n")
    with pytest.raises(v.VaultError):
        v.write_note("concept", "Flows", "## Intuition\nnew")
    v.write_note("concept", "Flows", "## Intuition\nnew\n\n## My take\nreplaced!\n", overwrite=True)
    body = v.split(path.read_text())[1]
    assert v.section(body, "Intuition") == "new" and v.section(body, "My take") == "I think this is subtle."


def test_notes_stay_inside_the_vault(v):
    path = v.write_note("concept", "../../escape", "## Intuition\nx")
    assert path.resolve().is_relative_to(v.ROOT.resolve() / "Concepts")


def test_check_catches_numbers_not_in_the_paper(v):
    p = v.Papers(v.ROOT)
    note, _ = p.add("2401.00001")
    note.write_text(note.read_text().replace("## Results that matter\n", "## Results that matter\nMOS 4.12 against 3.90 after 1250 steps, 9.99 later (§2).\n"))
    problems = "\n".join(v.check(note, p))
    assert "not in the paper: 9.99." in problems and "Empty section: ## Nuances" in problems


def test_connections_suggest_unlinked_notes(v):
    p = v.Papers(v.ROOT)
    v.write_note("concept", "Mel spectrogram", "## Intuition\nEnergy per frequency band over time.")
    v.write_note("paper", "A", "## How it works\nUses the [[Mel spectrogram]].")
    v.write_note("paper", "B", "## How it works\nPredicts a [[Mel spectrogram]].")
    v.write_note("concept", "Vocoder", "## Intuition\nTurns spectrogram energy bands into audio.")
    c = v.connections("A", v.Index(p))
    assert c["papers_sharing_concepts"] == {"B": ["Mel spectrogram"]} and c["links_to"] == ["Mel spectrogram"]
    assert "Vocoder" in v.connections("Mel spectrogram", v.Index(p))["similar_but_not_linked"]


SCENE = "explainer({ kicker: 'K', question: 'Why?', alt: 'a', state: {}, steps: [{ title: 't', text: 'x' }], source: 'Paper §1', draw(k) { k.dot('a', { x: 1, y: 1, r: 1 }); } });"


def test_explainer_is_one_sealed_page_and_keeps_its_source(v):
    import explainers
    importlib.reload(explainers)
    page = explainers.build("Folding", SCENE)
    html = page.read_text()
    assert page == v.ROOT / ".assistant" / "built" / "Folding.html" and SCENE in html and "function explainer(spec)" in html
    assert "default-src 'none'" in html and "{css}" not in html
    assert explainers.build("Folding").read_text() == html  # rebuilt from the saved scene


@pytest.mark.parametrize("name,scene,why", [
    ("../out", SCENE, "plain name"), ("Net", SCENE + "fetch('/x')", "network"), ("Broken", SCENE + "const = 1;", "JavaScript error"),
    ("Empty", "draw()", "never calls"), ("Bare", "explainer({ question: 'Why?' })", "no steps"), ("Missing", None, "no scene called"),
])
def test_bad_scenes_are_refused_and_leave_nothing_behind(v, name, scene, why):
    import explainers
    importlib.reload(explainers)
    with pytest.raises(v.VaultError, match=why):
        explainers.build(name, scene)
    assert not list(v.ROOT.glob(".assistant/built/*"))


@pytest.mark.parametrize("scene", sorted((Path(__file__).resolve().parent.parent / "scenes").glob("*.js")), ids=lambda p: p.stem)
def test_shipped_scenes_are_sound(v, scene):
    import explainers
    importlib.reload(explainers)
    assert explainers.faults(scene.read_text()) == []


@pytest.fixture
def reader(v):
    import reader
    return importlib.reload(reader)


def page_of(v, reader, key):
    import json
    return json.loads(reader.build(v.Papers(v.ROOT), key).read_text())


def test_page_keeps_the_paper_and_nothing_that_could_run(v, reader):
    page = page_of(v, reader, "2401.00001")
    assert page["mode"] == "text" and [(s["n"], s["title"]) for s in page["sections"]] == [("", "Abstract"), ("1", "Method"), ("2", "Results")]
    method = page["sections"][1]["html"]
    assert '<a class="cite" data-ref="bib.bib1">' in method and '<a class="jump" data-to="S2">' in method
    assert 'data-tex="a &lt; b" data-n="(1)"' in method and '<b class="run">Training.</b> One GPU.' in method
    assert '<span class="note-text">Fifty raters.</span>' in page["sections"][2]["html"]
    assert not any(bad in str(page) for bad in ("steal", "javascript", "evil.example", "iframe", "onclick", "onerror"))
    assert all(link in page["sections"][2]["html"] for link in ('data-to="S2.F1.sf2">1(b)', 'data-to="S2.F1">1(c)'))  # a missing part leads to its figure
    assert page["refs"]["bib.bib1"] == {"tag": "[1]", "text": "A. Person. Older flows. arXiv:1234.56789", "title": "Older flows", "arxiv": "1234.56789"}


def test_page_is_made_once_and_again_when_the_format_changes(v, reader, monkeypatch):
    path = reader.build(v.Papers(v.ROOT), "2401.00001")
    path.write_text(path.read_text().replace("We flow.", "kept"))
    assert "kept" in reader.build(v.Papers(v.ROOT), "2401.00001").read_text()
    monkeypatch.setattr(reader, "VERSION", reader.VERSION + 1)
    assert "kept" not in reader.build(v.Papers(v.ROOT), "2401.00001").read_text()


def test_figures_side_by_side_are_cut_apart(reader):
    import pymupdf
    with pymupdf.open() as doc:
        page = doc.new_page(width=612, height=792)
        for x, n in ((60, 6), (320, 7)):
            page.draw_rect(pymupdf.Rect(x, 80, x + 230, 60 + 20 * n), color=(0, 0, 0))
            page.insert_text((x + 40, 80 + 20 * n), f"Figure {n}. A drawing of its own.", fontsize=9)
        find = lambda n: next(pymupdf.Rect(b[:4]) for b in page.get_text("blocks") if f"Figure {n}" in b[4])
        left, right = reader.around(page, find(6)), reader.around(page, find(7))
    assert left.x0 < 62 and 288 < left.x1 < 306 and 306 < right.x0 < 322 and right.x1 > 548


def test_numbers_in_circles_are_readable():
    assert arxiv.circled("input: \\small1\u20dd As in; \\small 2\u20dd then 3\u20dd, \\small stays") == "input: \u2460 As in; \u2461 then \u2462, \\small stays"


def private_pdf(path):
    import pymupdf
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((72, 72), "A Private Report About Codecs", fontsize=20, fontname="hebo")
        page.insert_text((72, 120), "1 Introduction", fontsize=13, fontname="hebo")
        page.insert_text((72, 150), "Codecs squeeze sound.", fontsize=10)
        doc.save(path)


def test_the_app_can_add_and_open_a_paper_that_is_only_a_pdf(v, reader):
    import cli
    importlib.reload(cli)
    private_pdf(v.ROOT / "Inbox" / "report.pdf")
    added = cli.run("add", "Inbox/report.pdf")
    assert added["new"] and added["key"].startswith("local-")
    assert cli.run("page", added["key"]) == cli.run("page", Path(added["note"]).stem)  # by key or by name
    page = page_of(v, reader, added["key"])
    assert page["mode"] == "pages" and [(s["n"], s["title"], s["page"]) for s in page["sections"]] == [("1", "Introduction", 1)]
    assert "Codecs squeeze sound." in [line[4] for line in page["pages"][0]["lines"]]
    assert cli.run("waiting")["waiting"][0]["why"] == "note started, not explained"
    with pytest.raises(v.VaultError):
        cli.run("page", "no such paper")


def test_highlights_survive_a_rewrite(v):
    marks = "- ==We flow.== (Abstract): yes"
    path = v.write_note("paper", "Flows", f"---\none_line: x\n---\n## Nuances\nold\n\n## Highlights\nfaked by a draft\n")
    assert "Highlights" not in path.read_text()
    path.write_text(path.read_text().replace("## My take", f"## Highlights\n{marks}\n\n## My take\nmine"))
    v.write_note("paper", "Flows", "## Nuances\nnew", overwrite=True)
    body = v.split(path.read_text())[1]
    assert (v.section(body, "Nuances"), v.section(body, "Highlights"), v.section(body, "My take")) == ("new", marks, "mine")


def test_reading_guide_must_match_the_paper(v, reader):
    p = v.Papers(v.ROOT)
    p.add("2401.00001")
    assert v.guide_faults("### Abstract\na\n\n### 1 Method\nb\n\n### Results\nc", "FlowTTS", p) == []
    fault = v.guide_faults("### 1 Method\nb\n\n### 7 Ethics\nc", "FlowTTS", p)
    assert len(fault) == 1 and "match no section: 7 Ethics" in fault[0]


@pytest.mark.skipif(sys.platform != "darwin", reason="uses the Mac's own web engine")
def test_a_new_explainer_is_opened_and_shown(v, monkeypatch):
    import explainers
    import look
    importlib.reload(explainers)
    draw = "draw(k, s, { w }) { k.text('one', { x: 100, y: 80, value: 'Two labels' }); k.text('two', { x: %s, y: 82, value: 'side by side' }); }"
    scene = "explainer({ kicker: 'K', question: 'Why?', alt: 'a', state: {}, height: 200, steps: [{ title: 't', text: 'x' }, { title: 'u', text: 'y' }], source: 'Paper §1', " + draw + " });"
    picture = v.ROOT / "look.png"
    good = look.look(explainers.build("Good", scene % "240"), picture)
    assert good == {"found": [], "steps": 2} and picture.read_bytes().startswith(b"\x89PNG")
    bad = look.look(explainers.build("Bad", scene % "w - 5"), picture)
    assert any('"two" runs outside' in f for f in bad["found"])
    broken = look.look(explainers.build("Broken", scene % "nowhere.x"), picture)
    assert len(broken["found"]) == 1 and "nowhere" in broken["found"][0]


def test_topics_keep_one_spelling_and_the_users_filing(v):
    import cli
    papers = v.Papers()
    note, _ = papers.add("2401.00001")
    assert list(v.topics()) == [""] and any("topic is empty" in p for p in v.check(note, papers))
    v.set_props(note, {"topic": " Speech  synthesis "})
    idea = v.write_note("concept", "Flow", "---\none_line: x\ntopic: speech-synthesis\n---\n## Intuition\nHi")
    assert v.split(idea.read_text())[0]["topic"] == "Speech synthesis"                       # joins the topic that exists
    v.write_note("concept", "Attention", "---\ntopic: Foundations\n---\nHi")
    assert list(v.topics()) == ["Speech synthesis", "Foundations"]                           # topics with papers come first
    v.write_note("paper", "FlowTTS", "---\none_line: y\ntopic: Audio\n---\nNew text", overwrite=True)
    assert v.split(note.read_text())[0]["topic"] == "Speech synthesis"                       # rewriting a note doesn't refile it
    v.set_props(note, {"topic": "Audio"})
    assert "Audio" in v.topics() and not any("topic" in p for p in v.check(note, papers))    # saying so does
    with pytest.raises(v.VaultError):
        v.set_props(note, {"topic": "Using normalizing flows to turn text into speech"})
    assert cli.run("about", "FlowTTS")["about"]["FlowTTS"].startswith("FlowTTS: Speech from Flows\nWe flow.")


def test_overview_is_laid_out_by_topic(v):
    server = importlib.reload(importlib.import_module("server"))
    note, _ = v.Papers().add("2401.00001")
    v.write_note("concept", "Flow", "---\none_line: moves\ntopic: Foundations\n---\nHi")
    said = server.overview()
    assert "## No topic yet\nPapers (1)\n- FlowTTS (2024, new)" in said and "## Topic: Foundations\nConcepts (1)\n- Flow: moves" in said
    assert "Already in use: Foundations" in server.set_properties("FlowTTS", {"topic": "Speech synthesis"})


# ---- discover ----

RSS = b"""<?xml version="1.0"?><!DOCTYPE x [<!ENTITY leak SYSTEM "file:///etc/hosts">]><rss><channel><title>Big Co Engineering | Blog</title>
<item><title>How we sharded &amp; survived</title><link>https://big.example/shard?utm_source=rss&amp;id=2</link><pubDate>%s</pubDate>
<description>&lt;p&gt;We moved &lt;b&gt;4 TB&lt;/b&gt;.&lt;script&gt;x&lt;/script&gt; It took a week. &lt;/p&gt;</description></item>
<item><title>Trick</title><link>javascript:steal()</link></item><item><title>&leak;</title><link>https://big.example/leak</link></item></channel></rss>"""
ATOM = b"""<feed xmlns="http://www.w3.org/2005/Atom"><title>Ann</title><entry><title>Relative</title><link rel="self" href="/self"/><link href="/post"/><updated>2026-12-20T10:00:00Z</updated></entry></feed>"""


@pytest.fixture
def finds(v, monkeypatch):
    import datetime as dt
    import json
    from email.utils import format_datetime

    import discover
    importlib.reload(discover)
    rss = RSS % format_datetime(dt.datetime.now(dt.UTC) - dt.timedelta(days=2)).encode()
    vote = lambda i, n: {"paper": {"id": i, "title": f"Paper {n}", "upvotes": n, "summary": "It is $2\\times$ faster at 360^\\circ.", "authors": [{"name": "A"}],
                                   "submittedOnDailyAt": dt.date.today().isoformat(), "githubRepo": "javascript:steal()"}}
    web = {"https://big.example/feed": rss, "https://ann.example/atom": ATOM,
           "https://ann.example": b'<html><head><link rel="alternate" type="application/atom+xml" href="/atom"></head></html>'}

    def fetch(url):
        if "daily_papers" in url:
            return json.dumps([vote("2612.00001", 5), vote("2612.00002", 9)]).encode(), url
        if url not in web:
            raise v.VaultError("answered 404")
        return web[url], url

    monkeypatch.setattr(discover, "fetch", fetch)
    monkeypatch.setattr(arxiv.Client, "near", lambda self, keys, limit=60: [
        {"title": "Near one", "externalIds": {"ArXiv": "2612.00001"}, "publicationDate": dt.date.today().isoformat(), "authors": [], "abstract": "Close."},
        {"title": "Mine already", "externalIds": {"ArXiv": "2401.00001"}, "publicationDate": dt.date.today().isoformat()},
        {"title": "Too old", "externalIds": {"ArXiv": "1901.00001"}, "publicationDate": "2019-01-01"}])
    monkeypatch.setattr(arxiv.Client, "_feed", lambda self, params: [])
    discover.sources_path().parent.mkdir(exist_ok=True)
    discover.replace(discover.sources_path(), {"sections": [{"name": "Trending papers", "from": "trending"}, {"name": "New in your topics", "from": "library", "sources": []},
                                                            {"name": "How companies build", "sources": [{"name": "Big Co", "feed": "https://big.example/feed"}]}]})
    return discover, web


def test_feeds_become_plain_text_with_safe_links(finds):
    discover, _ = finds
    name, posts = discover.read_feed(RSS % b"Tue, 22 Dec 2026 10:00:00 GMT")
    assert [p["url"] for p in posts] == ["https://big.example/shard?id=2"]
    assert posts[0]["title"] == "How we sharded & survived" and posts[0]["date"] == "2026-12-22"
    assert posts[0]["says"].startswith("We moved 4 TB") and "<" not in posts[0]["says"]
    assert not any("javascript" in p["url"] or "localhost" in p["title"] for p in posts)
    assert discover.read_feed(ATOM, "https://ann.example/atom")[1][0]["url"] == "https://ann.example/post"


def test_discover_gathers_merges_and_keeps_what_a_dead_site_gave(v, finds):
    discover, web = finds
    papers = v.Papers()
    note, _ = papers.add("2401.00001")
    v.set_props(note, {"topic": "Speech synthesis"})
    d = discover.Discover(papers)
    data = d.refresh(0)
    by = {i["id"]: i for i in data["items"]}
    assert not data["failed"] and [i["votes"] for i in data["items"][:2]] == [9, 5]
    assert [p[0] for p in by["2612.00001"]["in"]] == ["Trending papers", "New in your topics"] and by["2612.00001"]["topic"] == "Speech synthesis"
    assert "2401.00001" not in by and "1901.00001" not in by
    assert by["2612.00002"]["code"] == "" and by["2612.00002"]["says"] == "It is 2× faster at 360°."
    post = next(i for i in data["items"] if i["kind"] == "post")
    d.sort({post["id"]: "skip", "unknown": "Databases"}, [{"id": "2612.00002", "why": "<b>Fast</b>"}, {"id": "nope"}])
    del web["https://big.example/feed"]
    again = d.refresh(0)
    assert again["failed"] == {"Big Co": "answered 404"} and post["id"] in {i["id"] for i in again["items"]}
    assert again["labels"] == {post["id"]: "skip"} and again["picks"] == [{"id": "2612.00002", "why": "Fast"}]
    assert {i["id"]: i["seen"] for i in again["items"]} == {i["id"]: i["seen"] for i in data["items"]}
    assert d.refresh()["when"] == again["when"]


def test_follow_finds_the_feed_and_unfollow_tidies_up(v, finds):
    discover, _ = finds
    d = discover.Discover(v.Papers())
    assert d.follow("ann.example", "people I like") == {"name": "Ann", "feed": "https://ann.example/atom", "section": "People I like"}
    assert d.follow("speech codecs")["section"] == "New in your topics"
    for what, why in [("https://ann.example/atom", "already follow"), ("nothing.example", "Couldn't open"), ("http://127.0.0.1/feed", "isn't a web address"),
                      ("http://printer.local/feed", "isn't a web address"), ("", "Give a blog")]:
        with pytest.raises(v.VaultError, match=why):
            d.follow(what)
    data = d.refresh(only="Ann")
    assert [i["title"] for i in data["items"]] == ["Relative"] and data["when"] == 0      # nothing else was fetched
    d.unfollow("ann")
    assert d.load()["items"] == []
    assert [s["name"] for s in discover.sections()] == ["Trending papers", "New in your topics", "How companies build"]


def test_saved_for_later_is_not_waiting(v):
    (v.ROOT / "Inbox" / v.LATER).write_text("- [ ] [A paper](<https://arxiv.org/abs/2612.00001>)")
    assert v.Papers().waiting() == []
