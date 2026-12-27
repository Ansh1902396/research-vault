# Planning a build from several papers

A good build needs at least two papers, runs on the user's own machine, and shows something working within a day or two.

1. **Find the join.** Where does one paper's output become another's input? Check shapes, units and settings in both papers. Most multi-paper builds fail here.
2. **Offer two or three ideas** when the user hasn't picked one: what you'd have at the end, which papers it needs, the hardest part. Recommend one.
3. **Look at what they already have:** `overview`, their existing code, and builds they've done.
4. **Write the plan** as a note in `Builds/`. Properties: `one_line`, `status: planned`, `papers: ["[[A]]", "[[B]]"]`.

| Section | What goes in |
|---|---|
| `## What each paper gives` | Table: paper, the piece you take, where it is described |
| `## Where they join` | Exact shapes, rates and settings that must match, with their source |
| `## Milestones` | A numbered task list the user can tick: `1. [ ] **Same mel.** …`. Each ends in a test that passes and something to see, hear or measure. Smallest first |
| `## What could go wrong` | The likely failures, how to notice each, what to try |
| `## Start it` | The first command or prompt |

## Hand over to the user
By default **write the tests, not the solution**: people learn a paper by building it. For a new project, "Start it" has a ready prompt that names the papers and the join. For work inside an existing repo, plan the milestones as tests there. Write the code itself only when they ask for it.
