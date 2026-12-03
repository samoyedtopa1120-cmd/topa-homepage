"""Check that the X accounts named in the fan-art credits still exist.

Writes {"checked_at": ..., "handles": {"guromental": true, "xcwfinis": false, ...}}:
  true   the account exists, so the handle is linked
  false  X says there is no such account (deleted, renamed or suspended) every time it is asked,
         so the link is left out
  null   the check itself failed (network, rate limit); the handle stays linked rather than vanishing for a day

Accounts are looked up through the public FixTweet API (api.fxtwitter.com), because x.com profile
pages need a login and answer 200 for every name.
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from build_pages import X_HANDLE, fanart_handles  # noqa: E402

API = 'https://api.fxtwitter.com/'
USER_AGENT = 'topa-homepage-link-check'


NOT_FOUND_CONFIRMATIONS = 5  # the API sometimes answers "not found" for live accounts, so ask again before trusting it


def lookup(handle: str):
    """One API answer: True (exists), False (not found) or None (no usable answer)."""
    try:
        request = urllib.request.Request(API + handle, headers={'User-Agent': USER_AGENT})
        with urllib.request.urlopen(request, timeout=20) as response:
            data = json.loads(response.read())
    except urllib.error.HTTPError as error:
        return False if error.code == 404 else None
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None
    if data.get('code') == 200 and (data.get('user') or {}).get('screen_name', '').lower() == handle.lower():
        return True
    return False if data.get('code') == 404 else None


def account_exists(handle: str, answer=lookup, pause=1.5):
    """True as soon as one lookup finds the account; False only after every lookup says "not found"."""
    answers = []
    for attempt in range(NOT_FOUND_CONFIRMATIONS):
        result = answer(handle)
        if result is True:
            return True
        answers.append(result)
        if attempt < NOT_FOUND_CONFIRMATIONS - 1:
            time.sleep(pause)
    return False if all(result is False for result in answers) else None


def collect_handles(pages, fanart_json=None):
    handles = []
    for page in pages:
        if page.exists():
            handles += fanart_handles(page.read_text(encoding='utf-8'))
    if fanart_json and fanart_json.exists():
        for item in json.loads(fanart_json.read_text(encoding='utf-8')):
            for field in ('artist', 'client'):
                handles += X_HANDLE.findall(item.get(field, ''))
    unique = {}
    for handle in handles:
        unique.setdefault(handle.lower(), handle)
    return unique


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('output', type=Path)
    parser.add_argument('pages', type=Path, nargs='+', help='index.html files to read the fan-art credits from')
    parser.add_argument('--fanart', type=Path, help='fanart.json from fetch_fanart.py, if any')
    args = parser.parse_args()

    status = {}
    for key, handle in sorted(collect_handles(args.pages, args.fanart).items()):
        status[key] = account_exists(handle)
        print(f'@{handle}: ' + {True: 'ok', False: 'not found on X (link removed)', None: 'could not check (kept)'}[status[key]])
        time.sleep(0.4)
    args.output.write_text(json.dumps({
        'checked_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'handles': status,
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())
