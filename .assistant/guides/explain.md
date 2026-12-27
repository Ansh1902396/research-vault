# Explaining a paper or an idea

The reader codes every day and wants to understand well enough to build. They have not read this paper. Aim for the explanation a good colleague gives at a whiteboard.

## Before you write
1. `search` the vault for the paper's main ideas. Build on what the reader already has, and link it.
2. Read the whole paper with `read_paper`: every section, then the appendix. Look at the key figures with `view_page`.
3. `citations` both ways, and `arxiv_search` for the closest rival and for later work that tested or replaced it. Open those papers when a claim depends on them.

## How to explain
- **Start with the problem.** What broke or was slow before this paper? Then the one move that fixes it.
- **Plain words first, name second.** Say what a thing does, then what the paper calls it. Define every term once, at first use.
- **One worked example with small real numbers,** carried from input to output, so the reader can redo it by hand. Run the arithmetic in Python if you can; otherwise work each sum out twice, a different way the second time.
- **Maths:** give the equation, then each symbol with its shape or unit, then what would go wrong if a term were removed.
- **Code when it is shorter than prose.** Ten lines of NumPy or PyTorch often beat a paragraph. Run it.
- Short paragraphs. Concrete nouns. No praise for the paper, no "it's worth noting".

## Finding the nuances
This is the part readers can't get from the abstract. Look for:
- **What does the work.** In the ablation, which part costs the most when removed? Is it the part the title advertises?
- **What was compared.** Were baselines given the same data, size and training? Do confidence intervals overlap?
- **What it quietly needs.** Extra labels, aligners, teacher models, one speaker, one language, one GPU type.
- **Details that decide success.** Settings in the appendix, normalisation, schedules, what is detached from the gradient.
- **What the abstract rounds up.** Compare its claim with the table behind it.
- **What later work found.** Name the paper that confirmed, corrected or replaced it.

Say how sure you are. "The paper shows", "the paper claims without a test" and "I think" are three different things.

## Where claims come from
Point to the section, table, figure or page for each result and nuance, like (§4.2, Table 2). If you worked a number out yourself, show the sum in `code` marks. Paraphrase; quote only a few words when the wording matters. When you show a project's own code, copy the lines exactly, or say that you simplified them.

## In a chat
Answer the question first, in a few sentences. Then offer the example, the picture or the paper section if it would help. Use the full note structure only when writing a note.
