"""Scores, fixtures, results and tables from ESPN's public JSON feeds (no API key)."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from common import UTC, DataError, cached, esc

SITE = "https://site.web.api.espn.com/apis/site/v2/sports/%s/%s/scoreboard"
STANDINGS = "https://site.web.api.espn.com/apis/v2/sports/%s/%s/standings"

# key: (sport, ESPN league code, name, emoji)
LEAGUES = {
    "pl": ("soccer", "eng.1", "Premier League", "⚽"),
    "laliga": ("soccer", "esp.1", "La Liga", "⚽"),
    "bundesliga": ("soccer", "ger.1", "Bundesliga", "⚽"),
    "seriea": ("soccer", "ita.1", "Serie A", "⚽"),
    "ligue1": ("soccer", "fra.1", "Ligue 1", "⚽"),
    "ucl": ("soccer", "uefa.champions", "Champions League", "⚽"),
    "uel": ("soccer", "uefa.europa", "Europa League", "⚽"),
    "mls": ("soccer", "usa.1", "MLS", "⚽"),
    "nba": ("basketball", "nba", "NBA", "🏀"),
    "nfl": ("football", "nfl", "NFL", "🏈"),
    "mlb": ("baseball", "mlb", "MLB", "⚾"),
    "nhl": ("hockey", "nhl", "NHL", "🏒"),
}
ALIASES = {"epl": "pl", "premierleague": "pl", "england": "pl", "spain": "laliga", "germany": "bundesliga",
           "italy": "seriea", "france": "ligue1", "championsleague": "ucl", "europaleague": "uel",
           "basketball": "nba", "baseball": "mlb", "hockey": "nhl"}


def _plain(text):
    return "".join(c for c in text.lower() if c.isalnum())


def find_league(text):
    t = _plain(text)
    t = ALIASES.get(t, t)
    return t if t in LEAGUES else None


def parse_event(raw, key):
    """Turn one ESPN event into a flat dict, or None if it isn't a two-team match."""
    try:
        comp = raw["competitions"][0]
        sides = {c["homeAway"]: c for c in comp["competitors"]}
        home, away = sides["home"], sides["away"]
        status = raw["status"]
        sport = LEAGUES[key][0]
        when = datetime.fromisoformat(raw["date"].replace("Z", "+00:00"))
        return {
            "id": str(raw["id"]), "league": key, "date": when,
            "state": status["type"]["state"],  # pre, in or post
            "detail": status["type"].get("shortDetail", ""),
            "live": status["type"].get("shortDetail", ""),
            "home": home["team"]["displayName"], "away": away["team"]["displayName"],
            # team ids are only unique within a sport
            "home_id": "%s:%s" % (sport, home["team"]["id"]), "away_id": "%s:%s" % (sport, away["team"]["id"]),
            "hs": home.get("score"), "as": away.get("score"),
        }
    except (KeyError, IndexError, TypeError, ValueError):
        return None


def _periods(start, end):
    """The feed takes a day (YYYYMMDD) or a month (YYYYMM), not a range."""
    days = [start + timedelta(days=n) for n in range((end - start).days + 1)]
    if len(days) <= 3:  # alerts and today's scores: small downloads
        return [d.strftime("%Y%m%d") for d in days]
    return sorted({d.strftime("%Y%m") for d in days})


def fetch_events(key, start, end):
    """Matches between two dates (inclusive), or None if the feed failed."""
    sport, code = LEAGUES[key][:2]

    def parse(data):
        return [e for e in (parse_event(raw, key) for raw in data.get("events", [])) if e]

    events = {}
    try:
        for period in _periods(start, end):
            for ev in cached(SITE % (sport, code), {"dates": period, "limit": 1000}, ttl=45, parse=parse):
                # a late US match falls on the next day in UTC
                if start <= ev["date"].date() <= end + timedelta(days=1):
                    events[ev["id"]] = ev
    except DataError:
        return None
    return sorted(events.values(), key=lambda e: e["date"])


def fetch_many(keys, start, end):
    with ThreadPoolExecutor(max_workers=6) as pool:
        return dict(zip(keys, pool.map(lambda k: fetch_events(k, start, end), keys)))


def fetch_window(tz):
    """All leagues, one week back to two weeks ahead -> (events, all_failed)."""
    today = datetime.now(tz).date()
    data = fetch_many(list(LEAGUES), today - timedelta(days=7), today + timedelta(days=14))
    events = sorted((e for evs in data.values() for e in evs or []), key=lambda e: e["date"])
    return events, all(evs is None for evs in data.values())


def _line(ev, tz, with_date=False):
    when = ev["date"].astimezone(tz)
    day = when.strftime("%a %d %b ") if with_date else ""
    if ev["state"] == "pre":
        if ev["detail"].lower() in ("postponed", "canceled"):
            return "%s%s vs %s (%s)" % (day, ev["home"], ev["away"], ev["detail"])
        return "%s%s  %s vs %s" % (day, when.strftime("%H:%M"), ev["home"], ev["away"])
    score = "%s %s-%s %s" % (ev["home"], ev["hs"] or "0", ev["as"] or "0", ev["away"])
    if ev["state"] == "in":
        return "🔴 %s%s  (%s)" % (day, score, ev["live"])
    return "%s%s  (%s)" % (day, score, ev["detail"])


def _listing(title, tz, key, start, end, keep, with_date, newest_first=False, per_league=12, empty="No matches."):
    keys = [key] if key else list(LEAGUES)
    data = fetch_many(keys, start, end)
    if all(evs is None for evs in data.values()):
        raise DataError("scores feed unavailable")
    lines = [title]
    for k in keys:
        evs = [e for e in data[k] or [] if keep(e)]
        if newest_first:
            evs.reverse()
        if not evs:
            continue
        limit = 30 if key else per_league
        lines.append("\n%s %s" % (LEAGUES[k][3], LEAGUES[k][2]))
        lines += [_line(e, tz, with_date) for e in evs[:limit]]
        if len(evs) > limit:
            lines.append("… and %d more" % (len(evs) - limit))
    if len(lines) == 1:
        lines.append("\n" + empty)
    missing = [LEAGUES[k][2] for k in keys if data[k] is None]
    if missing:
        lines.append("\n⚠️ Couldn't load: %s" % ", ".join(missing))
    return "\n".join(lines)


def scores_text(tz, label, key=None, live_only=False):
    today = datetime.now(tz).date()

    def keep(e):
        if live_only:
            return e["state"] == "in"
        return e["state"] == "in" or e["date"].astimezone(tz).date() == today

    title = "%s (times: %s)" % ("🔴 Live now" if live_only else "📋 Today's matches", label)
    # the feed groups matches by US date, so look a day either side
    return _listing(title, tz, key, today - timedelta(days=1), today + timedelta(days=1), keep, False,
                    empty="Nothing is being played right now." if live_only else "No matches today.")


def fixtures_text(tz, label, key=None):
    today = datetime.now(tz).date()
    return _listing("📅 Upcoming fixtures (times: %s)" % label, tz, key, today, today + timedelta(days=13),
                    lambda e: e["state"] == "pre", True, per_league=5, empty="No fixtures in the next two weeks.")


def results_text(tz, label, key=None):
    today = datetime.now(tz).date()
    return _listing("✅ Latest results (times: %s)" % label, tz, key, today - timedelta(days=7), today,
                    lambda e: e["state"] == "post", True, newest_first=True, per_league=5,
                    empty="No results in the last week.")


def table_blocks(key):
    """League table as HTML messages, one per conference or group."""
    sport, code, name, emoji = LEAGUES[key]
    data = cached(STANDINGS % (sport, code), None, ttl=300)
    groups = data.get("children") or [data]
    blocks = []
    for group in groups:
        entries = (group.get("standings") or {}).get("entries") or []
        rows = []
        for entry in entries:
            stats = {s.get("name"): s for s in entry.get("stats", [])}
            value = lambda n: stats.get(n, {}).get("value") or 0
            shown = lambda n: str(stats.get(n, {}).get("displayValue", "-"))
            team = entry.get("team", {})
            label = (team.get("shortDisplayName") or team.get("displayName") or "?")[:14]
            if sport == "soccer":
                order = (value("rank"),)
                cols = (shown("gamesPlayed"), shown("pointDifferential"), shown("points"))
            else:
                order = (value("playoffSeed") or 99, -value("winPercent"), -value("points"))
                third = shown("points") if sport == "hockey" else shown("winPercent")
                cols = (shown("wins"), shown("losses"), third)
            rows.append((order, label, cols))
        if not rows:
            continue
        rows.sort(key=lambda r: r[0])
        head = {"soccer": ("P", "GD", "Pts"), "hockey": ("W", "L", "Pts")}.get(sport, ("W", "L", "PCT"))
        fmt = "%2s %-14s %3s %4s %4s"
        table = [fmt % (("#", "Team") + head)] + [fmt % ((i, label) + cols) for i, (_, label, cols) in enumerate(rows, 1)]
        title = group.get("name") if len(groups) > 1 else name
        blocks.append("%s <b>%s</b>\n<pre>%s</pre>" % (emoji, esc(title or name), esc("\n".join(table[:41]))))
    if not blocks:
        raise DataError("no table available")
    return blocks


def find_teams(events, query):
    """[(team_id, name)] matching what the user typed; an exact name wins."""
    wanted = _plain(query)
    if len(wanted) < 2:
        return []
    teams = {}
    for ev in events:
        teams[ev["home_id"]] = ev["home"]
        teams[ev["away_id"]] = ev["away"]
    found = sorted(((i, n) for i, n in teams.items() if wanted in _plain(n)), key=lambda t: t[1])
    exact = [t for t in found if _plain(t[1]) == wanted]
    return exact or found


def team_name(events, team_id):
    for ev in events:
        for side in ("home", "away"):
            if ev[side + "_id"] == team_id:
                return ev[side]
    return None


def team_summary(events, tz, team_id, name):
    mine = [e for e in events if team_id in (e["home_id"], e["away_id"])]
    sections = [
        ("🔴 Playing now", [e for e in mine if e["state"] == "in"]),
        ("✅ Recent results", [e for e in mine if e["state"] == "post"][-3:]),
        ("📅 Coming up", [e for e in mine if e["state"] == "pre"][:5]),
    ]
    lines = ["⭐ %s" % name]
    for title, evs in sections:
        if evs:
            lines.append("\n" + title)
            lines += ["%s  [%s]" % (_line(e, tz, True), LEAGUES[e["league"]][2]) for e in evs]
    if len(lines) == 1:
        lines.append("\nNo matches in the last week or next two weeks.")
    return "\n".join(lines)
