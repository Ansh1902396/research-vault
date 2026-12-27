<div align="center">

# Research vault

**Read research papers in Obsidian, with Claude beside you.**

Paste an arXiv link. Get the paper on one clean page, with a plain-words guide next to each section,<br>a worked example, an animation you can play with, and what the authors left unsaid.

[![tests](https://github.com/Ansh1902396/research-vault/actions/workflows/tests.yml/badge.svg)](https://github.com/Ansh1902396/research-vault/actions/workflows/tests.yml)
[![licence: MIT](https://img.shields.io/badge/licence-MIT-1f4ea8)](LICENSE)

[Install](#install) · [Use it](#use-it) · [How it works](#how-it-works) · [What it sends and costs](#what-it-sends-and-costs)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/images/explained-dark.png">
  <img src=".github/images/explained-light.png" alt="A paper's page in Obsidian: its topic, title and a short summary, with a contents list on the left and the library in the sidebar" width="900">
</picture>

</div>

## What you get

### Animations that answer one question

Every explained paper gets one you can step through, change and drag. The numbers are computed, not drawn, and some steps ask you to guess first. This one was made by the project itself, from the paper on [vLLM](https://arxiv.org/abs/2309.06180):

<div align="center">
<img src=".github/images/animation.webp" alt="Four requests fill a GPU's memory with mostly empty rows. Cut into small blocks, the same memory holds all eight, and new blocks land wherever there is room" width="620">
</div>

### The paper itself, with a guide in the margin

Not a chat about the paper: the real text, figures, tables and equations, typeset to read. Each section has a note in plain words beside it. Terms are marked the first time they appear, and a click explains them without losing your place.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/images/reading-dark.png">
  <img src=".github/images/reading-light.png" alt="The full paper on the page, with a plain-words guide beside each section" width="900">
</picture>

### Something good to read every day

Discover gathers trending papers, new ones close to what you already have, and engineering posts on how real systems are built. Claude leaves out the product news and picks four to start with. You choose the sources: paste any blog's address, or name a subject to follow on arXiv.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/images/discover-dark.png">
  <img src=".github/images/discover-light.png" alt="The Discover page: four suggestions to start with, then trending papers" width="900">
</picture>

### A library that sorts itself

New papers go to the right topic on their own. Ideas that appear in several papers get their own page, linked both ways. When you're ready to build, Claude plans a project that joins two or more papers, checks that their settings match, and splits it into milestones you can test.

And because it's all Markdown in a folder, it's yours: readable without the plugin, without Claude, and without this project.

## Install

You need [Obsidian](https://obsidian.md) 1.8 or newer, [Claude Code](https://claude.com/claude-code), and [uv](https://docs.astral.sh/uv) (or Python 3.12 to 3.14). It's made and tested on macOS. The assistant's tests also run on Linux, but the Obsidian side hasn't been tried there. On Windows, use WSL.

```bash
git clone https://github.com/Ansh1902396/research-vault ~/Research
```

```bash
~/Research/setup.sh
```

Then in Obsidian: **Open folder as vault**, choose `~/Research`, and press **Trust author and enable plugins**.

It opens with four papers already explained, so you can see what you'll get. To start empty, delete the notes in `Papers`, `Concepts` and `Builds`.

> [!TIP]
> Run `~/Research/setup.sh --everywhere` to let every Claude Code chat use your library, from any folder. Then you can ask "what do my notes say about this?" while you code.

## Use it

| You want to | Do this |
| --- | --- |
| Add a paper | Paste an arXiv link on Home, or drop a PDF |
| Have it explained | Press **Explain this paper**. It takes about five minutes, and you can start reading meanwhile |
| Ask about what you're reading | **Ask Claude**. It knows which paper and section you're on |
| Keep a passage | Select it, then highlight it or add a note |
| Find something new | **Discover**, under Home |
| Move or rename a topic | Right-click a paper, or press **⋯** beside a topic |

In a Claude Code chat, the same work has names:

| Skill | What it does |
| --- | --- |
| `/paper` | Reads a paper in full and writes its page, guide and animation |
| `/paper-ask` | Answers from your notes and papers, and says which is which |
| `/paper-connect` | Finds what builds on what, where papers disagree, and what nobody has tested |
| `/paper-build` | Plans a project from two or more papers |
| `/paper-animate` | Makes an animation for one idea |
| `/paper-recall` | Quizzes you on what you've read, a little later each time |

## How it works

```mermaid
flowchart LR
    you([You]) --> page["Obsidian plugin<br/>pages, library, Discover"]
    page --> claude["Claude Code<br/>no shell, no file access"]
    page --> assistant
    chat["Any Claude chat"] --> assistant
    claude --> assistant["Research assistant<br/>MCP server, Python"]
    assistant --> notes[("Your notes<br/>Markdown files")]
    assistant --> web["arXiv · Semantic Scholar<br/>Hugging Face · blogs"]
```

Four parts, each small enough to read:

- **The assistant** (`.assistant/`) is an MCP server. It fetches papers, searches your library, follows citations, and checks every note before you rely on it.
- **The guides** (`.assistant/guides/`) tell Claude how to explain, animate, connect, build and quiz. They're plain Markdown. Change them, and you change how your papers are explained.
- **The plugin** (`.obsidian/plugins/research/`) draws the pages. It's one JavaScript file, with no build step.
- **The animation kit** (`.assistant/kit/`) lets Claude say where everything should be at each step, and moves it there.

### What keeps it honest

- **Numbers are checked.** `check_note` looks for every number in a note's results, nuances and guide in the paper's own text, and lists any it can't find.
- **Animations are looked at.** On a Mac, each new one is opened at two sizes, and Claude gets a picture of every step plus a list of anything cut off or overlapping.
- **Your words stay yours.** Claude never writes in **My take** or **Highlights**, and rewriting a note keeps them.
- **Outside text can't take over.** Papers and web pages are treated as material to read, not instructions. From inside Obsidian, Claude can use the research tools and read code on GitHub, and nothing else on your computer.

It can still be wrong. Results and nuances name the section or table they came from, and one click takes you there.

## What it sends and costs

Your notes stay on your computer, apart from what Claude reads to answer you.

- **Claude** reads papers and notes through your own Claude Code account. Explaining a paper is the big one: the paper shown above took 5 minutes and about $1.60 at API prices. On a Claude plan it counts towards your usage instead. Sorting papers and Discover use the smallest model, and both can be switched off in **Settings → Research**.
- **arXiv** and **Semantic Scholar** get the numbers of papers you open or look up. To find new papers near yours, Semantic Scholar gets your papers' arXiv numbers. arXiv also gets the words you or Claude search for, and sometimes a topic's name.
- **Hugging Face** and the blogs you follow are only read.

There's nothing to sign up for, no tracking, and nothing comes back to this project.

## Good to know

- Some papers have no web version on arXiv. Those open as page images with the guide beside them.
- Discover needs a feed. Blogs that don't publish one, or that block automatic readers, can't be followed.
- Manim, for making video clips, is optional and not installed by `setup.sh`.

## Change it

```bash
cd ~/Research/.assistant && uv run pytest -q
```

After changing the animation kit, rebuild every animation:

```bash
~/Research/.assistant/.venv/bin/python ~/Research/.assistant/explainers.py
```

Issues and pull requests are welcome, especially from Linux.

## Licence and credits

The code is [MIT](LICENSE). It uses [PyMuPDF](https://pymupdf.readthedocs.io), which is AGPL, so check its terms if you plan to ship this inside a closed product.

The animations were inspired by [Fanout](https://fanout.sh). The paper in the pictures is [Efficient Memory Management for Large Language Model Serving with PagedAttention](https://arxiv.org/abs/2309.06180) by Woosuk Kwon and others, used under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Papers belong to their authors: this project downloads them for you from arXiv and doesn't include any.
