"""What the Obsidian app asks for. Prints one line of JSON.

  cli.py add <arXiv link, id or PDF path>    file a paper and prepare its page
  cli.py page <paper>                        prepare (or refresh) a paper's page
  cli.py waiting                             papers added but not explained yet
  cli.py about <paper> …                     title and opening of each, to pick its topic from
  cli.py discover [now]                      what's worth reading: fetched again if the last look is old, or "now"
  cli.py sorted <JSON>                       keep Claude's sorting of it: {"labels": {id: field}, "picks": [{id, why}]}
  cli.py follow <address or words> [section]
  cli.py unfollow <source>
"""

import json
import sys

import arxiv
import discover
import reader
import vault


def run(command: str, *args: str) -> dict:
    papers = vault.Papers()
    if command == "waiting":
        return {"waiting": papers.waiting()}
    if command == "add":
        note, new = papers.add(args[0])
        return {"note": str(note.relative_to(vault.ROOT)), "new": new, "key": papers.key(note.stem)}
    if command == "page":
        key = papers.key(args[0])
        return {"key": key, "page": str(reader.build(papers, key).relative_to(vault.ROOT))}
    if command == "about":
        return {"about": {a: about(papers, papers.key(a)) for a in args}}
    if command == "discover":
        return found(discover.Discover(papers).refresh(*([60] if args else [])))
    if command == "sorted":
        return found(discover.Discover(papers).sort(**json.loads(args[0])))
    if command == "follow":
        finder = discover.Discover(papers)
        source = finder.follow(*args)
        return {**found(finder.refresh(only=source["name"])), "followed": source}
    if command == "unfollow":
        finder = discover.Discover(papers)
        finder.unfollow(args[0])
        return found(finder.load())
    raise vault.VaultError(f"Unknown command {command!r}.")


def found(data: dict) -> dict:
    return {**data, "sections": discover.sections()}


def about(papers: vault.Papers, key: str) -> str:
    if arxiv.parse_id(key):
        meta = papers.client.metadata(key)
        return f"{meta['title']}\n{meta['abstract']}"[:1600]
    return "\n".join(papers.pages(key)[:1])[:1600]


if __name__ == "__main__":
    try:
        print(json.dumps(run(*sys.argv[1:]), ensure_ascii=False))
    except (arxiv.ArxivError, vault.VaultError, OSError, TypeError) as e:
        print(json.dumps({"error": str(e)}, ensure_ascii=False))
        sys.exit(1)
