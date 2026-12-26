"""Shared helpers for SportsHub: errors, HTML escaping, time zones, message splitting and cached downloads."""
import html
import json
import re
import threading
import time
import urllib.parse
import urllib.request
from datetime import timedelta, timezone
from zoneinfo import ZoneInfo, available_timezones

UTC = timezone.utc


class ToolError(Exception):
    """The user typed something we can't use; the message is shown to them."""


class DataError(Exception):
    """A public data feed failed or returned something unreadable."""


def esc(value):
    return html.escape(str(value), quote=False)


CITY_ALIASES = {
    "abuja": "Africa/Lagos", "accra": "Africa/Accra", "mumbai": "Asia/Kolkata", "delhi": "Asia/Kolkata",
    "india": "Asia/Kolkata", "nigeria": "Africa/Lagos", "ghana": "Africa/Accra", "kenya": "Africa/Nairobi",
    "uk": "Europe/London", "abudhabi": "Asia/Dubai", "beijing": "Asia/Shanghai", "washington": "America/New_York",
    "sanfrancisco": "America/Los_Angeles", "boston": "America/New_York", "miami": "America/New_York",
}


def _plain(name):
    return re.sub(r"[^a-z]", "", name.lower())


def parse_tz(text):
    """'Lagos', 'Europe/London', '+1' or 'UTC+05:30' -> (tzinfo, label)."""
    raw = (text or "").strip()
    m = re.fullmatch(r"(?:utc|gmt)?\s*([+-])\s*(\d{1,2})(?::?([0-5]\d))?", raw, re.I)
    if m:
        hours, minutes = int(m.group(2)), int(m.group(3) or 0)
        if hours * 60 + minutes <= 14 * 60:
            sign = 1 if m.group(1) == "+" else -1
            offset = timezone(sign * timedelta(hours=hours, minutes=minutes))
            return offset, "UTC%s%d%s" % (m.group(1), hours, ":%02d" % minutes if minutes else "")
    elif raw.lower() in ("utc", "gmt"):
        return UTC, "UTC"
    elif _plain(raw):
        wanted = _plain(raw)
        name = CITY_ALIASES.get(wanted)
        if not name:
            for zone in sorted(available_timezones()):
                if wanted in (_plain(zone), _plain(zone.rsplit("/", 1)[-1])):
                    name = zone
                    break
        if name:
            return ZoneInfo(name), name.rsplit("/", 1)[-1].replace("_", " ")
    raise ToolError("I don't know that time zone. Try a city like Lagos or London, or an offset like +1.")


def split_message(text, limit=4000):
    """Split long text into Telegram-sized parts, preferably at line breaks."""
    parts = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit)
        if cut <= 0:
            cut = limit
        parts.append(text[:cut].rstrip())
        text = text[cut:].lstrip("\n")
    parts.append(text)
    return parts


_CACHE = {}
_LOCK = threading.Lock()


def cached(url, params, ttl=60, kind="json", parse=None):
    """GET a URL, remembering the answer for ttl seconds. kind is 'json' or 'raw' (bytes).
    parse shrinks the decoded reply, so only its result is kept in memory."""
    if params:
        url += "?" + urllib.parse.urlencode(params)
    now = time.time()
    with _LOCK:
        hit = _CACHE.get(url)
    if hit and hit[0] > now:
        return hit[1]
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "SportsHub/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read()
        data = body if kind == "raw" else json.loads(body.decode("utf-8"))
        if parse:
            data = parse(data)
    except Exception as e:  # network, HTTP and decoding errors all mean "no data"
        raise DataError(str(e))
    with _LOCK:
        if len(_CACHE) > 500:
            _CACHE.clear()
        _CACHE[url] = (now + ttl, data)
    return data
