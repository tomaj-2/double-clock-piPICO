import time, math, framebuf, gc
from machine import ADC
from utime import ticks_ms, ticks_diff
import core
from core import rgb, disp, text2

DEMO = False
CLOCK_24H = True
FLIP_MS = 2500

BG, WHITE, GREEN, AMBER = 0, rgb(255, 255, 255), rgb(0, 200, 70), rgb(255, 170, 0)
CARD, FLAP = rgb(28, 28, 32), rgb(40, 40, 46)
STAT = rgb(200, 200, 210)

def chrome(v):
    v = 255 if v > 255 else (30 if v < 30 else v)
    return rgb(v, v, v + 8 if v < 247 else 255)

W, H = 320, 240
CW, CH, HH = 136, 150, 75
CX = (8, 176)
CARD_Y = 38
SPW, SPH, SPR_STRIDE = 56, 100, 7
SX = (8, 72)
SPY_TOP = 25

buf = mvb = hfb = sfb = hb = stfb = None
pal_card = pal_flap = None
cards = []
SPR = {}
ampm = ""
last_sec = last_temp = demo_t0 = 0
hdr_key = None
adc_t = None

# ---------- scena ----------
def draw_scene():
    sc = []
    for k in range(26):
        u = k / 25
        v = int(60 + 195 * max(0.0, 1 - abs(u - 0.38) * 2.0))
        sc.append((147 + k, 28, 1, 166, chrome(v)))
    sc += [(139, 22, 42, 6, chrome(190)), (139, 22, 42, 1, chrome(250)),
           (150, 23, 3, 3, chrome(90)), (168, 23, 3, 3, chrome(90)),
           (28, 28, 119, 4, chrome(200)), (28, 31, 119, 1, chrome(110)),
           (173, 28, 119, 4, chrome(200)), (173, 31, 119, 1, chrome(110)),
           (28, 32, 4, 6, chrome(170)), (288, 32, 4, 6, chrome(170)),
           (0, 106, 8, 26, chrome(130)), (2, 110, 3, 18, chrome(210)),
           (312, 106, 8, 26, chrome(130)), (315, 110, 3, 18, chrome(210))]
    bands = ((0.0, 0.2, 70), (0.2, 0.38, 150), (0.38, 0.5, 235),
             (0.5, 0.7, 170), (0.7, 0.9, 110), (0.9, 1.0, 70))
    for y in range(194, 240):
        j = y - 194
        dy = (240 - y) / 46.0
        hw = int(70 * (1 - dy * dy) ** 0.5)
        if hw < 14:
            hw = 14
        x0 = 160 - hw
        span = 2 * hw
        mul = 0.75 + 0.25 * (1 - j / 46.0)
        for f0, f1, v in bands:
            xa = x0 + int(f0 * span)
            xb = x0 + int(f1 * span)
            sc.append((xa, y, xb - xa, 1, chrome(int(v * mul))))
    for sy in range(0, H, 20):
        sfb.fill(BG)
        for x, y, w, h, c in sc:
            yy = y - sy
            if yy >= 20 or yy + h <= 0:
                continue
            sfb.fill_rect(x, yy, w, h, c)
        disp.blit(mvb[:12800], 0, sy, 320, 20)

# ---------- naglowek i status ----------
def draw_header(lt, ok, wifi_ok):
    hfb.fill(BG)
    if ok:
        text2(hfb, "%02d/%02d/%04d" % (lt[2], lt[1], lt[0]), 80, 3, WHITE)
    else:
        text2(hfb, "--/--/----", 80, 3, WHITE)
    hfb.fill_rect(248, 7, 8, 8, GREEN if wifi_ok else AMBER)
    disp.blit(mvb[:14080], 0, 0, 320, 22)
    
def read_temp():
    s = 0
    for _ in range(8):
        s += adc_t.read_u16()
    v = s / 8 * 3.3 / 65535
    return 27 - (v - 0.706) / 0.001721

def draw_status(x, s, w=96):
    fb = framebuf.FrameBuffer(buf, w, 16, framebuf.RGB565)
    fb.fill(BG)
    text2(fb, s, 0, 0, STAT)
    disp.blit(mvb[:w * 32], x, 218, w, 16)
    
# ---------- cyfry ----------
PEN_R = 5
PEN = [int((PEN_R * PEN_R - d * d) ** 0.5) for d in range(-PEN_R, PEN_R + 1)]

def stamp(fb, x, y):
    for i in range(2 * PEN_R + 1):
        d = PEN[i]
        fb.fill_rect(x - d, y - PEN_R + i, 2 * d + 1, 1, 1)

def stroke(fb, pts):
    for k in range(len(pts) - 1):
        x0, y0 = pts[k]
        x1, y1 = pts[k + 1]
        n = int(max(abs(x1 - x0), abs(y1 - y0)) / 3) + 1
        for j in range(n + 1):
            stamp(fb, int(x0 + (x1 - x0) * j / n), int(y0 + (y1 - y0) * j / n))

def arc(cx, cy, rx, ry, a0, a1, n=24):
    out = []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        out.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    return out

def glyph_defs():
    g = {}
    g['0'] = [arc(28, 50, 22, 44, 0, 360, 48)]
    g['1'] = [[(12, 24), (32, 6), (32, 94)]]
    g['2'] = [arc(28, 28, 22, 22, 180, 400, 20) + [(6, 94), (50, 94)]]
    g['3'] = [arc(26, 28, 20, 21, 200, 450, 24), arc(26, 72, 22, 22, 270, 520, 24)]
    g['4'] = [[(38, 94), (38, 6), (6, 68), (50, 68)]]
    g['5'] = [[(46, 8), (14, 8), (11, 48)] + arc(26, 70, 22, 24, 235, 500, 24)]
    g['6'] = [arc(28, 50, 22, 44, 300, 180, 24), [(6, 50), (6, 70)],
              arc(28, 70, 22, 24, 0, 360, 32)]
    g['7'] = [[(6, 8), (50, 8), (20, 94)]]
    g['8'] = [arc(28, 27, 19, 20, 0, 360, 32), arc(28, 71, 22, 23, 0, 360, 32)]
    g['9'] = [[(SPW - x, SPH - y) for x, y in s] for s in g['6']]
    g['-'] = [[(12, 50), (44, 50)]]
    return g

def build_sprites():
    for ch, strokes in glyph_defs().items():
        b = bytearray(SPR_STRIDE * SPH)
        fb = framebuf.FrameBuffer(b, SPW, SPH, framebuf.MONO_HLSB)
        for s in strokes:
            stroke(fb, s)
        half = SPR_STRIDE * (SPH // 2)
        tb = bytearray(b[:half])
        bb = bytearray(b[half:])
        SPR[ch] = (memoryview(tb), memoryview(bb),
                   framebuf.FrameBuffer(tb, SPW, SPH // 2, framebuf.MONO_HLSB),
                   framebuf.FrameBuffer(bb, SPW, SPH // 2, framebuf.MONO_HLSB))

# ---------- polowki kart ----------
def half_base(ci, top, chars):
    hb.fill(CARD)
    if top:
        hb.fill_rect(0, 0, 3, 1, BG); hb.fill_rect(0, 1, 1, 1, BG)
        hb.fill_rect(CW - 3, 0, 3, 1, BG); hb.fill_rect(CW - 1, 1, 1, 1, BG)
        for i, ch in enumerate(chars):
            hb.blit(SPR[ch][2], SX[i], SPY_TOP, -1, pal_card)
        hb.fill_rect(0, HH - 1, CW, 1, BG)
    else:
        hb.fill_rect(0, HH - 1, 3, 1, BG); hb.fill_rect(0, HH - 2, 1, 1, BG)
        hb.fill_rect(CW - 3, HH - 1, 3, 1, BG); hb.fill_rect(CW - 1, HH - 2, 1, 1, BG)
        for i, ch in enumerate(chars):
            hb.blit(SPR[ch][3], SX[i], 0, -1, pal_card)
        if ci == 0 and ampm:
            hb.text(ampm, 6, 58, WHITE)
        hb.fill_rect(0, 0, CW, 1, BG)

def flap_top(chars, hh):
    for r in range(hh):
        y = HH - hh + r
        sr = r * HH // hh
        hb.fill_rect(0, y, CW, 1, FLAP)
        if SPY_TOP <= sr < HH:
            o = (sr - SPY_TOP) * SPR_STRIDE
            for i, ch in enumerate(chars):
                row = framebuf.FrameBuffer(SPR[ch][0][o:o + SPR_STRIDE], SPW, 1,
                                           framebuf.MONO_HLSB)
                hb.blit(row, SX[i], y, -1, pal_flap)
    hb.fill_rect(0, HH - hh, CW, 1, BG)

def flap_bot(chars, hh):
    for r in range(hh):
        sr = r * HH // hh
        hb.fill_rect(0, r, CW, 1, FLAP)
        if sr < SPH // 2:
            o = sr * SPR_STRIDE
            for i, ch in enumerate(chars):
                row = framebuf.FrameBuffer(SPR[ch][1][o:o + SPR_STRIDE], SPW, 1,
                                           framebuf.MONO_HLSB)
                hb.blit(row, SX[i], r, -1, pal_flap)
    hb.fill_rect(0, hh - 1, CW, 1, BG)

def push(ci, top):
    disp.blit(mvb[:CW * HH * 2], CX[ci], CARD_Y + (0 if top else HH), CW, HH)

def draw_static(ci, chars):
    half_base(ci, True, chars); push(ci, True)
    half_base(ci, False, chars); push(ci, False)

# ---------- logika kart ----------
def new_card():
    return {'cur': '--', 'old': '', 'new': '', 't0': None,
            'b0': False, 't1': False, 'pend': None, 'dirty': True}

def start_flip(ci, new):
    st = cards[ci]
    st['old'] = st['cur']; st['new'] = new
    st['t0'] = ticks_ms(); st['b0'] = False; st['t1'] = False

def request(ci, new):
    st = cards[ci]
    if st['t0'] is None:
        if new != st['cur']:
            start_flip(ci, new)
    elif new != st['new']:
        st['pend'] = new

def card_step(ci, tk):
    st = cards[ci]
    if st['t0'] is None:
        if st['dirty']:
            draw_static(ci, st['cur'])
            st['dirty'] = False
        return False
    p = ticks_diff(tk, st['t0']) / FLIP_MS
    if p >= 1:
        st['cur'] = st['new']
        st['t0'] = None
        draw_static(ci, st['cur'])
        pend = st['pend']
        st['pend'] = None
        if pend and pend != st['cur']:
            start_flip(ci, pend)
        return st['t0'] is not None
    old, new = st['old'], st['new']
    if p < 0.5:
        a = 2 * p
        hh = int(HH * math.cos(math.pi / 2 * a * a))
        half_base(ci, True, new)
        if hh >= 1:
            flap_top(old, hh)
        push(ci, True)
        if not st['b0']:
            half_base(ci, False, old)
            push(ci, False)
            st['b0'] = True
    else:
        if not st['t1']:
            half_base(ci, True, new)
            push(ci, True)
            st['t1'] = True
        b = 2 * p - 1
        hh = int(HH * math.sin(math.pi / 2 * b))
        half_base(ci, False, old)
        if hh >= 1:
            flap_bot(new, hh)
        push(ci, False)
    return True

# ---------- interfejs modulu ----------
def start():
    global buf, mvb, hfb, sfb, hb, stfb, pal_card, pal_flap, cards, adc_t
    global last_sec, last_temp, demo_t0, hdr_key
    buf = bytearray(20480)
    mvb = memoryview(buf)
    hfb = framebuf.FrameBuffer(buf, 320, 22, framebuf.RGB565)
    sfb = framebuf.FrameBuffer(buf, 320, 20, framebuf.RGB565)
    hb = framebuf.FrameBuffer(buf, CW, HH, framebuf.RGB565)
    stfb = framebuf.FrameBuffer(buf, 96, 16, framebuf.RGB565)
    pal_card = framebuf.FrameBuffer(bytearray(4), 2, 1, framebuf.RGB565)
    pal_card.pixel(0, 0, CARD); pal_card.pixel(1, 0, WHITE)
    pal_flap = framebuf.FrameBuffer(bytearray(4), 2, 1, framebuf.RGB565)
    pal_flap.pixel(0, 0, FLAP); pal_flap.pixel(1, 0, WHITE)
    adc_t = ADC(4)
    draw_scene()
    draw_header(time.gmtime(0), False, False)
    build_sprites()
    cards = [new_card(), new_card()]
    hdr_key = None
    demo_t0 = ticks_ms()
    last_sec = -2
    last_temp = ticks_ms() - 10000
    draw_status(4, "--s", 80)

def stop():
    global buf, mvb, hfb, sfb, hb, stfb, pal_card, pal_flap, cards, adc_t
    SPR.clear()
    buf = mvb = hfb = sfb = hb = stfb = pal_card = pal_flap = adc_t = None
    cards = []
    gc.collect()

def step(tk):
    global ampm, last_sec, last_temp, hdr_key
    lt = None
    if DEMO:
        tot = 9 * 60 + 58 + ticks_diff(tk, demo_t0) // 5000
        lt = (2026, 12, 31, (tot // 60) % 24, tot % 60,
              (ticks_diff(tk, demo_t0) // 1000) % 60, 0, 0)
    else:
        lt = core.now_local()

    if lt:
        h = lt[3]
        if CLOCK_24H:
            ampm = ""
        else:
            ampm = "PM" if h >= 12 else "AM"
            h = h % 12 or 12
        request(0, "%02d" % h)
        request(1, "%02d" % lt[4])
        key = (lt[2], lt[1], lt[0], core.wifi_ok())
        if key != hdr_key:
            draw_header(lt, True, key[3])
            hdr_key = key

    sec = lt[5] if lt else -1
    if sec != last_sec:
        draw_status(4, "%02ds" % sec if sec >= 0 else "--s", 80)
        last_sec = sec
    if ticks_diff(tk, last_temp) > 5000:
        draw_status(224, "%.1fC" % read_temp())
        last_temp = tk

    busy = False
    for ci in (0, 1):
        if card_step(ci, ticks_ms()):
            busy = True
    if not busy:
        time.sleep_ms(40)