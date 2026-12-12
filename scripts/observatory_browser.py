"""Optional synthetic Chromium smoke test. Install Playwright separately."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from chronicle.observatory import server, snapshot
from chronicle.observatory_demo import populate


def main():
    from playwright.sync_api import sync_playwright

    with TemporaryDirectory() as directory:
        path = Path(directory) / "demo.db"
        cfg = populate(path)
        httpd, url = server(lambda: snapshot(path, None, cfg, True))
        worker = Thread(target=httpd.serve_forever, daemon=True)
        worker.start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    executable_path=os.environ.get("OBS_BROWSER"), chromium_sandbox=True
                )
                page = browser.new_page(
                    locale="en-US", color_scheme="light", viewport={"width": 1340, "height": 1080}
                )
                page.set_default_timeout(5000)
                errors = []
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                page.goto(url)
                page.locator(".stats").wait_for()
                assert "#" not in page.url
                page.screenshot(path="docs/observatory.png", full_page=True)
                page.get_by_text("Projects", exact=True).first.click()
                page.locator("button.projects").first.click()
                page.keyboard.press("Escape")
                page.keyboard.press("/")
                page.keyboard.type("offline")
                assert page.locator("button.row").count() == 1
                page.locator("button.row").click()
                assert "sample-0-0" in page.locator("#detail").inner_text()
                page.keyboard.press("Escape")
                page.get_by_text("Knowledge", exact=True).first.click()
                page.locator("#project").select_option("atlas")
                assert page.locator("button.row").count() == 2
                assert "Orbit" not in page.locator("#content").inner_text()
                page.locator("#project").select_option("")
                page.get_by_text("Overview", exact=True).first.click()
                page.locator("#lang").click()
                page.locator("#theme").click()
                page.get_by_text("Обзор", exact=True).first.wait_for()
                page.screenshot(path="docs/observatory-ru.png", full_page=True)
                page.set_viewport_size({"width": 375, "height": 740})
                for button in page.locator("nav button").all():
                    button.click()
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                assert not errors, errors
                print("Chromium", browser.version, "passed")
                browser.close()
        finally:
            httpd.shutdown()
            worker.join()
            httpd.server_close()


if __name__ == "__main__":
    main()
