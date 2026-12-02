"""Synthesize the demo's original SFX (no third-party samples): whoosh, click, pop, thud, rise."""
import sys, wave
from pathlib import Path
import numpy as np

SR = 48000
OUT = Path(__file__).resolve().parent / "video" / "public" / "sfx"
OUT.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(7)


def save(name, x, gain=0.8):
    x = x / (np.max(np.abs(x)) + 1e-9) * gain
    y = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    st = np.stack([y, y], axis=1)
    with wave.open(str(OUT / f"{name}.wav"), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(st.tobytes())


def env(n, a, r):
    t = np.arange(n) / SR
    e = np.minimum(1, t / a) * np.exp(-np.maximum(0, t - a) / r)
    return e


def lowpass(x, cut):  # one-pole, time-varying cutoff array allowed
    y = np.zeros_like(x); prev = 0.0
    cut = np.broadcast_to(cut, x.shape)
    for i in range(len(x)):
        a = 1 - np.exp(-2 * np.pi * cut[i] / SR)
        prev += a * (x[i] - prev); y[i] = prev
    return y


# whoosh: band-swept noise, 0.45 s
n = int(0.45 * SR); t = np.arange(n) / SR
noise = rng.standard_normal(n)
sweep = 300 + 5200 * np.sin(np.pi * t / t[-1]) ** 2
w = lowpass(noise, sweep) - lowpass(noise, sweep * 0.25)
w *= np.sin(np.pi * t / t[-1]) ** 1.5
save("whoosh", w, 0.55)

# click: short filtered tick
n = int(0.05 * SR); t = np.arange(n) / SR
c = np.sin(2 * np.pi * 2400 * t) * np.exp(-t / 0.006) + 0.4 * rng.standard_normal(n) * np.exp(-t / 0.002)
save("click", c, 0.5)

# pop (accept): two-tone bright blip
n = int(0.28 * SR); t = np.arange(n) / SR
p = (np.sin(2 * np.pi * 880 * t) * np.exp(-t / 0.05) + 0.7 * np.sin(2 * np.pi * 1320 * t) * np.exp(-(t - 0.07).clip(0) / 0.08) * (t > 0.07))
save("accept", p, 0.5)

# thud (reject): low pitch-drop + soft noise
n = int(0.5 * SR); t = np.arange(n) / SR
f = 160 * np.exp(-t / 0.15) + 55
th = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.18) + 0.15 * lowpass(rng.standard_normal(n), 600) * np.exp(-t / 0.05)
save("reject", th, 0.7)

# rise (logo): airy upward tone with shimmer, 1.4 s
n = int(1.4 * SR); t = np.arange(n) / SR
f = 220 * 2 ** (t / t[-1] * 1.0)
r = (np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.5 * np.sin(2 * np.pi * np.cumsum(f * 1.5) / SR)) * (t / t[-1]) ** 1.5 * np.exp(-np.maximum(0, t - 1.2) / 0.08)
r += 0.2 * lowpass(rng.standard_normal(n), 4000) * (t / t[-1]) ** 2
save("rise", r, 0.45)

# tick (kinetic text / stats): tiny soft tick
n = int(0.03 * SR); t = np.arange(n) / SR
save("tick", np.sin(2 * np.pi * 3200 * t) * np.exp(-t / 0.004), 0.3)
print("sfx written to", OUT)
