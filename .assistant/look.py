"""Opens an explainer in the Mac's own web engine, out of sight, and reports what is wrong with it and how each step looks.

  look.py <page.html> <picture.png>     prints the findings as JSON and saves one picture of all steps
"""

import json
import subprocess
import sys
import time
from pathlib import Path

WIDE, NARROW, LIMIT = 800, 360, 40  # px, px, seconds


def look(page: Path, picture: Path) -> dict | None:
    """Findings and a picture, or None where this can't run. In its own process: a web view needs the main thread."""
    try:
        run = subprocess.run([sys.executable, "-W", "ignore", __file__, str(page), str(picture)], capture_output=True, text=True, timeout=LIMIT + 10)
        return json.loads(run.stdout.strip().splitlines()[-1])
    except (subprocess.TimeoutExpired, json.JSONDecodeError, IndexError, OSError):
        return None


def main(page: Path, picture: Path) -> dict:
    import pymupdf
    from AppKit import NSApplication, NSApplicationActivationPolicyProhibited, NSBackingStoreBuffered, NSBitmapImageRep, NSWindow
    from Foundation import NSURL, NSDate, NSMakeRect, NSRunLoop
    from WebKit import WKWebView, WKWebViewConfiguration

    NSApplication.sharedApplication().setActivationPolicy_(NSApplicationActivationPolicyProhibited)  # no window, no Dock icon
    ends = time.monotonic() + LIMIT

    def wait(done):
        while not done():
            if time.monotonic() > ends:
                raise TimeoutError
            NSRunLoop.currentRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(.02))

    frame = NSMakeRect(0, 0, WIDE, 1000)
    window = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(frame, 0, NSBackingStoreBuffered, False)
    view = WKWebView.alloc().initWithFrame_configuration_(frame, WKWebViewConfiguration.alloc().init())
    window.setContentView_(view)
    view.loadFileURL_allowingReadAccessToURL_(NSURL.fileURLWithPath_(str(page.resolve())), NSURL.fileURLWithPath_(str(page.resolve().parent)))

    def js(code: str):
        box = []
        view.evaluateJavaScript_completionHandler_(f"(() => {{ {code} }})()", lambda value, error: box.append((value, error)))
        wait(lambda: box)
        value, error = box[0]
        if error:
            raise RuntimeError(str(error.userInfo().get("WKJavaScriptExceptionMessage") or error.localizedDescription()))
        return value

    def shot() -> bytes:
        box = []
        view.takeSnapshotWithConfiguration_completionHandler_(None, lambda image, error: box.append((image, error)))
        wait(lambda: box)
        image, error = box[0]
        if error:
            raise RuntimeError(str(error.localizedDescription()))
        return bytes(NSBitmapImageRep.imageRepWithData_(image.TIFFRepresentation()).representationUsingType_properties_(4, None))

    def size(width: int):
        window.setContentSize_((width, 1000))
        wait(lambda: js("return innerWidth") == width)
        height = int(js("return Math.ceil(document.querySelector('main').getBoundingClientRect().bottom + 16)"))
        window.setContentSize_((width, height))
        for _ in range(3):
            js("return 1")
        return height

    wait(lambda: not view.isLoading())
    try:
        wait(lambda: js("return !!(window.kit && document.querySelector('main svg'))"))
    except TimeoutError:
        return {"found": ["The page never drew anything. Look for an error thrown while the scene starts."]}
    found = []
    for width in (NARROW, WIDE):
        size(width)
        result = js("const r = kit.audit(); return r === 'clean' ? '' : r.join('\\n')")
        found += [f"{width} px, {line}" for line in result.splitlines()]
    shots = []
    for i in range(int(js("return kit.steps"))):                   # light and dark in turn, so both get looked at
        js(f"document.documentElement.dataset.theme = {i} % 2 ? 'dark' : 'light'; kit.go({i}); kit.settle(); return 1")
        height = size(WIDE)
        shots.append((shot(), height))
    rows = [shots[k:k + 2] for k in range(0, len(shots), 2)]
    sheet = pymupdf.open()
    out = sheet.new_page(width=2 * WIDE, height=sum(max(h for _, h in r) for r in rows) or 10)
    top = 0
    for row in rows:
        for k, (png, height) in enumerate(row):
            out.insert_image(pymupdf.Rect(k * WIDE, top, (k + 1) * WIDE, top + height), stream=png)
        top += max(h for _, h in row)
    out.get_pixmap(dpi=58).save(picture)
    return {"found": found, "steps": len(shots)}


if __name__ == "__main__":
    try:
        print(json.dumps(main(Path(sys.argv[1]), Path(sys.argv[2]))))
    except (RuntimeError, TimeoutError) as e:
        print(json.dumps({"found": [f"The page failed: {e}" if str(e) else "The page took too long to draw."]}))
