"""Read-only smoke test against a running dashboard. Run with uv run --with playwright."""
from playwright.sync_api import sync_playwright


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(viewport=dict(width=1400, height=945))
    page.set_default_timeout(7000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8765")
    page.get_by_text("本地服务已连接", exact=False).wait_for()
    page.get_by_role("button", name="新建会话").wait_for()
    page.get_by_role("button", name="新建项目").last.click()
    page.locator("select[name=template]").select_option("blank")
    page.locator("textarea[name=goal]").wait_for()
    assert not errors, errors
    browser.close()
