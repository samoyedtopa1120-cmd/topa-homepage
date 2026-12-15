"""Find when Topa last went live on YouTube and on Twitch, and save it to a JSON file.

YouTube needs YOUTUBE_API_KEY (the same key as fetch_videos.py). Twitch needs TWITCH_CLIENT_ID and
TWITCH_CLIENT_SECRET from an application registered at https://dev.twitch.tv/console. A platform
whose keys are missing, or whose lookup fails, is left out of the file; the page then hides its line.

Twitch has no "last went live" field, and Topa keeps no past broadcasts, so the workflow asks every
30 minutes whether a stream is in progress (her streams last at least 45 minutes). Each check that finds her
live records "seen"; --previous reads the file published by the last deployment, so once a check finds her
offline, the stream is kept with "ended" set to the last time it was seen live (at most ~30 minutes early).
If a past broadcast does exist, its start plus duration is used instead.

Output: {"youtube": {"started": ISO time, "live": bool, "title": ..., "url": ...},
         "twitch": {"started": ..., "live": bool, "title": ..., "url": ..., "seen": ISO time while live,
                    "ended": ISO time once over}}
With --changed-output, "changed=true|false" (whether the file differs from --previous) is appended there.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

CHANNEL_ID = 'UC2Vvw_S0IZvvrEmYu6Jz6XA'
UPLOADS = 'UU' + CHANNEL_ID[2:]
YOUTUBE = 'https://www.googleapis.com/youtube/v3/'
TWITCH_LOGIN = 'topa_1120'
TWITCH_TOKEN = 'https://id.twitch.tv/oauth2/token'
TWITCH = 'https://api.twitch.tv/helix/'
# Streams are looked for among this many of the newest uploads (2 API pages).
YOUTUBE_PAGES = 2


def request_json(url: str, data: bytes = None, headers=None):
    request = urllib.request.Request(url, data=data, headers={'User-Agent': 'topa-homepage-stream-sync', **(headers or {})})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read())


def iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def parse_time(text: str) -> datetime:
    return datetime.fromisoformat(text.replace('Z', '+00:00'))


def latest_youtube_stream(videos):
    """videos: items of videos.list with liveStreamingDetails. Scheduled streams that never started are skipped."""
    best = None
    for video in videos:
        details = video.get('liveStreamingDetails') or {}
        started = details.get('actualStartTime')
        if not started:
            continue
        if best is None or parse_time(started) > parse_time(best['started']):
            best = {
                'started': iso(parse_time(started)),
                'live': not details.get('actualEndTime'),
                'title': video.get('snippet', {}).get('title', ''),
                'url': f'https://www.youtube.com/watch?v={video["id"]}',
            }
    return best


def fetch_youtube(key: str):
    ids, token = [], ''
    for _ in range(YOUTUBE_PAGES):
        query = {'part': 'contentDetails', 'playlistId': UPLOADS, 'maxResults': 50, 'key': key}
        if token:
            query['pageToken'] = token
        page = request_json(YOUTUBE + 'playlistItems?' + urllib.parse.urlencode(query))
        ids += [item['contentDetails']['videoId'] for item in page.get('items', [])]
        token = page.get('nextPageToken')
        if not token:
            break
    videos = []
    for start in range(0, len(ids), 50):
        query = {'part': 'snippet,liveStreamingDetails', 'id': ','.join(ids[start:start + 50]), 'key': key}
        videos += request_json(YOUTUBE + 'videos?' + urllib.parse.urlencode(query)).get('items', [])
    return latest_youtube_stream(videos)


def twitch_duration(text: str):
    """"1h2m3s" (the format of /videos) as a timedelta; None if it cannot be read."""
    match = re.fullmatch(r'(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?', text or '')
    if not text or not match:
        return None
    hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return timedelta(hours=hours, minutes=minutes, seconds=seconds)


def latest_twitch_stream(live, archives, now: datetime):
    """live: items of /streams (empty when offline); archives: items of /videos?type=archive, newest first."""
    if live:
        stream = live[0]
        return {'started': iso(parse_time(stream['started_at'])), 'live': True,
                'title': stream.get('title', ''), 'url': f'https://www.twitch.tv/{TWITCH_LOGIN}', 'seen': iso(now)}
    if archives:
        video = archives[0]
        started = parse_time(video['created_at'])
        stream = {'started': iso(started), 'live': False,
                  'title': video.get('title', ''), 'url': video.get('url') or f'https://www.twitch.tv/{TWITCH_LOGIN}'}
        length = twitch_duration(video.get('duration', ''))
        if length:
            stream['ended'] = iso(started + length)
        return stream
    return None


def fetch_twitch(client_id: str, secret: str, now: datetime):
    body = urllib.parse.urlencode({'client_id': client_id, 'client_secret': secret,
                                   'grant_type': 'client_credentials'}).encode()
    token = request_json(TWITCH_TOKEN, data=body)['access_token']
    headers = {'Client-Id': client_id, 'Authorization': f'Bearer {token}'}
    users = request_json(TWITCH + 'users?' + urllib.parse.urlencode({'login': TWITCH_LOGIN}), headers=headers)['data']
    if not users:
        raise ValueError(f'Twitch user {TWITCH_LOGIN} not found')
    user_id = users[0]['id']
    live = request_json(TWITCH + 'streams?' + urllib.parse.urlencode({'user_id': user_id}), headers=headers)['data']
    archives = [] if live else request_json(
        TWITCH + 'videos?' + urllib.parse.urlencode({'user_id': user_id, 'type': 'archive', 'first': 1}),
        headers=headers)['data']
    return latest_twitch_stream(live, archives, now)


def load_previous(url: str):
    """streams.json of the site as last deployed; nothing on the first run or if it cannot be read."""
    # The query keeps a cached copy (Pages caches for 10 minutes) from hiding the last deployment.
    try:
        data = request_json(url + ('&' if '?' in url else '?') + f't={int(time.time())}')
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        print(f'No earlier stream times ({error}).')
        return {}
    return data if isinstance(data, dict) else {}


def remembered(stream):
    """A stream from the last deployment that this check did not find live: it is over. If it was live
    then, it ended after the last check that saw it ("seen"); without that time, "ended" stays unknown."""
    stream = {**stream, 'live': False}
    seen = stream.pop('seen', None)
    if seen and not stream.get('ended'):
        stream['ended'] = seen
    return stream


def keep_newest(previous, current):
    """Per platform, the stream that started last; this check wins over the remembered copy of the same stream."""
    merged = {}
    for platform in set(previous) | set(current):
        candidates = [stream for stream in (current.get(platform),) if stream]
        old = previous.get(platform)
        if isinstance(old, dict) and old.get('started'):
            candidates.append(remembered(old))
        try:
            merged[platform] = max(candidates, key=lambda stream: parse_time(stream['started']))
        except (KeyError, ValueError):
            continue
    return {platform: merged[platform] for platform in sorted(merged)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--previous', help='URL of the streams.json published by the last deployment')
    parser.add_argument('--changed-output', type=Path, help='file to append "changed=true|false" to ($GITHUB_OUTPUT)')
    args = parser.parse_args()
    result, problems, previous = {}, [], {}
    now = datetime.now(timezone.utc)
    youtube_key = os.environ.get('YOUTUBE_API_KEY', '').strip()
    if youtube_key:
        try:
            result['youtube'] = fetch_youtube(youtube_key)
        except (urllib.error.URLError, KeyError, ValueError) as error:
            # HTTPError reports the status only, so the key never appears in the message.
            problems.append(f'YouTube: {error}')
    else:
        problems.append('YouTube: YOUTUBE_API_KEY is not set')
    client_id = os.environ.get('TWITCH_CLIENT_ID', '').strip()
    secret = os.environ.get('TWITCH_CLIENT_SECRET', '').strip()
    if client_id and secret:
        try:
            result['twitch'] = fetch_twitch(client_id, secret, now)
        except (urllib.error.URLError, KeyError, ValueError) as error:
            problems.append(f'Twitch: {error}')
    else:
        problems.append('Twitch: TWITCH_CLIENT_ID / TWITCH_CLIENT_SECRET are not set')
    result = {platform: stream for platform, stream in result.items() if stream}
    if args.previous:
        previous = load_previous(args.previous)
        result = keep_newest(previous, result)
    for platform, stream in result.items():
        state = ' (live now)' if stream['live'] else f', ended {stream["ended"]}' if stream.get('ended') else ''
        print(f'{platform}: last stream started {stream["started"]}{state}.')
    if result:
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    if args.changed_output:
        changed = bool(result) and result != previous
        with args.changed_output.open('a', encoding='utf-8') as output:
            output.write(f'changed={"true" if changed else "false"}\n')
        print('Changed since the last deployment.' if changed else 'Same as the last deployment.')
    if problems:
        sys.exit('Some platforms were skipped; their line stays hidden.\n' + '\n'.join(problems))
