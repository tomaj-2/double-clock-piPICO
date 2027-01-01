import time, network, ntptime, framebuf
from machine import Pin, SPI
from utime import ticks_ms, ticks_diff
from secrets import NETWORKS

SPI_ID, SCK, MOSI, MISO = 1, 10, 11, 12
CS, DC, RST, BL = 9, 8, 15, 13
TP_CS, TP_IRQ, SD_CS = 16, 17, 22
MADCTL = 0xA0
INVERT = True
SPI_BAUD = 40_000_000
W, H = 320, 240

def rgb(r, g, b):
    c = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
    return ((c & 0xFF) << 8) | (c >> 8)

class ST7789:
    def __init__(self):
        Pin(TP_CS, Pin.OUT, value=1)
        Pin(SD_CS, Pin.OUT, value=1)
        self.spi = SPI(SPI_ID, baudrate=SPI_BAUD, polarity=0, phase=0,
                       sck=Pin(SCK), mosi=Pin(MOSI), miso=Pin(MISO))
        self.cs = Pin(CS, Pin.OUT, value=1)
        self.dc = Pin(DC, Pin.OUT, value=0)
        self.rst = Pin(RST, Pin.OUT, value=1)
        Pin(BL, Pin.OUT, value=1)
        self.rst(0); time.sleep_ms(50); self.rst(1); time.sleep_ms(120)
        self.cmd(0x01); time.sleep_ms(150)
        self.cmd(0x11); time.sleep_ms(120)
        self.cmd(0x3A, b'\x55')
        self.cmd(0x36, bytes([MADCTL]))
        self.cmd(0x21 if INVERT else 0x20)
        self.cmd(0x13)
        self.cmd(0x29); time.sleep_ms(20)

    def cmd(self, c, data=None):
        self.cs(0); self.dc(0); self.spi.write(bytes([c]))
        if data:
            self.dc(1); self.spi.write(data)
        self.cs(1)

    def blit(self, buf, x, y, w, h):
        self.cmd(0x2A, bytes([x >> 8, x & 255, (x + w - 1) >> 8, (x + w - 1) & 255]))
        self.cmd(0x2B, bytes([y >> 8, y & 255, (y + h - 1) >> 8, (y + h - 1) & 255]))
        self.cs(0); self.dc(0); self.spi.write(b'\x2C')
        self.dc(1); self.spi.write(buf); self.cs(1)

disp = ST7789()

# ---------- dotyk (przerwanie XPT2046, aktywne niskim) ----------
_irq = Pin(TP_IRQ, Pin.IN, Pin.PULL_UP)

def touched():
    return _irq.value() == 0

# ---------- czas ----------
base_s, t0 = 0, 0
synced = False
last_sync = ticks_ms()
wlan = network.WLAN(network.STA_IF)

def wifi_connect():
    wlan.active(True)
    if wlan.isconnected():
        return True
    for ssid, pw in NETWORKS:
        wlan.connect(ssid, pw)
        for _ in range(150):
            if wlan.isconnected():
                return True
            time.sleep_ms(100)
    return False

def sync():
    global base_s, t0, synced, last_sync
    last_sync = ticks_ms()
    if not wifi_connect():
        return False
    ntptime.host = "pool.ntp.org"
    ok = False
    for _ in range(3):
        try:
            ntptime.settime()
            ok = True
            break
        except Exception:
            time.sleep(1)
    if not ok:
        return False
    s = time.time()
    while time.time() == s:
        pass
    base_s, t0 = time.time(), ticks_ms()
    synced = True
    last_sync = ticks_ms()
    return True

def tick():
    if ticks_diff(ticks_ms(), last_sync) > (3600_000 if synced else 30_000):
        sync()

def utc_ms():
    return base_s * 1000 + ticks_diff(ticks_ms(), t0)

def _last_sunday(y, m):
    wd = time.gmtime(time.mktime((y, m, 31, 1, 0, 0, 0, 0)))[6]
    return 31 - ((wd + 1) % 7)

def local(utc_s):
    y = time.gmtime(utc_s)[0]
    a = time.mktime((y, 3, _last_sunday(y, 3), 1, 0, 0, 0, 0))
    b = time.mktime((y, 10, _last_sunday(y, 10), 1, 0, 0, 0, 0))
    return time.gmtime(utc_s + (7200 if a <= utc_s < b else 3600))

def now_local():
    return local(utc_ms() // 1000) if synced else None

def wifi_ok():
    return wlan.isconnected()

# ---------- pomocnicze rysowanie ----------
_glyph = framebuf.FrameBuffer(bytearray(8), 8, 8, framebuf.MONO_HLSB)

def text2(fb, s, x, y, c):
    for ch in s:
        _glyph.fill(0)
        _glyph.text(ch, 0, 0, 1)
        for yy in range(8):
            for xx in range(8):
                if _glyph.pixel(xx, yy):
                    fb.fill_rect(x + xx * 2, y + yy * 2, 2, 2, c)
        x += 16

def clear():
    z = bytearray(W * 20 * 2)
    for y in range(0, H, 20):
        disp.blit(z, 0, y, W, 20)

def message(s):
    b = bytearray(W * 16 * 2)
    f = framebuf.FrameBuffer(b, W, 16, framebuf.RGB565)
    text2(f, s, 10, 0, rgb(255, 255, 255))
    disp.blit(b, 0, 112, W, 16)