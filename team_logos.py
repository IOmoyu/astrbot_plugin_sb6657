from __future__ import annotations
import gzip
import hashlib
import urllib.request
import io
import json
import re
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple
LOGO_HOST = 'liquipedia.net'; LOGO_PX = 240; MIN_FETCH_GAP_SEC = 1.5; FAIL_RETRY_SEC = 600.0; MAX_AGE_SEC = 30 * 86400.0; MAX_BYTES = 3 * 1024 * 1024
TEAM_TTL_SEC = 7 * 86400.0; FIVEEPLAY_REFERER = 'https://event.5eplay.com/'; _REMOTE_SUFFIXES = ('5eplay.com', '5eplaycdn.com', 'bo3.gg')
_THUMB_RE = re.compile('(/thumb/.+/)(\\d+)px-([^/]+)$')
def logo_url(raw: str, px: int=LOGO_PX) -> str:
    s = (raw or '').strip()
    if not s: return ''
    if s.startswith('//'): s = 'https:' + s
    elif s.startswith('/'): s = f'https://{LOGO_HOST}{s}'
    u = urllib.parse.urlparse(s)
    if u.scheme != 'https' or (u.hostname or '').lower() != LOGO_HOST: return ''
    path = _THUMB_RE.sub(lambda m: f'{m.group(1)}{int(px)}px-{m.group(3)}', u.path)
    return urllib.parse.urlunparse(('https', u.netloc, path, '', '', ''))
def remote_logo_url(raw: str) -> str:
    lp = logo_url(raw)
    if lp: return lp
    s = (raw or '').strip()
    if s.startswith('//'): s = 'https:' + s
    u = urllib.parse.urlparse(s); host = (u.hostname or '').lower()
    if u.scheme != 'https' or not any((host == d or host.endswith('.' + d) for d in _REMOTE_SUFFIXES)): return ''
    if u.path.rsplit('/', 1)[-1].lower() in ('null.png', 'default.png', 'none.png'): return ''
    return urllib.parse.urlunparse(('https', u.netloc, u.path, '', u.query, ''))
def team_key(name: str) -> str:
    try:
        from .external_score import normalize_team
    except ImportError: from external_score import normalize_team
    base = normalize_team(name or '') or (name or '')
    return re.sub('[^a-z0-9]+', '-', str(base).lower()).strip('-')[:60]
def _decode_logo(data: bytes):
    from PIL import Image
    head = data[:512].lstrip().lower()
    if head.startswith(b'<svg') or head.startswith(b'<?xml'):
        import cairosvg
        data = cairosvg.svg2png(bytestring=data, output_width=LOGO_PX)
    im = Image.open(io.BytesIO(data)); im.load()
    return im.convert('RGBA')
def _yellow_bee_only(im):
    from PIL import Image, ImageChops
    rgba = im.convert('RGBA'); r, g, b, a = rgba.split(); hi = lambda lo: lambda v: 255 if v >= lo else 0
    lo = lambda hi_: lambda v: 255 if v <= hi_ else 0
    yellow = ImageChops.multiply(ImageChops.multiply(r.point(hi(170)), g.point(hi(140))), ImageChops.multiply(b.point(lo(120)), a.point(hi(60))))
    box = yellow.getbbox(); opaque = a.point(hi(60)).getbbox()
    if not box or not opaque: return rgba
    n_yellow = yellow.histogram()[255]; n_opaque = a.point(hi(60)).histogram()[255]
    if n_opaque == 0 or n_yellow / n_opaque < 0.15: return rgba
    if box == opaque: return rgba
    pad = max(2, int(max(box[2] - box[0], box[3] - box[1]) * 0.04)); x0, y0, x1, y1 = box; crop = rgba.crop((x0, y0, x1, y1))
    side = max(crop.size) + 2 * pad; out = Image.new('RGBA', (side, side), (0, 0, 0, 0))
    out.paste(crop, ((side - crop.size[0]) // 2, (side - crop.size[1]) // 2))
    return out
MIN_CONTENT_PX = 24; SOLID_FILL = 0.92; SAME_IMAGE_BITS = 4; PAIR_IOU = 0.8; PLACEHOLDER_NAMES = {'', 'tbd', 'tba', 'tbc', '?', '-', '待定', '未定', 'unknown'}
PLACEHOLDER_FPS = ('0f0f1f07071f0f0e', '010101071e1c1838')
def is_placeholder_name(name: str) -> bool: return (name or '').strip().lower() in PLACEHOLDER_NAMES
def _opaque(im, thr: int=60): return im.getchannel('A').point(lambda v: 255 if v >= thr else 0)
def _mean_luma(im, mask) -> float:
    from PIL import ImageStat
    if not mask.getbbox(): return 0.0
    return float(ImageStat.Stat(im.convert('RGB').convert('L'), mask=mask).mean[0])
def _silhouette_iou(m1, m2) -> float:
    from PIL import ImageChops, ImageStat
    b1, b2 = (m1.getbbox(), m2.getbbox())
    if not b1 or not b2: return 0.0
    a = m1.crop(b1).resize((48, 48)); b = m2.crop(b2).resize((48, 48)); inter = ImageStat.Stat(ImageChops.darker(a, b)).sum[0]
    union = ImageStat.Stat(ImageChops.lighter(a, b)).sum[0]
    return inter / union if union else 0.0
def pick_variant(im):
    from PIL import Image
    rgba = im.convert('RGBA'); w, h = rgba.size
    if h <= 0 or not 1.7 <= w / h <= 2.3: return rgba
    half = w // 2; left = rgba.crop((0, 0, half, h)); right = rgba.crop((half, 0, w, h)); ml, mr = (_opaque(left), _opaque(right))
    bl, br = (ml.getbbox(), mr.getbbox())
    if not bl or not br: return rgba
    area_l = (bl[2] - bl[0]) * (bl[3] - bl[1]); area_r = (br[2] - br[0]) * (br[3] - br[1])
    if not 0.7 <= area_l / max(area_r, 1) <= 1.45 or _silhouette_iou(ml, mr) < PAIR_IOU: return rgba
    ll, lr = (_mean_luma(left, ml), _mean_luma(right, mr)); pick, box = (left, bl) if ll > lr + 4 else (right, br)
    pad = max(2, int(max(box[2] - box[0], box[3] - box[1]) * 0.04)); crop = pick.crop(box); side = max(crop.size) + 2 * pad
    out = Image.new('RGBA', (side, side), (0, 0, 0, 0)); out.paste(crop, ((side - crop.size[0]) // 2, (side - crop.size[1]) // 2))
    return out
def fingerprint(im) -> str:
    from PIL import Image
    rgba = im.convert('RGBA'); box = _opaque(rgba, 20).getbbox()
    if box: rgba = rgba.crop(box)
    bg = Image.new('RGBA', rgba.size, (128, 128, 128, 255)); flat = Image.alpha_composite(bg, rgba).convert('L').resize((9, 8), Image.Resampling.BILINEAR)
    px = list(flat.getdata()); bits = 0
    for y in range(8):
        for x in range(8): bits = bits << 1 | (1 if px[y * 9 + x] > px[y * 9 + x + 1] else 0)
    return f'{bits:016x}'
def same_image(a: str, b: str) -> bool:
    try:
        return bin(int(a, 16) ^ int(b, 16)).count('1') <= SAME_IMAGE_BITS
    except (TypeError, ValueError): return False
def reject_reason(im, *, banned: Iterable[str]=()) -> str:
    rgba = im.convert('RGBA'); mask = _opaque(rgba); box = mask.getbbox()
    if not box: return 'empty'
    cw, ch = (box[2] - box[0], box[3] - box[1])
    if min(cw, ch) < MIN_CONTENT_PX or cw * ch < MIN_CONTENT_PX * MIN_CONTENT_PX * 2: return 'too small'
    from PIL import ImageStat
    filled = ImageStat.Stat(mask.crop(box)).mean[0] / 255.0; rgb = rgba.convert('RGB').crop(box)
    spread = max(ImageStat.Stat(rgb, mask=mask.crop(box)).stddev)
    if filled >= SOLID_FILL and spread < 6.0: return 'solid colour'
    fp = fingerprint(rgba)
    if any((same_image(fp, p) for p in PLACEHOLDER_FPS)): return 'placeholder'
    if any((same_image(fp, b) for b in banned)): return 'same as another image'
    return ''
def accept_logo(im, *, banned: Iterable[str]=()):
    one = pick_variant(im); why = reject_reason(one, banned=banned)
    if why: return (None, why)
    return (one, fingerprint(one))
def needs_light_plate(im) -> bool:
    from PIL import ImageChops, ImageStat, Image
    rgba = im.convert('RGBA'); mask = _opaque(rgba); n = ImageStat.Stat(mask).sum[0] / 255.0
    if n <= 0: return False
    r, g, b = rgba.convert('RGB').split()
    hi = ImageChops.lighter(ImageChops.lighter(r, g), b)
    lo = ImageChops.darker(ImageChops.darker(r, g), b)
    sat = ImageChops.subtract(hi, lo)
    hi_m = Image.composite(hi, Image.new('L', hi.size, 255), mask)
    sat_m = Image.composite(sat, Image.new('L', sat.size, 0), mask)
    dark_ratio = sum(hi_m.histogram()[:105]) / n
    vivid_ratio = sum(sat_m.histogram()[70:]) / n
    return dark_ratio >= 0.62 and vivid_ratio < 0.25
LOGO_FIXES: Dict[str, Callable[[Any], Any]] = {'vitality': _yellow_bee_only}; TEAM_FILE_REV = 'r3'

BUILTIN_BADGE_DIR = Path(__file__).resolve().parent / 'assets' / 'team_badges'
_BUILTIN_BADGE_ALIASES = {
    'teamvitality': 'vitality', 'g2esports': 'g2', 'navi': 'natusvincere',
    'teamspirit': 'spirit', 'fazeclan': 'faze', 'mousesports': 'mouz',
    'teamfalcons': 'falcons', 'teamliquid': 'liquid', 'furiaesports': 'furia',
    'mongolz': 'themongolz', 'auroragaming': 'aurora', 'virtuspro': 'virtuspro',
    'vp': 'virtuspro', 'complexitygaming': 'complexity', 'paingaming': 'pain',
    'nip': 'ninjasinpyjamas', 'betboomteam': 'betboom', 'lynnvisiongaming': 'lynnvision',
    'wildcardgaming': 'wildcard', 'imperial': 'imperial', 'imperialesports': 'imperial',
}

def builtin_team_badge(name: str) -> Optional[Path]:
    key = team_key(name)
    if not key:
        return None
    compact = key.replace('-', '')
    canon = _BUILTIN_BADGE_ALIASES.get(key) or _BUILTIN_BADGE_ALIASES.get(compact, compact)
    cand = BUILTIN_BADGE_DIR / f'{canon}.png'
    return cand if cand.is_file() else None

class LogoCache:
    def __init__(self, cache_dir: Path, *, user_agent: str, fetch: Optional[Callable[[str], bytes]]=None, min_gap: float=MIN_FETCH_GAP_SEC, sleep: Callable[[float], None]=time.sleep, clock: Callable[[], float]=time.time, team_ttl: float=TEAM_TTL_SEC, bo3_lookup: Optional[Callable[[str], str]]=None) -> None:
        self.dir = Path(cache_dir); self.team_ttl = float(team_ttl); self.bo3_lookup = bo3_lookup; self._index: Optional[Dict[str, str]] = None
        self._book: Optional[Dict[str, Any]] = None; self._team_failed: Dict[str, float] = {}; self.user_agent = user_agent
        self._network_enabled = (fetch is not None) or (str(user_agent or '').strip().lower() != 'offline'); self._fetch = fetch or self._http_fetch; self.min_gap = float(min_gap); self._sleep = sleep; self._clock = clock; self._lock = threading.RLock()
        self._last_fetch = 0.0; self._failed: Dict[str, float] = {}
    def _http_fetch(self, url: str) -> bytes:
        req = urllib.request.Request(
            url,
            headers={
                'User-Agent': self.user_agent or 'sb6657-cs2-bot/1.0.0',
                'Accept': 'image/png,image/webp,image/*,*/*;q=0.8',
                'Accept-Encoding': 'gzip',
            },
        )
        with urllib.request.urlopen(req, timeout=8.0) as resp:
            raw = resp.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError('logo exceeds max size')
            if (resp.headers.get('Content-Encoding') or '').lower().strip() == 'gzip':
                raw = gzip.decompress(raw)
            return raw
    def _path_for(self, url: str) -> Path:
        digest = hashlib.sha1(url.encode('utf-8')).hexdigest()[:16]
        return self.dir / f'{digest}.png'
    def get(self, raw_url: str) -> Optional[Path]:
        if not self._network_enabled: return None
        url = remote_logo_url(raw_url)
        if not url: return None
        path = self._path_for(url); now = self._clock()
        try:
            if path.is_file() and now - path.stat().st_mtime < MAX_AGE_SEC: return path
        except OSError: pass
        with self._lock:
            if path.is_file() and now - path.stat().st_mtime < MAX_AGE_SEC: return path
            failed_at = self._failed.get(url)
            if failed_at is not None and now - failed_at < FAIL_RETRY_SEC: return path if path.is_file() else None
            gap = self.min_gap - (self._clock() - self._last_fetch)
            if gap > 0 and self._last_fetch: self._sleep(gap)
            self._last_fetch = self._clock()
            try:
                data = self._fetch(url)
                if not data or len(data) > MAX_BYTES: raise ValueError('bad logo size')
                im = _decode_logo(data); self.dir.mkdir(parents=True, exist_ok=True); tmp = path.with_suffix('.tmp'); im.save(tmp, 'PNG')
                tmp.replace(path); self._failed.pop(url, None)
                return path
            except Exception:
                self._failed[url] = self._clock()
                return path if path.is_file() else None
    def _index_path(self) -> Path: return self.dir / f'team_index.{TEAM_FILE_REV}.json'
    def _load_index(self) -> Dict[str, str]:
        if self._index is None:
            try:
                data = json.loads(self._index_path().read_text('utf-8'))
                self._index = {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}
            except Exception: self._index = {}
        return self._index
    def remember(self, name: str, raw_url: str) -> None:
        if not self._network_enabled: return
        key = team_key(name); url = logo_url(raw_url)
        if not key or not url: return
        with self._lock:
            idx = self._load_index()
            if idx.get(key) == url: return
            idx[key] = url
            try:
                self.dir.mkdir(parents=True, exist_ok=True); tmp = self._index_path().with_suffix('.tmp')
                tmp.write_text(json.dumps(idx, ensure_ascii=False, sort_keys=True), 'utf-8'); tmp.replace(self._index_path())
            except OSError: pass
    def index_matches(self, matches: Iterable[Any]) -> None:
        for m in matches or []:
            raw = getattr(m, 'raw', None) or {}
            if getattr(m, 'source', '') not in ('liquipedia', 'pandascore', 'sample'): continue
            self.remember(getattr(m, 'team1', ''), str(raw.get('logo1') or '')); self.remember(getattr(m, 'team2', ''), str(raw.get('logo2') or ''))
    def _book_path(self) -> Path: return self.dir / f'team_fp.{TEAM_FILE_REV}.json'
    def _load_book(self) -> Dict[str, Any]:
        if self._book is None:
            try:
                data = json.loads(self._book_path().read_text('utf-8')); ok = isinstance(data, dict)
            except Exception: data, ok = ({}, False)
            self._book = {'teams': dict(data.get('teams') or {}) if ok else {}, 'bad': list(data.get('bad') or []) if ok else []}
        return self._book
    def _save_book(self) -> None:
        try:
            self.dir.mkdir(parents=True, exist_ok=True); tmp = self._book_path().with_suffix('.tmp')
            tmp.write_text(json.dumps(self._load_book(), ensure_ascii=False, sort_keys=True), 'utf-8'); tmp.replace(self._book_path())
        except OSError: pass
    def _banned(self, extra: Iterable[str]=()) -> List[str]: return [*self._load_book()['bad'], *extra]
    def _claim(self, key: str, fp: str) -> bool:
        book = self._load_book()
        for other, ofp in list(book['teams'].items()):
            if other != key and same_image(ofp, fp):
                book['teams'].pop(other, None)
                if fp not in book['bad']: book['bad'].append(fp)
                try:
                    self._team_path(other).unlink()
                except OSError: pass
                self._save_book()
                return False
        if book['teams'].get(key) != fp:
            book['teams'][key] = fp; self._save_book()
        return True
    def _team_path(self, key: str) -> Path: return self.dir / f'team_{key}.{TEAM_FILE_REV}.png'
    def _fresh(self, path: Path) -> bool:
        try:
            return path.is_file() and self._clock() - path.stat().st_mtime < self.team_ttl
        except OSError: return False
    def _drop_old_files(self, key: str) -> None:
        try:
            for old in self.dir.glob(f'team_{key}.*png'):
                if old.name != self._team_path(key).name: old.unlink()
        except OSError: pass
    def _file_ok(self, path: Path, banned: Iterable[str]) -> bool:
        try:
            from PIL import Image
            with Image.open(path) as im:
                im.load()
                return not reject_reason(im, banned=banned)
        except Exception: return False
    def get_team(self, name: str, own_url: str='', *, banned: Iterable[str]=()) -> Optional[Path]:
        if not self._network_enabled: return None
        key = team_key(name)
        if not key or is_placeholder_name(name): return None
        tp = self._team_path(key); no_go = self._banned(banned)
        if self._fresh(tp):
            if self._file_ok(tp, no_go): return tp
            try:
                tp.unlink()
            except OSError: pass
        self._drop_old_files(key)
        with self._lock:
            if self._fresh(tp) and self._file_ok(tp, no_go): return tp
            failed_at = self._team_failed.get(key)
            if failed_at is not None and self._clock() - failed_at < FAIL_RETRY_SEC: return tp if tp.is_file() and self._file_ok(tp, no_go) else None
            tried = set()
            def attempt(raw: str) -> Optional[Path]:
                url = remote_logo_url(raw)
                if not url or url in tried: return None
                tried.add(url); got = self.get(url)
                if got is None: return None
                try:
                    from PIL import Image
                    with Image.open(got) as src:
                        src.load(); one, info = accept_logo(src, banned=no_go)
                        if one is None: return None
                        fix = LOGO_FIXES.get(key)
                        if fix is not None: one = fix(one)
                        fp = fingerprint(one)
                        if not self._claim(key, fp): return None
                        self.dir.mkdir(parents=True, exist_ok=True); tmp = tp.with_suffix('.tmp'); one.save(tmp, 'PNG'); tmp.replace(tp)
                except Exception: return None
                return tp
            for raw in (own_url, self._load_index().get(key, '')):
                hit = attempt(raw)
                if hit:
                    self._team_failed.pop(key, None)
                    return hit
            if self.bo3_lookup is not None:
                try:
                    raw = self.bo3_lookup(name)
                except Exception: raw = ''
                hit = attempt(raw if isinstance(raw, str) else '')
                if hit:
                    self._team_failed.pop(key, None)
                    return hit
            self._team_failed[key] = self._clock()
            if tp.is_file() and self._file_ok(tp, no_go): return tp
            try:
                tp.unlink()
            except OSError: pass
            return builtin_team_badge(name)
    def _fp_of(self, path: Optional[Path]) -> str:
        if not path: return ''
        try:
            from PIL import Image
            with Image.open(path) as im:
                im.load()
                return fingerprint(im)
        except Exception: return ''
    def match_logos(self, team1: str, url1: str, team2: str, url2: str, event_url: str='') -> Tuple[Optional[Path], Optional[Path], Optional[Path]]:
        ev = self.get(event_url) if event_url else None; ev_fp = self._fp_of(ev); base = [ev_fp] if ev_fp else []
        a = self.get_team(team1, url1, banned=base); b = self.get_team(team2, url2, banned=base)
        if a is not None and (not a.is_file()): a = self.get_team(team1, url1, banned=base)
        fa, fb = (self._fp_of(a), self._fp_of(b))
        if fa and fb and same_image(fa, fb):
            with self._lock:
                book = self._load_book()
                if fa not in book['bad']:
                    book['bad'].append(fa); self._save_book()
                for path in (a, b):
                    try:
                        path.unlink()
                    except OSError: pass
            a = self.get_team(team1, url1, banned=base); b = self.get_team(team2, url2, banned=base)
        return (a, b, ev)
