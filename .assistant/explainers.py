"""Builds explainers: one scene file plus the motion kit becomes one page that needs nothing else.

Run it to rebuild every page after changing the kit:  .venv/bin/python explainers.py
"""

import html
import re
import shutil
import subprocess
import sys
from pathlib import Path

import vault

KIT = Path(__file__).resolve().parent / "kit"
PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
{css}</style>
</head>
<body>
<script>
{js}
</script>
<script>
{scene}
</script>
</body>
</html>
"""


def scenes() -> Path:
    return vault.ROOT / ".assistant" / "scenes"


def pages() -> Path:
    return vault.ROOT / ".assistant" / "built"


def faults(scene: str) -> list[str]:
    """Problems that can be seen without opening the page."""
    found = []
    if not re.search(r"\bexplainer\(\s*\{", scene):
        found.append("The scene never calls explainer({ … }).")
    if re.search(r"</script", scene, re.I):
        found.append("The scene contains </script, which would end the page early.")
    if re.search(r"\b(?:fetch|XMLHttpRequest|WebSocket|importScripts)\b|https?://", scene):
        found.append("The scene reaches for the network. The page is sealed, so compute everything inside it.")
    for key in ("kicker", "question", "steps", "source", "draw", "alt"):
        if not re.search(rf"\b{key}\s*(?::|\()", scene):
            found.append(f"The scene has no {key}.")
    if (node := shutil.which("node")) and not found:
        run = subprocess.run([node, "--check", "-"], input=scene, capture_output=True, text=True, timeout=20)
        if run.returncode:
            found.append("JavaScript error: " + " ".join(run.stderr.split("\n")[:5]).strip())
    return found


def build(name: str, scene: str | None = None) -> Path:
    """Write .assistant/built/<name>.html. With `scene`, save that as the source first."""
    name = name.removesuffix(".html").removesuffix(".js").strip()
    if not name or re.search(r'[\\/:*?"<>|#^\[\]]|^\.', name):
        raise vault.VaultError("Use a plain name for the explainer, without / : # or brackets.")
    source = scenes() / f"{name}.js"
    if scene is None:
        if not source.exists():
            raise vault.VaultError(f"There is no scene called {name}. Pass the scene to create it.")
        scene = source.read_text()
    if problems := faults(scene):
        raise vault.VaultError("Not saved. " + " ".join(problems))
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text(scene)
    page = pages() / f"{name}.html"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(PAGE.format(title=html.escape(name), css=(KIT / "kit.css").read_text(), js=(KIT / "kit.js").read_text().strip(), scene=scene.strip()))
    return page


if __name__ == "__main__":
    for path in sorted(scenes().glob("*.js")):
        try:
            print("built", build(path.stem).name)
        except vault.VaultError as e:
            sys.exit(f"{path.name}: {e}")
