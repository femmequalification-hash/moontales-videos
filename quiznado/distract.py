"""QuizNado07 'Don't get distracted' — follow the coloured item while the group shuffles...
but something ELSE happens in the background (a wolf loads the sheep in a truck, the house vanishes,
the sky turns to night...). Q1: which number is yours? Q2: did you notice what happened? -> REWIND.
6 scenes: farm, beach, city, sea, kitchen, space.
python3 distract.py long   OUT_DIR PREFIX SEED
python3 distract.py teaser OUT.mp4 SEED THUMB
python3 distract.py frames OUT_DIR SEED
"""
import sys, os, math, random, json
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render import F, user_logo, tick, ding, whoosh, ease, shadowed, YELLOW, WHITE, DEEP
from weights import Seg, say, render, txt, card, end_screen_seg, emoji, TIERS, RED, SOFT
from sheep import G, slots, num_badge, ring, title, badge_next, hook_banner, progress

GREEN = (34, 197, 94)
NAMES = {"🏠": "the house", "🌴": "the palm tree", "🚚": "the truck", "🌵": "a cactus", "🐑": "sheep",
         "⛱️": "the umbrella", "🏰": "the sandcastle", "⛵": "the boat", "🐚": "shells", "🦀": "crab",
         "🏢": "the building", "🌳": "the tree", "🌲": "a pine tree", "🚦": "the traffic light", "🚲": "bikes", "🚕": "taxi",
         "🏝️": "the island", "🐋": "the whale", "🌋": "a volcano", "🐠": "small fish", "🐟": "fish",
         "🕰️": "the clock", "🖼️": "the painting", "🪴": "the plant", "⏰": "an alarm clock", "🍪": "cookies", "🍩": "donut",
         "🌍": "the Earth", "🪐": "Saturn", "🌙": "the moon", "🌕": "a full moon", "⭐": "stars", "🚀": "rocket",
         "🐺": "wolf", "🐦": "bird", "🛸": "UFO", "🦈": "shark", "🐈": "cat", "👽": "alien", "🐴": "a horse", "🏛️": "a temple"}
SCENES = {
    "farm":    dict(sky=((150, 200, 240), (235, 228, 205)), ground=((176, 170, 92), (120, 140, 60)), item="🐑", tint=(235, 45, 55), cname="RED",
                    decor=[("🏠", .15, 120), ("🚚", .62, 150), ("🌴", .85, 190)], herd="🐑", thief="🐺", drop=.62, swap=("🌴", "🌵")),
    "beach":   dict(sky=((120, 200, 250), (250, 230, 200)), ground=((240, 215, 160), (222, 190, 135)), sea=(40, 140, 210), item="🦀", tint=(60, 120, 255), cname="BLUE",
                    decor=[("⛱️", .14, 120), ("🏰", .50, 120), ("⛵", .84, 130)], herd="🐚", thief="🐦", drop=1.2, swap=("🏰", "🏛️")),
    "city":    dict(sky=((170, 210, 240), (225, 228, 238)), ground=((110, 110, 120), (70, 70, 80)), lanes=True, item="🚕", tint=(235, 45, 55), cname="RED",
                    decor=[("🏢", .14, 170), ("🌳", .52, 140), ("🚦", .86, 120)], herd="🚲", thief="🛸", drop=1.2, swap=("🌳", "🌲")),
    "sea":     dict(sky=((110, 190, 240), (70, 160, 225)), ground=((40, 120, 200), (10, 50, 120)), item="🐟", tint=(255, 200, 0), cname="GOLD", nosky=True,
                    decor=[("🏝️", .15, 150), ("🐋", .52, 150), ("⛵", .85, 130)], herd="🐠", thief="🦈", drop=1.2, swap=("🏝️", "🌋")),
    "kitchen": dict(sky=((252, 238, 220), (240, 222, 200)), ground=((176, 116, 66), (128, 80, 42)), item="🍩", tint=(60, 120, 255), cname="BLUE", nosky=True,
                    decor=[("🕰️", .15, 120), ("🖼️", .52, 130), ("🪴", .86, 130)], herd="🍪", thief="🐈", drop=1.2, swap=("🕰️", "⏰")),
    "space":   dict(sky=((10, 10, 40), (50, 25, 90)), ground=((120, 120, 130), (80, 80, 90)), stars=True, item="🚀", tint=(40, 220, 90), cname="GREEN", nosky=True,
                    decor=[("🌍", .15, 140), ("🪐", .52, 150), ("🌙", .85, 110)], herd="⭐", thief="👽", drop=1.2, swap=("🌍", "🌕")),
}
ORDER = ["farm", "beach", "city", "sea", "kitchen", "space"]

# ---------------- art ----------------
_fc = {}
def hz_of(g): x0, y0, x1, y1 = g.field; return int((y1 - y0) * (0.32 if not g.portrait else 0.25))

def base_img(g, sc):
    key = (g.field, sc)
    if key in _fc: return _fc[key]
    S = SCENES[sc]; x0, y0, x1, y1 = g.field; W, H = x1 - x0, y1 - y0; hz = hz_of(g); rnd = random.Random(7)
    yy = np.linspace(0, 1, H)[:, None, None]
    sky = np.array(S["sky"][0]) * (1 - yy) + np.array(S["sky"][1]) * yy
    gr = np.array(S["ground"][0]) * (1 - yy) + np.array(S["ground"][1]) * yy
    arr = np.where(np.arange(H)[:, None, None] < hz, sky, gr).repeat(W, axis=1).astype(np.uint8)
    im = Image.fromarray(arr, "RGB").convert("RGBA"); d = ImageDraw.Draw(im)
    if "sea" in S: d.rectangle([0, hz - 4, W, hz + 46], fill=S["sea"])
    if S.get("stars"):
        for _ in range(160):
            sx, sy = rnd.randrange(W), rnd.randrange(hz); r = rnd.choice([1, 1, 2]); d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(255, 255, 230))
        for _ in range(40):
            cx, cy, r = rnd.randrange(W), rnd.randrange(hz + 20, H), rnd.uniform(15, 50); d.ellipse([cx - r * 1.6, cy - r * .5, cx + r * 1.6, cy + r * .5], fill=(95, 95, 105))
    elif sc == "sea":
        for _ in range(60):
            bx, by, r = rnd.randrange(W), rnd.randrange(hz + 60, H), rnd.uniform(3, 10); d.ellipse([bx - r, by - r, bx + r, by + r], outline=(200, 235, 255, 140), width=2)
        d.rectangle([0, H - 60, W, H], fill=(214, 190, 130))
    elif sc == "kitchen":
        for k in range(0, W, 90): d.line([(k, 0), (k, hz)], fill=(235, 215, 190), width=3)
        d.rectangle([0, hz - 10, W, hz + 6], fill=(110, 70, 40))
    elif S.get("lanes"):
        for k in range(0, W, 160): d.rectangle([k, int(hz + (H - hz) * .45), k + 80, int(hz + (H - hz) * .45) + 10], fill=(235, 235, 235))
        d.rectangle([0, hz, W, hz + 30], fill=(160, 160, 160))
    else:
        for _ in range(int(W * H / (900 if sc == "farm" else 2500))):
            gx, gy = rnd.randrange(W), rnd.randrange(hz, H); s = 3 + 10 * (gy - hz) / (H - hz)
            c = rnd.choice([(96, 112, 44), (140, 140, 70), (80, 96, 40)]) if sc == "farm" else (205, 180, 125)
            d.line([(gx, gy), (gx + rnd.uniform(-s, s) * 0.4, gy - s * 1.2)], fill=c, width=max(1, int(s / 4)))
    msk = Image.new("L", (W, H), 0); ImageDraw.Draw(msk).rounded_rectangle([0, 0, W - 1, H - 1], radius=34, fill=255)
    im.putalpha(msk); _fc[key] = im; return im

def sky_img(g, sc, night):
    """same scene with a darker/orange sky (night comes in slowly)"""
    key = (g.field, sc, round(night, 2))
    if key in _fc: return _fc[key]
    im = base_img(g, sc).copy(); hz = hz_of(g); W = im.width
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rectangle([0, 0, W, hz], fill=(20, 20, 70, int(200 * night))); d.rectangle([0, hz, W, im.height], fill=(10, 10, 40, int(110 * night)))
    lay.putalpha(Image.fromarray(np.minimum(np.array(lay.getchannel("A")), np.array(im.getchannel("A"))))); im.alpha_composite(lay)
    if night > 0.5:
        e = emoji("🌙", 90); e.putalpha(e.getchannel("A").point(lambda v: int(v * min(1, (night - .5) * 2)))); im.alpha_composite(e, (int(W * .35), 20))
    _fc[key] = im; return im

_tc = {}
def item_img(ch, size, tint=None, amt=0.0):
    key = (ch, size, tint, round(amt, 2))
    if key in _tc: return _tc[key]
    e = emoji(ch, size)
    if amt > 0:
        a = np.array(e).astype(np.float32); lum = a[..., :3].mean(axis=2, keepdims=True) / 255
        col = np.array(tint, np.float32)[None, None, :] * (0.6 + 0.65 * lum)
        a[..., :3] = a[..., :3] * (1 - amt) + np.clip(col, 0, 255) * amt
        e = Image.fromarray(a.astype(np.uint8), "RGBA")
    _tc[key] = e; return e

def isize(g, n):
    if g.portrait: return {3: 240, 4: 210, 5: 175}.get(n, 185 if n <= 6 else 160)
    return {3: 230, 4: 210, 5: 190}.get(n, 180 if n <= 7 else 165)

# ---------------- background events ----------------
def decor_pos(g, sc, i):
    x0, y0, x1, y1 = g.field; ch, fx, sz = SCENES[sc]["decor"][i]
    return x0 + (x1 - x0) * fx, y0 + hz_of(g) - sz * 0.38, sz

def herd_pos(g, k):
    x0, y0, x1, y1 = g.field; W = x1 - x0
    return x0 + W * (0.26 + 0.055 * k), y0 + hz_of(g) + 26, 62

def make_event(sc, kind, rnd):
    S = SCENES[sc]; names = [d[0] for d in S["decor"]]
    if kind == "take":
        k = rnd.choice([2, 3, 4]); opts = [k - 1, k, k + 1] if k > 2 else [2, 3, 4]; opts = [f"{o} {NAMES[S['herd']]}" for o in opts]
        return dict(kind="take", k=k, q=f"How many {NAMES[S['herd']]} did the {NAMES[S['thief']]} take?", opts=opts, ans=opts.index(f"{k} {NAMES[S['herd']]}"))
    if kind in ("vanish", "leave"):
        i = rnd.randrange(3) if kind == "vanish" else [j for j, n_ in enumerate(names) if n_ in ("🚚", "⛵", "🌙", "🐋")][0] if any(n_ in ("🚚", "⛵", "🌙", "🐋") for n_ in names) else 0
        opts = [NAMES[n_].capitalize() for n_ in names]
        return dict(kind=kind, i=i, q="What DISAPPEARED from the scene?", opts=opts, ans=i)
    if kind == "swap":
        a, b = S["swap"]; i = names.index(a); wrong = [x for x in ("🐴", "🌵", "🌲", "🏛️", "🌋", "⏰", "🌕") if x != b][:2]
        opts = [NAMES[b].capitalize()] + [NAMES[w].capitalize() for w in wrong]; rnd.shuffle(opts)
        return dict(kind="swap", i=i, to=b, q=f"What did {NAMES[a]} turn into?", opts=opts, ans=opts.index(NAMES[b].capitalize()))
    if kind == "night":
        opts = ["It became night", "Nothing changed", "It started to rain"]; rnd.shuffle(opts)
        return dict(kind="night", q="What changed in the SKY?", opts=opts, ans=opts.index("It became night"))

def draw_bg(im, g, sc, ev, p, hilite=False):
    """scene at event progress p (0..1): background + decor + herd + thief"""
    S = SCENES[sc]; p = max(0.0, min(1.0, p))
    night = ev["kind"] == "night" and p or 0.0
    im.alpha_composite(sky_img(g, sc, round(night * 20) / 20) if night else base_img(g, sc), (g.field[0], g.field[1]))
    x0, y0, x1, y1 = g.field; W = x1 - x0; hx = None
    for i, (ch, fx, sz) in enumerate(S["decor"]):
        x, y, s_ = decor_pos(g, sc, i); e = emoji(ch, sz); alpha = 1.0
        if ev["kind"] == "vanish" and ev["i"] == i: alpha = 1 - min(1, max(0, (p - .3) / .5)); hx = (x, y, sz)
        if ev["kind"] == "leave" and ev["i"] == i:
            x = x + (x1 + 200 - x) * ease(min(1, max(0, (p - .25) / .6))); hx = (decor_pos(g, sc, i)[0], y, sz)
        if ev["kind"] == "swap" and ev["i"] == i:
            f = min(1, max(0, (p - .3) / .5)); hx = (x, y, sz)
            e2 = emoji(ev["to"], sz); e2 = e2.copy(); e2.putalpha(e2.getchannel("A").point(lambda v: int(v * f))); alpha = 1 - f
            im.alpha_composite(e2, (int(x - sz / 2), int(y - sz / 2)))
        if alpha > 0.01:
            if alpha < 1: e = e.copy(); e.putalpha(e.getchannel("A").point(lambda v: int(v * alpha)))
            if x < x1 - sz * 0.2: im.alpha_composite(e, (int(x - sz / 2), int(y - sz / 2)))
    # herd: 5 small items; the thief takes k of them, one by one
    took = 0; carry = None; tx = ty = None
    if ev["kind"] == "take":
        k = ev["k"]; seg = 1 / k; j = min(k - 1, int(p / seg)); u = (p - j * seg) / seg; took = j
        hx_, hy_, hs = herd_pos(g, j); dx = x0 + W * (S["drop"] if S["drop"] <= 1 else 1.1); dy = y0 + hz_of(g)
        if u < .45: f = ease(u / .45); tx, ty = dx + (hx_ - dx) * f, dy + (hy_ - dy) * f - 30
        else:
            f = ease((u - .45) / .55); tx, ty = hx_ + (dx - hx_) * f, hy_ + (dy - hy_) * f - 30; carry = j
        if p >= 1: took = k; carry = None; tx = None
        hx = herd_pos(g, 0)[:2] + (W * 0.32,)
    for kk in range(5):
        if ev["kind"] == "take" and (kk < took or kk == carry): continue
        x, y, s_ = herd_pos(g, kk); im.alpha_composite(emoji(S["herd"], s_), (int(x - s_ / 2), int(y - s_ / 2)))
    if tx is not None and ev["kind"] == "take" and x0 - 100 < tx < x1 + 100:
        th = emoji(S["thief"], 110); im.alpha_composite(th, (int(tx - 55), int(ty - 55)))
        if carry is not None: im.alpha_composite(emoji(S["herd"], 62), (int(tx - 20), int(ty - 70)))
    if hilite and hx:
        d = ImageDraw.Draw(im); x, y, r = hx; r = max(r * 0.7, 70)
        if ev["kind"] == "take": x, y = herd_pos(g, 2)[:2]; r = W * 0.18
        d.ellipse([x - r, y - r * (0.6 if ev["kind"] == "take" else 1), x + r, y + r * (0.6 if ev["kind"] == "take" else 1)], outline=(254, 44, 85), width=10)
    if hilite and ev["kind"] == "night":
        d = ImageDraw.Draw(im); d.rounded_rectangle([x0 + 20, y0 + 10, x1 - 20, y0 + hz_of(g)], radius=24, outline=(254, 44, 85), width=10)

# ---------------- levels ----------------
# per round: (items, swaps, swap s, double, event kinds, think1, think2)
ROUNDS = [(3, 5, 0.85, 0, ["take", "leave"], 5, 6), (4, 7, 0.7, 0, ["take", "vanish", "leave"], 5, 6),
          (5, 9, 0.6, 1, ["vanish", "swap", "take"], 6, 7), (6, 10, 0.52, 1, ["swap", "night", "vanish"], 6, 7)]

def make_track(n, swaps, sd, dbl, rnd):
    for _ in range(60):
        start = rnd.randrange(n); moves = []
        for s in range(swaps):
            a, b = rnd.sample(range(n), 2); m = [(a, b)]
            if dbl and s % 2 == 1 and n >= 4:
                rest = [i for i in range(n) if i not in (a, b)]; c, d = rnd.sample(rest, 2); m.append((c, d))
            moves.append(m)
        pos = list(range(n))
        for m in moves:
            for a, b in m:
                ia, ib = pos.index(a), pos.index(b); pos[ia], pos[ib] = b, a
        if pos[start] != start: return dict(n=n, start=start, moves=moves, sd=sd, answer=pos[start])

def build_levels(seed):
    rnd = random.Random(seed); lvs = []
    for r, (n, sw, sd, dbl, kinds, t1, t2) in enumerate(ROUNDS):
        for s_i, sc in enumerate(ORDER):
            ks = [k for k in kinds if not (k == "night" and SCENES[sc].get("nosky"))]
            kind = ks[(s_i + r) % len(ks)]
            if kind == "leave" and not any(d[0] in ("🚚", "⛵", "🌙", "🐋") for d in SCENES[sc]["decor"]): kind = "vanish"
            lv = make_track(n, sw, sd, dbl, rnd); lv.update(scene=sc, ev=make_event(sc, kind, rnd), t1=t1, t2=t2, round=r); lvs.append(lv)
    return lvs

def level_seg(g, lv, chip, *, intro=None, reveal2=True, hook=None, short=False):
    sc = lv["scene"]; S = SCENES[sc]; n = lv["n"]; P0 = slots(g, n); size = isize(g, n); ev = lv["ev"]; snd = []
    vd = say(snd, 0.2, intro or f"Follow the {S['cname'].lower()} {NAMES[S['item']]}!")
    t_show = max(2.4, vd + 0.4); t_fade = t_show + 0.8; sd = lv["sd"]; gap = 0.07
    t_mv = [t_fade + 0.3 + i * (sd + gap) for i in range(len(lv["moves"]))]; t_q = t_mv[-1] + sd + 0.4
    for tm in t_mv: snd.append((tm, whoosh() * 0.2))
    ev_a, ev_b = t_fade - 0.4, t_q - 0.3                       # the background event happens while you follow
    vq = say(snd, t_q + 0.1, "Which number is it?"); t1 = max(lv["t1"], int(math.ceil(vq + 1)))
    for s in range(t1): snd.append((t_q + 0.2 + s, tick() * (1.4 if s >= t1 - 3 else 1)))
    t_r1 = t_q + 0.2 + t1; snd.append((t_r1, ding())); say(snd, t_r1 + 0.3, f"It's number {lv['answer'] + 1}!")
    t_tw = t_r1 + 2.2                                          # the twist
    vt = say(snd, t_tw + 0.2, "But wait! Did you notice what happened in the background? " + ev["q"]) + 0.2
    t_a2 = t_tw + max(3.0, vt - 2.5); t2 = lv["t2"]
    for s in range(t2): snd.append((t_a2 + s, tick() * (1.4 if s >= t2 - 3 else 1)))
    t_rw = t_a2 + t2
    if reveal2:
        snd.append((t_rw, whoosh() * 0.8)); t_r2 = t_rw + 3.2
        snd.append((t_r2, ding())); ra = say(snd, t_r2 + 0.2, f"The answer is {'ABC'[ev['ans']]}! {ev['opts'][ev['ans']]}!")
        total = t_r2 + max(3.0, ra + 0.8)
    else:
        total = t_rw; t_r2 = t_rw = 1e9
    states = []; pos = list(range(n))
    for m in lv["moves"]:
        states.append(list(pos))
        for a, b in m:
            ia, ib = pos.index(a), pos.index(b); pos[ia], pos[ib] = b, a
    final = list(pos); red = lv["start"]
    def positions(t):
        k = sum(1 for tm in t_mv if t >= tm) - 1
        if k < 0: return [P0[i] for i in range(n)]
        base = states[k]; u = min(1.0, (t - t_mv[k]) / sd)
        if u >= 1:
            nxt = states[k + 1] if k + 1 < len(states) else final; return [P0[nxt[i]] for i in range(n)]
        out = [P0[base[i]] for i in range(n)]; e = 0.5 - 0.5 * math.cos(math.pi * u)
        for j, (a, b) in enumerate(lv["moves"][k]):
            ia, ib = base.index(a), base.index(b)
            for it, (fr, to, sgn) in ((ia, (P0[a], P0[b], 1)), (ib, (P0[b], P0[a], -1))):
                (xa, ya, sa), (xb, yb, sb) = fr, to; up = sgn * (1 if j == 0 else -1)
                lift = (50 + 0.10 * abs(xb - xa)) if up > 0 else -(18 + 0.03 * abs(xb - xa))
                out[it] = (xa + (xb - xa) * e, ya + (yb - ya) * e - lift * math.sin(math.pi * u), sa + (sb - sa) * e)
        return out
    def draw_items(im, t, tint_amt, fade=1.0):
        Pn = positions(t)
        for i in sorted(range(n), key=lambda i: Pn[i][1]):
            x, y, s = Pn[i]; sz = int(size * s); e = item_img(S["item"], sz, S["tint"], tint_amt if i == red else 0.0)
            if fade < 1: e = e.copy(); e.putalpha(e.getchannel("A").point(lambda v: int(v * fade)))
            ImageDraw.Draw(im).ellipse([x - sz * .34, y + sz * .34, x + sz * .34, y + sz * .48], fill=(40, 30, 20, int(60 * fade)))
            im.alpha_composite(e, (int(x - sz / 2), int(y - sz / 2)))
    def options2(im, reveal):
        x0, y0, x1, y1 = g.field; W = x1 - x0
        lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        if not g.portrait:
            boxes = [(x0 + 60 + k * (W - 120) / 3 + 15, y1 - 170, x0 + 60 + (k + 1) * (W - 120) / 3 - 15, y1 - 50) for k in range(3)]
        else:
            boxes = [(x0 + 60, y0 + 330 + k * 150, x1 - 60, y0 + 450 + k * 150) for k in range(3)]
        for k, b in enumerate(boxes):
            ok = reveal and k == ev["ans"]; col = GREEN if ok else ((235, 225, 245) if reveal else WHITE)
            d.rounded_rectangle(b, radius=30, fill=col, outline=DEEP, width=5)
            cx = b[0] + 60; cy = (b[1] + b[3]) / 2; d.ellipse([cx - 36, cy - 36, cx + 36, cy + 36], fill=YELLOW if not ok else WHITE)
            d.text((cx, cy), "ABC"[k], font=F(44), fill=DEEP, anchor="mm")
            s = ev["opts"][k]; f = 46
            while d.textlength(s, font=F(f)) > (b[2] - b[0]) - 140 and f > 26: f -= 2
            d.text((cx + 56, cy), s, font=F(f), fill=WHITE if ok else DEEP, anchor="lm")
        im.alpha_composite(lay)
    def draw(im, t):
        x0, y0, x1, y1 = g.field
        if t < t_rw:
            p = (t - ev_a) / (ev_b - ev_a)
            draw_bg(im, g, sc, ev, p)
            tint = 1.0 if t < t_show else max(0.0, 1 - (t - t_show) / 0.8)
            if t_r1 <= t: tint = min(1.0, (t - t_r1) / 0.3)
            if t < t_tw: draw_items(im, t, tint)
            if t < t_show:
                Pn = positions(t); x, y, s = Pn[red]; ay = y - size * s * 0.62 - 50 - 16 * abs(math.sin(t * 5))
                d = ImageDraw.Draw(im); d.polygon([(x - 46, ay - 20), (x + 46, ay - 20), (x, ay + 44)], fill=RED, outline=WHITE, width=5)
                d.rectangle([x - 18, ay - 80, x + 18, ay - 20], fill=RED, outline=WHITE, width=5); d.polygon([(x - 42, ay - 17), (x + 42, ay - 17), (x, ay + 39)], fill=RED)
                title(im, g, f"FOLLOW THE {S['cname']} {NAMES[S['item']].upper()}!", YELLOW)
            elif t < t_q: title(im, g, "DON'T LOSE IT!" if t < t_fade + 1.2 else "KEEP YOUR EYES ON IT...", WHITE)
            elif t < t_tw:
                for k in range(n):
                    x, y, s = P0[k]; ok = t >= t_r1 and k == lv["answer"]
                    num_badge(im, x, y - size * s * 0.6, k + 1, GREEN if ok else WHITE, 38 if not g.portrait else 44)
                if t >= t_r1:
                    x, y, s = P0[lv["answer"]]; R = size * s * 0.62; ImageDraw.Draw(im).ellipse([x - R, y - R, x + R, y + R], outline=GREEN, width=10)
                    title(im, g, f"IT'S NUMBER {lv['answer'] + 1}!", YELLOW, 76)
                else:
                    title(im, g, "Which number is it?", YELLOW); ring(im, g, t_r1 - t, t1)
            else:   # twist: dark overlay, question + options
                dim = Image.new("RGBA", (x1 - x0, y1 - y0), (20, 8, 50, 205)); m = Image.new("L", dim.size, 0)
                ImageDraw.Draw(m).rounded_rectangle([0, 0, dim.width - 1, dim.height - 1], radius=34, fill=205); dim.putalpha(m); im.alpha_composite(dim, (x0, y0))
                txt(im, (g.W / 2, y0 + (110 if not g.portrait else 110)), "BUT WAIT... DID YOU NOTICE? 👀".replace(" 👀", ""), 70 if not g.portrait else 60, (254, 90, 110), 7)
                qy = y0 + (230 if not g.portrait else 230); q = ev["q"]; fs = 62 if not g.portrait else 52
                dd = ImageDraw.Draw(im)
                while dd.textlength(q, font=F(fs)) > (x1 - x0) - 80 and fs > 36: fs -= 2
                txt(im, (g.W / 2, qy), q, fs, WHITE, 6)
                if t >= t_a2 - 0.3:
                    options2(im, False); g2 = G(g.portrait); g2.ring = ((x1 - 110, y0 + 110, 70) if not g.portrait else (g.W / 2, y1 - 120, 75)); ring(im, g2, (t_rw - t) if reveal2 else max(0, total - t), t2)
                title(im, g, "Comment A, B or C!" if short else "Look at the background!", YELLOW)
        else:
            if t < t_r2:     # REWIND: the background event replayed fast, items faded
                u = (t - t_rw) / (t_r2 - t_rw); p = ease(u)
                draw_bg(im, g, sc, ev, p, hilite=u > 0.85); draw_items(im, t_mv[-1] * 0 + t_fade + 0.1, 0.0, fade=0.25)
                rw = Image.new("RGBA", (x1 - x0, y1 - y0), (120, 140, 255, 40)); m = Image.new("L", rw.size, 0)
                ImageDraw.Draw(m).rounded_rectangle([0, 0, rw.width - 1, rw.height - 1], radius=34, fill=40); rw.putalpha(m); im.alpha_composite(rw, (x0, y0))
                d = ImageDraw.Draw(im); bx, by = x0 + 40, y0 + 30
                d.rounded_rectangle([bx, by, bx + 300, by + 80], radius=20, fill=(20, 20, 20, 200))
                d.polygon([(bx + 60, by + 40), (bx + 90, by + 18), (bx + 90, by + 62)], fill=WHITE); d.polygon([(bx + 30, by + 40), (bx + 60, by + 18), (bx + 60, by + 62)], fill=WHITE)
                d.text((bx + 110, by + 40), "REWIND", font=F(42), fill=WHITE, anchor="lm")
                title(im, g, "Here is what you missed...", WHITE)
            else:
                draw_bg(im, g, sc, ev, 1.0, hilite=True)
                options2(im, True)
                title(im, g, f"{'ABC'[ev['ans']]}) {ev['opts'][ev['ans']]}!", YELLOW, 66)
        if hook and t < 2.4: hook_banner(im, g, hook, t, 2.4)
    def key(t):
        if hook and t < 2.4: return None
        if t < t_show: return ("a", int(t * 15))
        if t < t_q: return None
        if t < t_tw: return ("q", int((t - t_q) * 10)) if t < t_r1 else ("r", min(4, int((t - t_r1) / .1)))
        if t < t_rw: return ("w", int((t - t_tw) * 10))
        if t < t_r2: return None
        return "z"
    return Seg(total, draw, key, snd, chip)

def with_prog(seg, cur, N):
    d0 = seg.draw
    def draw(im, t): d0(im, t); progress(im, G(False), cur, N)
    seg.draw = draw; return seg

SCN = {"farm": "THE FARM", "beach": "THE BEACH", "city": "THE CITY", "sea": "UNDER THE SEA", "kitchen": "THE KITCHEN", "space": "SPACE"}
def make_long(outdir, prefix, seed):
    g = G(False); lvs = build_levels(seed); N = len(lvs); segs = []
    segs.append(card(g, [("DON'T GET DISTRACTED!", 110, YELLOW), ("Follow the colored one...", 66, WHITE), ("but watch EVERYTHING 👀".replace(" 👀", ""), 60, SOFT)],
                     "Follow the colored one, and don't lose it. But be careful: every level has a second question! Watch everything!", 3, 0.3))
    for i, lv in enumerate(lvs):
        name, col = TIERS[min(5, lv["round"] + (1 if i % 6 >= 3 else 0) + lv["round"])]; chip = f"LEVEL {i + 1} / {N} • {SCN[lv['scene']]}"
        if i == 0:
            segs.append(card(g, [("LEVEL 1", 120, YELLOW), ("THE FARM", 80, WHITE)], "Level one. The farm!", 1.4, 0.1, chip))
        else:
            segs.append(card(g, [(f"LEVEL {i + 1}", 120, YELLOW), (SCN[lv["scene"]], 80, col)], f"Level {i + 1}. {SCN[lv['scene']].lower()}!", 1.3, 0.1, chip))
        segs.append(with_prog(level_seg(g, lv, chip, intro=("Last level! Follow the green rocket, and watch everything!" if i == N - 1 else None)), i, N))
        if i + 1 in (6, 14):
            segs.append(card(g, [("Be honest...", 96, YELLOW), ("Did you see the wolf? 🐺".replace(" 🐺", ""), 76, WHITE), ("Type YES or NO below!", 58, SOFT)],
                             "Be honest. Did you see the wolf the first time? Type yes or no in the comments!", 2.6, 0.2, chip))
        if i + 1 in (10, 19):
            segs.append(card(g, [("Still with us?", 86, WHITE), ("SMASH LIKE", 110, YELLOW), ("and subscribe to QuizNado07", 52, SOFT)],
                             "Still with us? Smash like, and subscribe to QuizNado07!", 3, 0.4, chip))
        if i + 1 == 12:
            segs.append(card(g, [("The last levels...", 92, YELLOW), ("the sky can change too!", 64, WHITE), ("Stay until the end!", 70, WHITE)],
                             "In the last levels, even the sky can change! Stay until the end!", 2.2, 0.2, chip))
    segs.append(card(g, [("What's your score?", 96, YELLOW), (f"___ / {N * 2}", 124, WHITE), ("2 questions per level • comment it!", 56, SOFT)],
                     f"Two questions per level. What's your score out of {N * 2}? Write it in the comments!", 3, 0.8))
    segs.append(end_screen_seg(g))
    total = render(segs, g, f"{outdir}/{prefix}.mp4")
    json.dump(lvs, open(f"{outdir}/{prefix}_answers.json", "w"), ensure_ascii=False)
    print("long", round(total, 1), "s", flush=True)

def make_teaser(out, seed, long_thumb):
    g = G(True); g.footer = ""; rnd = random.Random(seed + 7)
    lv = make_track(5, 8, 0.6, 1, rnd); lv.update(scene="farm", ev=make_event("farm", "take", rnd), t1=4, t2=6, round=2)
    segs = [level_seg(g, lv, "DON'T GET DISTRACTED", intro="Follow the red sheep! Don't lose it!", reveal2=False, hook="DON'T BLINK!", short=True)]
    th = Image.open(long_thumb).convert("RGBA"); snd = []
    d = say(snd, 0.1, "Comment A, B or C! The answer, and twenty four levels, are in the full video on QuizNado07!") + 0.4
    def draw(im, t):
        im.alpha_composite(base_img(g, "farm"), (g.field[0], g.field[1])); im.alpha_composite(Image.new("RGBA", im.size, (20, 8, 50, 200)))
        txt(im, (g.W / 2, 560), "FULL VIDEO OUT NOW!", 76, YELLOW, 8); txt(im, (g.W / 2, 660), "Answer + 24 levels inside", 58, WHITE, 6)
        tw = 940; t2 = th.resize((tw, int(tw * th.height / th.width)), Image.LANCZOS)
        shadowed(im, (70, 740, 70 + tw, 740 + t2.height), 24, WHITE, blur=16, off=10, alpha=110)
        m = Image.new("L", t2.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, t2.width - 1, t2.height - 1], radius=24, fill=255); im.paste(t2, (70, 740), m)
        dd = ImageDraw.Draw(im); cx, cy = 70 + tw - 70, 740 + t2.height - 55
        dd.ellipse([cx - 48, cy - 48, cx + 48, cy + 48], fill=RED); dd.polygon([(cx - 15, cy - 24), (cx - 15, cy + 24), (cx + 26, cy)], fill=WHITE)
        y = 740 + t2.height + 75; p = 1 + 0.03 * math.sin(t * 6)
        dd.rounded_rectangle([g.W / 2 - 400 * p, y + 10, g.W / 2 + 400 * p, y + 115], radius=52, fill=RED, outline=WHITE, width=5)
        dd.text((g.W / 2, y + 62), "SUBSCRIBE & LIKE", font=F(58), fill=WHITE, anchor="mm")
    segs.append(Seg(max(4.0, d), draw, lambda t: ("e", int(t * 10) % 11), snd, "QuizNado07"))
    total = render(segs, g, out)
    ev = lv["ev"]; print("teaser", round(total, 1), "s; Q1 number", lv["answer"] + 1, "Q2", "ABC"[ev["ans"]], ev["opts"][ev["ans"]], flush=True)

def thumbnail(path):
    g = G(False); g.field = (0, 0, 1920, 1080)
    im = Image.new("RGBA", (1920, 1080)); ev = dict(kind="take", k=3)
    draw_bg(im, g, "farm", dict(kind="none"), 0.0)
    S = [(1100, 800), (1400, 800), (1700, 800)]
    for k, (x, y) in enumerate(S): im.alpha_composite(item_img("🐑", 280, (235, 45, 55), 1.0 if k == 1 else 0.0), (x - 140, y - 140))
    d = ImageDraw.Draw(im); x, ay = 1400, 610
    d.polygon([(x - 70, ay - 40), (x + 70, ay - 40), (x, ay + 60)], fill=RED, outline=WHITE, width=8); d.rectangle([x - 28, ay - 140, x + 28, ay - 40], fill=RED, outline=WHITE, width=8)
    d.polygon([(x - 64, ay - 35), (x + 64, ay - 35), (x, ay + 52)], fill=RED)
    wx, wy = 1560, 330; im.alpha_composite(emoji("🐺", 190), (wx - 95, wy - 95)); im.alpha_composite(emoji("🐑", 110), (wx - 40, wy - 170))
    d = ImageDraw.Draw(im); d.ellipse([wx - 170, wy - 210, wx + 170, wy + 130], outline=(254, 44, 85), width=12)
    txt(im, (wx + 230, wy - 150), "?!", 120, (254, 44, 85), 10)
    shade = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0)); ImageDraw.Draw(shade).rectangle([0, 0, 880, 1080], fill=(25, 10, 60, 185))
    im.alpha_composite(shade.filter(ImageFilter.GaussianBlur(40))); im.alpha_composite(user_logo(120), (30, 25))
    txt(im, (450, 260), "DON'T GET", 140, WHITE, 12); txt(im, (450, 430), "DISTRACTED!", 130, YELLOW, 12)
    d = ImageDraw.Draw(im); s = "YOU WILL MISS IT"; f = F(70); w = d.textlength(s, font=f) + 80
    d.rounded_rectangle([450 - w / 2, 590, 450 + w / 2, 710], radius=44, fill=(254, 44, 85)); d.text((450, 650), s, font=f, fill=WHITE, anchor="mm")
    im.alpha_composite(emoji("👀", 130), (385, 760))
    im.convert("RGB").resize((1280, 720), Image.LANCZOS).save(path, quality=93)

if __name__ == "__main__":
    a = sys.argv
    if a[1] == "long": make_long(a[2], a[3], int(a[4]))
    elif a[1] == "teaser": make_teaser(a[2], int(a[3]), a[4])
    elif a[1] == "thumb": thumbnail(a[2])
    elif a[1] == "frames":
        from weights import background
        lvs = build_levels(int(a[3])); out = []
        for i in (0, 7, 15, 23):
            g = G(False); s = level_seg(g, lvs[i], f"LEVEL {i + 1}")
            for frac, nm in ((0.08, "show"), (0.3, "mid"), (0.62, "twist"), (0.99, "rev")):
                im = background(g, s.chip); s.draw(im, s.dur * frac); im.convert("RGB").resize((640, 360)).save(f"{a[2]}/d_{i}_{nm}.png")
        thumbnail(f"{a[2]}/thumb.jpg")
        print([(l["scene"], l["ev"]["kind"]) for l in lvs])
