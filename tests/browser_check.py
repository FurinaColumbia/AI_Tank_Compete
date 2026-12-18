"""Optional CI test only. Practice and the generated page need no dependencies."""
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright


def main():
    path = Path(sys.argv[1]).resolve()
    output = Path('out')
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome', headless=True)
        page = browser.new_page(viewport={'width':1366, 'height':850}, offline=True)
        page.set_default_timeout(6000)
        errors = []
        page.on('pageerror', lambda err: errors.append(str(err)))
        page.goto(path.as_uri())
        assert page.title().startswith('AI坦克动荡争霸赛')
        assert page.locator('.brand').inner_text().strip() == 'AI坦克动荡争霸赛'
        page.screenshot(path=output/'desktop.png')
        page.click('#start')
        assert page.input_value('#seek') == '0'
        page.click('#next')
        assert page.input_value('#seek') == '1'
        page.keyboard.press('ArrowLeft')
        assert page.input_value('#seek') == '0'
        page.select_option('#speed', '4')
        page.click('#play')
        page.wait_for_function("Number(document.getElementById('seek').value) > 1")
        page.click('#play')
        page.click('#trail')
        assert page.get_attribute('#trail', 'aria-pressed') == 'false'
        page.click('#advance')
        page.click('#analysis')
        assert page.locator('#sizes tr').count() == 10
        page.screenshot(path=output/'statistics.png', full_page=True)
        page.click('#watch')
        assert page.locator('.row').count() == 12
        for row in page.locator('.row').all():
            row.click()
            page.locator('#seek').press('End')
            assert int(page.input_value('#seek')) > 0
        page.select_option('#filter', '回弹自伤')
        assert page.locator('.row').count() >= 1
        page.select_option('#filter', 'all')
        for w in (390, 350, 801, 1024):
            page.set_viewport_size({'width':w, 'height':850})
            page.wait_for_timeout(100)
            page.screenshot(path=output/f'width-{w}.png')
            assert page.evaluate("document.body.scrollWidth") <= w
            assert page.locator('.brand').bounding_box()['height'] <= 55
        assert not errors, errors
        browser.close()
        print('12 replays, controls, filters, analysis and 5 viewports OK')


if __name__ == '__main__':
    main()
