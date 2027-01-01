import gc, sys, time
from utime import ticks_ms, ticks_diff
import core

CLOCKS = ("santa", "flip")      # kolejnosc przelaczania dotykiem

core.clear()
core.message("Laczenie z Wi-Fi...")
core.sync()

mod = None

def load(i):
    global mod
    if mod is not None:
        mod.stop()
        sys.modules.pop(mod.__name__, None)
        mod = None
    gc.collect()
    core.clear()
    core.message("Ladowanie...")
    mod = __import__(CLOCKS[i])
    core.clear()
    mod.start()

idx = 0
load(idx)
t_touch = ticks_ms()

while True:
    tk = ticks_ms()
    core.tick()
    if core.touched() and ticks_diff(tk, t_touch) > 600:
        t_rel = ticks_ms()
        while core.touched() and ticks_diff(ticks_ms(), t_rel) < 2000:
            time.sleep_ms(20)
        idx = (idx + 1) % len(CLOCKS)
        load(idx)
        t_touch = ticks_ms()
        continue
    mod.step(tk)