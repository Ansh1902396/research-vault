---
name: paper
description: Read research papers and explain them in the user's Obsidian research vault, with a worked example, an animation, nuances and connections. Use when the user shares a paper, arXiv link or PDF to read, explain, summarise or save, or asks to explain their new or waiting papers.
argument-hint: "[arXiv link, PDF path, paper name, or nothing for everything waiting]"
---

# Explain a paper

Input: $ARGUMENTS

1. **Find the paper.** With a link, id, PDF or name: `add_paper`. With nothing: `overview` lists what's waiting. If more than three are waiting, say how many, start with the three newest, and ask about the rest at the end.
2. **Read the rules:** `guide("explain")` and `guide("notes")`.
3. **Read the whole paper**, appendix included, with `read_paper`. Look at its key figures with `view_page`. Follow `citations` and `arxiv_search` to the closest rival and to later work that tested it.
4. **Write the note** with `save_note`. Include the reading guide (one part per section) and the words to know: they appear beside the paper while the user reads it. Create or extend the concept notes it touches. Compute the worked example in Python when you can run it; otherwise do the sum twice.
5. **Animate its central idea** by following `guide("animate")`, and embed it under "See it move" and under the matching section of the reading guide. Look at the picture `save_explainer` returns before you call it done.
6. **Run `check_note`** on every note you touched and fix what it lists. Then set `status: explained` and `recall_due` to three days from today.
7. **Reply in chat** with the idea in two or three sentences, the most surprising nuance, how it connects to what's already in the vault, and a link to the note.

Never write in `## My take`.

The `research` MCP tools do the reading, searching and saving in the research vault. If they aren't available, work on its files directly: the same guides are in `.assistant/guides/`.
