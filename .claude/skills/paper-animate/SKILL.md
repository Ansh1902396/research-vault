---
name: paper-animate
description: Make an interactive animated explainer, or a short Manim video, for one idea from a paper or concept. Use when the user wants to see how something works, asks for an animation, visualisation or interactive demo of a research idea, or says a picture would help.
argument-hint: "<idea or paper>"
---

# Animate an idea

Idea: $ARGUMENTS

1. Read `guide("animate")` in full. It has the plan, the drawing kit, a finished scene and the checks.
2. Read the paper section the idea comes from, so what moves is what the method really does.
3. Write the scene and save it with `save_explainer`. Make a Manim video instead only if they want something to post.
4. Do every check in the guide. `save_explainer` opens the page and returns the problems and a picture of every step: don't report it as done until it lists none and you have looked at each step.
5. Embed it in the note it belongs to, and show it to the user.

The `research` MCP tools do the reading, searching and saving in the research vault. If they aren't available, work on its files directly: the same guides are in `.assistant/guides/`.
