import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from build_pages import render_streams  # noqa: E402
from fetch_streams import keep_newest, latest_twitch_stream, latest_youtube_stream  # noqa: E402

PAGE = (
    '<div class="link-copy"><strong>Topa Ch. 多帕</strong>'
    '<small class="link-last" data-last-stream="youtube" hidden><span data-i18n="links.lastStream">最後開台</span> <time></time></small></div>'
    '<div class="link-copy"><strong>topa_1120</strong>'
    '<small class="link-last" data-last-stream="twitch" hidden><span data-i18n="links.lastStream">最後開台</span> <time></time></small></div>'
)


class FetchStreamsTests(unittest.TestCase):
    def test_youtube_picks_the_newest_stream_that_started(self):
        videos = [
            {'id': 'upload', 'snippet': {'title': 'cover'}},
            {'id': 'old', 'snippet': {'title': 'old'}, 'liveStreamingDetails': {
                'actualStartTime': '2026-12-01T12:00:00Z', 'actualEndTime': '2026-12-01T14:00:00Z'}},
            {'id': 'new', 'snippet': {'title': 'new'}, 'liveStreamingDetails': {
                'actualStartTime': '2026-12-10T13:00:00Z', 'actualEndTime': '2026-12-10T15:00:00Z'}},
            {'id': 'planned', 'snippet': {'title': 'later'}, 'liveStreamingDetails': {
                'scheduledStartTime': '2026-12-20T13:00:00Z'}},
        ]
        self.assertEqual(latest_youtube_stream(videos), {
            'started': '2026-12-10T13:00:00Z', 'live': False, 'title': 'new',
            'url': 'https://www.youtube.com/watch?v=new'})
        self.assertIsNone(latest_youtube_stream(videos[:1]))

    def test_twitch_uses_the_live_stream_then_the_last_broadcast(self):
        live = [{'started_at': '2026-12-15T12:00:00Z', 'title': 'now'}]
        archive = [{'created_at': '2026-12-12T11:30:00Z', 'title': 'vod', 'url': 'https://www.twitch.tv/videos/1'}]
        self.assertTrue(latest_twitch_stream(live, archive)['live'])
        self.assertEqual(latest_twitch_stream([], archive)['started'], '2026-12-12T11:30:00Z')
        self.assertIsNone(latest_twitch_stream([], []))

    def test_a_recorded_stream_is_kept_until_a_newer_one(self):
        before = {'twitch': {'started': '2026-12-15T12:00:00Z', 'live': True, 'title': 'a', 'url': 'u'}}
        self.assertEqual(keep_newest(before, {})['twitch']['started'], '2026-12-15T12:00:00Z')
        self.assertFalse(keep_newest(before, {})['twitch']['live'])
        newer = {'twitch': {'started': '2026-12-18T12:00:00Z', 'live': True, 'title': 'b', 'url': 'u'}}
        self.assertEqual(keep_newest(before, newer)['twitch']['title'], 'b')
        self.assertEqual(keep_newest({'twitch': {'broken': 1}}, {}), {})

    def test_page_shows_taiwan_time_and_hides_unknown_platforms(self):
        rendered = render_streams(PAGE, {'youtube': {'started': '2026-12-10T13:00:00Z'}})
        self.assertIn('<small class="link-last" data-last-stream="youtube"><span data-i18n="links.lastStream">最後開台</span> '
                      '<time datetime="2026-12-10T21:00+08:00">2026.12.10 21:00</time></small>', rendered)
        self.assertIn('data-last-stream="twitch" hidden', rendered)
        self.assertEqual(render_streams(PAGE, None), PAGE)

    def test_banner_links_to_the_last_stream(self):
        hero = ('<p class="hero-last" hidden><span data-i18n="hero.lastStream">上次開台</span>'
                '<a class="hero-last-link" data-hero-stream="youtube" hidden></a>'
                '<a class="hero-last-link" data-hero-stream="twitch" hidden></a></p>')
        self.assertEqual(render_streams(hero, {}), hero, 'No data keeps the banner line hidden')
        rendered = render_streams(hero, {'youtube': {'started': '2026-12-07T13:10:48Z', 'title': 'A&B',
                                                     'url': 'https://www.youtube.com/watch?v=abc'}})
        self.assertIn('<p class="hero-last">', rendered)
        self.assertIn('href="https://www.youtube.com/watch?v=abc" title="A&amp;B · 2026.12.07 21:10 (UTC+8)"', rendered)
        self.assertIn('<time datetime="2026-12-07T21:10+08:00" data-ago>12/07 21:10</time>', rendered)
        self.assertIn('data-hero-stream="twitch" hidden></a>', rendered)


if __name__ == '__main__':
    unittest.main()
