---
name: paper-ask
description: Answer a research question from the user's own paper notes and the full papers in their vault, then arXiv. Use when they ask how a method works, what a paper found, how papers differ, or what their notes say about an idea.
argument-hint: "<question>"
---

# Answer from the research vault

Question: $ARGUMENTS

1. `search` the vault under two or three different wordings, then `read_note` on the best hits.
2. For any number or claim about a result, open the paper with `read_paper` and check it there. A note can be wrong.
3. If the vault doesn't cover it, use `arxiv_search` and read what you rely on.
4. Answer first, in a few sentences, in the style of `guide("explain")`. Mark what comes from their notes, what comes from a paper (with section, table or page), and what is your own reasoning.
5. If the answer deserves to be kept, offer to add it to a note.

The `research` MCP tools do the reading, searching and saving in the research vault. If they aren't available, work on its files directly: the same guides are in `.assistant/guides/`.
