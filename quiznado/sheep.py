"""QuizNado07 'Follow the red sheep' — one sheep is red, it turns white like the others, the flock shuffles,
then: which number is YOUR sheep? (idea from a viral 'follow your sheep' reel, rebuilt as a code-drawn quiz)
python3 sheep.py long   OUT_DIR PREFIX SEED   -> 30 levels (3 -> 9 sheep, faster, dust storm, wolf), 10+ min, thumbnail
python3 sheep.py teaser OUT.mp4 SEED THUMB    -> Short posted at the same time: one hard round, NO answer
python3 sheep.py frames OUT_DIR SEED          -> preview stills
"""
import sys, os, math, random, json
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render import F, user_logo, tick, ding, whoosh, ease, shadowed, YELLOW, WHITE, DEEP, FPS
from weights import Seg, say, render, txt, card, end_screen_seg, emoji, TIERS, RED, SOFT

GREEN = (34, 197, 94)

# ---------------- geometry ----------------
class G:
    def __init__(self, portrait):
        self.portrait = portrait
        if portrait:
            self.W, self.H = 1080, 1920; self.field = (30, 470, 1050, 1560); self.chip_y = 405
            self.title_y = 1640; self.ring = (540, 640, 80)
        else:
            self.W, self.H = 1920, 1080; self.field = (60, 140, 1860, 960); self.chip_y = 95
            self.title_y = 1015; self.ring = (960, 260, 78)
        self.footer = "@QuizNado07 • Subscribe for more!"

# ---------------- art ----------------
_fc = {}
def field_img(g, storm=0.0):
    """meadow: sky, far hill, grass texture, palm + little house far away"""
    key = (g.field, round(storm, 2))
    if key in _fc: return _fc[key]
    x0, y0, x1, y1 = g.field; W, H = x1 - x0, y1 - y0
    if ("base", g.field) not in _fc:
        rnd = random.Random(3); hz = int(H * (0.30 if not g.portrait else 0.22))
        yy = np.linspace(0, 1, H)[:, None, None]
        sky = np.array((150, 200, 240)) * (1 - yy) + np.array((235, 228, 205)) * yy
        grass = np.array((176, 170, 92)) * (1 - yy) + np.array((120, 140, 60)) * yy
        arr = np.where(np.arange(H)[:, None, None] < hz, sky, grass).repeat(W, axis=1).astype(np.uint8)
        im = Image.fromarray(arr, "RGB").convert("RGBA"); d = ImageDraw.Draw(im)
        for _ in range(int(W * H / 900)):     # grass tufts, smaller near the horizon
            gx, gy = rnd.randrange(W), rnd.randrange(hz, H); s = 3 + 10 * (gy - hz) / (H - hz)
            c = rnd.choice([(96, 112, 44), (140, 140, 70), (80, 96, 40), (170, 160, 90)])
            d.line([(gx, gy), (gx + rnd.uniform(-s, s) * 0.4, gy - s * 1.6)], fill=c, width=max(1, int(s / 4)))
        for _ in range(int(W * H / 20000)):  # dry earth patches near the front
            gx, gy = rnd.randrange(W), rnd.randrange(int(hz + (H - hz) * 0.45), H); r = rnd.uniform(30, 90)
            d.ellipse([gx - r * 1.8, gy - r * 0.4, gx + r * 1.8, gy + r * 0.4], fill=(150, 128, 86, 60))
        for ch, fx, sz in (("🌴", 0.80, 190), ("🏠", 0.20, 120), ("🌵", 0.55, 80)):
            e = emoji(ch, sz); im.alpha_composite(e, (int(W * fx - sz / 2), hz - int(sz * 0.82)))
        msk = Image.new("L", (W, H), 0); ImageDraw.Draw(msk).rounded_rectangle([0, 0, W - 1, H - 1], radius=34, fill=255)
        im.putalpha(msk); _fc[("base", g.field)] = im
    im = _fc[("base", g.field)]
    if storm > 0:
        im = im.copy(); dust = Image.new("RGBA", im.size, (214, 180, 110, int(215 * storm)))
        dust.putalpha(Image.fromarray((np.array(im.getchannel("A")) * (0.84 * storm)).astype(np.uint8)))
        im.alpha_composite(dust)
    _fc[key] = im; return im

_sc = {}
def sheep(size, red=0.0, flip=False):
    """white sheep emoji; red 0..1 dyes the wool red (face and legs stay dark)"""
    key = (size, round(red, 2), flip)
    if key in _sc: return _sc[key]
    e = emoji("🐑", size)
    if flip: e = e.transpose(Image.FLIP_LEFT_RIGHT)
    if red > 0:
        a = np.array(e).astype(np.float32); lum = a[..., :3].mean(axis=2); sat = a[..., :3].max(axis=2) - a[..., :3].min(axis=2)
        wool = np.clip((lum - 150) / 60, 0, 1) * np.clip((60 - sat) / 40, 0, 1) * red
        tgt = np.stack([230 * lum / 255 + 25, 38 * lum / 255, 48 * lum / 255], axis=2)
        a[..., :3] = a[..., :3] * (1 - wool[..., None]) + tgt * wool[..., None]
        e = Image.fromarray(a.astype(np.uint8), "RGBA")
    _sc[key] = e; return e

def slots(g, n):
    """slot centres (x, y, scale): one row up to 5, then a back row and a front row"""
    x0, y0, x1, y1 = g.field; W, H = x1 - x0, y1 - y0
    if n <= 5 or (g.portrait and n <= 3):
        ys = [y0 + H * 0.66]; rows = [n]
    else:
        back = n // 2; rows = [back, n - back]; ys = [y0 + H * (0.50 if not g.portrait else 0.48), y0 + H * (0.78 if not g.portrait else 0.76)]
    out = []
    for r, (cnt, yy) in enumerate(zip(rows, ys)):
        sc = 0.86 if (len(rows) == 2 and r == 0) else 1.0
        span = W * (0.78 if cnt > 2 else 0.5)
        for i in range(cnt):
            xx = x0 + W / 2 + (i - (cnt - 1) / 2) * (span / max(1, cnt - 1) if cnt > 1 else 0)
            out.append((xx, yy, sc))
    return out

def sheep_size(g, n):
    if g.portrait: return {3: 260, 4: 220, 5: 180}.get(n, 200 if n <= 6 else 170)
    return {3: 250, 4: 230, 5: 210}.get(n, 200 if n <= 7 else 180)

# ---------------- level ----------------
# (sheep, swaps, swap seconds, double swaps, dust storm, wolf, think, tier)
PLAN = ([(3, 4, 0.95, 0, 0, 0, 6, 0)] * 2 + [(3, 6, 0.85, 0, 0, 0, 6, 0)] * 3 +
        [(4, 7, 0.75, 0, 0, 0, 6, 1)] + [(4, 8, 0.42, 0, 0, 0, 5, 1)] * 3 + [(4, 9, 0.70, 0, 0, 0, 6, 1)] +
        [(5, 9, 0.65, 0, 0, 0, 7, 2)] * 3 + [(5, 10, 0.60, 0, 1, 0, 7, 2)] * 3 +
        [(6, 10, 0.58, 0, 0, 0, 7, 3)] * 2 + [(6, 11, 0.55, 1, 1, 0, 7, 3)] * 2 + [(6, 11, 0.55, 1, 0, 1, 7, 3)] * 2 +
        [(7, 12, 0.50, 1, 1, 0, 8, 4)] * 2 + [(7, 12, 0.48, 1, 1, 1, 8, 4)] * 3 +
        [(8, 14, 0.45, 1, 1, 1, 9, 5)] * 2 + [(9, 15, 0.42, 1, 1, 1, 10, 5)])
SPEED = (6, 7, 8)

def make_level(n, swaps, sd, dbl, rnd):
    start = rnd.randrange(n); moves = []
    for s in range(swaps):
        a, b = rnd.sample(range(n), 2); m = [(a, b)]
        if dbl and s % 2 == 1 and n >= 4:
            rest = [i for i in range(n) if i not in (a, b)]; c, d = rnd.sample(rest, 2); m.append((c, d))
        moves.append(m)
    pos = list(range(n)); red = start          # pos[item] = slot; the red sheep is an item
    for m in moves:
        for a, b in m:                          # swap the sheep standing in slots a and b
            ia, ib = pos.index(a), pos.index(b); pos[ia], pos[ib] = b, a
    # make sure the answer is not the start slot too often (more fun)
    return {"n": n, "start": start, "moves": moves, "sd": sd, "answer": pos[red]}

def build_levels(seed):
    rnd = random.Random(seed); lvs = []; last = None
    for (n, sw, sd, dbl, dust, wolf, th, tier) in PLAN:
        for _ in range(50):
            lv = make_level(n, sw, sd, dbl, rnd)
            if lv["answer"] != lv["start"] and lv["answer"] != last: break
        last = lv["answer"]; lv.update(dust=dust, wolf=wolf); lvs.append(lv)
    return lvs

def num_badge(im, x, y, k, col=WHITE, r=40):
    d = ImageDraw.Draw(im)
    d.ellipse([x - r - 4, y - r - 4, x + r + 4, y + r + 4], fill=DEEP); d.ellipse([x - r, y - r, x + r, y + r], fill=col)
    d.text((x, y), str(k), font=F(int(r * 1.25)), fill=DEEP, anchor="mm")

def ring(im, g, left, total):
    cx, cy, r = g.ring; d = ImageDraw.Draw(im); frac = max(0.0, left / total)
    d.ellipse([cx - r - 10, cy - r - 10, cx + r + 10, cy + r + 10], fill=(30, 20, 30))
    d.arc([cx - r - 4, cy - r - 4, cx + r + 4, cy + r + 4], -90, -90 + 360 * frac, fill=YELLOW if frac > 0.34 else RED, width=12)
    d.text((cx, cy), str(max(1, math.ceil(left))), font=F(int(r * 1.15)), fill=WHITE, anchor="mm")

def title(im, g, s, col=WHITE, size=None):
    size = size or (64 if not g.portrait else 66); txt(im, (g.W / 2, g.title_y), s, size, col, 7)

def level_seg(g, lv, chip, *, think, intro=None, reveal=True, q_text="Which one is YOUR sheep?", hook=None,
              badge=None, show_t=None):
    n = lv["n"]; S = slots(g, n); size = sheep_size(g, n); snd = []
    vd = say(snd, 0.2, intro or "Follow the red sheep! Don't lose it!")
    t_show = show_t if show_t is not None else max(2.6, vd + 0.5)
    t_fade = t_show + 0.8; sd = lv["sd"]; gap = 0.07
    t_mv = [t_fade + 0.3 + i * (sd + gap) for i in range(len(lv["moves"]))]
    t_q = t_mv[-1] + sd + 0.4
    for tm in t_mv: snd.append((tm, whoosh() * 0.22))
    if lv["dust"]:
        mid = len(t_mv) // 2; t_d0, t_d1 = t_mv[max(0, mid - 2)], t_mv[min(len(t_mv) - 1, mid + 1)] + sd
    else: t_d0 = t_d1 = -1
    t_w0 = t_mv[len(t_mv) // 3] if lv["wolf"] else -1; t_w1 = t_w0 + 2.2
    vq = say(snd, t_q + 0.1, "Which number is your sheep?")
    t_think = t_q + 0.2
    think = max(think, int(math.ceil(vq + 1)))
    for s in range(think): snd.append((t_think + s, tick() * (1.5 if s >= think - 3 else 1)))
    t_rev = t_think + think
    if reveal:
        snd.append((t_rev, ding())); rv = say(snd, t_rev + 0.3, f"It's number {lv['answer'] + 1}!")
        total = t_rev + max(3.0, rv + 1.0)
    else:
        total = t_rev; t_rev = 1e9
    # precompute where each item is after each move
    states = []; pos = list(range(n))
    for m in lv["moves"]:
        states.append(list(pos))
        for a, b in m:
            ia, ib = pos.index(a), pos.index(b); pos[ia], pos[ib] = b, a
    final = list(pos); red_item = lv["start"]      # item id == starting slot
    def positions(t):
        """(x, y, scale) of every item at time t"""
        k = sum(1 for tm in t_mv if t >= tm) - 1
        if k < 0: return [S[i] for i in range(n)]
        base = states[k]; u = min(1.0, (t - t_mv[k]) / sd)
        if u >= 1:
            nxt = states[k + 1] if k + 1 < len(states) else final
            return [S[nxt[i]] for i in range(n)]
        out = [S[base[i]] for i in range(n)]; e = 0.5 - 0.5 * math.cos(math.pi * u)
        for j, (a, b) in enumerate(lv["moves"][k]):
            ia, ib = base.index(a), base.index(b)
            for it, (fr, to, sgn) in ((ia, (S[a], S[b], 1)), (ib, (S[b], S[a], -1))):
                (xa, ya, sa), (xb, yb, sb) = fr, to; up = sgn * (1 if j == 0 else -1); lift = (50 + 0.10 * abs(xb - xa)) if up > 0 else -(18 + 0.03 * abs(xb - xa))
                out[it] = (xa + (xb - xa) * e, ya + (yb - ya) * e - lift * math.sin(math.pi * u), sa + (sb - sa) * e)
        return out
    def draw(im, t):
        storm = 0.0
        if t_d0 >= 0 and t_d0 - 0.4 <= t <= t_d1 + 0.4:
            storm = min(1, (t - t_d0 + 0.4) / 0.4, (t_d1 + 0.4 - t) / 0.4) * 0.72
        fi = field_img(g, round(storm * 20) / 20); im.alpha_composite(fi, (g.field[0], g.field[1]))
        P = positions(t)
        redness = 1.0 if t < t_show else max(0.0, 1 - (t - t_show) / 0.8)
        if t >= t_rev: redness = min(1.0, (t - t_rev) / 0.3)
        order = sorted(range(n), key=lambda i: P[i][1])
        for i in order:
            x, y, sc = P[i]; sz = int(size * sc); bob = 0 if t_mv[0] <= t < t_q else 4 * math.sin(t * 3 + i)
            sh = sheep(sz, redness if i == red_item else 0.0)
            d = ImageDraw.Draw(im); d.ellipse([x - sz * 0.36, y + sz * 0.36, x + sz * 0.36, y + sz * 0.50], fill=(60, 50, 20, 70))
            im.alpha_composite(sh, (int(x - sz / 2), int(y - sz / 2 + bob)))
        if storm > 0.02:   # dust passes in FRONT of the flock too
            dust = Image.new("RGBA", (g.field[2] - g.field[0], g.field[3] - g.field[1]), (214, 180, 110, int(150 * storm)))
            m = Image.new("L", dust.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, dust.width - 1, dust.height - 1], radius=34, fill=int(150 * storm))
            dust.putalpha(m); im.alpha_composite(dust, (g.field[0], g.field[1]))
        if t_w0 >= 0 and t_w0 <= t <= t_w1:   # a wolf runs through the field
            u = (t - t_w0) / (t_w1 - t_w0); x0, y0, x1, y1 = g.field
            wx = x1 + 100 - (x1 - x0 + 200) * u; wy = y0 + (y1 - y0) * 0.60 + 12 * math.sin(u * 30)
            w = emoji("🐺", 170 if not g.portrait else 150); im.alpha_composite(w, (int(wx - 85), int(wy - 85)))
        if t < t_show:     # bouncing arrow over the red sheep
            x, y, sc = P[red_item]; sz = size * sc; ay = y - sz * 0.62 - 50 - 16 * abs(math.sin(t * 5))
            d = ImageDraw.Draw(im); d.polygon([(x - 46, ay - 20), (x + 46, ay - 20), (x, ay + 44)], fill=RED, outline=WHITE, width=5)
            d.rectangle([x - 18, ay - 80, x + 18, ay - 20], fill=RED, outline=WHITE, width=5)
            d.polygon([(x - 42, ay - 17), (x + 42, ay - 17), (x, ay + 39)], fill=RED)
            title(im, g, "FOLLOW THE RED SHEEP!", YELLOW)
        elif t < t_q:
            title(im, g, "DON'T BLINK!" if t < t_fade + 1.2 else "KEEP YOUR EYES ON IT...", WHITE)
        else:
            for k in range(n):
                x, y, sc = S[k]; sz = size * sc; ok = t >= t_rev and k == lv["answer"]
                num_badge(im, x, y - sz * 0.60, k + 1, GREEN if ok else WHITE, 38 if not g.portrait else 44)
            if t >= t_rev:
                x, y, sc = S[lv["answer"]]; sz = size * sc; dd = ImageDraw.Draw(im); R = sz * 0.62
                dd.ellipse([x - R, y - R, x + R, y + R], outline=GREEN, width=10)
                title(im, g, f"IT'S NUMBER {lv['answer'] + 1}!", YELLOW, 76)
            else:
                title(im, g, q_text, YELLOW); ring(im, g, t_rev - t if reveal else total - t, think)
        if badge: badge_next(im, g, badge)
        if hook and t < 2.4: hook_banner(im, g, hook, t, 2.4)
    def key(t):
        if t < t_show: return ("a", int(t * 15)) if not hook else None
        if t < t_q: return None
        if t < t_rev: return ("q", int((t - t_think) * 10))
        return ("r", min(4, int((t - t_rev) / 0.1)))
    return Seg(total, draw, key, snd, chip)

def badge_next(im, g, text):
    d = ImageDraw.Draw(im); f = F(40); w = d.textlength(text, font=f) + 120; x1, y0 = g.W - 30, 190
    d.rounded_rectangle([x1 - w, y0, x1, y0 + 78], radius=39, fill=(254, 44, 85), outline=WHITE, width=4)
    d.text((x1 - w + 30, y0 + 39), text, font=f, fill=WHITE, anchor="lm")
    e = emoji("👀", 50); im.alpha_composite(e, (int(x1 - 75), int(y0 + 39 - e.height / 2)))

def hook_banner(im, g, text, t, dur):
    if t >= dur: return
    a = min(1, (dur - t) / 0.25); sc = 0.92 + 0.08 * abs(math.sin(t * 5))
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay); f = F(int(88 * sc))
    w = d.textlength(text, font=f) + 90; cy = g.field[1] + (g.field[3] - g.field[1]) * 0.28; h = 150 * sc
    d.rounded_rectangle([g.W / 2 - w / 2, cy - h / 2, g.W / 2 + w / 2, cy + h / 2], radius=34, fill=(254, 44, 85), outline=WHITE, width=6)
    d.text((g.W / 2, cy), text, font=f, fill=WHITE, anchor="mm")
    lay.putalpha(lay.getchannel("A").point(lambda v: int(v * a))); im.alpha_composite(lay)

def progress(im, g, cur, N):
    d = ImageDraw.Draw(im); x0, y, x1 = 1250, 95, 1830; step = (x1 - x0) / (N - 1)
    for k in range(N - 1):
        x = x0 + k * step
        if k < cur: d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=YELLOW)
        elif k == cur: d.ellipse([x - 10, y - 10, x + 10, y + 10], fill=WHITE, outline=YELLOW, width=3)
        else: d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=(255, 255, 255, 80))
    e = emoji("🏆", 40); im.alpha_composite(e, (int(x1 - 20), int(y - 20)))

def with_prog(seg, cur, N):
    d0 = seg.draw
    def draw(im, t): d0(im, t); progress(im, G(False), cur, N)
    seg.draw = draw; return seg

# ---------------- long video ----------------
def make_long(outdir, prefix, seed):
    g = G(False); lvs = build_levels(seed); N = len(lvs); segs = []; last = lvs[-1]
    segs.append(card(g, [("FOLLOW THE RED SHEEP!", 110, YELLOW), ("30 levels • it gets faster", 66, WHITE), ("Level 30 = 9 sheep + dust storm + wolf 🐺".replace(" 🐺", ""), 54, SOFT)],
                     "Follow the red sheep! Thirty levels, and it gets faster and faster. Level thirty has nine sheep, a dust storm and a wolf! Let's go!", 3, 0.3))
    for i, (lv, (n, sw, sd, dbl, dust, wolf, th, tier)) in enumerate(zip(lvs, PLAN)):
        name, col = TIERS[tier]; chip = f"LEVEL {i + 1} / {N} • " + ("SPEED ROUND" if i in SPEED else name)
        if i == 0:
            segs.append(card(g, [("Let's start easy!", 90, WHITE), ("LEVEL 1", 120, YELLOW)], "Let's start easy. Level 1!", 1.2, 0.1, chip))
        elif i == SPEED[0]:
            segs.append(card(g, [("SPEED ROUND!", 120, YELLOW), ("super fast shuffles", 70, WHITE)], "Speed round! Super fast shuffles. Don't blink!", 2.0, 0.1, chip))
        elif i not in SPEED:
            more = PLAN[i - 1][0] != n; extra = ("DUST STORM!" if dust and not PLAN[i - 1][4] else ("WATCH OUT: WOLF!" if wolf and not PLAN[i - 1][5] else None))
            label = extra or (f"NOW {n} SHEEP!" if more else name)
            segs.append(card(g, [(f"LEVEL {i + 1}", 120, YELLOW), (label, 76, col)],
                             f"Level {i + 1}. " + ({"DUST STORM!": "A dust storm is coming!", "WATCH OUT: WOLF!": "Watch out, a wolf!"}.get(extra) or (f"Now {n} sheep!" if more else f"{name.lower()}.")),
                             1.2, 0.1, chip))
        segs.append(with_prog(level_seg(g, lv, chip, think=th,
                                        intro=("Last level! Nine sheep! Follow the red one!" if i == N - 1 else ("Fast! Go!" if i in SPEED else None)),
                                        show_t=(1.8 if i in SPEED else None)), i, N))
        if i + 1 in (5, 16):
            segs.append(card(g, [("Still perfect?", 104, YELLOW), (f"Got all {i + 1}?", 84, WHITE), ("Type YES in the comments!", 58, SOFT)],
                             f"Did you get all {i + 1} so far? Type yes in the comments!", 2.4, 0.2, chip))
        if i + 1 in (11, 22):
            segs.append(card(g, [(f"LEVEL {N} is coming...", 92, YELLOW), ("9 sheep, a dust storm AND a wolf!", 60, WHITE), ("Stay until the end!", 70, WHITE)],
                             f"Level {N} is coming. Nine sheep, a dust storm and a wolf! Stay until the end!", 2.2, 0.2, chip))
        if i + 1 in (9, 19, 26):
            segs.append(card(g, [("Still following?", 86, WHITE), ("SMASH LIKE", 110, YELLOW), ("and subscribe to QuizNado07", 52, SOFT)],
                             "Still following? Smash like, and subscribe to QuizNado07!", 3, 0.4, chip))
    segs.append(card(g, [("What's your score?", 96, YELLOW), (f"___ / {N}", 124, WHITE), ("Comment it below!", 60, SOFT)],
                     f"How many did you get out of {N}? Write your score in the comments!", 3, 0.8))
    segs.append(end_screen_seg(g))
    total = render(segs, g, f"{outdir}/{prefix}.mp4")
    json.dump(lvs, open(f"{outdir}/{prefix}_answers.json", "w"), ensure_ascii=False)
    thumbnail(f"{outdir}/{prefix}_THUMBNAIL.jpg")
    print("long", round(total, 1), "s", flush=True)

# ---------------- Short ----------------
SHORT_PLAN = (6, 11, 0.55, 1, 1, 1)
def make_teaser(out, seed, long_thumb):
    g = G(True); g.footer = ""; rnd = random.Random(seed + 100)
    n, sw, sd, dbl, dust, wolf = SHORT_PLAN
    for _ in range(50):
        lv = make_level(n, sw, sd, dbl, rnd)
        if lv["answer"] != lv["start"]: break
    lv.update(dust=dust, wolf=wolf)
    segs = [level_seg(g, lv, "ONLY SHARP EYES 👀".replace(" 👀", ""), think=6, reveal=False, hook="DON'T BLINK!",
                      intro="Follow the red sheep! Don't blink!", q_text="Comment the number!")]
    th = Image.open(long_thumb).convert("RGBA"); snd = []
    d = say(snd, 0.1, "Comment your number! The answer, and thirty levels, are in the full video on QuizNado07!") + 0.4
    def draw(im, t):
        im.alpha_composite(field_img(g), (g.field[0], g.field[1]))
        im.alpha_composite(Image.new("RGBA", im.size, (20, 8, 50, 200)))
        txt(im, (g.W / 2, 560), "FULL VIDEO OUT NOW!", 76, YELLOW, 8)
        txt(im, (g.W / 2, 660), "Answer + 30 levels inside", 58, WHITE, 6)
        tw = 940; t2 = th.resize((tw, int(tw * th.height / th.width)), Image.LANCZOS)
        shadowed(im, (70, 740, 70 + tw, 740 + t2.height), 24, WHITE, blur=16, off=10, alpha=110)
        m = Image.new("L", t2.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, t2.width - 1, t2.height - 1], radius=24, fill=255)
        im.paste(t2, (70, 740), m)
        dd = ImageDraw.Draw(im); cx, cy = 70 + tw - 70, 740 + t2.height - 55
        dd.ellipse([cx - 48, cy - 48, cx + 48, cy + 48], fill=RED); dd.polygon([(cx - 15, cy - 24), (cx - 15, cy + 24), (cx + 26, cy)], fill=WHITE)
        y = 740 + t2.height + 75; p = 1 + 0.03 * math.sin(t * 6)
        dd.rounded_rectangle([g.W / 2 - 400 * p, y + 10, g.W / 2 + 400 * p, y + 115], radius=52, fill=RED, outline=WHITE, width=5)
        dd.text((g.W / 2, y + 62), "SUBSCRIBE & LIKE", font=F(58), fill=WHITE, anchor="mm")
    segs.append(Seg(max(4.0, d), draw, lambda t: ("e", int(t * 10) % 11), snd, "QuizNado07"))
    total = render(segs, g, out)
    print("teaser", round(total, 1), "s; answer number", lv["answer"] + 1, flush=True)
    return lv["answer"] + 1

# ---------------- thumbnail ----------------
def thumbnail(path):
    g = G(False); g.field = (0, 0, 1920, 1080)
    _fc.pop(("base", g.field), None)
    im = Image.new("RGBA", (1920, 1080)); im.alpha_composite(field_img(g), (0, 0))
    S = [(1060, 760), (1330, 760), (1600, 760), (1195, 560), (1465, 560), (1735, 560)]
    for k, (x, y) in sorted(enumerate(S), key=lambda a: a[1][1]):
        sz = 250 if y > 600 else 215; im.alpha_composite(sheep(sz, 1.0 if k == 1 else 0.0), (x - sz // 2, y - sz // 2))
    d = ImageDraw.Draw(im); x, ay = 1330, 560
    d.polygon([(x - 70, ay - 40), (x + 70, ay - 40), (x, ay + 60)], fill=RED, outline=WHITE, width=8)
    d.rectangle([x - 28, ay - 140, x + 28, ay - 40], fill=RED, outline=WHITE, width=8)
    d.polygon([(x - 64, ay - 35), (x + 64, ay - 35), (x, ay + 52)], fill=RED)
    shade = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0)); sd = ImageDraw.Draw(shade)
    sd.rectangle([0, 0, 900, 1080], fill=(25, 10, 60, 170)); shade = shade.filter(ImageFilter.GaussianBlur(40)); im.alpha_composite(shade)
    im.alpha_composite(user_logo(120), (30, 25))
    txt(im, (470, 250), "FOLLOW", 150, WHITE, 12); txt(im, (470, 420), "THE RED", 150, RED, 12); txt(im, (470, 590), "SHEEP!", 160, YELLOW, 13)
    d = ImageDraw.Draw(im); s = "DON'T BLINK"; f = F(76); w = d.textlength(s, font=f) + 80
    d.rounded_rectangle([470 - w / 2, 730, 470 + w / 2, 860], radius=44, fill=WHITE); d.text((470, 795), s, font=f, fill=DEEP, anchor="mm")
    im.alpha_composite(emoji("👀", 110), (470 + int(w / 2) - 40, 700))
    im.convert("RGB").resize((1280, 720), Image.LANCZOS).save(path, quality=93)

if __name__ == "__main__":
    a = sys.argv
    if a[1] == "long": make_long(a[2], a[3], int(a[4]))
    elif a[1] == "teaser": make_teaser(a[2], int(a[3]), a[4])
    elif a[1] == "frames":
        from weights import background
        lvs = build_levels(int(a[3]))
        for i in (0, 20, 29):
            g = G(False); s = level_seg(g, lvs[i], f"LEVEL {i + 1}", think=PLAN[i][6])
            for tt, nm in ((1.0, "show"), (s.dur * 0.45, "mid"), (s.dur - 5, "ask"), (s.dur - 0.4, "rev")):
                im = background(g, s.chip); s.draw(im, tt); im.convert("RGB").resize((960, 540)).save(f"{a[2]}/f_{i}_{nm}.png")
        thumbnail(f"{a[2]}/thumb.jpg")
        print([l["answer"] + 1 for l in lvs])
