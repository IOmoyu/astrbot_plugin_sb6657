"""Read-only, bounded collection. Never persist cookies or request headers."""

import datetime as dt
import email.utils
import json
import time
import urllib.error
import urllib.request

TZ = dt.timezone(dt.timedelta(hours=8))


def now():
    return dt.datetime.now(TZ)


def pull(root, source, mid, timeout=10):
    log = {"at": now().isoformat(timespec="seconds"), "source": source}
    provider = "five" if source in ("five", "schedule") else "wm"
    gate = root / (provider + ".until")
    if gate.exists() and float(gate.read_text()) > time.time():
        return dict(log, error="cooldown")
    url = {
        "five": "https://esports-data.5eplaycdn.com/v1/api/csgo/matches/csgo_mc_"
        + mid
        + "/data",
        "wm": "https://gwapi.pwesports.cn/eventcenter/app/csgo/event/getMatchDetail?matchId="
        + mid,
        "schedule": "https://app.5eplay.com/api/tournament/session_list?game_status=1&game_type=1&grades=&page=1&limit=20",
        "day": "https://gwapi.pwesports.cn/eventcenter/app/csgo/event/getMatchList?matchTime="
        + now().date().isoformat()
        + "+00:00:00",
    }[source]
    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "sb6657/1.1.1 (https://github.com/IOmoyu/astrbot_plugin_sb6657)"
            },
        )
        with urllib.request.urlopen(req, timeout=timeout) as res:
            log.update(http=res.status, date=res.headers.get("Date"))
            obj = json.loads(res.read(4 * 1024 * 1024))
            if obj.get("success") is not True and obj.get("code") != 0:
                raise ValueError("bad envelope")
            log["body"] = (
                obj.get("data") if source in ("five", "schedule") else obj["result"]
            )
    except urllib.error.HTTPError as e:
        log.update(http=e.code, error=str(e))
        if e.code in (429, 403):
            retry = e.headers.get("Retry-After", "")
            delay = 86400
            try:
                delay = max(
                    delay,
                    int(retry)
                    if retry.isdigit()
                    else email.utils.parsedate_to_datetime(retry).timestamp()
                    - time.time(),
                )
            except (ValueError, TypeError, OverflowError, AttributeError, OSError):
                delay = 86400
            gate.write_text(str(time.time() + delay))
    except (
        urllib.error.URLError,
        OSError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
    ) as e:
        log["error"] = str(e)
    return log
