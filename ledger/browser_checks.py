"""Shared visual checks for the portal's Playwright journeys."""

import os


def inspect_layout(case, page, name, *, open_menu=False):
    original = page.viewport_size
    for width in (1366, 390, 320, 900, 1100):
        page.set_viewport_size({"width": width, "height": 850})
        page.locator("#menu").wait_for(
            state="visible" if width <= 880 and page.locator("aside").count() else "hidden"
        )
        if open_menu:
            if width <= 880:
                page.locator("#menu").press("Enter")
            case.assertTrue(page.locator("#navigation").is_visible())
            page.locator("nav [aria-current]").press("Tab")
            case.assertTrue(page.locator("nav a:focus-visible").count())
            page.locator(".preferences summary").press("Enter")
            case.assertTrue(page.locator(".preferences[open] #theme").is_visible())
        for scale in (100, 125, 150, 200):
            page.evaluate("n => document.documentElement.style.fontSize = n+'%'", scale)
            clipped = page.evaluate("""() => [...document.querySelectorAll(
                'html, aside, .panel, .sheet, .stub, td, tbody th, tfoot th, button, nav a, h1, .upload, .field'
            )].filter(e => e.clientWidth && e.scrollWidth > e.clientWidth + 1)
              .map(e => e.tagName + '.' + e.className)""")
            case.assertEqual(clipped, [], (name, width, scale))
            # A very narrow column can wrap every digit without overflowing the page.
            wrapped = page.locator("td.money").evaluate_all("""cells => cells.some(cell => {
                const text = document.createRange();
                text.selectNodeContents(cell.querySelector('strong') || cell);
                return text.getClientRects().length > 1;
            })""")
            case.assertFalse(wrapped, (name, width, scale))
            if scale == 100 and width in (1366, 390) and os.environ.get("MEMBER_SCREENSHOTS"):
                suffix = "-mobile" if width == 390 else ""
                page.evaluate("window.scrollTo(0, 0)")
                height = page.evaluate("document.documentElement.scrollHeight")
                page.set_viewport_size({"width": width, "height": height})
                for scheme in ("light", "dark"):
                    page.emulate_media(color_scheme=scheme)
                    variant = "" if scheme == "light" else "dark/"
                    page.screenshot(
                        path=f".local/04a/{variant}{name}{suffix}.png", animations="disabled"
                    )
                page.emulate_media(color_scheme="light")
                page.set_viewport_size({"width": width, "height": 850})
        if open_menu:
            page.keyboard.press("Escape")
            case.assertTrue(page.locator(".preferences summary:focus").count())
            if width <= 880:
                page.keyboard.press("Escape")
                case.assertTrue(page.locator("#menu:focus").count())
    page.evaluate("document.documentElement.style.fontSize = ''")
    page.set_viewport_size(original)
