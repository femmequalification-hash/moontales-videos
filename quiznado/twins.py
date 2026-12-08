"""QuizNado07 'Find the Twins' — numbered cards with emojis in different orders; only TWO cards are exactly the same.
python3 twins.py long   OUT_DIR PREFIX SEED   -> 24 levels, 10+ min, thumbnail, answers
python3 twins.py teaser OUT.mp4 SEED THUMB    -> Short (same time as the long video)
python3 twins.py frames OUT_DIR SEED
"""
import sys, os, math, random, json, itertools
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render import F, user_logo, tick, ding, whoosh, ease, shadowed, YELLOW, WHITE, DEEP
from weights import Seg, say, render, txt, bar, card, end_screen_seg, TIERS, RED, SOFT
from findnum import G, badge_next, hook_banner
from oddemoji import emo, progress

PINK = (254, 44, 85); CARD = (255, 255, 255); PAPER = (252, 240, 246)
POOL = ["🍎", "🐶", "⚽", "⭐", "🚗", "🍌", "🐱", "🎈", "🍩", "🦋", "🐸", "🍓", "🌻", "🐟", "🍕", "🚀"]
# (cards, cols, k emojis per card, pool size, mode, think, tier)
#   mode 'rep': k from pool with repeats  'norep': k distinct from pool  'perm': all k = same set, only the order changes
PLAN = ([(6, 3, 2, 3, "rep", 9, 0)] * 4 + [(6, 3, 2, 3, "rep", 5, 1)] * 3 +
        [(8, 4, 3, 4, "norep", 13, 1)] * 4 + [(10, 5, 3, 3, "rep", 18, 2)] * 4 +
        [(12, 4, 4, 4, "perm", 23, 3)] * 4 + [(15, 5, 4, 4, "perm", 28, 4)] * 3 + [(20, 5, 4, 4, "perm", 34, 5)] * 2)
SPEED = (4, 5, 6)

def arrangements(sym, k, mode):
    if mode == "rep": return list(itertools.product(sym, repeat=k))
    if mode == "norep": return list(itertools.permutations(sym, k))
    return list(itertools.permutations(sym[:k]))

def make_level(spec, rnd, last):
    n, cols, k, p, mode, th, tier = spec
    while True:
        sym = rnd.sample(POOL, p)
        if not set(sym) & set(last): break
    arr = arrangements(sym, k, mode); picks = rnd.sample(arr, n - 1); twin = rnd.choice(picks)
    cards = picks + [twin]; rnd.shuffle(cards)
    idx = [i for i, c in enumerate(cards) if c == twin]
    assert len(idx) == 2 and len(set(cards)) == n - 1
    return {"cards": [list(c) for c in cards], "cols": cols, "k": k, "twins": [idx[0] + 1, idx[1] + 1], "sym": sym}

def build_levels(seed):
    rnd = random.Random(seed); out = []; last = []
    for spec in PLAN:
        lv = make_level(spec, rnd, last); last = lv["sym"]; out.append(lv)
    return out

_gc = {}
def grid_img(box, lv, reveal=0.0):
    key = (box, id(lv), round(min(1, reveal), 1))
    if key in _gc: return _gc[key]
    x0, y0, x1, y1 = box; W, H = x1 - x0, y1 - y0; n = len(lv["cards"]); cols = lv["cols"]; rows = math.ceil(n / cols); k = lv["k"]
    im = Image.new("RGBA", (W + 40, H + 40), (0, 0, 0, 0)); shadowed(im, (0, 0, W, H), 30, PAPER, blur=14, off=8, alpha=90)
    pad, gap = 22, 16; cw = (W - 2 * pad - gap * (cols - 1)) / cols; ch = (H - 2 * pad - gap * (rows - 1)) / rows
    rv = min(1.0, reveal); d = ImageDraw.Draw(im)
    for i, c in enumerate(lv["cards"]):
        r, q = divmod(i, cols); cx0 = pad + q * (cw + gap); cy0 = pad + r * (ch + gap); tw = (i + 1) in lv["twins"]
        lay = Image.new("RGBA", (int(cw) + 2, int(ch) + 2), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
        ld.rounded_rectangle([0, 0, cw, ch], radius=int(min(cw, ch) * 0.12), fill=CARD, outline=(220, 205, 235), width=3)
        if k == 4:                                   # 2x2 layout
            es = int(min(cw, ch) * 0.36)
            for j, e in enumerate(c):
                gx, gy = j % 2, j // 2
                lay.alpha_composite(emo(e, es), (int(cw / 2 + (gx - 1) * es * 1.08 + es * 0.04), int(ch / 2 + 6 + (gy - 1) * es * 1.04)))
        elif ch > cw * 1.15:                          # tall card: stack vertically (bigger emojis)
            es = int(min(cw * 0.62, (ch - 20) / (k + 0.35)))
            for j, e in enumerate(c):
                lay.alpha_composite(emo(e, es), (int(cw / 2 - es / 2 + 6), int(ch / 2 + (j - k / 2) * es * 1.05 + 10)))
        else:
            es = int(min(cw / (k + 0.5), ch * 0.6))
            for j, e in enumerate(c):
                lay.alpha_composite(emo(e, es), (int(cw / 2 + (j - k / 2) * es * 1.05 + es * 0.025), int(ch / 2 - es / 2 + 6)))
        b = max(16, int(min(cw, ch) * 0.13))
        ld.ellipse([6, 6, 6 + 2 * b, 6 + 2 * b], fill=DEEP); ld.text((6 + b, 6 + b), str(i + 1), font=F(int(b * 1.15)), fill=WHITE, anchor="mm")
        if rv > 0 and not tw: lay.putalpha(lay.getchannel("A").point(lambda v: int(v * (1 - 0.7 * rv))))
        im.alpha_composite(lay, (int(cx0), int(cy0)))
        if rv > 0 and tw:
            d.rounded_rectangle([cx0 - 8, cy0 - 8, cx0 + cw + 8, cy0 + ch + 8], radius=int(min(cw, ch) * 0.14),
                                outline=PINK + (int(255 * rv),), width=max(7, int(min(cw, ch) * 0.05)))
    _gc[key] = im; return im

def label(im, g):
    s = "FIND THE TWINS!"; size = 92 if not g.portrait else 82; d = ImageDraw.Draw(im)
    w = d.textlength(s, font=F(size)) + 70; cx, cy = g.find_xy
    shadowed(im, (cx - w / 2, cy - size * 0.75, cx + w / 2, cy + size * 0.75), 40, WHITE, blur=12, off=6, alpha=80)
    ImageDraw.Draw(im).text((cx, cy), s, font=F(size), fill=DEEP, anchor="mm")
    txt(im, g.hint_xy, "Only 2 cards are exactly the same", 42 if not g.portrait else 40, SOFT, 5)

def level_seg(g, lv, chip, *, think, intro=None, reveal=True, hold=3.0, instant=False, prog=None, badge=None,
              hook=None, hook_dur=2.4, min_intro=1.6, q_text="Which two?"):
    snd = []; a, b = lv["twins"]
    vd = say(snd, 0.2, intro or "Find the twins!")
    if not instant: snd.insert(0, (0.25, whoosh() * 0.6))
    t_think = 0.0 if instant else max(min_intro, vd + 0.4)
    if instant: think = max(think, int(math.ceil(vd + 0.5)))
    for s in range(think): snd.append((t_think + s, tick() * (1.5 if s >= think - 3 else 1)))
    t_rev = t_think + think
    if reveal:
        snd.append((t_rev, ding())); rv = say(snd, t_rev + 0.3, f"Cards {a} and {b}!"); total = t_rev + max(hold, rv + 0.8)
    else:
        total = t_rev; t_rev = 1e9
    def draw(im, t):
        pop = 1.0 if instant else ease(min(1, t / 0.3))
        gi = grid_img(g.box, lv, (t - t_rev) / 0.3 if t >= t_rev else 0.0)
        if pop < 1: gi = gi.copy(); gi.putalpha(gi.getchannel("A").point(lambda v: int(v * pop)))
        im.alpha_composite(gi, (g.box[0], g.box[1]))
        label(im, g)
        if prog: progress(im, g, *prog)
        if badge: badge_next(im, g, badge)
        if t >= t_rev:
            txt(im, g.q_xy, f"Cards {a} & {b}!", 72, YELLOW, 7)
        elif t >= t_think:
            txt(im, g.q_xy, q_text, 60, YELLOW, 6)
            left = max(0.0, (t_rev if reveal else total) - t); bar(im, g, min(1, left / think), max(1, math.ceil(left)))
        if hook: hook_banner(im, g, hook, t, hook_dur)
    def key(t):
        if t < 0.35 and not instant: return None
        if hook and t < hook_dur: return None
        if t >= t_rev: return ("r", min(4, int((t - t_rev) / 0.1)))
        if t < t_think: return "a"
        return ("c", int((t - t_think) * 10))
    return Seg(total, draw, key, snd, chip)

# ---------------- long video ----------------
def make_long(outdir, prefix, seed):
    g = G(False); lvs = build_levels(seed); N = len(lvs); segs = []; last = lvs[-1]
    segs.append(level_seg(g, last, f"LEVEL {N} / {N} • IMPOSSIBLE", think=1, reveal=False, instant=True,
                          hook="ONLY 2 ARE THE SAME", hook_dur=2.6,
                          intro=f"Twenty cards. Only two are exactly the same. Can you find them? The answer is at the very end!"))
    for i, (lv, spec) in enumerate(zip(lvs, PLAN)):
        n, cols, k, p, mode, th, tier = spec; name, col = TIERS[tier]
        chip = f"LEVEL {i + 1} / {N} • " + ("SPEED ROUND" if i in SPEED else name)
        if i == 0:
            segs.append(card(g, [("Let's start easy!", 90, WHITE), ("Find the 2 identical cards", 62, SOFT)],
                             "Let's start easy! Find the two cards that are exactly the same.", 2.0, 0.1, chip))
        elif i == SPEED[0]:
            segs.append(card(g, [("SPEED ROUND!", 120, YELLOW), ("3 levels • 5 seconds each", 70, WHITE)],
                             "Speed round! Three levels, only five seconds each. Go!", 2.0, 0.1, chip))
        elif i not in SPEED:
            prev = PLAN[i - 1]; newm = prev[4] != mode and mode == "perm"
            lab = "SAME EMOJIS, NEW ORDER!" if newm else (f"{n} CARDS NOW" if prev[0] != n else name)
            segs.append(card(g, [(f"LEVEL {i + 1}", 120, YELLOW), (lab, 70 if newm else 80, col)],
                             f"Level {i + 1}." + (" Careful! Same emojis, only the order changes!" if newm else (" More cards!" if prev[0] != n else "")),
                             1.4 if not newm else 2.4, 0.1, chip))
        segs.append(level_seg(g, lv, chip, think=th, hold=2.4 if (tier == 0 or i in SPEED) else 3.0, prog=(i, N),
                              intro=("Here is the one from the start! Find the twins!" if i == N - 1 else
                                     ("Five seconds! Go!" if i in SPEED else None))))
        if i + 1 in (4, 15):
            segs.append(card(g, [("Still perfect?", 104, YELLOW), ("Type YES in the comments!", 64, WHITE)],
                             "Still perfect? Type yes in the comments!", 2.2, 0.2, chip))
        if i + 1 in (9, 18):
            segs.append(card(g, [(f"LEVEL {N} is coming...", 92, YELLOW), ("the one from the start!", 64, WHITE), ("Stay until the end!", 70, WHITE)],
                             f"Level {N} is coming. The one from the start! Stay until the end to see the answer!", 2.2, 0.2, chip))
        if i + 1 in (7, 15, 21):
            segs.append(card(g, [("Found them?", 86, WHITE), ("SMASH LIKE", 110, YELLOW), ("and subscribe to QuizNado07", 52, SOFT)],
                             "Found them? Smash like, and subscribe to QuizNado07!", 3, 0.4, chip))
    segs.append(card(g, [("What's your score?", 96, YELLOW), (f"___ / {N}", 124, WHITE), ("Comment it below!", 60, SOFT)],
                     f"How many did you find out of {N}? Write your score in the comments!", 3, 0.8))
    segs.append(end_screen_seg(g))
    total = render(segs, g, f"{outdir}/{prefix}.mp4")
    json.dump([{"twins": l["twins"], "cards": l["cards"]} for l in lvs], open(f"{outdir}/{prefix}_answers.json", "w"), ensure_ascii=False)
    print("long", round(total, 1), "s", flush=True)

# ---------------- Short ----------------
def make_teaser(out, seed, long_thumb):
    g = G(True); g.footer = ""; lvs = build_levels(seed); hi = 15; hard = lvs[hi]; chip = f"LEVEL {hi + 1} • HARD"
    segs = [level_seg(g, hard, chip, think=1, reveal=False, instant=True, hook="ONLY 2 ARE THE SAME", hook_dur=2.6,
                      intro="Only two cards are exactly the same! Two quick ones first!"),
            level_seg(g, lvs[1], "WARM-UP 1/2", think=5, hold=1.8, badge=f"NEXT: LEVEL {hi + 1}"),
            level_seg(g, lvs[8], "WARM-UP 2/2", think=7, hold=1.8, badge=f"NEXT: LEVEL {hi + 1}"),
            level_seg(g, hard, chip, think=10, reveal=False, q_text="No answer here...", intro=f"Now level {hi + 1}! Find the twins!")]
    th = Image.open(long_thumb).convert("RGBA"); snd = []
    d = say(snd, 0.1, "Comment the two numbers! The answer is in the full video, out now on QuizNado07!") + 0.4
    def draw(im, t):
        im.alpha_composite(grid_img(g.box, hard), (g.box[0], g.box[1]))
        im.alpha_composite(Image.new("RGBA", im.size, (20, 8, 50, 200)))
        txt(im, (g.W / 2, 560), "Comment the 2 numbers!", 72, YELLOW, 8)
        txt(im, (g.W / 2, 660), "Answer in the full video", 58, WHITE, 6)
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
    print("teaser", round(total, 1), "s; level", hi + 1, "twins", hard["twins"], flush=True)

# ---------------- thumbnail (twins present, never marked) ----------------
def thumbnail(path, seed):
    import numpy as np
    y, x = np.mgrid[0:1080, 0:1920]; t = ((y / 1080 + x / 1920) / 2)[..., None]
    im = Image.fromarray((np.array((255, 196, 0)) * (1 - t) + np.array((255, 84, 64)) * t).astype(np.uint8), "RGB").convert("RGBA")
    im.alpha_composite(user_logo(120), (30, 25))
    rnd = random.Random(seed + 5); lv = make_level((9, 3, 3, 3, "norep", 0, 0) if False else (6, 3, 3, 3, "norep", 0, 0), rnd, [])
    box = (980, 170, 1860, 1010); im.alpha_composite(grid_img(box, lv), box[:2])
    d = ImageDraw.Draw(im); s = "FIND THE"; f = F(120); w = d.textlength(s, font=f) + 90
    d.rounded_rectangle([490 - w / 2, 230, 490 + w / 2, 400], radius=50, fill=WHITE); d.text((490, 315), s, font=f, fill=DEEP, anchor="mm")
    txt(im, (490, 545), "TWINS!", 190, WHITE, 15)
    txt(im, (490, 750), "Only 2 are the same", 78, (60, 20, 120), 0)
    d = ImageDraw.Draw(im); d.text((490, 750), "Only 2 are the same", font=F(78), fill=WHITE, anchor="mm", stroke_width=9, stroke_fill=(60, 20, 120))
    st = Image.new("RGBA", (560, 130), (0, 0, 0, 0)); sd = ImageDraw.Draw(st)
    sd.rounded_rectangle([0, 0, 559, 129], radius=24, fill=(220, 38, 38), outline=WHITE, width=8)
    sd.text((280, 65), "IMPOSSIBLE", font=F(84), fill=WHITE, anchor="mm")
    st = st.rotate(-8, expand=True, resample=Image.BICUBIC); im.alpha_composite(st, (1420 - st.width // 2, 75 - st.height // 2))
    im.convert("RGB").resize((1280, 720), Image.LANCZOS).save(path, quality=93)

if __name__ == "__main__":
    a = sys.argv
    if a[1] == "long": make_long(a[2], a[3], int(a[4]))
    elif a[1] == "teaser": make_teaser(a[2], int(a[3]), a[4])
    elif a[1] == "thumb": thumbnail(a[2], int(a[3]))
    elif a[1] == "frames":
        from weights import background
        lvs = build_levels(int(a[3])); print([l["twins"] for l in lvs])
        for i, portrait in ((0, False), (10, False), (23, False), (15, True)):
            g = G(portrait); s = level_seg(g, lvs[i], f"LEVEL {i + 1}", think=PLAN[i][5], prog=None if portrait else (i, 24))
            for tt, nm in ((3.0, "ask"), (s.dur - 0.3, "rev")):
                im = background(g, s.chip); s.draw(im, tt)
                im.convert("RGB").resize((g.W // 2, g.H // 2)).save(f"{a[2]}/t_{i}_{'p' if portrait else 'l'}_{nm}.png")
        thumbnail(f"{a[2]}/thumb.jpg", int(a[3]))
