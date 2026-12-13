"""Run from project root. Optional CHROME points at Chromium executable."""

import os, sys, subprocess, time
from pathlib import Path
from playwright.sync_api import sync_playwright

proc = subprocess.Popen(
    [sys.executable, "app.py", "--no-browser"], env={**os.environ, "VP_PORT": "8902"}
)
try:
    time.sleep(0.7)
    with sync_playwright() as pw:
        b = pw.chromium.launch(
            executable_path=os.getenv("CHROME"),
            args=[
                "--single-process",
                "--no-zygote",
                "--use-gl=angle",
                "--use-angle=swiftshader",
            ],
        )
        t = b.new_page(viewport={"width": 1440, "height": 1020})
        errors = []
        t.on("pageerror", lambda e: errors.append(str(e)))

        def seek(x):
            t.locator("#seek").evaluate(
                '(e,x)=>{e.value=x;e.dispatchEvent(new Event("input"))}', x
            )
            t.wait_for_timeout(350)

        t.goto("http://127.0.0.1:8902/")
        t.wait_for_selector("canvas", timeout=6000)
        t.wait_for_selector("#joints div")
        seek(20.1)
        t.screenshot(path="docs/overview.png", full_page=True)
        seek(100)
        assert "6 / 6" in t.inner_text("#yield")
        with t.expect_download() as d:
            t.click("#export")
        assert '"passed": 6' in d.value.path().read_text()
        t.select_option("#scenario", "Placement slip")
        t.click("#run")
        t.wait_for_function("document.querySelector('#seek').max<15")
        seek(100)
        assert "verification failed" in t.inner_text("#notice")
        t.click("#angle")
        t.set_viewport_size({"width": 390, "height": 844})
        t.wait_for_timeout(300)
        assert t.evaluate("document.documentElement.scrollWidth<=390")
        if Path("VisionPick.html").exists():
            t.goto(Path("VisionPick.html").resolve().as_uri())
            t.wait_for_selector("#joints div", timeout=6000)
            t.wait_for_selector("canvas", timeout=6000)
            t.select_option("#scenario", "Camera drift")
            t.click("#run")
            t.wait_for_timeout(900)
            assert "Reference drift" in t.inner_text("#notice")
        assert not errors, errors
        b.close()
        print("Browser checks passed")
finally:
    proc.terminate()
    proc.wait()
