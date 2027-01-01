"""QuizNado07 'Find the missing piece' — an emoji with a square hole, several pieces, only ONE fits exactly.
Wrong pieces come from another emoji (easy), are turned / mirrored, or are cut a few pixels off (hard).
python3 puzzle.py long   OUT_DIR PREFIX SEED   -> 30 levels (3 -> 8 pieces), 10+ min, thumbnail, answers
python3 puzzle.py teaser OUT.mp4 SEED THUMB    -> Short posted at the same time: level 30 first, 2 warm-ups, level 30 again NO answer
python3 puzzle.py frames OUT_DIR SEED          -> preview stills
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
POOL = ["🎆", "🎇", "🎉", "🥳", "🦊", "🐯", "🦁", "🐼", "🦄", "🐙", "🦜", "🐸", "🍉", "🍓", "🍕", "🍩", "🎂", "🌻",
        "🚗", "🚀", "🎸", "🐢", "🦋", "🐠", "🍔", "🌮", "🧁", "🐝", "🦩", "🐞", "🍍", "🎈", "🦚", "🌈"[:0] or "🍒"]
# (pieces, distractor kinds, think s, tier)
PLAN = ([(3, ["other"], 7, 0)] * 5 + [(4, ["other", "rot180", "mirror"], 9, 1)] + [(4, ["other", "rot180"], 5, 1)] * 3 +
        [(4, ["other", "rot180", "mirror"], 9, 1)] + [(4, ["off22", "rot90", "mirror", "rot180"], 12, 2)] * 6 +
        [(6, ["off16", "mirror", "rot90", "rot180", "vflip"], 15, 3)] * 6 +
        [(6, ["off12", "off10", "mirror", "rot90", "vflip"], 18, 4)] * 5 +
        [(8, ["off10", "off8", "off12", "mirror", "rot90", "vflip", "rot270"], 24, 5)] * 3)
SPEED = (6, 7, 8)
C = 150; P = 46   # emoji canvas, piece size (base pixels)

_base = {}
def base(ch):
    if ch not in _base:
        im = Image.new("RGBA", (C, C), (0, 0, 0, 0)); ImageDraw.Draw(im).text((C / 2, C / 2), ch, font=EMO, embedded_color=True, anchor="mm")
        _base[ch] = im
    return _base[ch]

def patch(ch, x, y):
    return base(ch).crop((x, y, x + P, y + P))

def good_spot(ch, x, y):
    a = np.array(patch(ch, x, y)).astype(int)
    return (a[..., 3] > 150).mean() > 0.93 and a[..., :3].std(axis=(0, 1)).mean() > 22

def piece(spec):
    kind, ch, x, y = spec
    im = patch(ch, x, y)
    if kind == "mirror": im = ImageOps.mirror(im)
    elif kind == "vflip": im = ImageOps.flip(im)
    elif kind.startswith("rot"): im = im.rotate(int(kind[3:]))
    return im

def pdiff(a, b):
    a = np.array(a).astype(int); b = np.array(b).astype(int)
    return np.abs(a[..., :3] - b[..., :3]).mean() + np.abs(a[..., 3] - b[..., 3]).mean() * 0.5

def make_level(k, kinds, rnd, used, tier):
    for _ in range(400):
        ch = rnd.choice([p for p in POOL if p not in used] or POOL)
        spots = [(x, y) for x in range(8, C - P - 8, 4) for y in range(8, C - P - 8, 4) if good_spot(ch, x, y)]
        if not spots: continue
        x, y = rnd.choice(spots); ok = piece(["ok", ch, x, y]); opts = []; tries = 0
        while len(opts) < k - 1 and tries < 80:
            tries += 1; kind = rnd.choice(kinds)
            if kind == "other":
                o = rnd.choice([p for p in POOL if p != ch]); sp = [(a, b) for (a, b) in [(x, y)] + [(rnd.randrange(8, C - P - 8), rnd.randrange(8, C - P - 8)) for _ in range(20)] if good_spot(o, a, b)]
                if not sp: continue
                spec = ["other", o, *sp[0]]
            elif kind.startswith("off"):
                dd = int(kind[3:]); ang = rnd.random() * 6.283
                nx, ny = int(round(x + dd * math.cos(ang))), int(round(y + dd * math.sin(ang)))
                if not (0 <= nx <= C - P and 0 <= ny <= C - P) or not good_spot(ch, nx, ny): continue
                spec = ["off", ch, nx, ny]
            else:
                spec = [kind, ch, x, y]
            pc = piece(spec); lo = 10 if tier >= 3 else 16
            if pdiff(ok, pc) < lo or any(pdiff(pc, piece(q)) < 7 for q in opts): continue
            opts.append(spec)
        if len(opts) == k - 1: break
    used.append(ch); ans = rnd.randrange(k)
    while ANS and ans == ANS[-1]: ans = rnd.randrange(k)
    ANS.append(ans); opts.insert(ans, ["ok", ch, x, y])
    return {"emoji": ch, "k": k, "opts": opts, "ans": ans, "hole": [x, y]}

ANS = []
def build_levels(seed):
    ANS.clear(); rnd = random.Random(seed); used = []
    return [make_level(k, kinds, rnd, used, tier) for (k, kinds, th, tier) in PLAN]

def letter(lv): return LET[lv["ans"]]

def layout(k):
    return {3: (3, 1), 4: (2, 2), 6: (3, 2), 8: (4, 2)}[k]

TS = 300  # target size in the panel
def holed(lv, size):
    """the emoji with a dark hole where the missing piece goes"""
    im = base(lv["emoji"]).copy(); x, y = lv["hole"]
    d = ImageDraw.Draw(im); d.rectangle([x, y, x + P - 1, y + P - 1], fill=INK + (255,))
    im = im.resize((size, size), Image.LANCZOS); s = size / C; d = ImageDraw.Draw(im)
    d.text(((x + P / 2) * s, (y + P / 2) * s), "?", font=F(int(P * s * 0.7)), fill=YELLOW, anchor="mm")
    d.rectangle([x * s, y * s, (x + P) * s, (y + P) * s], outline=WHITE, width=4)
    return im

_gc = {}
def panel(g, lv, reveal):
    """paper card: emoji with a hole on top, pieces A.. below; reveal 0..1 flies the right piece into the hole"""
    rv = round(min(1.0, max(0.0, reveal)), 1); key = (g.box, json.dumps(lv["opts"]), lv["ans"], rv)
    if key in _gc: return _gc[key]
    x0, y0, x1, y1 = g.box; W, H = x1 - x0, y1 - y0
    im = Image.new("RGBA", (W + 40, H + 40), (0, 0, 0, 0)); shadowed(im, (0, 0, W, H), 30, PAPER, blur=14, off=8, alpha=90)
    d = ImageDraw.Draw(im)
    top = 330; d.ellipse([W / 2 - 165, 20, W / 2 + 165, top - 4], fill=(255, 226, 120))
    tx, ty = int(W / 2 - TS / 2), 14; im.alpha_composite(holed(lv, TS), (tx, ty))
    d.line([(60, top + 12), (W - 60, top + 12)], fill=(220, 200, 230), width=4)
    cols, rows = layout(lv["k"]); ax0, ay0, ax1, ay1 = 30, top + 30, W - 30, H - 24
    cs = min((ax1 - ax0) / cols, (ay1 - ay0) / rows); gx = ax0 + ((ax1 - ax0) - cs * cols) / 2; gy = ay0 + ((ay1 - ay0) - cs * rows) / 2
    fs = int(cs * 0.66); fly = None
    for i, spec in enumerate(lv["opts"]):
        cx, cy = gx + (i % cols + .5) * cs, gy + (i // cols + .5) * cs; ok = i == lv["ans"]
        bx = [cx - cs * 0.46, cy - cs * 0.46, cx + cs * 0.46, cy + cs * 0.46]
        if rv > 0 and ok:
            d.rounded_rectangle(bx, radius=int(cs * 0.12), fill=(220, 252, 231), outline=GREEN, width=max(6, int(cs * 0.04)))
        else:
            d.rounded_rectangle(bx, radius=int(cs * 0.12), fill=(255, 255, 255), outline=(230, 215, 238), width=3)
        pc = piece(spec).resize((fs, fs), Image.LANCZOS)
        if rv > 0 and not ok:
            pc = pc.copy(); pc.putalpha(pc.getchannel("A").point(lambda v: int(v * (1 - 0.75 * rv))))
        if rv > 0 and ok: fly = (cx, cy + cs * 0.04, pc)
        else:
            im.alpha_composite(pc, (int(cx - fs / 2), int(cy - fs / 2 + cs * 0.04)))
            ImageDraw.Draw(im).rectangle([cx - fs / 2, cy - fs / 2 + cs * 0.04, cx + fs / 2, cy + fs / 2 + cs * 0.04], outline=(200, 185, 215), width=2)
        r = max(22, int(cs * 0.11)); lx, ly = bx[0] + r * 0.9, bx[1] + r * 0.9
        d.ellipse([lx - r, ly - r, lx + r, ly + r], fill=GREEN if (rv > 0 and ok) else YELLOW)
        d.text((lx, ly), LET[i], font=F(int(r * 1.25)), fill=DEEP, anchor="mm")
    if fly:
        cx, cy, pc = fly; e = ease(rv); s = TS / C; hx, hy = lv["hole"]
        hcx, hcy = tx + (hx + P / 2) * s, ty + (hy + P / 2) * s; size = int(fs + (P * s - fs) * e)
        px, py = cx + (hcx - cx) * e, cy + (hcy - cy) * e
        if rv >= 1:   # piece in place: show the whole emoji again
            im.alpha_composite(base(lv["emoji"]).resize((TS, TS), Image.LANCZOS), (tx, ty))
        else:
            im.alpha_composite(pc.resize((size, size), Image.LANCZOS), (int(px - size / 2), int(py - size / 2)))
    _gc[key] = im; return im

def find_label(im, g, lv):
    s = "FIND THE MISSING PIECE!"; size = 92 if not g.portrait else 80
    d = ImageDraw.Draw(im)
    while d.textlength(s, font=F(size)) > (700 if not g.portrait else 900): size -= 2
    w = d.textlength(s, font=F(size)) + 70; cx, cy = g.find_xy
    shadowed(im, (cx - w / 2, cy - size * 0.75, cx + w / 2, cy + size * 0.75), 40, WHITE, blur=12, off=6, alpha=80)
    ImageDraw.Draw(im).text((cx, cy), s, font=F(size), fill=DEEP, anchor="mm")
    txt(im, g.hint_xy, f"{lv['k']} pieces • only 1 fits", 46 if not g.portrait else 44, SOFT, 5)

def level_seg(g, lv, chip, *, think, intro=None, reveal=True, hold=3.2, q_text="Which piece fits?", instant=False,
              prog=None, badge=None, hook=None, hook_dur=2.4, min_intro=1.6, reveal_say=None):
    snd = []; vd = say(snd, 0.2, intro or "Which piece fits the hole?")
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
        gi = panel(g, lv, (t - t_rev) / 0.6 if t >= t_rev else 0.0)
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
        if t >= t_rev: return ("r", min(6, int((t - t_rev) / 0.1)))
        if t < t_think: return "a"
        return ("c", int((t - t_think) * 10))
    return Seg(total, draw, key, snd, chip)

# ---------------- long video ----------------
def make_long(outdir, prefix, seed):
    g = G(False); lvs = build_levels(seed); N = len(lvs); segs = []; last = lvs[-1]
    segs.append(level_seg(g, last, f"LEVEL {N} / {N} • IMPOSSIBLE", think=1, reveal=False, instant=True,
                          hook="ONLY SHARP EYES", hook_dur=2.6,
                          intro=f"Only one piece fits. Level {N} is almost impossible. The answer is at the very end!"))
    for i, (lv, (k, kinds, th, tier)) in enumerate(zip(lvs, PLAN)):
        name, col = TIERS[tier]; chip = f"LEVEL {i + 1} / {N} • " + ("SPEED ROUND" if i in SPEED else name)
        if i == 0:
            segs.append(card(g, [("Let's start easy!", 90, WHITE), ("LEVEL 1", 120, YELLOW)], "Let's start easy. Level 1!", 1.2, 0.1, chip))
        elif i == SPEED[0]:
            segs.append(card(g, [("SPEED ROUND!", 120, YELLOW), ("3 levels • 5 seconds each", 70, WHITE)],
                             "Speed round! Three levels, only five seconds each. Go!", 2.0, 0.1, chip))
        elif i not in SPEED:
            more = PLAN[i - 1][0] != k
            label = f"NOW {k} PIECES!" if more else name
            segs.append(card(g, [(f"LEVEL {i + 1}", 120, YELLOW), (label, 76, col)],
                             f"Level {i + 1}." + (f" Now {k} pieces!" if more else f" {name.lower()}."), 1.2, 0.1, chip))
        segs.append(level_seg(g, lv, chip, think=th, hold=2.8 if (tier == 0 or i in SPEED) else 3.4, prog=(i, N),
                              intro=("Here is the one from the start! Which piece fits?" if i == N - 1 else
                                     ("Five seconds! Go!" if i in SPEED else None))))
        if i + 1 in (5, 16):
            segs.append(card(g, [("Still perfect?", 104, YELLOW), (f"Got all {i + 1}?", 84, WHITE), ("Type YES in the comments!", 58, SOFT)],
                             f"Did you get all {i + 1} so far? Type yes in the comments!", 2.4, 0.2, chip))
        if i + 1 in (11, 22):
            segs.append(card(g, [(f"LEVEL {N} is coming...", 92, YELLOW), ("8 pieces, almost the same!", 64, WHITE), ("Stay until the end!", 70, WHITE)],
                             f"Level {N} is coming. Eight pieces that look almost the same! Stay until the end!", 2.2, 0.2, chip))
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
                      intro="Only one piece fits! But first, two quick ones!"),
            level_seg(g, lvs[4], "WARM-UP 1/2", think=4, hold=1.6, badge=f"NEXT: LEVEL {N}", reveal_say=f"{letter(lvs[4])}!"),
            level_seg(g, lvs[12], "WARM-UP 2/2", think=5, hold=1.6, badge=f"NEXT: LEVEL {N}", reveal_say=f"{letter(lvs[12])}! Got it?"),
            level_seg(g, hard, chip, think=7, reveal=False, q_text="Comment your letter!", intro=f"Now level {N}! Which piece fits?")]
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
    im = Image.fromarray((np.array((20, 190, 170)) * (1 - t) + np.array((90, 40, 220)) * t).astype(np.uint8), "RGB").convert("RGBA")
    im.alpha_composite(user_logo(120), (30, 25))
    rnd = random.Random(11); lv = make_level(4, ["off14", "mirror", "rot90"], rnd, [p for p in POOL if p != "🦊"], 3)
    pw, ph = 860, 940; x0, y0 = 1010, 70
    shadowed(im, (x0, y0, x0 + pw, y0 + ph), 34, PAPER, blur=16, off=10, alpha=110); d = ImageDraw.Draw(im)
    d.ellipse([x0 + pw / 2 - 180, y0 + 15, x0 + pw / 2 + 180, y0 + 375], fill=(255, 226, 120))
    im.alpha_composite(holed(lv, 340), (int(x0 + pw / 2 - 170), y0 + 25))
    for i, spec in enumerate(lv["opts"]):
        cx, cy = x0 + 225 + (i % 2) * 410, y0 + 520 + (i // 2) * 265
        d.rounded_rectangle([cx - 190, cy - 122, cx + 190, cy + 122], radius=26, fill=WHITE, outline=(230, 215, 238), width=4)
        pc = piece(spec).resize((190, 190), Image.LANCZOS); im.alpha_composite(pc, (cx - 95 + 20, cy - 95))
        d.ellipse([cx - 178, cy - 110, cx - 118, cy - 50], fill=YELLOW); d.text((cx - 148, cy - 80), LET[i], font=F(44), fill=DEEP, anchor="mm")
    txt(im, (500, 300), "WHICH", 170, WHITE, 13); txt(im, (500, 490), "PIECE?", 190, YELLOW, 14)
    d = ImageDraw.Draw(im); s = "ONLY 1 FITS"; f = F(80); w = d.textlength(s, font=f) + 80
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
        print(''.join(letter(l) for l in lvs), [l['emoji'] for l in lvs])
