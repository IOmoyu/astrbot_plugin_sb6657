"""Pillow layouts for the 6657 Sports broadcast and editorial cards."""

from pathlib import Path
from PIL import Image, ImageDraw

try:
    from . import match_card as mc, daily_top_card as dt
except ImportError:
    import match_card as mc, daily_top_card as dt

BLACK = "#151719"
WHITE = "#f7f8f6"
PALETTES = {
    "ice": ('#101c2c', '#f4f8ff', '#83caff', '#adc0d4', '#30445b', '#cedceb'),
    "ember": ('#1c1b1b', '#fff8f3', '#ff8754', '#c0b7b0', '#443d39', '#d5c9bf'),
    "jade": ('#0b2523', '#f1fbf6', '#76dabb', '#a0c2b8', '#2c4c46', '#c1ddd2'),
    "iris": ('#221e33', '#f8f5ff', '#c2aaff', '#bcb5d3', '#48405e', '#d6cde9'),
    "cobalt": ('#fafbff', '#121b30', '#1647c9', '#516078', '#cdd5e5', '#808da9'),
    "clay": ('#f6efe2', '#2e211d', '#aa3924', '#715f54', '#d5c7b7', '#978479'),
    "carbon": ('#161616', '#f4f4f4', '#ff8389', '#c6c6c6', '#393939', '#c6c6c6'),
    "nord": ('#2e3440', '#eceff4', '#8fdef0', '#c8d2e5', '#4c566a', '#d8dee9'),
    "mocha": ('#1e1e2e', '#cdd6f4', '#f5c2e7', '#bac2de', '#45475a', '#a6adc8'),
    "oxblood": ('#45142a', '#fff4e7', '#ffca85', '#e4bbbf', '#73384b', '#eac0b8'),
    "ultra": ('#162fa0', '#ffffff', '#71ffe2', '#c1d3ff', '#425fc3', '#c4d2ff'),
    "mono": ('#090a0b', '#d2d3d5', '#ffffff', '#b0b2b6', '#38393b', '#a3a5aa'),
    "solar": ('#fdf6e3', '#073642', '#006b68', '#52676e', '#cfc9b8', '#728789'),
    "latte": ('#eff1f5', '#343649', '#b51246', '#53566c', '#ccd0da', '#77809b'),
    "sage": ('#e3efe6', '#132f28', '#15603e', '#425f53', '#b1caba', '#647e72'),
    "irisfog": ('#eee8ff', '#261948', '#5534b2', '#584e72', '#c9bee7', '#8574af'),
    "blush": ('#fce4dc', '#401e1a', '#a22c16', '#78493f', '#e2bcb0', '#996f63'),
    "sky": ('#cfe7ff', '#141d2d', '#004d88', '#385877', '#9fbed9', '#567893'),
}
GRAY = "#b2b6b7"
SLATE = "#303337"
PAPER = "#f7f2e6"
RED = "#b52c1f"
BLUE = "#1743c5"


def pair(a, b):
    return f"{a}–{b}" if str(a).isdigit() and str(b).isdigit() else "VS"


class Page:
    def __init__(self, label, right="", *, paper=False, white=False, accent=None):
        self.bg = PAPER if paper else WHITE if white else BLACK
        self.fg = BLACK if paper or white else WHITE
        self.hi = accent or (RED if paper else BLUE if white else "#83caff")
        self.mid = "#595b59" if paper or white else GRAY
        self.line = "#c8c5b9" if paper or white else "#414448"
        self.bar = self.mid
        if not paper and not white:
            key = dt.MATCH_PALETTE.get()
            if label in ("弹幕晚报", "直播间语录") and key in ('cobalt', 'clay', 'solar', 'latte', 'sage', 'irisfog', 'blush', 'sky'):
                key = "ice"
            self.bg, self.fg, self.hi, self.mid, self.line, self.bar = PALETTES.get(
                key, PALETTES["cobalt"]
            )
        self.im = Image.new("RGB", (1000, 1650), self.bg)
        self.d = ImageDraw.Draw(self.im)
        self.wordmark()
        self.t(500, 48, label, 36, self.fg, "mm", 325)
        self.t(958, 48, right, 31, self.mid, "rm", 285)
        self.rule(98, self.hi, 3)

    def wordmark(self):
        layer = Image.new("L", (203, 80))
        ImageDraw.Draw(layer).text(
            (6, 37), "SB6657", font=mc._font(mc._LATIN_BOLD, 63), anchor="lm", fill=255
        )
        layer = layer.transform(
            layer.size,
            Image.Transform.AFFINE,
            (1, 0.16, -9, 0, 1, 0),
            Image.Resampling.BICUBIC,
        )
        self.im.paste(self.hi, (36, 9, 239, 89), layer)
        x = 36 + layer.getbbox()[2] + 10
        with Image.open(Path(__file__).with_name("logo.png")) as icon:
            egg = icon.convert("RGBA")
            egg = egg.crop(egg.getbbox())
            egg.thumbnail((65, 72), Image.Resampling.LANCZOS)
        self.im.paste(egg, (x, 49 - egg.height // 2), egg)

    def room(self, y):
        if y <= self.im.height:
            return
        im = Image.new("RGB", (1000, int(y + 500)), self.bg)
        im.paste(self.im)
        self.im = im
        self.d = ImageDraw.Draw(im)

    def t(self, x, y, s, size=36, c=None, a="lm", w=912, *, bold=True):
        s = str(s or "").replace("\n", " ").strip() if s != 0 else "0"
        if not s:
            return
        self.room(y + size)
        fam = mc._LATIN_BOLD if bold else mc._LATIN_SEMI

        def face(sz):
            if not bold and mc._has_cjk(s):
                return mc._font(mc._CJK_CANDIDATES, int(sz * 0.86))
            return mc._fit_font(fam, s, sz)

        s = s[:300]
        f = face(size)
        if mc._text_width(f, s) > w:
            size = max(24, int(size * w / mc._text_width(f, s)))
            f = face(size)
        if mc._text_width(f, s) > w:
            lo, hi = 0, len(s)
            while lo < hi:
                k = (lo + hi + 1) // 2
                if mc._text_width(f, s[:k] + "…") <= w:
                    lo = k
                else:
                    hi = k - 1
            s = s[:lo] + "…"
        self.d.text((x, y), s, font=f, anchor=a, fill=c or self.fg)

    def rect(self, x, y, w, h, c):
        if w > 0 and h > 0:
            self.room(y + h)
            self.d.rectangle((x, y, x + w - 1, y + h - 1), fill=c)

    def rule(self, y, c=None, h=2):
        self.rect(42, y, 916, h, c or self.line)

    def end(self, y, path, left="", right=""):
        self.room(y + 85)
        self.rule(y)
        self.t(42, y + 39, left, 28, self.mid, w=630 if right else 916, bold=False)
        self.t(958, y + 39, right, 28, self.mid, "rm", 272)
        path = Path(path or "/tmp/sb6657_card.png")
        path.parent.mkdir(parents=True, exist_ok=True)
        self.im.crop((0, 0, 1000, y + 82)).save(path, "PNG")
        return path

    def duel(self, y, names, logos, values, win=None, *, height=151):
        from PIL import ImageStat, ImageFilter, ImageOps, ImageColor

        cy = y + height // 2 + 17
        for i, name in enumerate(names):
            x = (181, 819)[i]
            icon = mc._load_logo(logos[i], height, 230)
            if icon:
                mask = icon.getchannel("A")
                lum = ImageStat.Stat(icon.convert("L"), mask).mean[0]
                bg = ImageColor.getcolor(self.bg, "L")
                if abs(lum - bg) < 63:
                    mask = ImageOps.expand(mask, 5, 0).filter(ImageFilter.MaxFilter(9))
                    self.im.paste(
                        self.fg,
                        (
                            x - icon.width // 2 - 5,
                            cy - icon.height // 2 - 5,
                            x - icon.width // 2 - 5 + mask.width,
                            cy - icon.height // 2 - 5 + mask.height,
                        ),
                        mask,
                    )
                self.im.paste(icon, (x - icon.width // 2, cy - icon.height // 2), icon)
            else:
                self.t(x, cy, str(name)[:3].upper(), 88, self.mid, "mm", 220)
            self.t(
                x,
                y + height + 66,
                name,
                54,
                self.hi if i == win else self.fg,
                "mm",
                317,
            )
        if not any(values) and not any(str(v) == "0" for v in values):
            self.t(500, cy, "VS", 110, self.mid, "mm")
        else:
            pct = "%" in str(values[0])
            for i, v in enumerate(values):
                self.t(
                    (468, 532)[i],
                    cy - (8 if pct else 14),
                    v,
                    90 if pct else 178,
                    self.hi if win == i else self.fg,
                    ("rm", "lm")[i],
                    164,
                )
            if pct:
                self.rect(498, cy - 38, 4, 76, self.line)
            else:
                for yy in (cy - 26, cy + 24):
                    self.d.ellipse((490, yy - 10, 510, yy + 10), fill=self.mid)
        return y + height + 116

    def maps(self, y, maps, focus="", cut=None):
        maps = [z for z in maps if z.get("name")]
        for offset in range(0, len(maps), 3):
            group = maps[offset : offset + 3]
            width = 960 // len(group)
            for j, z in enumerate(group):
                x = 42 + j * width
                hidden = cut is not None and offset + j >= cut
                hot = not hidden and (z["name"] == focus or z.get("state") == "live")
                cc = self.hi if hot else self.line
                self.rect(x, y + 20, width - 44, 4, cc)
                self.t(
                    x, y + 57, z["name"], 36, self.hi if hot else self.fg, w=width - 152
                )
                score = pair(z.get("s1"), z.get("s2"))
                self.t(
                    x + width - 44,
                    y + 57,
                    "待赛"
                    if hidden or score == "VS" or z.get("state") == "pending"
                    else score,
                    37,
                    self.hi if hot else self.fg,
                    "rm",
                    107,
                )
            y += 88
        return y

    def copy(self, y, text, size, width=916, x=42, limit=4, c=None):
        font = mc._font(mc._CJK_BOLD_CANDIDATES, size)
        if self.bg == PAPER and not dt.current_cjk_font_path():
            font = (
                mc._truetype(
                    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", size
                )
                or font
            )
        emoji = dt.load_emoji_font()
        lines = dt.wrap_cjk(
            str(text)[:3000], font, width, emoji_font=emoji, emoji_px=size
        )
        if len(lines) > 1 and len(lines[-1]) <= 3 and "\n" not in text:
            for factor in (0.9, 0.8, 0.7):
                candidate = dt.wrap_cjk(
                    str(text)[:3000],
                    font,
                    int(width * factor),
                    emoji_font=emoji,
                    emoji_px=size,
                )
                if len(candidate) == len(lines) and len(candidate[-1]) > 3:
                    lines = candidate
                    break
        if len(lines) > limit:
            lines = lines[:limit]
            lines[-1] = lines[-1][:-1] + "…"
        for line in lines:
            self.room(y + size * 2)
            dt.draw_text_mixed(
                self.im, self.d, (x, y), line, font, c or self.fg, emoji, size
            )
            y += int(size * 1.42)
        return y

    def stats(self, y, table, names, live=False):
        metric = "adr" if live else "rating"
        allp = [p for side in table.values() for p in side]
        peak = (
            max((p[metric] for p in allp), default=0)
            if all(p.get(metric) is not None for p in allp)
            else 0
        )
        for i, name in enumerate(names):
            team = table.get("team" + str(i + 1)) or []
            if not team:
                continue
            y += 10
            columns = (
                [(361, "K"), (434, "A"), (507, "D"), (610, "+/-"), (758, "ADR")]
                if live
                else [
                    (316, "K"),
                    (378, "A"),
                    (440, "D"),
                    (535, "+/-"),
                    (640, "ADR"),
                    (758, "KAST"),
                    (952, "RT"),
                ]
            )
            self.t(42, y + 27, name, 40, self.hi, w=246)
            for x, label in columns:
                self.t(x, y + 27, label, 28, self.mid, "rm")
            y += 56
            self.rule(y, self.mid)
            for p in sorted(
                team, key=lambda p: (p.get(metric) or 0, p.get("k") or 0), reverse=True
            ):
                best = bool(peak and p[metric] == peak)
                cy = y + 30
                self.t(
                    42,
                    cy,
                    p.get("nick"),
                    35,
                    self.hi if best else self.fg,
                    w=225 if not live else 268,
                )
                delta = (p.get("k") or 0) - (p.get("d") or 0)
                values = [
                    p.get("k"),
                    p.get("a"),
                    p.get("d"),
                    f"{delta:+d}" if delta else 0,
                    f"{p['adr']:.1f}" if p.get("adr") is not None else None,
                ]
                if not live:
                    values.extend(
                        [
                            f"{p['kast']:.1%}" if p.get("kast") is not None else None,
                            f"{p['rating']:.2f}"
                            if p.get("rating") is not None
                            else None,
                        ]
                    )
                for (x, k), v in zip(columns, values):
                    self.t(
                        x,
                        cy,
                        "–" if v is None else v,
                        34,
                        self.hi
                        if best and k == ("ADR" if live else "RT")
                        else self.mid
                        if k == "+/-"
                        else self.fg,
                        "rm",
                        92 if k != "KAST" else 110,
                        bold=k in ("ADR", "RT"),
                    )
                if peak and peak > 0:
                    length = 164 if live else 92
                    self.rect(790, cy - 6, length, 13, self.line)
                    self.rect(
                        790,
                        cy - 6,
                        int(length * p[metric] / peak),
                        13,
                        self.hi if best else self.bar,
                    )
                y += 59
            y += 13
        return y


def match(
    *,
    names,
    logos,
    score,
    stage,
    maps,
    path,
    foot="",
    event="",
    bo="",
    focus="",
    note="",
    table=None,
    live=False,
    log=None,
    veto=None,
    cut=None,
    extras=(),
    win=None,
):
    p = Page(stage, bo)
    p.t(500, 146, event, 39, p.mid, "mm", 910)
    y = p.duel(198, names, logos, score, win)
    if note:
        p.t(500, y + 32, note, 37, p.hi, "mm")
        y += 74
    y = p.maps(y, maps or [], focus, cut)
    seq = "".join(log or [])
    if seq and (seq.count("A"), seq.count("B")) == score:
        step = 916 / (len(seq) + 0.65 * (len(log) - 1))
        x = 42
        for part in log:
            for dot in part:
                p.rect(
                    x,
                    y + 10,
                    max(1, step - 4),
                    19,
                    p.hi if dot == ("B" if win == 1 else "A") else p.mid,
                )
                x += step
            x += 0.65 * step
        y += 39
    if veto:
        terms = []
        for action, label in [("pick", "PICK"), ("decider", "DECIDER"), ("ban", "BAN")]:
            items = [v.get("map", "") for v in veto if v.get("action") == action]
            if items:
                terms.append(label + "  " + " / ".join(items))
        if terms:
            p.t(42, y + 23, "    |    ".join(terms), 28, p.mid)
            y += 51
    if table:
        y = p.stats(y, table, names, live)
    for text in extras:
        if text:
            p.rule(y)
            p.t(42, y + 39, text, 35)
            y += 78
    return p.end(
        y + 10,
        path,
        foot,
        "实时 ADR"
        if live and table
        else "按 Rating 排序"
        if table and all(p.get("rating") is not None for t in table.values() for p in t)
        else "",
    )


def next_line(n):
    if n:
        return f"下一场    {n.get('time', '')}    {n.get('team_a', '')}  vs  {n.get('team_b', '')}"
    return ""


def render_board(
    m, table, kind, out_path, logos, *, ev=None, nxt=None, highlight="", banner=""
):
    live = kind == "live"
    final = kind == "final"
    maps = ev.maps if ev else m.maps
    focus = "" if final else ev.map_name if ev else m.current_map
    series = ev.series if ev else (m.team1_score, m.team2_score)
    score = series if final else ev.map_score if ev else (m.map_score1, m.map_score2)
    names = (m.team1, m.team2)
    stage = m.raw.get("stage", "").split()
    event = m.event or "CS2"
    if stage and stage[-1] not in event:
        event += "   " + stage[-1]
    winner = names.index(m.winner) if m.winner in names else None
    note = "大比分  " + pair(*series)
    label = "实时赛况" if live else "系列赛结束" if final else "单图结束"
    if not final:
        no = (
            ev.map_no
            if ev
            else next((i for i, z in enumerate(maps, 1) if z["name"] == focus), 1)
        )
        note = f"图 {no}    {focus}      /      " + note
        if not live and None not in score and score[0] != score[1]:
            winner = int(score[1] > score[0])
    else:
        note = "赛果待确认"
        if winner is not None:
            note = m.winner + " 获胜"
            if m.best_of == 3 and len(maps) == 3 and sorted(series) == [1, 2]:
                first = maps[0]
                if (
                    first.get("s1") is not None
                    and first.get("s2") is not None
                    and first["s1"] != first["s2"]
                    and int(first["s2"] > first["s1"]) != winner
                ):
                    note = m.winner + " 让一追二"
    if not live:
        roster = [v for t in table.values() for v in t]
        if roster and all(p.get("rating") is not None for p in roster):
            top = max(roster, key=lambda p: p["rating"])
            note += f"      /      最高 RT    {top['nick']}   {top['rating']:.2f}"
    stamp = m.raw.get("observed", "")
    foot = m.raw.get("origin", "5EPlay") + (
        "     " + stamp[:10] + "   " + stamp[11:16] if stamp else ""
    )
    return match(
        names=names,
        logos=logos,
        score=tuple(score) if None not in score else ("–", "–"),
        stage=label,
        maps=maps,
        path=out_path,
        foot=foot,
        event=event,
        bo="BO" + str(m.best_of) if m.best_of else "",
        focus=focus,
        note=note,
        table=table,
        live=live,
        log=m.raw.get("round_log", {}).get(focus.lower()),
        veto=m.raw.get("veto") if live else None,
        cut=ev.map_no if kind == "map" else None,
        extras=(banner, next_line(nxt), highlight),
        win=winner,
    )


def compact(v):
    a, b = v["team_a"], v["team_b"]
    names = (a, b)
    logos = v.get("logo_a"), v.get("logo_b")
    banner = v.get("banner")
    if "series" in v:
        final = v["final"]
        score = v["series"] if final else v["map_score"]
        win = (
            int(score[1] > score[0])
            if None not in score and score[1] != score[0]
            else None
        )
        return match(
            names=names,
            logos=logos,
            score=[n if n is not None else "–" for n in score],
            stage="系列赛结束" if final else "单图结束",
            maps=v["maps"],
            path=v["out_path"],
            foot=v["footnote"],
            event=v["event"],
            bo=v["bo"],
            focus="" if final else v["map_name"],
            note=(names[win] + " 获胜" if win is not None else "待确认")
            if final
            else f"图 {v['map_no']}    {v['map_name']}      大比分 {pair(*v['series'])}",
            table=v["players"],
            win=win,
            cut=None if final else v["map_no"],
            extras=(
                next_line(v["next_match"]),
                v["danmaku_highlight"],
                "下一张    " + v["next_map"] if v["next_map"] and not final else "",
            ),
        )
    score = mc._parse_score(v["score"])
    win = names.index(v["winner"]) if v["winner"] in names else None
    live = v["status"] == "live"
    title = (
        "玩机器在看"
        if banner
        else "实时赛况"
        if live
        else "系列赛结束"
        if v["status"] in ("completed", "finished")
        else "赛前预告"
    )
    pred = v["prediction_summary"] or {}
    extra = (
        f"群友支持率    {a}  {pred.get('pct_a')}%       {b}  {pred.get('pct_b')}%"
        if pred.get("total")
        else ""
    )
    note = v["start_label"] or (
        "系列赛大比分" if live else (v["winner"] + " 获胜" if v["winner"] else "")
    )
    if not mc._has_score(*score):
        score = ("–", "–") if live else ("", "")
    if not live and win is None and v["status"] == "upcoming":
        note = v["start_label"] or "开赛时间待定"
    return match(
        names=names,
        logos=logos,
        score=score,
        stage=title,
        maps=v["maps"],
        path=v["out_path"],
        foot=v["footnote"],
        event=v["event"] or v["title"],
        bo=v["bo"],
        note=note,
        win=win,
        veto=v["veto"],
        extras=(
            extra,
            banner if banner and not banner.startswith("玩机器在看") else "",
        ),
    )


def schedule(v):
    rows = v["rows"]
    p = Page("赛事日程", "北京时间", white=True)
    p.t(42, 189, v["title"], 77, p.hi, w=704)
    p.t(958, 193, f"{len(rows):02d} 场", 41, p.fg, "rm", 167)
    y = 277
    for r in rows:
        live = r.get("status") == "live"
        watching = v["watching_id"] and r.get("match_id") == v["watching_id"]
        p.rule(y, p.hi if live else p.line, 3 if live else 2)
        tag = (
            "在看"
            if watching
            else "LIVE"
            if live
            else "结束"
            if r.get("status") in ("completed", "finished")
            else r.get("time_label") or "待赛"
        )
        p.t(42, y + 48, tag, 43, p.hi if live else p.fg, w=134)
        p.t(524, y + 47, r.get("team1") or r.get("team_a") or "待定", 43, a="rm", w=320)
        p.t(584, y + 47, r.get("score") or "VS", 36, p.hi if live else p.mid, "mm", 96)
        p.t(644, y + 47, r.get("team2") or r.get("team_b") or "待定", 43, w=314)
        p.t(42, y + 100, r.get("bo", ""), 29, p.mid)
        p.t(
            958,
            y + 100,
            "    ".join(filter(None, [r.get("event"), r.get("tier")])),
            29,
            p.mid,
            "rm",
            751,
            bold=False,
        )
        y += 134
    if not rows:
        p.t(42, y + 50, "暂无赛程")
        y += 121
    return p.end(y, v["out_path"], v["subtitle"] or "CS2", "开赛时间以赛事方为准")


def prediction(v):
    a, b = v["team_a"], v["team_b"]
    total = v["tot"]
    state = "已结算" if v["settled"] else "已封盘" if v["closed"] else "竞猜中"
    p = Page("群友竞猜", state)
    p.t(500, 150, v["event"] or "CS2", 39, p.mid, "mm")
    pct = (v["pct_a"], v["pct_b"]) if total else (0, 0)
    y = p.duel(
        216,
        (a, b),
        (v["logo_a"], v["logo_b"]),
        [str(z) + "%" if total else "–" for z in pct],
    )
    p.t(42, y + 55, f"{a}   {v['count_a']} 人", 38, p.hi, w=438)
    p.t(958, y + 55, f"{b}   {v['count_b']} 人", 38, p.fg, "rm", 438)
    p.rect(42, y + 97, 916, 26, p.bar if total else p.line)
    p.rect(42, y + 97, round(916 * v["count_a"] / total) if total else 0, 26, p.hi)
    msg = (
        "胜方    " + v["winner"]
        if v["settled"] and v["winner"]
        else "已封盘，等待赛果"
        if v["closed"]
        else "还没有人投票"
        if not total
        else "群友支持率"
    )
    p.t(42, y + 197, msg, 50, w=646)
    p.t(958, y + 197, f"{total} 人参与", 35, p.mid, "rm", 245)
    return p.end(
        y + 265,
        v["out_path"],
        v["footnote"]
        or (
            "6657 竞猜榜"
            if v["settled"]
            else "封盘后自动结算"
            if v["closed"]
            else "回复 1、2 或队名参与竞猜"
        ),
        "群内娱乐",
    )


def guide(v):
    welcome = "group_enabled" in v
    p = Page(
        "观赛指南" if welcome else "常用指令",
        "新群上手" if welcome else "快捷查询",
        white=not welcome,
    )
    if welcome:
        p.rect(0, 99, 1000, 238, p.hi)
        p.t(40, 186, "一起看比赛。", 98, p.bg)
        p.t(
            44,
            282,
            ("已订阅" if v["group_enabled"] else "尚未订阅")
            + "     /     "
            + v["preset_name"]
            + "模式",
            36,
            p.bg,
        )
        cmds = [
            ("6657 开播提醒 开", "订阅开播通知"),
            ("6657 赛况", "查询比分和选手表现"),
            ("6657 赛程", "查看下一场比赛"),
            ("6657 换 队名", "切换关注的比赛"),
            ("6657 梗图", "抽一条直播间热梗"),
            ("6657 模式 均衡", "调整群推送频率"),
            ("6657 静音 30", "暂停推送 30 分钟"),
        ]
        y = 377
        if v["watching_text"]:
            p.t(42, y + 27, v["watching_text"], 38)
            y += 94
    else:
        s = v["summary"] or {}
        cmds = v["cmds"]
        if s.get("team_a"):
            score = mc._parse_score(s.get("score", ""))
            y = p.duel(
                128,
                (s["team_a"], s.get("team_b") or "待定"),
                (s.get("logo_a"), s.get("logo_b")),
                score if mc._has_score(*score) else ("", ""),
                height=125,
            )
            p.t(
                500,
                y + 25,
                s.get("detail") or s.get("event") or "当前对阵",
                34,
                p.mid,
                "mm",
            )
            y += 85
        else:
            p.t(42, 180, "暂无进行中的比赛", 50, p.hi)
            y = 259
    for i, (command, desc) in enumerate(cmds, 1):
        p.rule(y)
        p.t(42, y + 50, f"{i:02}", 32, p.mid)
        p.t(129, y + 50, command, 44, p.hi, w=428)
        p.t(958, y + 50, desc, 34, p.fg, "rm", 389, bold=False)
        y += 103
    hint = v.get("hint") or "更多指令请发 6657 help"
    if v["footnote"]:
        p.t(42, y + 34, v["footnote"], 27, p.mid)
        y += 70
    return p.end(y + 4, v["out_path"], hint)


def recap(v):
    p = Page("弹幕战报", "实时热度")
    p.t(42, 227, v["mpm"], 196, p.hi, w=480)
    p.t(958, 212, "条 / 分钟", 50, p.fg, "rm")
    p.t(958, 278, "热度    " + v["hype"], 38, p.hi, "rm")
    p.rule(349)
    for i, (label, num) in enumerate(
        [
            ("峰值 / 分", v["peak"]),
            ("活跃人数 / 分", v["senders"]),
            ("高光推送", v["highlights_count"]),
            ("总推送", v["pushes_count"]),
        ]
    ):
        x = 42 + i * 236
        p.t(x, 399, label, 31, p.mid, w=205)
        p.t(x, 459, num, 56, w=206)
    y = 519
    if v["watching_text"]:
        p.t(42, y + 24, v["watching_text"], 36, p.hi)
        y += 92
    p.rule(y)
    p.t(42, y + 42, "弹幕热词", 36)
    p.t(958, y + 42, "人数        次数", 30, p.mid, "rm")
    y += 87
    for i, r in enumerate(v["phrases"], 1):
        p.rule(y)
        p.t(42, y + 44, f"{i:02}", 35, p.hi)
        p.t(120, y + 44, r.get("text"), 36, w=588)
        p.t(835, y + 44, r.get("senders", 0), 37, p.mid, "rm", 94)
        p.t(958, y + 44, r.get("count", 0), 42, p.hi, "rm", 104)
        y += 91
    if not v["phrases"]:
        p.t(42, y + 48, "正在积累弹幕", 33, GRAY)
        y += 100
    return p.end(y, v["out_path"], v["footnote"] or "玩机器直播间", "弹幕统计")


def editorial(v):
    dark = v["dark"]
    daily = "rows" in v
    label = "弹幕晚报" if daily else "直播间语录"
    p = Page(
        label,
        dt.format_shanghai_date(v["when"]) if daily else v["title"],
        paper=not dark,
    )
    if daily:
        p.t(42, 198, v["title"].replace(" Top", ""), 98, w=695)
        p.t(958, 202, "TOP " + str(len(v["rows"])), 60, p.hi, "rm", 205)
        y = 296
        for i, row in enumerate(v["rows"]):
            p.rule(y, p.hi if i == 0 else p.line, 5 if i == 0 else 2)
            p.t(42, y + 66, f"{row.rank:02}", 78 if not i else 56, p.hi, w=101)
            end = p.copy(y + 28, row.text, 47 if not i else 36, 770, 178, 5, p.fg)
            if row.copy_count:
                p.t(178, end + 28, dt.format_copy_label(row.copy_count), 29, p.mid)
                end += 48
            y = max(y + 130, end + 32)
        return p.end(y, v["out_path"], "玩机器直播间", "近 24 小时")
    p.t(40, 232, "“", 231, p.hi)
    text = v["body"]
    size = (
        83
        if len(text) <= 24
        else 62
        if len(text) <= 48
        else 43
        if len(text) <= 110
        else 34
    )
    if len(text) <= 42:
        longest = max(text.splitlines(), key=len)
        if len(longest) <= 18:
            while (
                size > 45
                and mc._text_width(mc._font(mc._CJK_BOLD_CANDIDATES, size), longest)
                > 875
            ):
                size -= 2
    y = p.copy(253, text, size, 893, 46, 14)
    p.t(935, y + 114, "”", 186, p.hi, "rm")
    return p.end(
        y + 158,
        v["out_path"],
        v["subtitle"] or "玩机器直播间",
        dt.format_copy_label(v["copy_count"]),
    )
