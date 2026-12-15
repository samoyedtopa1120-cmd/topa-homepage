import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from build_pages import render_streams  # noqa: E402
from fetch_streams import keep_newest, latest_twitch_stream, latest_youtube_stream, twitch_duration  # noqa: E402

NOW = datetime(2026, 12, 15, 13, 10, tzinfo=timezone.utc)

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
        archive = [{'created_at': '2026-12-12T11:30:00Z', 'title': 'vod', 'url': 'https://www.twitch.tv/videos/1',
                    'duration': '1h45m3s'}]
        self.assertEqual(latest_twitch_stream(live, archive, NOW), {
            'started': '2026-12-15T12:00:00Z', 'live': True, 'title': 'now',
            'url': 'https://www.twitch.tv/topa_1120', 'seen': '2026-12-15T13:10:00Z'})
        past = latest_twitch_stream([], archive, NOW)
        self.assertEqual((past['started'], past['ended']), ('2026-12-12T11:30:00Z', '2026-12-12T13:15:03Z'))
        self.assertNotIn('ended', latest_twitch_stream([], [{**archive[0], 'duration': '?'}], NOW))
        self.assertIsNone(latest_twitch_stream([], [], NOW))
        self.assertIsNone(twitch_duration(''))

    def test_a_stream_no_longer_live_ends_when_it_was_last_seen(self):
        live = {'twitch': {'started': '2026-12-15T12:00:00Z', 'live': True, 'title': 'a', 'url': 'u',
                           'seen': '2026-12-15T12:40:00Z'}}
        still = {'twitch': {**live['twitch'], 'seen': '2026-12-15T13:10:00Z'}}
        self.assertEqual(keep_newest(live, still), still, 'A later check of the same stream wins')
        over = keep_newest(live, {})['twitch']
        self.assertEqual((over['live'], over['ended']), (False, '2026-12-15T12:40:00Z'))
        self.assertNotIn('seen', over)
        self.assertEqual(keep_newest({'twitch': over}, {}), {'twitch': over}, 'An ended stream stays as it is')
        newer = {'twitch': {'started': '2026-12-18T12:00:00Z', 'live': True, 'title': 'b', 'url': 'u', 'seen': 'x'}}
        self.assertEqual(keep_newest(live, newer)['twitch']['title'], 'b')
        legacy = keep_newest({'twitch': {'started': '2026-12-15T12:00:00Z', 'live': True}}, {})['twitch']
        self.assertEqual(legacy, {'started': '2026-12-15T12:00:00Z', 'live': False}, 'No "seen": the end stays unknown')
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

    def test_twitch_live_then_counted_from_the_end(self):
        hero = ('<p class="hero-last" hidden><a class="hero-last-link" data-hero-stream="twitch" hidden></a></p>')
        live = {'twitch': {'started': '2026-12-15T13:48:00Z', 'live': True, 'title': 'T', 'url': 'https://www.twitch.tv/topa_1120',
                           'seen': '2026-12-15T14:40:00Z'}}
        rendered = render_streams(PAGE + hero, live)
        self.assertIn('<small class="link-last is-live" data-last-stream="twitch"><span class="link-live" data-i18n="links.live">直播中</span>', rendered)
        self.assertIn('<time datetime="2026-12-15T21:48+08:00" data-seen="2026-12-15T22:40+08:00">2026.12.15 21:48</time>', rendered)
        self.assertIn('<a class="hero-last-link is-live" data-hero-stream="twitch"', rendered)
        self.assertIn('title="T · 2026.12.15 21:48– (UTC+8)"', rendered)
        self.assertIn('<time datetime="2026-12-15T22:40+08:00" data-ago data-live><span data-i18n="hero.live">直播中</span></time>', rendered)
        over = {'twitch': {'started': '2026-12-15T13:48:00Z', 'live': False, 'title': 'T',
                           'url': 'https://www.twitch.tv/topa_1120', 'ended': '2026-12-15T16:20:00Z'}}
        rendered = render_streams(PAGE + hero, over)
        self.assertIn('<time datetime="2026-12-15T21:48+08:00" data-ended="2026-12-16T00:20+08:00">2026.12.15 21:48–12.16 00:20</time>', rendered)
        self.assertIn('title="T · 2026.12.15 21:48–12.16 00:20 (UTC+8)"', rendered)
        self.assertIn('<time datetime="2026-12-16T00:20+08:00" data-ago>12/16 00:20</time>', rendered)
        self.assertNotIn('is-live', rendered)
        same_day = {'twitch': {**over['twitch'], 'ended': '2026-12-15T15:00:00Z'}}
        self.assertIn('>2026.12.15 21:48–23:00</time>', render_streams(PAGE, same_day))


if __name__ == '__main__':
    unittest.main()
