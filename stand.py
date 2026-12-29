"""Стенд для самопочинки: помощник целиком, но без микрофона, экрана, интернета и Claude. На нём Claude воспроизводит поломку и проверяет починку.
    from stand import said, tool
    r = said("следующий пост", title="Home / X - Google Chrome", exe="chrome.exe")
        r.did - что сделано с компьютером: [("post", 1), ...];  r.claude - что ушло Claude;  r.spoke - что сказал вслух;  r.state - «сон», «слушаю», «работаю»
    said("говорил с другом и вдруг привет клод", state="сон").state == "слушаю"
    said(["первая фраза", "вторая"]) - фразы подряд, second="..." - как расслышала вторая модель, playing="Исполнитель - Трек" - играет Spotify
    r = tool("do", {"steps": [{"action": "volume", "text": "+10"}]}, title=..., exe=..., items={5: ("кнопка", "Готово", (100, 200))}, say_yes=False)
        r.out - ответ инструмента, r.error - текст ошибки, r.asked - какие вопросы задал, r.did - нажатия и команды"""
import types
import numpy as np
import admin, answer, brain, ears, settings as S, tongues
admin.wake, admin.setup = lambda force=False: False, lambda off=False, wait=0: False      # на стенде Windows ни о чём не спрашиваем

class PC:
    """Компьютер понарошку: всё, что с ним сделали, лежит в did."""
    def __init__(self, title="Рабочий стол", exe="explorer.exe", windows=(), playing=""):
        self.did = []; self.top = (1, title, exe); self.rest = list(windows) + ([(9, playing or "Spotify Premium", "spotify.exe")] if playing or not any("spotify" in w[2] for w in windows) else [])
    def windows(self): return [self.top] + self.rest
    def active(self): return self.top[0], self.top[2]
    def title(self): return self.top[0], self.top[1]
    def rect(self): return [0, 0, 1920, 1080]
    def is_browser(self): return self.top[2] in ("chrome.exe", "msedge.exe", "firefox.exe", "brave.exe")
    def level(self): return 50, False
    def find_app(self, n): return None
    def local(self, t): return None
    def under(self, x, y): return None
    def typed(self, t): self.did.append(("typed", t)); return True
    def holds(self, t): return True
    text = None                                                 # что сейчас набрано в поле
    def grab(self): return self.text
    def snap(self): return b"", 1.0, (0, 0), None
    def differs(self, a, b): return True
    def changed(self, was, sec=1): return True
    def front(self, exe=None, sec=0): return True
    def __getattr__(self, n):
        if n.startswith("__"): raise AttributeError(n)
        def f(*a, **k): self.did.append((n, *a)); return None
        return f
class Mind:
    """Вместо Claude: только запоминает, что ему передали."""
    def __init__(self, *a): self.heard = []; self.stopped = False; self.limits = {}; self.lock = __import__("threading").Lock()
    def start(self): self.stopped = False
    def stop(self): self.stopped = True
    def say(self, t): self.heard.append(t)
class Ear:
    """Вместо модели речи: «слышит» заданный текст."""
    def __init__(self): self.text = ""
    def recognize(self, a, **k): return self.text
def _ears(pc, spoke):
    real = answer.VAD, __import__("onnx_asr").load_model
    ears.VAD = answer.VAD = lambda: types.SimpleNamespace(reset=lambda: None); __import__("onnx_asr").load_model = lambda *a, **k: Ear()
    try: e = ears.Ears(Mind, pc, spoke.append); e.kept = lambda a, t: None; return e      # фразы со стенда к последним фразам Хозяина не примешиваем
    finally: answer.VAD, __import__("onnx_asr").load_model = real; ears.VAD = answer.VAD
def said(text, state="слушаю", title="Рабочий стол", exe="explorer.exe", windows=(), playing="", second=None):
    pc = PC(title, exe, windows, playing); spoke = []; e = _ears(pc, spoke); e.talk = spoke.append; e.set(state)
    for t in [text] if isinstance(text, str) else text:
        e.asr.text, e.asr2.text = t, second or t; e.phrase(np.zeros(int(16000 * max(1.0, min(20, len(t.split()) * 0.4))), np.float32))
        if e.hold is not None: a, e.hold = e.hold, None; e.task(e.held, a)
    return types.SimpleNamespace(did=pc.did, claude=e.brain.heard, lang=e.lang, spoke=spoke, state=e.state, shown=e.history)
def tool(name, args, title="Рабочий стол", exe="explorer.exe", windows=(), playing="", items=None, say_yes=False, typed=""):
    pc = PC(title, exe, windows, playing); asked = []
    hands = types.SimpleNamespace(items={i: {"kind": k, "name": n, "xy": xy, "meta": ""} for i, (k, n, xy) in (items or {}).items()}, stat="", look=lambda: None, screen=lambda: "экран", tool=lambda n, **k: (pc.did.append((n, k)), ("ок", []))[1])
    b = brain.Brain(pc, hands, lambda *a: (asked.append(a[0]), say_yes)[1], lambda t: None); b.typed = typed; pc.text = typed or None; r = types.SimpleNamespace(did=pc.did, asked=asked, out="", error="")
    try: r.out = b.act(name, args)
    except RuntimeError as e: r.error = str(e)
    finally: b.http.shutdown()
    return r
