"""Проверка по частям на языке человека. Результат пишет в check.txt: без текста с экрана и без личного."""
import contextlib, json, platform, re, subprocess, sys, time, traceback, types
import settings as S
from labels import L
T = lambda k, *a: L(k, S.HOME, *a)
QUIET = "--quiet" in sys.argv                            # без вопросов: микрофон проверит знакомство при первом запуске
BAD = []; LOGIN = []; SMALL = []; WARN = set(); E_ = {}; screen = lambda t: print(t, file=sys.__stdout__, flush=True)
def part(name, f):
    t = time.time()
    try:
        with contextlib.redirect_stdout(out): got = f()          # служебные строки программы - в check.txt, на экране только итог на языке человека
        say(f"[{'!' if name in WARN else 'OK'}] {T(name)}: {got} ({time.time()-t:.1f} s)")
    except Exception as e: BAD.append(T(name)); say(f"[{T('НЕТ')}] {T(name)}: {e if isinstance(e, Told) else type(e).__name__}"); traceback.print_exc(file=out)
class Told(RuntimeError):
    """Причина, понятная человеку и уже на его языке. Остальные ошибки - целиком в check.txt."""
def ears():
    from ears import Ears
    e = E_["e"] = Ears(lambda *a: types.SimpleNamespace(), None, lambda t: None)
    import tongues
    if tongues.more() and not e.second_ear.load(): SMALL.extend([1] * (e.second_ear.why == "память")); raise Told(L(tongues.DEAF.get(e.second_ear.why, tongues.DEAF["сбой"]), S.HOME))
    return T("модели загружены")
def mic():
    import numpy as np, sounddevice as sd
    try: d = sd.query_devices(kind="input")["name"]
    except Exception: raise Told(T("Микрофон недоступен. Подключи его или разреши доступ: Параметры Windows, Конфиденциальность, Микрофон"))
    if QUIET:
        a = sd.rec(16000, 16000, 1, "float32"); sd.wait()
        if np.abs(a).max() <= 0.0005: WARN.add("Микрофон")     # тишина - не «всё хорошо», но и не повод бросать установку: знакомство подскажет
        return f"{d}, " + T("сигнал есть" if np.abs(a).max() > 0.0005 else "полная тишина. Проверь, что микрофон включён и Windows разрешает к нему доступ: Параметры, Конфиденциальность, Микрофон")
    screen("\n   " + T("Через три секунды скажи: «Клод, привет, открой Spotify»")); time.sleep(3); screen(f"   >>> {T('СЛУШАЮ 6 СЕКУНД')} <<<"); a = sd.rec(int(6*16000), 16000, 1, "float32"); sd.wait(); a = a[:, 0]
    return T("услышал «{0}», громкость {1}, микрофон: {2}", E_['e'].write(a), f"{np.abs(a).max():.2f}", d)
def voice():
    import tongues
    from piper_tts import PiperVoice
    v = PiperVoice.load(tongues.voice_file(S.HOME)); word = L("Готово", S.HOME)
    if not sum(len(c.audio_int16_bytes) for c in v.synthesize(word)): raise RuntimeError("пустой звук")
    return T("звук есть")
def hands():
    from hands import Hands
    h = Hands(); h.start(); h.look(); h.p.kill(); return T("работают")
def claude():
    import queue; from brain import Brain; from hands import Hands
    def simple(why):
        WARN.add("Claude Code"); return T(why) + ". " + T("Простые команды работают и без него")
    exe = Brain.exe()
    if not exe: raise Told(T("нет Claude Code"))
    try:
        p = subprocess.run([exe, "auth", "status"], capture_output=True, timeout=20, creationflags=0x08000000)
        if Brain.trouble_kind(p.stderr.decode("utf-8", "replace")) == "network": return simple("Нет связи с Claude. Проверь интернет")
        signed = json.loads(p.stdout).get("loggedIn")
    except subprocess.TimeoutExpired: return simple("Claude не ответил вовремя")
    except (OSError, ValueError, AttributeError): signed = None
    if signed is False: LOGIN.append(1); raise Told(T("вход в Claude ещё не сделан"))
    if signed is not True: return simple("Не удалось проверить вход в Claude")
    q = queue.Queue(); b = Brain(None, Hands(), None, q.put); b.trouble = lambda t: t      # сам установщик решает, когда предлагать вход
    try:
        b.say("Проверка связи. Ответь ровно двумя буквами: OK")
        r = q.get(timeout=60)
    except queue.Empty: return simple("Claude не ответил вовремя")
    finally: b.stop(); b.http.shutdown()
    if re.fullmatch(r"\s*(?:ok|ок)[.!]?\s*", r, re.I): return T("отвечает")
    kind = Brain.trouble_kind(r)
    return simple({"network": "Нет связи с Claude. Проверь интернет", "limit": "Лимит Claude закончился", "plan": "Проверь подписку Claude", "login": "Не удалось проверить вход в Claude"}.get(kind, "Не удалось получить ответ от Claude"))
if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); out = open(S.HERE + "/check.txt", "w", encoding="utf-8")
    def say(*a): print(*a, flush=True); print(*a, file=out, flush=True)
    say(platform.platform(), sys.version.split()[0])
    for n, f in (("Распознавание речи", ears), ("Микрофон", mic), ("Голос", voice), ("Руки (Windows MCP)", hands), ("Claude Code", claude)): part(n, f)
    say(T("ИТОГ: всё работает") if not BAD else T("ИТОГ: не работает: {0}", ", ".join(BAD))); soft = {T("Микрофон"), *([T("Claude Code")] if LOGIN else []), *([T("Распознавание речи")] if SMALL else [])}; sys.exit(1 if set(BAD) - soft else 2 if LOGIN else 0)      # 2 - осталось войти в Claude. Без микрофона и с малой памятью установка всё равно удалась: что делать, сказано строкой выше
