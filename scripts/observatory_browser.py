"""Optional synthetic Chromium smoke test. Install Playwright separately."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from chronicle.observatory import server, snapshot
from chronicle.observatory_demo import populate
from chronicle.store import Store


def main():
    from playwright.sync_api import expect, sync_playwright

    with TemporaryDirectory() as directory:
        path = Path(directory) / "demo.db"
        cfg = populate(path)
        httpd, url = server(lambda **kwargs: snapshot(path, None, cfg, True, **kwargs))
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
                expect(page.locator("button.row")).to_have_count(1)
                page.locator("button.row").click()
                assert "sample-0-0" in page.locator("#detail").inner_text()
                page.keyboard.press("Escape")
                page.get_by_text("Knowledge", exact=True).first.click()
                page.locator("#project").select_option("atlas")
                expect(page.locator("button.row")).to_have_count(2)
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
                page.locator("#lang").click()
                store = Store(path)
                sample = store.events()[0]
                del sample["global_sequence"], sample["received_at"]
                sample["project_id"] = "batch"
                sample["project"]["name"] = "Batch"
                sample["kind"] = "SessionStart"
                sample["evidence"] = "observed"
                sample["payload"] = {}
                batch = []
                for i in range(610):
                    row = dict(sample)
                    row["event_id"] = f"synthetic-{i:04}"
                    batch.append(row)
                store.append(batch)
                page.locator("#refresh").click()
                page.get_by_text("Timeline", exact=True).first.click()
                page.locator("#project").select_option("batch")
                expect(page.locator("button.row")).to_have_count(50)
                assert page.locator("button.history").first.evaluate(
                    "(row) => Array.from(row.children).every(c => c.scrollWidth <= c.clientWidth)"
                )
                page.get_by_text("Next", exact=True).click()
                expect(page.locator("button.row")).to_have_count(50)
                page.get_by_text("Previous", exact=True).click()
                expect(page.locator("button.row")).to_have_count(50)
                page.locator("#query").fill("synthetic-0000")
                expect(page.locator("button.row")).to_have_count(1)
                page.locator("button.row").click()
                assert "synthetic-0000" in page.locator("#detail").inner_text()
                page.keyboard.press("Escape")
                page.locator("#source").select_option("derived")
                page.locator(".empty").wait_for()
                page.locator("#clear").click()
                page.locator("#order").select_option("asc")
                expect(page.locator("button.row")).to_have_count(50)
                page.locator("button.row").first.click()
                assert "synthetic-0000" in page.locator("#detail").inner_text()
                page.keyboard.press("Escape")
                page.route("**/history", lambda route: route.fulfill(status=503))
                page.locator("#query").fill("test")
                page.get_by_text("Retry", exact=True).wait_for()
                page.unroute("**/history")
                page.get_by_text("Retry", exact=True).click()
                page.locator(".empty").wait_for()
                assert not errors, errors
                print("Chromium", browser.version, "passed")
                browser.close()
        finally:
            httpd.shutdown()
            worker.join()
            httpd.server_close()


if __name__ == "__main__":
    main()
