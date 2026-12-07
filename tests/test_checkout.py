import re
import unittest
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


class CheckoutTests(unittest.TestCase):
    def test_same_offline_keyboard_task_on_both_static_variants(self):
        with sync_playwright() as p:
            browser = p.chromium.launch(channel='chrome')
            for variant in ('good', 'bad'):
                with self.subTest(variant=variant):
                    page = browser.new_page(offline=True)
                    requests = []
                    page.on('request', lambda r: requests.append(r.url))
                    page.goto((ROOT / 'site' / 'index.html').as_uri())
                    link = page.get_by_role('link', name=variant.title() + ' checkout', exact=True)
                    self.assertEqual(link.count(), 1, 'Static variant link is missing')
                    link.click()
                    expect(page.get_by_role('heading', name='Demo checkout', exact=True)).to_be_visible()
                    for _ in range(24):
                        page.keyboard.press('Tab')
                        if page.evaluate('document.activeElement.id') == 'pay':
                            break
                    expect(page.get_by_role('button', name='Pay 24 demo credits')).to_be_focused()
                    page.keyboard.press('Enter')
                    expect(page.get_by_role('status')).to_have_text('Demo order complete. No payment was made.')
                    self.assertTrue(all(u.startswith('file:') for u in requests))
                    self.assertIsNone(re.search(r'<form\b', page.content(), re.I))
                    page.close()
            browser.close()
