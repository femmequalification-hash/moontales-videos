"""QuizNado07 'Find the right shadow' — one coloured emoji, several black shadows, only ONE matches exactly.
Wrong shadows are another emoji (easy), mirrored, turned, squashed, or have a tiny bite / bump (hard).
python3 shadow.py long   OUT_DIR PREFIX SEED   -> 30 levels (3 -> 8 shadows), 10+ min, thumbnail, answers
python3 shadow.py teaser OUT.mp4 SEED THUMB    -> Short posted at the same time: level 30 first, 2 warm-ups, level 30 again NO answer
python3 shadow.py frames OUT_DIR SEED          -> preview stills
"""
import sys, os, math, random, json
import numpy as np
from PIL import Image, ImageDraw, ImageOps, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render import F, user_logo, tick, ding, whoosh, ease, shadowed, YELLOW, WHITE, DEEP
from weights import Seg, say, render, txt, bar, card, end_screen_seg, EMO, TIERS, RED, SOFT
from findnum import G, badge_next, hook_banner
from flipemoji import progress, PAPER

INK = (34, 20, 66); GREEN = (34, 197, 94); LET = "ABCDEFGH"
POOL = ["🦌", "🎅", "⛄", "🦒", "🐘", "🐓", "🦜", "🐟", "🚗", "🐌", "🦕", "🦖", "🐕", "🐈", "🐇", "🦘", "🐎", "🚀",
        "🎸", "🐢", "🐧", "🦩", "🦢", "🐊", "🦓", "🐿️", "🦔", "🐄", "🐪", "🦏", "🛵", "🚲", "🦉", "🐬"]
# (shadows, distractor kinds, think s, tier)
PLAN = ([(3, ["other"], 7, 0)] * 5 + [(4, ["other", "mirror"], 9, 1)] + [(4, ["other", "mirror"], 5, 1)] * 3 +
        [(4, ["other", "mirror"], 9, 1)] + [(4, ["mirror", "rot25", "squash80", "other"], 12, 2)] * 6 +
        [(6, ["mirror", "rot15", "squash85", "bite", "bump"], 15, 3)] * 6 +
        [(6, ["mirror", "rot10", "squash88", "bite", "bump", "mbite"], 18, 4)] * 5 +
        [(8, ["mirror", "rot8", "squash90", "bite", "bump", "mbite", "rot-8"], 24, 5)] * 3)
SPEED = (6, 7, 8)
C = 150  # canvas for one figure (emoji fills most of it)

_base = {}
def base(ch):
    if ch not in _base:
        im = Image.new("RGBA", (C, C), (0, 0, 0, 0)); ImageDraw.Draw(im).text((C / 2, C / 2), ch, font=EMO, embedded_color=True, anchor="mm")
        _base[ch] = im
    return _base[ch]

def edge_point(a, rnd):
    """an opaque pixel on the outline, far-ish from the centre (so a bite/bump is visible but small)"""
    m = a > 100; e = m & ~np.roll(m, 3, 0) | m & ~np.roll(m, -3, 0) | m & ~np.roll(m, 3, 1) | m & ~np.roll(m, -3, 1)
    ys, xs = np.nonzero(e); cy, cx = np.nonzero(m); my, mx = cy.mean(), cx.mean()
    d = np.hypot(ys - my, xs - mx); keep = d > np.percentile(d, 55); i = rnd.choice(list(np.nonzero(keep)[0]))
    return xs[i], ys[i], mx, my

def figure(ch, kind, rnd_seed=0):
    """RGBA colour figure after the transform (the shadow is its alpha)"""
    im = base(ch).copy(); rnd = random.Random(rnd_seed)
    if kind in ("mirror", "mbite"): im = ImageOps.mirror(im)
    if kind.startswith("rot"): im = im.rotate(-int(kind[3:]), resample=Image.BICUBIC, center=(C / 2, C / 2))
    if kind.startswith("squash"):
        s = int(kind[6:]) / 100; vertical = rnd.random() < 0.5
        w, h = (C, int(C * s)) if vertical else (int(C * s), C)
        sm = im.resize((w, h), Image.LANCZOS); im = Image.new("RGBA", (C, C), (0, 0, 0, 0)); im.alpha_composite(sm, ((C - w) // 2, (C - h) // 2))
    if kind in ("bite", "bump", "mbite"):
        a = np.array(im.getchannel("A")); x, y, mx, my = edge_point(a, rnd); r = 13
        msk = Image.new("L", (C, C), 0); dm = ImageDraw.Draw(msk)
        if kind == "bump":
            ux, uy = (x - mx), (y - my); n = math.hypot(ux, uy) or 1; x, y = x + ux / n * r * 0.7, y + uy / n * r * 0.7
            dm.ellipse([x - r, y - r, x + r, y + r], fill=255)
            blob = Image.new("RGBA", (C, C), (90, 60, 40, 255)); im.paste(blob, (0, 0), Image.fromarray(np.where(np.array(msk) > 0, 255, 0).astype(np.uint8)))
            im.alpha_composite(base(ch) if kind != "mbite" else im)
        else:
            dm.ellipse([x - r, y - r, x + r, y + r], fill=255); al = np.array(im.getchannel("A")); al[np.array(msk) > 0] = 0; im.putalpha(Image.fromarray(al))
    return im

def mask(im): return np.array(im.getchannel("A")) > 100

def diff(a, b): return (a ^ b).sum() / max(1, a.sum())

def make_level(k, kinds, rnd, used, tier):
    for _ in range(200):
        ch = rnd.choice([p for p in POOL if p not in used] or POOL)
        ref = mask(base(ch)); opts = []; tries = 0
        while len(opts) < k - 1 and tries < 60:
            tries += 1; kind = rnd.choice(kinds); sd = rnd.randrange(10 ** 6)
            if kind == "other":
                o = rnd.choice([p for p in POOL if p != ch]); m = mask(base(o)); spec = ["other", o, 0]
            else:
                m = mask(figure(ch, kind, sd)); spec = [kind, ch, sd]
            lo = 0.05 if tier >= 3 else 0.10
            if diff(ref, m) < lo or any(diff(m, q[1]) < 0.04 for q in opts) or spec in [q[0] for q in opts]: continue
            opts.append((spec, m))
        if len(opts) == k - 1: break
    used.append(ch); ans = rnd.randrange(k)
    while len(ANS) >= 1 and ans == ANS[-1]: ans = rnd.randrange(k)   # never the same letter twice in a row
    ANS.append(ans)
    specs = [s for s, _ in opts]; specs.insert(ans, ["ok", ch, 0])
    return {"emoji": ch, "k": k, "opts": specs, "ans": ans}

ANS = []
def build_levels(seed):
    ANS.clear(); rnd = random.Random(seed); used = []
    return [make_level(k, kinds, rnd, used, tier) for (k, kinds, th, tier) in PLAN]

def letter(lv): return LET[lv["ans"]]

_fc = {}
def fig_img(spec, size):
    key = (tuple(spec), size)
    if key not in _fc:
        kind, ch, sd = spec
        im = base(ch) if kind in ("ok", "other") else figure(ch, kind, sd)
        sil = Image.new("RGBA", (C, C), INK + (255,)); sil.putalpha(Image.fromarray((mask(im) * 255).astype(np.uint8)))
        col = base(ch) if kind == "ok" else im
        _fc[key] = (sil.resize((size, size), Image.LANCZOS), col.resize((size, size), Image.LANCZOS))
    return _fc[key]

def layout(k):
    return {3: (3, 1), 4: (2, 2), 6: (3, 2), 8: (4, 2)}[k]

_gc = {}
def panel(g, lv, reveal):
    """paper card: colour emoji on top, shadows A.. below; reveal 0..1 colours the right shadow and dims the others"""
    rv = round(min(1.0, max(0.0, reveal)), 1); key = (g.box, json.dumps(lv["opts"]), lv["ans"], rv)
    if key in _gc: return _gc[key]
    x0, y0, x1, y1 = g.box; W, H = x1 - x0, y1 - y0
    im = Image.new("RGBA", (W + 40, H + 40), (0, 0, 0, 0)); shadowed(im, (0, 0, W, H), 30, PAPER, blur=14, off=8, alpha=90)
    d = ImageDraw.Draw(im)
    # spotlight disc behind the target
    top = 330; d.ellipse([W / 2 - 165, 28, W / 2 + 165, top - 12], fill=(255, 226, 120))
    col = base(lv["emoji"]).resize((300, 300), Image.LANCZOS); im.alpha_composite(col, (int(W / 2 - 150), 14))
    d.line([(60, top + 12), (W - 60, top + 12)], fill=(220, 200, 230), width=4)
    cols, rows = layout(lv["k"]); ax0, ay0, ax1, ay1 = 30, top + 30, W - 30, H - 24
    cs = min((ax1 - ax0) / cols, (ay1 - ay0) / rows); gx = ax0 + ((ax1 - ax0) - cs * cols) / 2; gy = ay0 + ((ay1 - ay0) - cs * rows) / 2
    fs = int(cs * 0.80)
    for i, spec in enumerate(lv["opts"]):
        cx, cy = gx + (i % cols + .5) * cs, gy + (i // cols + .5) * cs; ok = i == lv["ans"]
        bx = [cx - cs * 0.46, cy - cs * 0.46, cx + cs * 0.46, cy + cs * 0.46]
        if rv > 0 and ok:
            d.rounded_rectangle(bx, radius=int(cs * 0.12), fill=(220, 252, 231), outline=GREEN, width=max(6, int(cs * 0.04)))
        else:
            d.rounded_rectangle(bx, radius=int(cs * 0.12), fill=(255, 255, 255), outline=(230, 215, 238), width=3)
        sil, colr = fig_img(spec, fs); pos = (int(cx - fs / 2), int(cy - fs / 2 + cs * 0.04))
        if rv > 0 and ok:
            s2 = sil.copy(); s2.putalpha(s2.getchannel("A").point(lambda v: int(v * (1 - rv)))); im.alpha_composite(s2, pos)
            c2 = colr.copy(); c2.putalpha(c2.getchannel("A").point(lambda v: int(v * rv))); im.alpha_composite(c2, pos)
        elif rv > 0:
            s2 = sil.copy(); s2.putalpha(s2.getchannel("A").point(lambda v: int(v * (1 - 0.75 * rv)))); im.alpha_composite(s2, pos)
        else:
            im.alpha_composite(sil, pos)
        r = max(22, int(cs * 0.11)); lx, ly = bx[0] + r * 0.9, bx[1] + r * 0.9
        d.ellipse([lx - r, ly - r, lx + r, ly + r], fill=GREEN if (rv > 0 and ok) else YELLOW)
        d.text((lx, ly), LET[i], font=F(int(r * 1.25)), fill=DEEP, anchor="mm")
    _gc[key] = im; return im

def find_label(im, g, lv):
    s = "FIND THE RIGHT SHADOW!"; size = 92 if not g.portrait else 80
    d = ImageDraw.Draw(im)
    while d.textlength(s, font=F(size)) > (700 if not g.portrait else 900): size -= 2
    w = d.textlength(s, font=F(size)) + 70; cx, cy = g.find_xy
    shadowed(im, (cx - w / 2, cy - size * 0.75, cx + w / 2, cy + size * 0.75), 40, WHITE, blur=12, off=6, alpha=80)
    ImageDraw.Draw(im).text((cx, cy), s, font=F(size), fill=DEEP, anchor="mm")
    txt(im, g.hint_xy, f"{lv['k']} shadows • only 1 is right", 46 if not g.portrait else 44, SOFT, 5)

def level_seg(g, lv, chip, *, think, intro=None, reveal=True, hold=3.2, q_text="Which one is it?", instant=False,
              prog=None, badge=None, hook=None, hook_dur=2.4, min_intro=1.6, reveal_say=None):
    snd = []; vd = say(snd, 0.2, intro or "Which shadow is the right one?")
    if not instant: snd.insert(0, (0.25, whoosh() * 0.6))
    t_think = 0.0 if instant else max(min_intro, vd + 0.4)
    if instant: think = max(think, int(math.ceil(vd + 0.5)))
    for s in range(think): snd.append((t_think + s, tick() * (1.5 if s >= think - 3 else 1)))
    t_rev = t_think + think
    if reveal:
        snd.append((t_rev, ding())); rv = say(snd, t_rev + 0.3, reveal_say or f"It's {letter(lv)}!")
        total = t_rev + max(hold, rv + 0.6)
    else:
        total = t_rev; t_rev = 1e9
    def draw(im, t):
        pop = 1.0 if instant else ease(min(1, t / 0.3))
        gi = panel(g, lv, (t - t_rev) / 0.5 if t >= t_rev else 0.0)
        if pop < 1:
            gi = gi.copy(); gi.putalpha(gi.getchannel("A").point(lambda a: int(a * pop)))
        im.alpha_composite(gi, (g.box[0], g.box[1]))
        find_label(im, g, lv)
        if prog: progress(im, g, *prog)
        if badge: badge_next(im, g, badge)
        if t >= t_rev:
            txt(im, g.q_xy, f"It's {letter(lv)}!", 72, YELLOW, 6)
        elif t >= t_think:
            txt(im, g.q_xy, q_text, 56 if g.portrait else 62, YELLOW, 6)
            left = max(0.0, (t_rev if reveal else total) - t); bar(im, g, min(1, left / think), max(1, math.ceil(left)))
        if hook: hook_banner(im, g, hook, t, hook_dur)
    def key(t):
        if t < 0.35 and not instant: return None
        if hook and t < hook_dur: return None
        if t >= t_rev: return ("r", min(5, int((t - t_rev) / 0.1)))
        if t < t_think: return "a"
        return ("c", int((t - t_think) * 10))
    return Seg(total, draw, key, snd, chip)

# ---------------- long video ----------------
def make_long(outdir, prefix, seed):
    g = G(False); lvs = build_levels(seed); N = len(lvs); segs = []; last = lvs[-1]
    segs.append(level_seg(g, last, f"LEVEL {N} / {N} • IMPOSSIBLE", think=1, reveal=False, instant=True,
                          hook="ONLY SHARP EYES", hook_dur=2.6,
                          intro=f"Only one shadow is right. Level {N} is almost impossible. The answer is at the very end!"))
    for i, (lv, (k, kinds, th, tier)) in enumerate(zip(lvs, PLAN)):
        name, col = TIERS[tier]; chip = f"LEVEL {i + 1} / {N} • " + ("SPEED ROUND" if i in SPEED else name)
        if i == 0:
            segs.append(card(g, [("Let's start easy!", 90, WHITE), ("LEVEL 1", 120, YELLOW)], "Let's start easy. Level 1!", 1.2, 0.1, chip))
        elif i == SPEED[0]:
            segs.append(card(g, [("SPEED ROUND!", 120, YELLOW), ("3 levels • 5 seconds each", 70, WHITE)],
                             "Speed round! Three levels, only five seconds each. Go!", 2.0, 0.1, chip))
        elif i not in SPEED:
            more = PLAN[i - 1][0] != k
            label = f"NOW {k} SHADOWS!" if more else name
            segs.append(card(g, [(f"LEVEL {i + 1}", 120, YELLOW), (label, 76, col)],
                             f"Level {i + 1}." + (f" Now {k} shadows!" if more else f" {name.lower()}."), 1.2, 0.1, chip))
        segs.append(level_seg(g, lv, chip, think=th, hold=2.8 if (tier == 0 or i in SPEED) else 3.4, prog=(i, N),
                              intro=("Here is the one from the start! Which shadow is right?" if i == N - 1 else
                                     ("Five seconds! Go!" if i in SPEED else None))))
        if i + 1 in (5, 16):
            segs.append(card(g, [("Still perfect?", 104, YELLOW), (f"Got all {i + 1}?", 84, WHITE), ("Type YES in the comments!", 58, SOFT)],
                             f"Did you get all {i + 1} so far? Type yes in the comments!", 2.4, 0.2, chip))
        if i + 1 in (11, 22):
            segs.append(card(g, [(f"LEVEL {N} is coming...", 92, YELLOW), ("8 shadows, tiny differences!", 64, WHITE), ("Stay until the end!", 70, WHITE)],
                             f"Level {N} is coming. Eight shadows with tiny differences! Stay until the end!", 2.2, 0.2, chip))
        if i + 1 in (9, 19, 26):
            segs.append(card(g, [("Got it right?", 86, WHITE), ("SMASH LIKE", 110, YELLOW), ("and subscribe to QuizNado07", 52, SOFT)],
                             "Got it right? Smash like, and subscribe to QuizNado07!", 3, 0.4, chip))
    segs.append(card(g, [("What's your score?", 96, YELLOW), (f"___ / {N}", 124, WHITE), ("Comment it below!", 60, SOFT)],
                     f"How many did you get out of {N}? Write your score in the comments!", 3, 0.8))
    segs.append(end_screen_seg(g))
    total = render(segs, g, f"{outdir}/{prefix}.mp4")
    json.dump(lvs, open(f"{outdir}/{prefix}_answers.json", "w"), ensure_ascii=False)
    thumbnail(f"{outdir}/{prefix}_THUMBNAIL.jpg", lvs)
    print("long", round(total, 1), "s", flush=True)

# ---------------- Short ----------------
def make_teaser(out, seed, long_thumb):
    g = G(True); g.footer = ""; lvs = build_levels(seed); N = len(lvs); hard = lvs[-1]; chip = f"LEVEL {N} • IMPOSSIBLE"
    segs = [level_seg(g, hard, chip, think=1, reveal=False, instant=True, hook="ONLY SHARP EYES", hook_dur=2.6,
                      intro="Only one shadow is right! But first, two quick ones!"),
            level_seg(g, lvs[4], "WARM-UP 1/2", think=4, hold=1.6, badge=f"NEXT: LEVEL {N}", reveal_say=f"{letter(lvs[4])}!"),
            level_seg(g, lvs[12], "WARM-UP 2/2", think=5, hold=1.6, badge=f"NEXT: LEVEL {N}", reveal_say=f"{letter(lvs[12])}! Got it?"),
            level_seg(g, hard, chip, think=7, reveal=False, q_text="Comment your letter!", intro=f"Now level {N}! Which shadow is right?")]
    th = Image.open(long_thumb).convert("RGBA"); snd = []
    d = say(snd, 0.1, "Comment your letter! The answer is in the full video, out now on QuizNado07!") + 0.4
    def draw(im, t):
        im.alpha_composite(panel(g, hard, 0), (g.box[0], g.box[1]))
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
    print("teaser", round(total, 1), "s; level", N, hard["emoji"], "answer", letter(hard), flush=True)

# ---------------- thumbnail ----------------
def thumbnail(path, lvs):
    y, x = np.mgrid[0:1080, 0:1920]; t = ((y / 1080 + x / 1920) / 2)[..., None]
    im = Image.fromarray((np.array((255, 170, 40)) * (1 - t) + np.array((120, 40, 220)) * t).astype(np.uint8), "RGB").convert("RGBA")
    im.alpha_composite(user_logo(120), (30, 25))
    # right: big target + 4 shadows (one subtly wrong ones), answer never marked
    rnd = random.Random(7); lv = make_level(4, ["mirror", "rot15", "bite"], rnd, [p for p in POOL if p != "🦌"], 3)
    pw, ph = 860, 940; x0, y0 = 1010, 70
    shadowed(im, (x0, y0, x0 + pw, y0 + ph), 34, PAPER, blur=16, off=10, alpha=110); d = ImageDraw.Draw(im)
    d.ellipse([x0 + pw / 2 - 175, y0 + 20, x0 + pw / 2 + 175, y0 + 370], fill=(255, 226, 120))
    im.alpha_composite(base(lv["emoji"]).resize((330, 330), Image.LANCZOS), (int(x0 + pw / 2 - 165), y0 + 30))
    for i, spec in enumerate(lv["opts"]):
        cx, cy = x0 + 225 + (i % 2) * 410, y0 + 520 + (i // 2) * 265
        d.rounded_rectangle([cx - 190, cy - 122, cx + 190, cy + 122], radius=26, fill=WHITE, outline=(230, 215, 238), width=4)
        sil, _ = fig_img(spec, 225); im.alpha_composite(sil, (cx - 112, cy - 108))
        d.ellipse([cx - 178, cy - 110, cx - 118, cy - 50], fill=YELLOW); d.text((cx - 148, cy - 80), LET[i], font=F(44), fill=DEEP, anchor="mm")
    txt(im, (500, 300), "WHICH", 170, WHITE, 13); txt(im, (500, 490), "SHADOW?", 185, YELLOW, 14)
    d = ImageDraw.Draw(im); s = "ONLY 1 IS RIGHT"; f = F(76); w = d.textlength(s, font=f) + 80
    d.rounded_rectangle([500 - w / 2, 640, 500 + w / 2, 770], radius=44, fill=WHITE); d.text((500, 705), s, font=f, fill=DEEP, anchor="mm")
    st = Image.new("RGBA", (560, 130), (0, 0, 0, 0)); sd = ImageDraw.Draw(st)
    sd.rounded_rectangle([0, 0, 559, 129], radius=24, fill=(220, 38, 38), outline=WHITE, width=8)
    sd.text((280, 65), "IMPOSSIBLE", font=F(84), fill=WHITE, anchor="mm")
    st = st.rotate(8, expand=True, resample=Image.BICUBIC); im.alpha_composite(st, (500 - st.width // 2, 900 - st.height // 2))
    im.convert("RGB").resize((1280, 720), Image.LANCZOS).save(path, quality=93)

if __name__ == "__main__":
    a = sys.argv
    if a[1] == "long": make_long(a[2], a[3], int(a[4]))
    elif a[1] == "teaser": make_teaser(a[2], int(a[3]), a[4])
    elif a[1] == "frames":
        from weights import background
        lvs = build_levels(int(a[3]))
        for i in (0, 12, 20, 29):
            g = G(False); s = level_seg(g, lvs[i], f"LEVEL {i + 1}", think=PLAN[i][2], prog=(i, 30))
            for tt, nm in ((3.0, "ask"), (s.dur - 0.4, "rev")):
                im = background(g, s.chip); s.draw(im, tt); im.convert("RGB").resize((960, 540)).save(f"{a[2]}/s_{i}_{nm}.png")
        thumbnail(f"{a[2]}/thumb.jpg", lvs)
        print([(i + 1, lv["emoji"], [o[0] for o in lv["opts"]], letter(lv)) for i, lv in enumerate(lvs)])
