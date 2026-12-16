"""Public stable-release discovery. Call from a background worker, not the GUI."""
from dataclasses import dataclass
import json
import time
from threading import Lock
import re
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

REPOSITORY = 'Andreyfdfd/MusicLocal'
API = f'https://api.github.com/repos/{REPOSITORY}/releases/latest'
CURRENT_VERSION = "2.2.0"

@dataclass(frozen=True)
class ReleaseResult:
    status: str
    version: str = ''
    notes: str = ''
    release_url: str = ''
    installer_url: str = ''
    sha256: str = ''
    retry_at: float = 0


def version_tuple(value):
    match = re.fullmatch(r'v?(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)', value, re.ASCII)
    if not match:
        raise ValueError('Not a stable semantic version')
    return tuple(map(int, match.groups()))


def interpret_release(data, current=CURRENT_VERSION):
    installed = version_tuple(current)
    if not isinstance(data, dict):
        return ReleaseResult('unavailable')
    if data.get('draft') is not False or data.get('prerelease') is not False:
        return ReleaseResult('no_release')
    try:
        version = version_tuple(data.get('tag_name', ''))
    except (ValueError, TypeError):
        return ReleaseResult('unavailable')
    if version <= installed:
        return ReleaseResult('current')
    tag = data['tag_name']
    version_text = '.'.join(map(str, version))
    release_url = f'https://github.com/{REPOSITORY}/releases/tag/{tag}'
    expected = f'MusicLocal-{version_text}-Setup.exe'
    for asset in data.get('assets', []) or []:
        if not isinstance(asset, dict) or asset.get('name') != expected or asset.get('state') != 'uploaded':
            continue
        url = asset.get('browser_download_url', '')
        if url != f'https://github.com/{REPOSITORY}/releases/download/{tag}/{expected}':
            continue
        digest = asset.get('digest') or ''
        sha = digest[7:].lower() if isinstance(digest,str) and re.fullmatch(r'sha256:[a-fA-F0-9]{64}',digest) else ''
        return ReleaseResult('available',version_text,str(data.get('body') or ''),release_url,url,sha)
    return ReleaseResult('available',version_text,str(data.get('body') or ''),release_url)


def check_release(current=CURRENT_VERSION, *, opener=urlopen, timeout=8):
    version_tuple(current)
    request = Request(API, headers={'Accept':'application/vnd.github+json','User-Agent':'MusicLocal-Update','X-GitHub-Api-Version':'2022-11-28'})
    try:
        with opener(request, timeout=timeout) as response:
            if response.geturl() != API:
                return ReleaseResult('unavailable')
            raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                return ReleaseResult('unavailable')
            return interpret_release(json.loads(raw), current)
    except HTTPError as exc:
        try:
            headers = exc.headers or {}
            limited = exc.code == 429 or (exc.code == 403 and (
                headers.get('X-RateLimit-Remaining') == '0' or headers.get('Retry-After') is not None
                or b'rate limit' in (exc.read(8192) if exc.fp is not None else b'').lower()))
            if limited:
                now = time.time()
                deadlines = [now + 60]
                for key, offset in [('X-RateLimit-Reset', 0), ('Retry-After', now)]:
                    try:
                        deadlines.append(float(headers[key]) + offset)
                    except (KeyError, TypeError, ValueError):
                        pass
                if len(deadlines) == 1:
                    deadlines.append(now + 3600)
                return ReleaseResult('rate_limited', retry_at=max(deadlines))
            return ReleaseResult('no_release' if exc.code == 404 else 'unavailable')
        finally:
            exc.close()
    except (URLError, OSError, ValueError, TypeError, UnicodeError, AttributeError):
        return ReleaseResult('unavailable')


# LUNAR_UPDATE_RATE_LIMIT_10C
class ReleaseCache:
    def __init__(self, fetch=check_release, clock=time.time):
        self.fetch = fetch
        self.clock = clock
        self.lock = Lock()
        self.result = None
        self.until = 0

    def check(self):
        with self.lock:
            if self.result is not None and self.clock() < self.until:
                return self.result
            result = self.fetch()
            self.result = result
            self.until = (result.retry_at if result.status == 'rate_limited'
                          else self.clock() + (3600 if result.status in
                          ('available', 'current', 'no_release') else 60))
            return result

cached_release = ReleaseCache().check
