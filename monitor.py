from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()

    response = page.goto(
        "https://www.bidcom.com.ar/outlet",
        wait_until="domcontentloaded",
        timeout=60000
    )

    print("Estado HTTP:", response.status)
    print("Titulo:", page.title())
    print(page.locator("body").inner_text()[:4000])

    browser.close()

    if response.status >= 400:
        raise RuntimeError("No se pudo acceder a Bidcom")
