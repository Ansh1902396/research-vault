# Writing notes

Every note starts with YAML properties and uses `##` headings exactly as below. Link ideas and papers with `[[Note name]]`. Every note ends with `## My take`: leave it empty, it belongs to the user.

## Paper → `Papers/`
`add_paper` starts it. Keep its properties and fill in:
- `one_line`: what the paper lets you do, under 15 words
- `topic`: see below
- `concepts`: 2 to 5 links, e.g. `["[[Mel spectrogram]]"]`
- `status`: `new` → `explained` once `check_note` passes → `understood` only after the user passes recall
- `recall_due`: 3 days after it is explained

| Section | What goes in |
|---|---|
| `> [!abstract] In one breath` | Two or three sentences a friend would follow |
| `## The problem` | What was broken, slow or impossible before |
| `## How it works` | The steps in order, each pointing to its section or figure |
| `## Worked example` | Small numbers carried through and checked. Never say how you checked them, or what you couldn't run |
| `## The maths, symbol by symbol` | The one to three equations that matter |
| `## See it move` | The explainer for its central idea |
| `## Results that matter` | A few numbers, what they were compared with, where they are |
| `## Nuances` | See guide("explain") |
| `## Connections` | Papers in the vault, then papers on arXiv, and *how* each relates |
| `## What you could build` | One or two builds, better if they need another paper too |
| `## Check yourself` | 3 to 5 questions, each a folded callout: `> [!question]- Question` then `> Answer` |
| `## Reading guide` | One `###` part per section of the paper. It appears beside that section while the user reads |
| `## Words to know` | One line per term: `- **Term** (other form, ABC): what it means`. It appears when the user points at the word |

`## Highlights` may follow. It holds what the user marked while reading, so leave it alone, like `## My take`.

### The reading guide
The user has the paper open and reads your words in a narrow column next to the authors'. So don't repeat the section: say what it is for, what to look at, and what to doubt.
- Copy each heading from the paper, number first: `### 2.3 Discriminator`, `### Abstract`, `### A Model Configuration`. `read_paper` lists them, and `check_note` tells you which don't match.
- Cover every section with something to say, the appendix too. Skip acknowledgements and pure references.
- 30 to 110 words each. Lead with the point. Use a bold lead-in for a second point, such as **Look at**, **A doubt**, **If you build**.
- Name places as `Table 2`, `Figure 1`, `Eq. 5` or `§4.2`. They become links that jump there. Link ideas as `[[Mel spectrogram]]`.
- Put the explainer block at the end of the section it explains, as well as under "See it move".

### The words
15 to 35 terms that a good programmer from another field would stop at, including the paper's own names, datasets and rival systems. One plain sentence each, in this paper's sense. In the brackets, list the other forms used in the paper: plurals work by themselves. Ideas with their own concept note don't need a line here: their `one_line` is shown instead.

## Concept → `Concepts/`
One idea that more than one paper uses, never tied to a single paper. Properties: `topic`, `one_line` (shown when the user points at the word), `aliases` (every form papers use, such as `mel-spectrogram`, so the page can find it). Sections: Intuition, Worked example, See it move (optional), Where it breaks, Papers that use it, Related ideas, My take. Before creating one, `search` for it under other names. When a new paper uses an existing idea, add the paper to that note.

## Topics
The library is laid out by topic, so every paper and concept has exactly one `topic`. `overview` shows those in use.
- A topic is a **field**, such as `Speech synthesis`, `Language models` or `Image generation`: two or three words, first letter capital, wide enough for ten papers. Never a method, a dataset or one paper's problem.
- **Use one that exists** if it fits. Start a new one only for a field the library doesn't have.
- Ideas that serve many fields, such as [[Receptive field]], go in `Foundations`. Ideas of one field go with that field.
- If the note already has a topic, the user may have chosen it. Leave it, and say so if you think another fits better.
- Past about 20 papers in a topic, suggest a split to the user. Don't do it unasked.

## Build → `Builds/`
See guide("build").

## Embedding an explainer
    ```explainer
    Name
    ```

The frame fits itself to the page.

## Finish
Run `check_note` and fix what it lists. It catches missing sections, dead links, unclosed equations, numbers that aren't in the paper, and guide headings that match no section.
