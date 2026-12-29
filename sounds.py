"""Мягкие звуки вместо слов: проснулся, готово, остановился, уснул. Считаются кодом при первом запуске, файлов нет.
Тембр - войлочный молоточек: плавное начало, тёплые нижние ноты, долгое угасание, без резких верхов."""
import functools, io, threading, wave
import numpy as np
RATE, LOUD = 44100, 0.17
D4, G4, A4, D5 = 293.66, 392.0, 440.0, 587.33
# (нота, когда начинается, сколько звучит, громкость)
TUNES = {"on": ((D4, 0.0, 0.55, 0.8), (A4, 0.13, 0.75, 1.0)), "ok": ((D5, 0.0, 0.42, 0.62), (G4, 0.0, 0.5, 0.55)), "stop": ((G4, 0.0, 0.4, 0.85),), "off": ((A4, 0.0, 0.6, 0.85), (D4, 0.2, 1.1, 1.0))}
def note(f, sec):
    """Одна нота: основной тон и чуть-чуть обертонов, верхние гаснут быстрее."""
    t = np.arange(int(RATE * sec)) / RATE; rise = np.sin(np.minimum(t / 0.022, 1) * np.pi / 2) ** 2; fall = np.minimum((sec - t) / 0.09, 1)
    return sum(a * np.sin(2 * np.pi * f * k * t) * np.exp(-t * d / sec) for k, a, d in ((1, 1.0, 4.2), (2, 0.16, 8.0), (3, 0.045, 13.0))) * rise * fall
@functools.lru_cache(None)
def sound(kind):
    """Звук целиком в формате WAV, с лёгким эхом комнаты."""
    tune = TUNES[kind]; x = np.zeros(int(RATE * (max(at + sec for _, at, sec, _ in tune) + 0.25)))
    for f, at, sec, loud in tune: i = int(at * RATE); y = note(f, sec) * loud; x[i:i + len(y)] += y
    for ms, k in ((41, 0.16), (73, 0.10), (113, 0.06)): n = int(RATE * ms / 1000); x[n:] += k * x[:-n]
    x = np.convolve(x, np.hanning(17) / np.hanning(17).sum(), "same"); x[-2000:] *= np.linspace(1, 0, 2000); x *= LOUD / np.abs(x).max(); b = io.BytesIO()
    with wave.open(b, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes((x * 32767).astype(np.int16).tobytes())
    return b.getvalue()
def play(kind):
    """Сыграть и не ждать."""
    def go():
        import winsound
        try: winsound.PlaySound(sound(kind), winsound.SND_MEMORY | winsound.SND_NODEFAULT)
        except RuntimeError as e: print("звук:", e, flush=True)
    threading.Thread(target=go, daemon=True).start()
