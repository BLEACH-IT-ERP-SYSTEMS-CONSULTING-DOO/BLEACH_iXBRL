"""Headless UI acceptance test. No access to the user's browser profile."""

import sys
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from desktop import bind_server  # noqa: E402

server = bind_server()
Thread(target=server.run, daemon=True).start()
url = f"http://127.0.0.1:{server.effective_port}"
output = ROOT / "output"
output.mkdir(exist_ok=True)
try:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width": 1180, "height": 800}, color_scheme="light")
        problems = []
        page.on("pageerror", lambda exc: problems.append(str(exc)))
        page.goto(url)
        expect(page.locator(".status.ok")).to_be_visible()
        page.screenshot(path=output / "light.png", full_page=True)
        page.click("#theme")
        page.reload()
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        page.screenshot(path=output / "dark.png", full_page=True)
        page.click("#language")
        expect(page.locator("h1:visible .en")).to_have_text("Create an iXBRL report")
        page.click("#sample")
        expect(page.locator("#filename")).to_have_text("bilans_2025.xlsx")
        page.click("#run")
        expect(page.locator("#result")).to_contain_text("19 facts", timeout=90000)
        expect(page.locator("#result")).to_contain_text("Arelle · Passed")
        with page.expect_download() as download:
            page.get_by_text("Download XHTML").click()
        report = output / "download.xhtml"
        download.value.save_as(report)
        with page.expect_download() as download:
            page.get_by_text("Download ZIP").click()
        assert download.value.suggested_filename.endswith(".zip")
        page.get_by_text("Preview", exact=True).click()
        expect(page.frame_locator("iframe").locator("h1")).to_contain_text("2025")
        page.click("#close")
        page.click('button[data-page="validate"]')
        page.set_input_files("#file", report)
        page.click("#run")
        expect(page.locator("#result")).to_contain_text("Validation passed", timeout=30000)
        page.click('button[data-page="examples"]')
        expect(page.locator(".example")).to_have_count(8)
        page.click('[data-sample="accounts.ods"]')
        expect(page.locator("#filename")).to_have_text("accounts.ods")
        page.select_option('[name="validate_mode"]', "structural")
        page.click("#run")
        expect(page.locator("#result")).to_contain_text("8 facts")
        page.set_viewport_size({"width": 390, "height": 844})
        for name in ("docs", "examples", "validate", "convert"):
            page.click(f'button[data-page="{name}"]')
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
        page.screenshot(path=output / "mobile.png", full_page=True)
        assert not problems, problems
        browser.close()
        print(
            "UI passed: themes, language, example, conversion, downloads, preview, validation, mobile"
        )
finally:
    server.close()
