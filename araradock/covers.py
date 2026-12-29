"""Fetch only known Spotify image hosts on explicit opt-in, without redirects."""
import re

from .bounded import bounded

LIMIT = 8 * 1024 * 1024
COVER = re.compile(r'https://(i\.scdn\.co|i\.spotifycdn\.com)(/image/[a-zA-Z0-9_-]{8,128})')


def download(url):
    match = COVER.fullmatch(url)
    if not match:
        return None
    import http.client  # Only for a remote cover: a local one needs neither this nor ssl.
    connection = http.client.HTTPSConnection(match[1], timeout=4)
    try:
        connection.request('GET', match[2], headers={'Accept': 'image/jpeg,image/png'})
        response = connection.getresponse()
        if response.status != 200 or response.headers.get_content_type() not in ('image/jpeg','image/png'):
            return None
        data = bounded(response, LIMIT)
        if len(data) <= LIMIT and data.startswith((b'\xff\xd8\xff', b'\x89PNG\r\n\x1a\n')):
            return data
    except (OSError, http.client.HTTPException):
        return None
    finally:
        connection.close()
