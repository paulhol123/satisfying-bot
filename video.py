"""Erzeugt jeden Tag ein anderes Video (Bild, Musik und Text komplett per Code)."""
import colorsys, glob, re, subprocess, wave
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, SR = 1080, 1920, 30, 44100
cx, cy = 540, 960
FONTS = glob.glob("/usr/share/fonts/**/Inter-ExtraBold.otf", recursive=True) + glob.glob("/usr/share/fonts/**/DejaVuSans-Bold.ttf", recursive=True)

HOOKS = {
 "de": ["{n} Kugeln starten gleichzeitig.\n*Wann treffen sie sich wieder?*", "Jede Kugel ist etwas schneller.\n*Wann sind alle wieder gleich?*",
        "Errätst du die Sekunde,\n*in der alle ankommen?*", "Perfekter Start.\n*Wann kommt das perfekte Ende?*", "{k} Geschwindigkeiten, ein Ziel.\n*Wann treffen sich alle?*"],
 "en": ["{n} balls start together.\n*When do they meet again?*", "Each ball is slightly faster.\n*When do they line up again?*",
        "Can you guess the second\n*they all arrive?*", "Perfect start.\n*When is the perfect ending?*", "{k} speeds, one goal.\n*When do they all meet?*"]}
MID = {"de": ["Dein Tipp:\n*Welche Sekunde?*", "*Nur die Hälfte!*", "Für alle braucht es\n*noch mal so lange*"],
       "en": ["Your guess:\n*Which second?*", "*Only half of them!*", "All of them need\n*just as long again*"]}
CAP = {"de": "{hook}\n\nSchreib deinen Tipp in die Kommentare. 👇\nBild und Musik sind komplett per Code erzeugt.\n\n{tags}",
       "en": "{hook}\n\nDrop your guess in the comments. 👇\nVisuals and music are generated entirely with code.\n\n{tags}"}


class Video:
    def __init__(s, nr, lang="de", tags=""):
        r = np.random.default_rng(1000 + nr); s.r = r; s.nr = nr
        s.motiv = ("strahlen", "wellen", "ringe")[nr % 3]
        s.T = int(r.choice([30, 31, 32])); s.bar = s.T / 16; s.beat = s.bar / 4
        s.hue, s.span = r.random(), float(r.choice([.18, .3, .42, .6])); s.sat = float(r.uniform(.6, .85))
        b = np.array(colorsys.hsv_to_rgb((s.hue + .1) % 1, .55, 1))[::-1]; s.tint = b
        if s.motiv == "strahlen":
            s.sym = int(r.choice([2, 3, 4, 5])); s.K = {2: 16, 3: 12, 4: 10, 5: 8}[s.sym]; s.seq = (list(range(s.K)) + list(range(s.K))[::-1]) * s.sym
        elif s.motiv == "wellen":
            s.K = int(r.choice([12, 14, 16])); s.seq = list(range(s.K)) * 2
        else:
            s.K = int(r.choice([8, 10, 12])); s.seq = list(range(s.K)) * 2
        s.n = len(s.seq); s.N0 = int(r.integers(14, 18)); s.freq = (s.N0 + np.arange(s.K)) / s.T
        if r.random() < .5: s.freq = s.freq[::-1]
        s.style = str(r.choice(["house", "afro"])); s.key = int(r.integers(-3, 4)); s.prog = [[0, 1, 2, 3], [0, 2, 3, 1], [1, 3, 0, 2], [0, 3, 1, 2]][r.integers(4)]
        s.kicks = [k for k in range(64) if not (28 <= k < 32 or k >= 58)]; s.ks = set(s.kicks)
        y, x = np.mgrid[0:H, 0:W]; d = np.hypot(x - cx, y - cy)
        s.bg = (np.exp(-(d / 800) ** 2)[..., None] * s.tint * 42 + 9).astype(np.float32)
        s.R = 46; y, x = np.mgrid[-46:47, -46:47]; d = np.hypot(x, y)
        s.G = np.clip(np.exp(-(d / 20) ** 2) * .55 + np.clip(13.5 - d, 0, 1), 0, 1).astype(np.float32); s.C = np.clip(8.5 - d, 0, 1).astype(np.float32)
        hook = HOOKS[lang][int(r.integers(5))].format(n=s.n, k=s.K); m = MID[lang]; B = s.bar; h = s.T / 2
        cd = lambda e: [(e - (i + 1) * B / 2, e - i * B / 2, str(i + 1)) for i in (2, 1, 0)]
        s.texts = [(a, b, s._text(x), len(x) == 1) for a, b, x in [(0, 2.2 * B, hook), (3 * B, 5 * B, m[0])] + cd(h) + [(h, h + 1.8 * B, m[1]), (10.7 * B, 12.8 * B, m[2])] + cd(s.T)]
        s.caption = CAP[lang].format(hook=hook.replace("*", "").replace("\n", " "), tags=tags)

    # ---------- Bild
    def col(s, k, t): return np.array(colorsys.hsv_to_rgb((s.hue + s.span * k / (s.K - 1) + t / s.T) % 1, s.sat, 1)[::-1], np.float32) * 255

    def _text(s, x):
        big = len(x) == 1; sz = 170 if big else 62; lines = x.split("\n")
        while True:
            f = ImageFont.truetype(FONTS[0], sz)
            if max(f.getlength(l.replace("*", "")) for l in lines) < 960: break
            sz -= 2
        im = Image.new("RGBA", (W, 300)); d = ImageDraw.Draw(im); y = 150 - sz * 1.28 * len(lines) / 2; on = False
        for l in lines:
            xx = (W - f.getlength(l.replace("*", ""))) / 2
            for p in re.split(r"(\*)", l):
                if p == "*": on = not on
                elif p: d.text((xx, y), p, font=f, fill=(255, 224, 70) if on or big else (255, 255, 255), stroke_width=7, stroke_fill=(8, 5, 12)); xx += f.getlength(p)
            y += sz * 1.28
        a = np.array(im).astype(np.float32); al = a[..., 3:] / 255
        return np.dstack([a[..., 2::-1] * al, al])

    def _step(s, tr, t, decay):
        tr *= decay; f = tr.copy(); ph = s.freq * t; since = (ph % 1) / s.freq; a = np.abs(np.sin(np.pi * ph)); P = lambda x, y: (int(x * 16), int(y * 16)); AA = cv2.LINE_AA
        pts = []; line = (80, 66, 70); cols = [s.col(k, t) for k in range(s.K)]
        glow = lambda k: float(np.exp(-since[k] * 6))
        if s.motiv == "strahlen":
            ang = np.arange(s.n) * 2 * np.pi / s.n - np.pi / 2
            pts = [(cx + (455 - 385 * a[k]) * np.cos(q), cy + (455 - 385 * a[k]) * np.sin(q)) for k, q in zip(s.seq, ang)]
            cv2.circle(f, P(cx, cy), 481 * 16, line, 2, AA, 4)
            for i, k in enumerate(s.seq):
                e = glow(k); h = 180 / s.n * .86; q = np.degrees(ang[i])
                if e > .02: cv2.ellipse(f, P(cx, cy), (int((481 + 40 * (1 - e)) * 16),) * 2, 0, q - h, q + h, (cols[k] * e).tolist(), max(2, int(9 * e)), AA, 4)
            cv2.polylines(f, [np.round(np.array(pts) * 16).astype(np.int32)], True, (60, 52, 56), 2, AA, 4)
        elif s.motiv == "wellen":
            dx = 900 / (s.K - 1); lo, hi = 1440, 560
            for side in (0, 1):
                for k in range(s.K):
                    x = 90 + k * dx; y = lo - 26 - 405 * a[k] if side == 0 else hi + 26 + 405 * a[k]; pts.append((x, y)); e = glow(k); yy = lo if side == 0 else hi; o = (1 - e) * 30 * (1 if side == 0 else -1)
                    if e > .02: cv2.line(f, P(x - dx * .42, yy + o), P(x + dx * .42, yy + o), (cols[k] * e).tolist(), max(2, int(10 * e)), AA, 4)
                y = lo if side == 0 else hi; cv2.line(f, P(60, y), P(1020, y), line, 2, AA, 4)
                cv2.polylines(f, [np.round(np.array(pts[-s.K:]) * 16).astype(np.int32)], False, (60, 52, 56), 2, AA, 4)
        else:
            for k in range(s.K):
                rad = 90 + k * 385 / (s.K - 1); e = glow(k); cv2.circle(f, P(cx, cy), int(rad * 16), (np.array(line) * .8 + cols[k] * .75 * e).tolist(), 2 + int(4 * e), AA, 4)
            for h in (0, np.pi):
                for k in range(s.K):
                    rad = 90 + k * 385 / (s.K - 1); q = np.pi * ph[k] - np.pi / 2 + h; pts.append((cx + rad * np.cos(q), cy + rad * np.sin(q)))
            cv2.line(f, P(cx, cy - 505), P(cx, cy + 505), (110, 96, 100), 2, AA, 4)
        R = s.R
        for (x, y), k in zip(pts, s.seq):
            x0, y0 = int(x), int(y); M = np.float32([[1, 0, x - x0], [0, 1, y - y0]]); g = cv2.warpAffine(s.G, M, (93, 93)); c = cv2.warpAffine(s.C, M, (93, 93)); sl = np.s_[y0 - R:y0 + R + 1, x0 - R:x0 + R + 1]
            tr[sl] = np.maximum(tr[sl], g[..., None] * cols[k] * .5); f[sl] = np.maximum(f[sl], g[..., None] * cols[k]) + c[..., None] * 90
        return f

    def frame(s, tr, t):
        s._step(tr, (t - .5 / FPS) % s.T, .927); f = s._step(tr, t, .927)
        b = int(t / s.beat); e = float(np.exp(-(t - b * s.beat) * 9)) if b in s.ks else 0.; f += s.bg * (1 + 1.2 * e); u = t - s.T / 2
        if 0 <= u < 1.2: f += np.exp(-u * 6) * s.tint * 85; cv2.circle(f, (cx, cy), int(490 + u * 900), (np.array([240, 225, 245]) * np.exp(-u * 3.5)).tolist(), 6, cv2.LINE_AA)
        z = 1 + .02 * e
        return cv2.warpAffine(np.clip(f, 0, 255).astype(np.uint8), np.float32([[z, 0, cx * (1 - z)], [0, z, cy * (1 - z)]]), (W, H), borderMode=cv2.BORDER_REPLICATE)

    def overlay(s, f, t):
        for a, b, im, big in s.texts:
            if a <= t < b:
                u = t - a; z = 1 if a == 0 else 1 + .35 * np.exp(-u * 16) * np.cos(u * 26); al = 1 if a == 0 else min(1, (u + .034) / .1)
                if not big: al = min(al, (b - t) / .15)
                m = cv2.warpAffine(im, np.float32([[z, 0, cx * (1 - z)], [0, z, 150 * (1 - z)]]), (W, 300)) * al; f[190:490] = (f[190:490] * (1 - m[..., 3:]) + m[..., :3]).astype(np.uint8)
        return f

    def warm(s, t):
        tr = np.zeros((H, W, 3), np.float32)
        for j in range(24, 0, -1): s.frame(tr, (t - j / FPS) % s.T)
        return tr

    def still(s, t): return s.overlay(s.frame(s.warm(t), t), t)

    # ---------- Musik (eigene Komposition, nahtlose Schleife)
    def music(s, path):
        L = SR * s.T; rng = np.random.default_rng(3); BAR, BEAT = s.bar, s.beat; S = BEAT / 4; Z = lambda: np.zeros((L, 2)); hz = lambda m: 440 * 2 ** ((m + s.key - 69) / 12)
        ax = lambda d: np.arange(int(SR * d)) / SR
        def put(b, v, t, g=1, p=.5):
            i = (int(round(t * SR)) + np.arange(len(v))) % L; b[i, 0] += v * g * np.sqrt(2 * (1 - p)); b[i, 1] += v * g * np.sqrt(2 * p)
        def tone(m, d, roll, nh, a=.004, r=.02, dec=0, det=0):
            q = ax(d); v = np.zeros(len(q))
            for h in range(1, nh + 1):
                if hz(m) * h > 15000: break
                for dd in ((-det, det) if det else (0,)): v += np.sin(2 * np.pi * hz(m + dd) * h * q + h * 1.3 * (dd > 0)) / h * np.exp(-h * roll) * np.exp(-q * dec * (1 + h * .25))
            return v * np.minimum(q / a, 1) * np.minimum((d - q) / r, 1).clip(0)
        def noise(d, lo, hi):
            n = int(SR * d); X = np.fft.rfft(rng.normal(size=n)); f = np.fft.rfftfreq(n, 1 / SR); X[(f < lo) | (f > hi)] = 0; v = np.fft.irfft(X, n); return v / np.abs(v).max()
        q = ax(.38); kick = np.sin(2 * np.pi * (48 * q + 110 / 32 * (1 - np.exp(-q * 32)))) * np.exp(-q * 8) * np.minimum((.38 - q) * 40, 1) + .25 * noise(.38, 1500, 9000) * np.exp(-q * 300)
        q = ax(.28); clap = noise(.28, 900, 9000) * (np.exp(-q * 19) + .6 * np.exp(-np.abs(q - .012) * 500)); hat = noise(.28, 7000, 16000) * np.exp(-q * 24); tick = noise(.28, 8500, 16000) * np.exp(-q * 75)
        conga = lambda f0: np.sin(2 * np.pi * (f0 * q + 1.2 * (1 - np.exp(-q * 40)))) * np.exp(-q * 17)
        dr, ba, pa, pl, fx = Z(), Z(), Z(), Z(), Z()
        for b in s.kicks: put(dr, kick, b * BEAT)
        for b in range(64):
            bar = b // 4; full = 8 <= bar < 14; brk = bar == 7 or b >= 58
            if brk: continue
            put(dr, hat, (b + .5) * BEAT, .2 if full else .13, .56)
            if (4 <= bar < 7 or full) and b % 2: put(dr, clap, b * BEAT, .42 if s.style == "house" else .26)
            if full:
                for i in range(4): put(dr, tick, (b + i / 4) * BEAT, .09 + .05 * (i == 3), .35)
            if s.style == "afro" and bar >= 2:
                for i, f0 in {0: ((3, 196),), 1: ((2, 294),), 2: ((1, 196), (3, 294)), 3: ((2, 220),)}[b % 4]: put(dr, conga(f0), (b + i / 4) * BEAT, .3, .3 + .4 * (f0 > 250))
        CH = [(38, (57, 62, 65, 72)), (34, (58, 62, 65, 69)), (41, (57, 60, 65, 69)), (36, (55, 60, 64, 67))]
        for bar in range(16):
            root, ch = CH[s.prog[bar // 2 % 4]]; full = 8 <= bar < 14; brk = bar == 7 or bar == 15
            for i, m in enumerate(ch): put(pa, tone(m, BAR * 1.05, .42 if full else .75, 14, .05, .09, det=.07), bar * BAR, .13 if full else .075, .2 + .2 * i)
            if not brk:
                for i in ((2, 6, 7, 10, 14, 15) if s.style == "house" else (0, 3, 6, 10, 11, 14)) if full else (2, 6, 10, 14): put(ba, tone(root, S * 1.8, .35 if full else .6, 10, dec=3), bar * BAR + i * S, .6 if full else .42)
            if full:
                for i in (0, 3, 6, 10, 13):
                    for j, m in enumerate(ch): put(pa, tone(m + 12, .24, .3, 12, dec=9), bar * BAR + i * S, .11, .15 + .23 * j)
        for st in (7, 15):
            q = ax(BAR); u = q / BAR; end = np.minimum((BAR - q) * 60, 1)
            put(fx, noise(BAR, 2500, 14000)[:len(q)] * u ** 2.5 * .3 * end, st * BAR); put(fx, np.sin(2 * np.pi * np.cumsum(220 * 2 ** (2 * u)) / SR) * u ** 2 * .1 * end, st * BAR)
            for i in range(16):
                if i >= 8 or i % 2 == 0: put(fx, clap, st * BAR + i * S, .06 + .26 * (i / 16) ** 2)
        q = ax(2.8); crash = noise(2.8, 3000, 15000) * np.exp(-q * 1.9) * np.minimum((2.8 - q) * 5, 1); sub = np.sin(2 * np.pi * (38 * q + 12 * (1 - np.exp(-q * 5)))) * np.exp(-q * 2.4) * np.minimum((2.8 - q) * 5, 1)
        for t in (0, s.T / 2): put(fx, crash, t, .3); put(fx, sub, t, .5)
        sc = [0, 3, 5, 7, 10]
        for k in range(s.K):
            v = tone(62 + 12 * (k // 5) + sc[k % 5], 1.3, .9, 6, .002, .2, dec=4.5)
            for j in range(int(round(s.freq[k] * s.T))):
                t = round(j / s.freq[k] / S) * S
                for g, dl, p in ((1, 0, .15 + .7 * k / (s.K - 1)), (.35, 3 * S, .2), (.18, 6 * S, .8)): put(pl, v, t + dl, .27 * g, p)
        q = ax(2); ir = Z(); ir[:len(q)] = rng.normal(size=(len(q), 2)) * np.exp(-q * 3.4)[:, None]; IR = np.fft.rfft(ir, axis=0); f = np.fft.rfftfreq(L, 1 / SR); IR[(f < 250) | (f > 7000)] = 0
        send = pl * .9 + pa * .6 + fx * .35; wet = np.fft.irfft(np.fft.rfft(send, axis=0) * IR, L, axis=0); wet *= .45 * send.std() / wet.std()
        duck = np.ones(L); q = ax(BEAT); e = 1 - .78 * np.exp(-(q / .15) ** 2)
        for b in s.kicks: i = int(round(b * BEAT * SR)); m = min(len(e), L - i); duck[i:i + m] = np.minimum(duck[i:i + m], e[:m])
        mix = dr * .85 + (ba * .75 + pa + wet) * duck[:, None] + pl * (.5 + .5 * duck[:, None]) + fx
        mix = np.tanh(mix / np.sqrt((mix ** 2).mean()) * .22) * .93
        with wave.open(path, "wb") as w: w.setparams((2, 2, SR, 0, "NONE", "")); w.writeframes((mix * 32000).astype("<i2").tobytes())

    def render(s, out):
        s.music("ton.wav")
        p = subprocess.Popen(f"ffmpeg -y -v error -f rawvideo -pix_fmt bgr24 -s {W}x{H} -r {FPS} -i - -i ton.wav -c:v libx264 -crf 20 -preset veryfast -pix_fmt yuv420p -c:a aac -b:a 192k -t {s.T} -movflags +faststart {out}".split(), stdin=subprocess.PIPE)
        tr = s.warm(0)
        for i in range(FPS * s.T): p.stdin.write(s.overlay(s.frame(tr, i / FPS), i / FPS).tobytes())
        p.stdin.close()
        if p.wait(): raise RuntimeError("ffmpeg ist fehlgeschlagen")
