"""Check how the website is assembled for deployment."""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name('build_pages.py')


class BuildPagesTests(unittest.TestCase):
    def test_publishes_website_files_only(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'main'
            (source / 'assets').mkdir(parents=True)
            (source / 'assets/avatar.jpg').write_bytes(b'main')
            (source / 'index.html').write_text(
                '<html><head><title>Topa</title></head><body><img src="./assets/avatar.jpg"></body></html>')
            (source / 'styles.css').write_text('/* main */')
            (source / 'script.js').write_text('// interaction')
            (source / 'private-notes.md').write_text('not a website asset')
            (source / 'donate').mkdir()
            (source / 'donate/index.html').write_text('<html>donate</html>')
            result = subprocess.run([sys.executable, str(SCRIPT), str(source), str(root / 'site')],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            site = root / 'site'
            self.assertEqual((site / 'index.html').read_bytes(), (source / 'index.html').read_bytes())
            self.assertEqual((site / 'assets/avatar.jpg').read_bytes(), b'main')
            self.assertTrue((site / 'script.js').exists())
            self.assertTrue((site / '.nojekyll').exists())
            self.assertFalse((site / 'private-notes.md').exists())
            self.assertFalse((site / 'staging').exists())
            self.assertEqual((site / 'donate/index.html').read_text(), '<html>donate</html>')

    def test_asset_urls_change_with_content(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            original_html = (
                '<html><head><title>Topa</title>'
                '<link rel="stylesheet" href="./styles.css?v=old" />'
                '<script src="./script.js" defer></script>'
                '</head><body>Topa</body></html>'
            )
            source = root / 'main'
            (source / 'assets').mkdir(parents=True)
            (source / 'index.html').write_text(original_html)
            (source / 'styles.css').write_text('/* main */')
            (source / 'script.js').write_text('// same script')
            def assemble(name):
                subprocess.run([sys.executable, str(SCRIPT), str(source), str(root / name)], check=True,
                               capture_output=True)
                return (root / name / 'index.html').read_text()
            first = assemble('first')
            pattern = r'href="(\./styles\.css\?v=[a-f0-9]{12})"'
            first_url = re.search(pattern, first)
            self.assertTrue(first_url, 'The page needs a content-versioned CSS URL')
            self.assertRegex(first, r'src="\./script\.js\?v=[a-f0-9]{12}"')
            self.assertEqual(assemble('same'), first, 'Unchanged files must keep stable URLs')
            (source / 'styles.css').write_text('/* new production style */')
            self.assertNotEqual(re.search(pattern, assemble('changed'))[1], first_url[1])
            self.assertEqual((source / 'index.html').read_text(), original_html)

    def test_youtube_titles_become_cards(self):
        sys.path.insert(0, str(SCRIPT.parent))
        from build_pages import render_videos, split_title
        from fetch_videos import classify
        self.assertEqual(classify('【歌ってみた】残響散歌 / Aimer｜covered by 多帕 Topa'), 'cover')
        self.assertEqual(classify('【Official Music Video】負け犬同盟｜多帕 Topa x 魷魷 Yuyu'), 'original')
        self.assertEqual(classify('【Offical Music Video】新曲｜多帕 Topa'), 'original')
        self.assertIsNone(classify('【歌回剪輯】從前說 / 小阿七｜covered by 多帕'))
        self.assertEqual(
            split_title('【歌ってみた】Happy Halloween/Junky feat.鏡音リン｜covered by 多帕 Topa   #vtuber #歌ってみた', 'cover'),
            ('Happy Halloween/Junky feat.鏡音リン', 'covered by 多帕 Topa'))
        self.assertEqual(split_title('【歌ってみた】食虫植物 / covered by 多帕 Topa', 'cover'),
                         ('食虫植物', 'covered by 多帕 Topa'))
        self.assertEqual(split_title('【Official Music Video】冬天．我們不說再見｜多帕 Topa', 'original'),
                         ('冬天．我們不說再見', '多帕 Topa'))
        page = '<div><!-- videos:start --><a>old</a><!-- videos:end --></div>'
        songs = [{'id': 'abcdefghijk', 'title': '【歌ってみた】A&B / C｜covered by 多帕 Topa',
                  'category': 'cover', 'thumbnail': 'https://i.ytimg.com/vi/abcdefghijk/hq.jpg',
                  'published': '2026-10-25T17:00:00Z'}]
        rendered = render_videos(page, songs)
        self.assertNotIn('old', rendered)
        self.assertIn('class="video-card featured"', rendered)
        self.assertIn('data-video-id="abcdefghijk"', rendered)
        self.assertIn('<h3>A&amp;B / C</h3>', rendered)
        # 17:00 UTC is already the next day in Taiwan.
        self.assertIn('<p>Cover · <time datetime="2026-10-26">2026.10.26</time></p>', rendered)
        self.assertIn('<span class="video-badge" data-kind="cover" aria-hidden="true">Cover</span></span>', rendered)
        self.assertEqual(render_videos(page, []), page, 'No synced list keeps the written cards')
        self.assertEqual(render_videos('<p>no markers</p>', songs), '<p>no markers</p>')

    def test_missing_files_fail_before_creating_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            result = subprocess.run(
                [sys.executable, str(SCRIPT), str(root / 'main'), str(root / 'site')],
                capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('index.html', result.stderr)
            self.assertFalse((root / 'site').exists())


    def test_shorts_become_vertical_cards(self):
        sys.path.insert(0, str(SCRIPT.parent))
        from build_pages import render_shorts
        page = '<div id="shorts-row"><!-- shorts:start -->\nold\n<!-- shorts:end --></div>'
        shorts = [
            {'id': 'T2rpIPpmVdU', 'title': '【歌ってみた】可愛くてごめん / HoneyWorks | covered by 多帕 Topa'},
            {'id': 'b1zcwZuvuTc', 'title': '大安森林公園公共鋼琴！ENDLESS RAIN！   #vtuber #cover'},
            {'id': 'x<y>zzzzzzz', 'title': 'A & <B>'},
        ]
        rendered = render_shorts(page, shorts)
        self.assertNotIn('old', rendered)
        self.assertIn('href="https://www.youtube.com/shorts/T2rpIPpmVdU" data-video-id="T2rpIPpmVdU" data-short="true"', rendered)
        self.assertIn('src="https://i.ytimg.com/vi/T2rpIPpmVdU/oardefault.jpg"', rendered)
        self.assertIn('<h3>可愛くてごめん / HoneyWorks</h3>', rendered)
        self.assertIn('<h3>大安森林公園公共鋼琴！ENDLESS RAIN！</h3>', rendered)
        self.assertIn('<h3>A &amp; &lt;B&gt;</h3>', rendered)
        self.assertNotIn('x<y>', rendered)
        self.assertEqual(render_shorts(page, []), page)

    def test_song_counts_follow_the_cards(self):
        sys.path.insert(0, str(SCRIPT.parent))
        from build_pages import render_stats
        page = (
            '<span data-stat="all">9</span><span data-stat="original">9</span><span data-stat="cover">9</span><span data-stat="short">9</span>'
            '<!-- videos:start -->\n<a class="video-card" data-category="cover"></a>'
            '<a class="video-card" data-category="original"></a><a class="video-card" data-category="cover"></a>'
            '\n<!-- videos:end -->'
            '<!-- shorts:start -->\n<a class="short-card"></a>\n<!-- shorts:end -->'
        )
        rendered = render_stats(page)
        self.assertIn('data-stat="all">3<', rendered)
        self.assertIn('data-stat="original">1<', rendered)
        self.assertIn('data-stat="cover">2<', rendered)
        self.assertIn('data-stat="short">1<', rendered)
        no_lists = '<span data-stat="cover">16</span>'
        self.assertEqual(render_stats(no_lists), no_lists)

    def test_shorts_playlist_plus_keywords(self):
        sys.path.insert(0, str(SCRIPT.parent))
        from fetch_videos import excluded_shorts, merge_shorts
        playlist = [{'id': 'p2', 'title': '【歌ってみた】B'}, {'id': 'p1', 'title': '【歌ってみた】A'}]
        tab = [
            {'id': 'p1', 'title': '【歌ってみた】A', 'published': '2026-01-01T00:00:00Z'},
            {'id': 'old', 'title': '【歌ってみた】舊的', 'published': '2025-01-01T00:00:00Z'},
            {'id': 'new', 'title': 'bling-bang-bang-born 歌ってみた', 'published': '2026-06-01T00:00:00Z'},
            {'id': 'cov', 'title': '從前說｜covered by 多帕', 'published': '2025-06-01T00:00:00Z'},
            {'id': 'talk', 'title': '美國超市好多酷東西！', 'published': '2026-07-01T00:00:00Z'},
            {'id': 'recap', 'title': '【2025歌ってみたまとめ】', 'published': '2026-12-01T00:00:00Z'},
            {'id': 'discover', 'title': 'I discovered a cat', 'published': '2026-08-01T00:00:00Z'},
        ]
        merged = merge_shorts(playlist, tab, {'recap'})
        self.assertEqual([item['id'] for item in merged], ['p2', 'p1', 'new', 'cov', 'old'])
        self.assertEqual([item['id'] for item in merge_shorts(playlist, [], {'p1'})], ['p2'])
        with tempfile.TemporaryDirectory() as temp:
            listing = Path(temp) / 'exclude.txt'
            listing.write_text('# comment\nabc123  # why\n\n  def456\n', encoding='utf-8')
            self.assertEqual(excluded_shorts(listing), {'abc123', 'def456'})
            self.assertEqual(excluded_shorts(Path(temp) / 'missing.txt'), set())
        self.assertIn('WeTJlrdHHCE', excluded_shorts())

if __name__ == '__main__':
    unittest.main()
