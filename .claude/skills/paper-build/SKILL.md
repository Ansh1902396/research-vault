---
name: paper-build
description: Plan something to build that combines ideas from two or more research papers. Use when the user wants a project from their reading, asks what they could build with some papers, or wants to implement ideas from several papers together.
argument-hint: "<papers or goal>"
---

# Plan a build from several papers

Goal: $ARGUMENTS

Follow `guide("build")`. Read the settings in each paper before you claim two pieces fit together. Look at the user's existing code first. Save the plan in `Builds/`, run `check_note`, and finish with the first command to run.

People learn a paper by building it, so write the failing tests and coach. Write the solution only when they ask.

The `research` MCP tools do the reading, searching and saving in the research vault. If they aren't available, work on its files directly: the same guides are in `.assistant/guides/`.
