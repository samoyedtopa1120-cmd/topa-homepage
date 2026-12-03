"""Fan-art credits link to X only for accounts that are not known to be gone."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from build_pages import fanart_handles, link_x_handles  # noqa: E402
from check_x_handles import account_exists, collect_handles  # noqa: E402

PAGE = (
    '<p class="fanart-author"><span data-i18n="fanart.artist">作者：</span>Guro@暗月の剣（ @guromental ）</p>\n'
    '<p class="fanart-author"><span data-i18n="fanart.artist">作者：</span>迷子焼き（ @ maigoyaki ）<br />'
    '<span data-i18n="fanart.client">委託人：</span>羊羊（@XcwFinis）</p>\n'
    '<p class="fanart-note">mail@example.com and @notacredit stay as they are</p>'
)


class XHandleTests(unittest.TestCase):
    def test_handles_found_only_in_credits(self):
        self.assertEqual(fanart_handles(PAGE), ['guromental', 'maigoyaki', 'XcwFinis'])

    def test_links_follow_the_check(self):
        page = link_x_handles(PAGE, {'guromental': True, 'maigoyaki': None, 'xcwfinis': False})
        self.assertIn('Guro@暗月の剣（ <a class="fanart-x" href="https://x.com/guromental" target="_blank" '
                      'rel="noopener noreferrer">@guromental</a> ）', page)
        self.assertIn('href="https://x.com/maigoyaki"', page)      # could not check: keep the link
        self.assertIn('>@maigoyaki</a>', page)                     # "@ maigoyaki" is tidied up
        self.assertNotIn('x.com/XcwFinis', page)                   # gone from X: plain text
        self.assertIn('羊羊（@XcwFinis）', page)
        self.assertIn('<span data-i18n="fanart.client">委託人：</span>', page)  # markup untouched
        self.assertIn('mail@example.com and @notacredit stay as they are', page)

    def test_without_a_check_everything_is_linked(self):
        page = link_x_handles(PAGE)
        self.assertEqual(page.count('class="fanart-x"'), 3)
        self.assertEqual(link_x_handles(page), page)                # running twice changes nothing

    def test_collect_from_pages_and_discord(self):
        with tempfile.TemporaryDirectory() as temp:
            page = Path(temp) / 'index.html'
            page.write_text(PAGE, encoding='utf-8')
            fanart = Path(temp) / 'fanart.json'
            fanart.write_text(json.dumps([{'artist': '新人（@NewArtist）', 'client': '@GUROMENTAL'}]), encoding='utf-8')
            handles = collect_handles([page, Path(temp) / 'missing.html'], fanart)
            self.assertEqual(sorted(handles), ['guromental', 'maigoyaki', 'newartist', 'xcwfinis'])

    def test_one_not_found_is_not_enough(self):
        flaky = iter([False, False, True])
        self.assertIs(account_exists('flaky', answer=lambda h: next(flaky), pause=0), True)
        self.assertIs(account_exists('gone', answer=lambda h: False, pause=0), False)
        mixed = iter([False, None, False, False, False])
        self.assertIsNone(account_exists('unsure', answer=lambda h: next(mixed), pause=0))


if __name__ == '__main__':
    unittest.main()
