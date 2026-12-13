import re


def number(v):
    return None if v in (None, "", "-", "--") else int(v)


def players(rows, five):
    result = []
    for p in rows or []:
        name = p.get("name") if five else (p.get("playerDTO") or {}).get("name")
        if not name:
            continue
        keys = (
            ("kill", "death", "adr", "kast", "rating", "assist")
            if five
            else ("kills", "deaths", "adr", "kast", "rating", "assists")
        )
        pid = re.sub(
            r"^(csgo_pl_|hltv_player_)",
            "",
            str(p.get("id") if five else p.get("playerId")),
        )
        result.append(
            [name, pid]
            + [
                str(p.get(k)).rstrip("%") if p.get(k) not in ("", None) else None
                for k in keys
            ]
        )
    return result


def trace(x):
    # Only count confirmed rounds. 0:0 columns are unused slots.
    lines = []
    a, b = [x.get(t + "_stats") or {} for t in ("t1", "t2")]
    for phase in ["fh", "sh", "ot"]:
        first = a.get(phase + "_data") or []
        second = b.get(phase + "_data") or []
        if len(first) != len(second):
            return None
        seq = ""
        for p, q in zip(first, second):
            if p and q:
                return None
            if p or q:
                seq += "A" if p else "B"
        if seq:
            lines.append(seq)
    return lines


def five(m):
    c = m["mc_info"]
    g = m["global_state"]
    teams = [c[t + "_info"] for t in ("t1", "t2")]
    ids = [re.sub(r"^(?:csgo_tm_|hltv_team_)", "", x["id"]) for x in teams]
    bp = [
        (x["map_name"].lower(), x["bp_type"], x.get("team_side", ""))
        for x in g.get("bp_map_item") or []
    ]
    maps = []
    for x in m.get("bouts_state") or []:
        score = [
            number((x.get(t + "_stats") or {}).get("all_score")) for t in ("t1", "t2")
        ]
        if x["status"] == "1":
            status = "live"
        elif (
            x["status"] == "2"
            and None not in score
            and score[0] != score[1]
            and x.get("result") == ("t1" if score[0] > score[1] else "t2")
        ):
            status = "done"
        else:
            continue
        maps.append(
            dict(
                name=x["map_name"].lower(),
                score=score,
                status=status,
                phase=x.get("curr_bout_stage"),
                rounds=trace(x),
                quick=[
                    number((x.get(t + "_stats") or {}).get("quick_score"))
                    for t in ("t1", "t2")
                ],
                players=[players(x.get(t + "_pr_stats"), True) for t in ("t1", "t2")],
            )
        )
    return dict(
        totals=[players(g.get(t + "_player_stats"), True) for t in ("t1", "t2")],
        event=(m.get("tt_info") or {}).get("disp_name", ""),
        stage=c.get("tt_stage_desc", ""),
        logos=[x.get("logo", "") for x in teams],
        mid=c["id"].removeprefix("csgo_mc_"),
        ids=ids,
        teams=[x["disp_name"] for x in teams],
        ts=int(c["plan_ts"]),
        bo=int(c["format"]),
        status={"0": "planned", "-1": "planned", "1": "live", "2": "final"}[
            str(g["status"])
        ],
        series=[number(g.get(t + "_score")) for t in ("t1", "t2")],
        bp=bp,
        maps=maps,
    )


def verified_live_maps(m):
    """Perfect World may publish split round logs before publishing player tables."""
    try:
        wins = [int(m["score1"]), int(m["score2"])]
        count = sum(wins)
        if min(wins) < 0 or not 0 < count < 5:
            return []
        data = m.get("singleMatchDataDTOS") or []
        by_id = {
            v["mapId"]: v["mapName"].lower()
            for v in m["mapBPDTOS"]
            if v["type"] in (2, 3)
        }
        if len(data) < count:
            return []
        maps = []
        totals = [0, 0]
        for i, rec in enumerate(data[:count]):
            name = by_id[rec["mapId"]]
            if (
                not name
                or rec["boxNum"] != i + 1
                or any(z["name"] == name for z in maps)
            ):
                return []
            a, b = rec["scores"].split(",")
            segments = [[int(t) for t in v.split(":")] for v in (a, b)]
            if len(segments[0]) != len(segments[1]) or len(segments[0]) < 2:
                return []
            score = [sum(side) for side in segments]
            high, low = max(score), min(score)
            if not (
                high == 13
                and low <= 11
                or high >= 16
                and (high - 16) % 3 == 0
                and 2 <= high - low <= 4
            ):
                return []
            home, away = [
                rec[k].replace(",", "") for k in ("homeWinIcon", "awayWinIcon")
            ]
            if not home.isdigit() or not away.isdigit() or len(home) != len(away):
                return []
            seq = ""
            for x, y in zip(home, away):
                if x != "0" and y != "0":
                    return []
                if x != "0" or y != "0":
                    seq += "A" if x != "0" else "B"
            if [seq.count(t) for t in "AB"] != score:
                return []
            if [seq[:12].count(t) for t in "AB"] != [side[0] for side in segments]:
                return []
            totals[int(score[1] > score[0])] += 1
            maps.append(
                dict(
                    name=name,
                    score=score,
                    status="done",
                    round_trace=seq,
                    players=[[], []],
                )
            )
        return maps if totals == wins else []
    except (AttributeError, ValueError, TypeError, KeyError, IndexError):
        return []


def wm(m):
    # BP uses its own home/away team identifiers.
    fixture = (m.get("singleMatchDataDTOS") or [{}])[0]
    sides = {fixture.get("homeTeamId"): "t1", fixture.get("awayTeamId"): "t2"}

    bp = [
        (
            x["mapName"].lower(),
            {1: "ban", 2: "pick", 3: "left"}.get(x["type"], "?"),
            sides.get(x.get("teamId"), "?") if x.get("teamId") else "",
        )
        for x in m.get("mapBPDTOS") or []
    ]
    maps = []
    for s in m.get("statsDTOList") or []:
        name = s["mapDTO"]["nameEn"].lower()
        if name == "all":
            continue
        score = [number(s.get("score1")), number(s.get("score2"))]
        if None in score or score == [0, 0]:
            continue
        status = (
            "done"
            if s.get("winnerTeamId")
            == (m["team1Id"] if score[0] > score[1] else m["team2Id"])
            and score[0] != score[1]
            else "unconfirmed"
        )
        maps.append(
            dict(
                name=name,
                score=score,
                status=status,
                players=[
                    players(s.get(t + "PlayerStatsDTOList"), False)
                    for t in ("team1", "team2")
                ],
            )
        )
    if m["status"] == 1 and not m.get("statsDTOList"):
        maps = verified_live_maps(m)
    return dict(
        mid=str(m["matchId"]),
        ids=[str(m[t + "Id"]) for t in ("team1", "team2")],
        teams=[m[t + "DTO"]["name"] for t in ("team1", "team2")],
        ts=int(m["startTime"]) // 1000,
        bo=int(str(m["bo"]).lower().removeprefix("bo")),
        status={1: "live", 2: "planned", 3: "final"}[m["status"]],
        series=[number(m.get("score1")), number(m.get("score2"))],
        bp=bp,
        maps=maps,
    )


def parse(rows, mid):
    out = {}
    errors = {}
    for row in rows:
        k = row["source"]
        try:
            if "error" in row:
                raise ValueError(row["error"])
            m = {"five": five, "wm": wm}[k](row["body"]["match"])
            if (
                m["mid"] != mid
                or any(x in ("", "0", "None") for x in m["ids"])
                or len(set(m["ids"])) != 2
                or not all(
                    isinstance(t, str)
                    and t.strip()
                    and t.strip().lower() not in ("tbd", "待定")
                    for t in m["teams"]
                )
                or m["bo"] not in (1, 3, 5, 7)
                or any(v is not None and v < 0 for v in m["series"])
                or any(
                    v is not None and v < 0 for item in m["maps"] for v in item["score"]
                )
            ):
                raise ValueError("identity")
            out[k] = m
        except (KeyError, ValueError, TypeError, AttributeError, IndexError) as exc:
            errors[k] = str(exc)
    return out, errors


def aligned(a, b):
    return (
        a["mid"] == b["mid"]
        and a["ids"] == b["ids"]
        and a["bo"] == b["bo"]
        and abs(a["ts"] - b["ts"]) <= 900
    )


def finished(m):
    wins = [0, 0]
    if m["status"] != "final" or not m["maps"]:
        return False
    for x in m["maps"]:
        a, b = x["score"]
        if x["status"] != "done" or None in (a, b) or a == b:
            return False
        wins[int(b > a)] += 1
    return (
        len(m["maps"]) <= m["bo"]
        and wins == m["series"]
        and max(wins) == m["bo"] // 2 + 1
    )


def audit_players(a, b):
    details = []
    for left, right in zip(a["maps"], b["maps"]):
        if left["name"] != right["name"] or left["status"] != "done":
            continue
        for side in (0, 1):
            matches = {v[1]: v for v in right["players"][side] if v[1].isdigit()}
            for v in left["players"][side]:
                other = matches.get(v[1])
                ok = []
                if other:
                    for x, y in zip(v[2:], other[2:]):
                        try:
                            ok.append(float(x) == float(y))
                        except (TypeError, ValueError):
                            ok.append(False)
                details.append(
                    dict(
                        map=left["name"],
                        player=v[0],
                        id=v[1],
                        peer=other[0] if other else None,
                        equal=bool(other) and all(ok),
                    )
                )
    return details


def compare(mid, src, ledger):
    result = {"id": mid, "mode": "offline", "events": []}
    if not src:
        return result
    m = src.get("five") or src["wm"]
    result.update(
        teams=m["teams"],
        status=m["status"],
        series=m["series"],
        bp=m["bp"],
        maps=m["maps"],
    )
    prior = ledger.get(mid, {})
    if prior and not aligned(prior, m):
        return dict(result, mode="identity_conflict", maps=[], series=None)
    if len(src) == 1:
        if prior.get("final") and m["status"] != "final":
            return dict(result, mode="hold")
        return dict(result, mode="single-" + next(iter(src)))
    b = src["wm"]
    if not aligned(m, b):
        return dict(result, mode="identity_conflict", maps=[], series=None)
    result["players_checked"] = audit_players(m, b)
    result["bp_equal"] = bool(m["bp"]) and m["bp"] == b["bp"]

    def scores(x):
        return [(z["name"], z["score"]) for z in x["maps"] if z["status"] == "done"]

    conflict = (
        m["status"] != b["status"]
        or (m["status"] != "planned" and m["series"] != b["series"])
        or scores(m) != scores(b)
    )
    if m["status"] == "live":
        confirmed = [z for z in m["maps"] if z["status"] == "done"]
        for left, right in zip(confirmed, b["maps"]):
            if (
                "round_trace" in right
                and "".join(left.get("rounds") or []) != right["round_trace"]
            ):
                conflict = True
        wins = [0, 0]
        for _, (left, right) in scores(m):
            wins[int(right > left)] += 1
        if wins != m["series"] or max(wins) >= m["bo"] // 2 + 1:
            conflict = True
    for item in m["maps"]:
        if item["status"] != "done":
            continue
        steps = item["rounds"]
        if steps is None or (
            steps and ["".join(steps).count(t) for t in "AB"] != item["score"]
        ):
            conflict = True
    if conflict or (prior.get("final") and m["status"] != "final"):
        return dict(result, mode="hold")
    if m["status"] == "final" and not (finished(m) and finished(b)):
        return dict(result, mode="hold")
    result["mode"] = "dual"
    result["live_score_source"] = (
        "5E" if any(x["status"] == "live" for x in m["maps"]) else None
    )
    if prior.get("confirmed") and scores(m)[: len(prior["confirmed"])] != [
        (a, b) for a, b in prior["confirmed"]
    ]:
        return dict(result, mode="hold")
    if not prior:
        prior = {k: m[k] for k in ("mid", "ids", "bo", "ts")}
        prior.update(seen=[], final=False)
        ledger[mid] = prior
        baseline = True
    else:
        baseline = False
    prior["confirmed"] = scores(m)
    for name, score in scores(m):
        if name not in prior["seen"]:
            prior["seen"].append(name)
            if not baseline:
                result["events"].append("map:" + name)
    if m["status"] == "final" and not prior["final"]:
        prior["final"] = True
        if not baseline:
            result["events"].append("final")
    return result


def process(rows, mid, state):
    src, err = parse(rows, mid)
    r = compare(mid, src, state)
    r.update(at=rows[0]["at"], errors=err, sources=src)
    return r
