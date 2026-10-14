from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    page = browser.new_page()
    page.goto("https://linkedin.com")
    #page.fill("input", "you@example.com")
    #page.fill("input#password", "password")
    #page.click("button[type=submit]")
    #browser.close()
