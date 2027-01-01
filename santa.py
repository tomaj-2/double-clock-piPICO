import time, framebuf, random, gc
from utime import ticks_ms, ticks_diff
import core
from core import rgb, disp, text2, W, H

# ---------- kolory ----------
BG, WHITE, GREEN = rgb(0, 0, 0), rgb(255, 255, 255), rgb(0, 200, 70)
SKIN, AMBER = rgb(240, 190, 140), rgb(255, 170, 0)
YEL, PANT, EYE = rgb(255, 210, 0), rgb(40, 60, 130), rgb(20, 20, 60)
FLOOR, LAD = rgb(60, 60, 75), rgb(160, 115, 60)
HAT, HAIR = rgb(215, 25, 35), rgb(130, 80, 35)
SUIT = [rgb(200, 30, 45), rgb(20, 140, 70), rgb(170, 20, 90),
        rgb(25, 110, 190), rgb(220, 90, 20)]

CLK_IN, CLK_OUT = WHITE, GREEN

# ---------- geometria cyfr ----------
T, DW, DH, TOP = 10, 58, 140, 62
DX = (8, 74, 192, 258)
BODY_Y, SH = 40, 20
VH = (DH - 3 * T) // 2
SEGS = {
    'a': (T, 0, DW - 2 * T, T),
    'g': (T, (DH - T) // 2, DW - 2 * T, T),
    'd': (T, DH - T, DW - 2 * T, T),
    'f': (0, T, T, VH),
    'b': (DW - T, T, T, VH),
    'e': (0, 2 * T + VH, T, VH),
    'c': (DW - T, 2 * T + VH, T, VH),
}
DIGITS = {0: 'abcdef', 1: 'bc', 2: 'abdeg', 3: 'abcdg', 4: 'bcfg',
          5: 'acdfg', 6: 'acdefg', 7: 'abc', 8: 'abcdefg', 9: 'abcdfg'}

def bar_rect(b):
    di, s = b
    x, y, w, h = SEGS[s]
    return DX[di] + x, TOP + y, w, h

def mask(hh, mm):
    d = (hh // 10, hh % 10, mm // 10, mm % 10)
    return {(i, s) for i, n in enumerate(d) for s in DIGITS[n]}

# ---------- plan animacji ----------
WALK = 40.0
CLIMB_F = 0.6
EXIT_V = 45.0
PICK_PAUSE = 0.6
LEAD = 19.0
MAN_H = 23
FY = 237
GROW = 1.0
RETRACT = 1.1

def center(b):
    x, y, w, h = bar_rect(b)
    return x + w / 2, y + h / 2

def vert(b):
    r = bar_rect(b)
    return r[3] > r[2]

def dist(p, q):
    return ((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2) ** 0.5

def edge_x(x):
    return -14 if x < 160 else W + 14

def build_plan(old, new):
    R = [b for b in old if b not in new]
    A = [b for b in new if b not in old]
    cand = sorted((dist(center(r), center(a)), r, a)
                  for r in R for a in A if vert(r) == vert(a))
    ur, ua, tasks = set(), set(), []
    for _, r, a in cand:
        if r not in ur and a not in ua:
            ur.add(r); ua.add(a); tasks.append((r, a))
    tasks += [(r, None) for r in R if r not in ur]
    tasks += [(None, a) for a in A if a not in ua]
    for k in range(len(tasks) - 1, 0, -1):
        j = random.getrandbits(16) % (k + 1)
        tasks[k], tasks[j] = tasks[j], tasks[k]
    n = len(tasks)
    workers, end = [], 0.0
    for i, (r, a) in enumerate(tasks):
        b = r or a
        bh = bar_rect(b)[3]
        off = bh // 2 + MAN_H
        if r:
            sx, sy = center(r)
            sfy = sy + off
            es = edge_x(sx)
            legs = [(es, FY, sx, FY, False, False),
                    (sx, FY, sx, sfy, False, True),
                    (sx, sfy, sx, FY, True, True)]
            if a:
                dx, dy = center(a)
                dfy = dy + off
                legs += [(sx, FY, dx, FY, True, False),
                         (dx, FY, dx, dfy, True, True)]
            else:
                legs += [(sx, FY, es, FY, True, False)]
        else:
            dx, dy = center(a)
            dfy = dy + off
            ed = edge_x(dx)
            legs = [(ed, FY, dx, FY, True, False),
                    (dx, FY, dx, dfy, True, True)]
        ext = []
        if a:
            ed = edge_x(dx)
            ext = [(dx, dfy, dx, FY, False, True),
                   (dx, FY, ed, FY, False, False)]
        units = 0.0
        for l in legs:
            ln = dist((l[0], l[1]), (l[2], l[3]))
            units += ln / (CLIMB_F if l[5] else 1.0)
        nasc = (1 if r else 0) + (1 if a else 0)
        pause = (PICK_PAUSE if r else 0.0) + GROW * nasc
        td = -0.15 - 0.25 * (n - 1 - i) - (0.8 if not a else 0.0)
        v = WALK
        if units / v + pause > td + LEAD:
            v = units / max(1.0, td + LEAD - pause)
            if v > 120:
                v = 120
        t = td - (units / v + pause)
        segs, ends = [], []
        pick_t = t if not r else None
        for k, l in enumerate(legs):
            ln = dist((l[0], l[1]), (l[2], l[3]))
            t1 = t + ln / (v * (CLIMB_F if l[5] else 1.0))
            segs.append((l[0], l[1], l[2], l[3], t, t1, l[4], l[5]))
            ends.append(t1)
            t = t1
            if r and k == 1:
                pick_t = t1
                t = t1 + PICK_PAUSE
            elif (k + 1 < len(legs) and legs[k + 1][5]
                  and legs[k + 1][3] < legs[k + 1][1]):
                t = t1 + GROW
        place_t = ends[-1]
        lad = []
        if r:
            lad.append((legs[1][0], legs[1][3], ends[0], ends[2]))
        ex_end = None
        if ext:
            te = max(place_t + 0.3, 1.2 + i * 0.35)
            for l in ext:
                ln = dist((l[0], l[1]), (l[2], l[3]))
                t1 = te + ln / (EXIT_V * (CLIMB_F if l[5] else 1.0))
                segs.append((l[0], l[1], l[2], l[3], te, t1, l[4], l[5]))
                if ex_end is None:
                    ex_end = t1
                te = t1
            dwalk = 3 if r else 0
            lad.append((dx, dfy, ends[dwalk], ex_end))
        end = max(end, segs[-1][5])
        for q in lad:
            end = max(end, q[3] + RETRACT)
        workers.append((r, a, segs, pick_t, place_t, off, SUIT[i % len(SUIT)], lad))
    return workers, end + 0.5

def pos(segs, t):
    if t < segs[0][4] or t > segs[-1][5]:
        return None
    last = segs[0]
    for s in segs:
        if t < s[4]:
            return last[2], last[3], False, (1 if last[2] >= last[0] else -1), False
        if t <= s[5]:
            f = (t - s[4]) / (s[5] - s[4]) if s[5] > s[4] else 1
            dx = s[2] - s[0]
            return (s[0] + dx * f, s[1] + (s[3] - s[1]) * f, True,
                    1 if dx >= 0 else -1, s[7])
        last = s
    return last[2], last[3], False, (1 if last[2] >= last[0] else -1), False

# ---------- bufory (alokowane w start()) ----------
sbuf = sfb = hbuf = hfb = pbuf = pfb = None
snow = []
CREW = []
plan = None
last_sec = last_fw = -1
prev = 0

def draw_header(lt, ok, wifi_ok):
    hfb.fill(BG)
    if ok:
        text2(hfb, "%02d:%02d:%02d" % (lt[3], lt[4], lt[5]), 6, 8, WHITE)
        text2(hfb, "%02d/%02d/%04d" % (lt[2], lt[1], lt[0]), 154, 8, WHITE)
    else:
        text2(hfb, "--:--:--", 6, 8, WHITE)
        text2(hfb, "--/--/----", 154, 8, WHITE)
    hfb.fill_rect(140, 2, 6, 6, GREEN if wifi_ok else AMBER)
    disp.blit(hbuf, 0, 0, W, 32)

SEG_W = 8

def hsv_rgb(h):
    i = int(h * 6)
    f = h * 6 - i
    q = int(255 * (1 - f))
    t = int(255 * f)
    return [(255, t, 0), (q, 255, 0), (0, 255, t),
            (0, q, 255), (t, 0, 255), (255, 0, q)][i % 6]

N_SEG = W // SEG_W
RAIN = [rgb(*hsv_rgb(i / N_SEG * 0.83)) for i in range(N_SEG)]

def draw_progress(fw):
    pfb.fill(BG)
    for i in range(N_SEG):
        x0 = i * SEG_W
        if x0 >= fw:
            break
        w = SEG_W if x0 + SEG_W <= fw else fw - x0
        pfb.fill_rect(x0, 2, w, 4, RAIN[i])
    disp.blit(pbuf, 0, 32, W, 8)

def add_man(items, fx, fy, col, dirn, carry, moving, climb, ph):
    fx, fy = int(fx), int(fy)
    if moving and ph and not climb:
        fy -= 1
    a = items.append
    if carry:
        a((fx - 6, fy - 21, 2, 9, col))
        a((fx + 4, fy - 21, 2, 9, col))
        a((fx - 6, fy - 23, 2, 2, SKIN))
        a((fx + 4, fy - 23, 2, 2, SKIN))
    elif climb:
        u = 0 if ph else 3
        v = 3 if ph else 0
        a((fx - 6, fy - 21 + u, 2, 7, col))
        a((fx + 4, fy - 21 + v, 2, 7, col))
        a((fx - 6, fy - 23 + u, 2, 2, SKIN))
        a((fx + 4, fy - 23 + v, 2, 2, SKIN))
    else:
        up = 1 if (moving and ph) else 0
        dn = 1 if (moving and not ph) else 0
        a((fx - 5, fy - 9 + up, 2, 4, col))
        a((fx + 3, fy - 9 + dn, 2, 4, col))
        a((fx - 5, fy - 5 + up, 2, 1, SKIN))
        a((fx + 3, fy - 5 + dn, 2, 1, SKIN))
    a((fx - 4, fy - 15, 1, 6, HAIR))
    a((fx + 3, fy - 15, 1, 6, HAIR))
    a((fx - 3 * dirn - (1 if dirn > 0 else 0), fy - 11, 1, 3, HAIR))
    a((fx - 3, fy - 15, 6, 5, SKIN))
    a(((fx + 1) if dirn > 0 else (fx - 2), fy - 13, 1, 2, EYE))
    a((fx + (1 if dirn > 0 else -2), fy - 11, 1, 1, HAT))
    a((fx - 3, fy - 20, 6, 3, HAT))
    a((fx - 2, fy - 22, 4, 2, HAT))
    a((fx - 5 if dirn > 0 else fx + 3, fy - 21, 2, 2, WHITE))
    a((fx - 4, fy - 17, 8, 2, WHITE))
    a((fx - 3, fy - 10, 6, 4, col))
    a((fx - 4, fy - 6, 8, 3, col))
    a((fx - 4, fy - 3, 8, 1, WHITE))
    if moving and ph:
        a((fx - 3, fy - 2, 2, 2, WHITE)); a((fx + 1, fy - 2, 2, 1, HAT))
    elif moving:
        a((fx - 3, fy - 2, 2, 1, HAT)); a((fx + 1, fy - 2, 2, 2, WHITE))
    else:
        a((fx - 3, fy - 2, 2, 2, WHITE)); a((fx + 1, fy - 2, 2, 2, HAT))

def render_body(bars, hot, carried, men, colon, ph, ladders):
    cin, cout = CLK_IN, CLK_OUT
    items = [(0, 238, W, 2, FLOOR)]
    fl = [(int(s[0]), int(s[1]), s[3]) for s in snow]
    for b in bars:
        r = bar_rect(b)
        items.append((r[0], r[1], r[2], r[3], -3 if b in hot else -1))
    for x, y, w, h in carried:
        items.append((int(x - w / 2), int(y - h / 2), w, h, -1))
    if colon:
        items.append((155, TOP + 45, 10, 10, -2))
        items.append((155, TOP + 95, 10, 10, -2))
    for m in men:
        add_man(items, m[0], m[1], m[2], m[3], m[4], m[5], m[6], ph)
    for sy in range(BODY_Y, H, SH):
        sfb.fill(BG)
        for fx, fy, sz in fl:
            yy = fy - sy
            if -sz < yy < SH:
                sfb.fill_rect(fx, yy, sz, sz, SNOW_COL[sz - 1])
        for lx, ly in ladders:
            lx = int(lx)
            ly = int(ly)
            y0 = ly if ly > sy else sy
            y1 = 238 if 238 < sy + SH else sy + SH
            if y0 >= y1:
                continue
            sfb.fill_rect(lx - 5, y0 - sy, 2, y1 - y0, LAD)
            sfb.fill_rect(lx + 3, y0 - sy, 2, y1 - y0, LAD)
            ry = ((y0 + 7) // 8) * 8
            while ry < y1:
                sfb.fill_rect(lx - 5, ry - sy, 10, 1, LAD)
                ry += 8
        for x, y, w, h, k in items:
            yy = y - sy
            if yy >= SH or yy + h <= 0:
                continue
            if k == -1:
                sfb.fill_rect(x, yy, w, h, cout)
                sfb.fill_rect(x + 1, yy + 1, w - 2, h - 2, cin)
            elif k == -3:
                sfb.fill_rect(x, yy, w, h, cout)
                sfb.fill_rect(x + 1, yy + 1, w - 2, h - 2, AMBER)
            elif k == -2:
                sfb.fill_rect(x, yy, w, h, cin)
            else:
                sfb.fill_rect(x, yy, w, h, k)
        disp.blit(sbuf, 0, sy, W, SH)

# ---------- ekipa ----------
def update_crew(dt, now_t):
    for c in CREW:
        if ticks_diff(now_t, c[4]) < 0:
            continue
        c[0] += c[1] * c[2] * dt / 1000
        if c[0] < 12:
            c[0] = 12; c[1] = 1
        elif c[0] > W - 12:
            c[0] = W - 12; c[1] = -1
        r = random.getrandbits(8)
        if r < 2:
            c[4] = now_t + 600 + random.getrandbits(11)
        elif r < 4:
            c[1] = -c[1]

# ---------- snieg ----------
SNOW_N = 50
SNOW_COL = (rgb(150, 110, 255), rgb(255, 255, 255))
SNOW_BOT = 236

def snow_spawn(s, top):
    s[0] = random.getrandbits(9) % W
    s[1] = BODY_Y - 2 if top else BODY_Y + random.getrandbits(8) % (SNOW_BOT - BODY_Y)
    big = (random.getrandbits(2) == 0)
    s[2] = (28 + random.getrandbits(4)) if big else (12 + random.getrandbits(4))
    s[3] = 2 if big else 1
    s[4] = (random.getrandbits(4) - 8) * 0.6

def update_snow(dt):
    if dt > 100:
        dt = 100
    for s in snow:
        s[1] += s[2] * dt / 1000
        s[0] += s[4] * dt / 1000
        if s[0] < 0:
            s[0] += W
        elif s[0] >= W:
            s[0] -= W
        if s[1] >= SNOW_BOT:
            snow_spawn(s, True)

# ---------- interfejs modulu ----------
def start():
    global sbuf, sfb, hbuf, hfb, pbuf, pfb, snow, CREW
    global plan, last_sec, last_fw, prev
    sbuf = bytearray(W * SH * 2)
    sfb = framebuf.FrameBuffer(sbuf, W, SH, framebuf.RGB565)
    hbuf = bytearray(W * 32 * 2)
    hfb = framebuf.FrameBuffer(hbuf, W, 32, framebuf.RGB565)
    pbuf = bytearray(W * 8 * 2)
    pfb = framebuf.FrameBuffer(pbuf, W, 8, framebuf.RGB565)
    snow = []
    for _ in range(SNOW_N):
        f = [0, 0, 0, 1, 0]
        snow_spawn(f, False)
        snow.append(f)
    CREW = []
    for i in range(4):
        CREW.append([30 + i * 70, 1 if i % 2 else -1,
                     18 + (random.getrandbits(5) % 20), SUIT[i % len(SUIT)], 0])
    plan = None
    last_sec = -1
    last_fw = -1
    prev = ticks_ms()
    draw_header(time.gmtime(0), False, False)

def stop():
    global sbuf, sfb, hbuf, hfb, pbuf, pfb, snow, CREW, plan
    sbuf = sfb = hbuf = hfb = pbuf = pfb = None
    snow = []
    CREW = []
    plan = None
    gc.collect()

def step(tk):
    global plan, last_sec, last_fw, prev
    if not core.synced:
        time.sleep_ms(200)
        return

    dt = ticks_diff(tk, prev)
    prev = tk
    if dt > 200:
        dt = 200
    now = core.utc_ms()
    lt = core.local(now // 1000)
    B = (now // 60000 + 1) * 60000

    if plan and now >= plan[0] + int(plan[2] * 1000):
        plan = None
    if plan is None and now >= B - 20000:
        old = mask(lt[3], lt[4])
        nl = core.local(B // 1000)
        new = mask(nl[3], nl[4])
        wk, end = build_plan(old, new)
        plan = (B, wk, end, old, new)

    update_crew(dt, tk)
    update_snow(dt)
    ph = (tk // 150) & 1
    colon = (now % 1000) < 500
    men = [(c[0], FY, c[3], c[1], False, ticks_diff(tk, c[4]) >= 0, False)
           for c in CREW]
    carried, hot, ladders = [], set(), []

    if plan:
        t = (now - plan[0]) / 1000
        bars = set(plan[3])
        for r, a, segs, pt, plt, off, col, lad in plan[1]:
            if r and pt is not None and t >= pt:
                bars.discard(r)
            if a and plt is not None and t >= plt:
                bars.add(a)
                if t - plt < 0.7:
                    hot.add(a)
            for lx, ly, ts_, te_ in lad:
                if t < ts_ or t > te_ + RETRACT:
                    continue
                if t < ts_ + GROW:
                    top = 238 - (238 - ly) * (t - ts_) / GROW
                elif t <= te_:
                    top = ly
                else:
                    top = ly + (238 - ly) * (t - te_) / RETRACT
                ladders.append((lx, top))
            p = pos(segs, t)
            if p is None:
                continue
            b = r or a
            carry = pt is not None and plt is not None and pt <= t < plt
            if carry:
                br = bar_rect(b)
                carried.append((p[0], p[1] - off, br[2], br[3]))
            cheer = (a is not None and len(segs) >= 2 and not p[2]
                     and plt <= t < segs[-2][4])
            men.append((p[0], p[1], col, p[3], carry, p[2], p[4] or cheer))
    else:
        bars = mask(lt[3], lt[4])

    if lt[5] != last_sec:
        draw_header(lt, True, core.wifi_ok())
        last_sec = lt[5]
    fw = (lt[5] // 10) * W // 5
    if fw != last_fw:
        draw_progress(fw)
        last_fw = fw
    render_body(bars, hot, carried, men, colon, ph, ladders)