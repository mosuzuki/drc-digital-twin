"""Optional browser smoke checks. Install playwright and Chromium separately."""

import functools, http.server, json, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


server = http.server.ThreadingHTTPServer(
    ("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(ROOT / "_site"))
)
threading.Thread(target=server.serve_forever, daemon=True).start()
try:
    with sync_playwright() as p:
        import os

        executable = os.environ.get("CHROMIUM_PATH")
        browser = p.chromium.launch(
            headless=True,
            **({"executable_path": executable} if executable else {}),
            args=["--no-sandbox"],
        )
        page = browser.new_page(viewport={"width": 1365, "height": 1000})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"http://127.0.0.1:{server.server_port}", wait_until="networkidle")
        page.locator("#atlas").wait_for(state="visible")
        page.locator("#lab-content").wait_for(state="visible")
        assert page.locator("#lab-summary tbody tr").count() == 3
        assert "5,133" in page.locator("#lab-run").inner_text()
        page.select_option("#lab-tail", "14")
        page.select_option("#lab-seed", "9")
        assert "5,713" in page.locator("#lab-run").inner_text()
        assert "seed 9" in page.locator("#lab-run").inner_text()
        assert page.locator("#ebola-table tbody tr").count() == 3
        page.select_option("#ebola-outbreak", "COD-equateur-2020")
        assert page.locator("#ebola-table tbody tr").count() == 2
        assert "130" in page.locator("#ebola-table").inner_text()
        assert page.locator("#model-table tbody tr").count() == 26
        page.select_option("#level", "zones")
        assert page.locator("#area option").count() >= 519
        page.select_option("#metric", "facilities")
        page.select_option("#level", "areas")
        assert page.locator("#area option").count() >= 9720
        page.select_option("#level", "provinces")
        page.locator("#research").scroll_into_view_if_needed()
        page.screenshot(path="/tmp/drc-laboratory-desktop.png")
        page.set_viewport_size({"width": 390, "height": 844})
        page.locator("#research").scroll_into_view_if_needed()
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        ), "mobile overflow"
        page.screenshot(path="/tmp/drc-laboratory-mobile.png")
        assert not errors, errors
        print(
            json.dumps(
                {
                    "desktop": "pass",
                    "mobile": "pass",
                    "existing_atlas": "pass",
                    "lab_selection": "pass",
                    "ebola_selection": "pass",
                    "javascript_errors": errors,
                }
            )
        )
        browser.close()
finally:
    server.shutdown()
