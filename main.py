"""Запуск: 2-start.bat"""
import os, queue, sys, threading, time, traceback
AUTO = "--auto" in sys.argv                             # запущен вместе с Windows
if AUTO: os.environ["HF_HUB_OFFLINE"] = "1"; time.sleep(15)       # модели уже на диске, интернет не нужен; не мешаем Windows загрузиться
import settings as S
LOG = open(S.HERE + "/log.txt", "a", encoding="utf-8", buffering=1); MARK = [LOG.tell()]
SEEN = os.path.join(S.HERE, "backup", "learned.txt")     # до какого места журнала опыт уже разобран
if sys.stdout is None or sys.executable.lower().endswith("pythonw.exe"): sys.stdout = sys.stderr = LOG
import autostart
AGAIN = os.path.join(S.HERE, "backup", "again")          # его запустили снова, пока он дочинивал себя после выключения
if not autostart.alone(): os.makedirs(os.path.dirname(AGAIN), exist_ok=True); open(AGAIN, "w").close(); print("уже запущен, вторая копия закрылась", flush=True); os._exit(0)
if os.path.exists(AGAIN): os.remove(AGAIN)
import faulthandler; CRASH = open(S.HERE + "/crash.txt", "w", encoding="utf-8"); faulthandler.enable(CRASH)      # если упадёт сама Windows-часть, здесь останется место падения
import sounddevice as sd
from brain import Brain
from ears import Ears, RATE
from hands import Hands
import pc as pcs
from pc import PC
import answer, craft, direct, hello, lessons, live, repair, routes, share, stress, tongues, update
from PySide6 import QtCore, QtGui, QtWidgets
from ui_window import Window
from labels import W

ui, says, HUSH, AUDIO = queue.Queue(), queue.Queue(), threading.Event(), threading.Lock()
def show(s, t=""):
    ui.put((s, t))
    if True: print(time.strftime("%H:%M:%S"), s, "|", t[:200].replace("\n", " / "), flush=True)      # журнал log.txt, только на этом компьютере

LCID = {"ru": "419", "uk": "422", "en": "409;809", "es": "C0A;80A;40A", "fr": "40C;C0C", "de": "407;C07;807", "it": "410", "pl": "415", "pt": "816;416"}
def voice():
    """Голоса Piper, работают на ноутбуке. Грузится голос домашнего языка, остальные - когда на них заговорили. Не загрузился - голос Windows на том же языке. Русский голос читает только русское."""
    try:
        import numpy as np
        from piper_tts import PiperVoice
        others = {}
        def other(lang):
            with TUNE:
                f = tongues.voice_file(lang)
                if lang not in others and os.path.exists(f):
                    t0 = time.time(); others[lang] = stress.native(PiperVoice.load(f), lang) if lang in ("ru", "uk", "de") else PiperVoice.load(f); print(f"голос: {tongues.VOICES[lang]}, {time.time()-t0:.1f} c", flush=True)
                    for old in list(others)[:-3]: del others[old]       # держим в памяти не больше трёх
                return others.get(lang)
        if other(S.HOME) is None: print("голос: нет файла для", S.HOME, flush=True)
        LIVE["voice"] = other
        def piper(text, lang):
            who = other(lang) or (other(S.HOME) if S.HOME != "ru" else None)
            if who is None: return False
            for c in who.synthesize(tongues.readable(text, lang)):               # звуком управляет только этот поток: остановка из чужого потока роняла программу
                if HUSH.is_set(): return True
                a = np.frombuffer(c.audio_int16_bytes, np.int16); n = c.sample_rate // 20
                with AUDIO, sd.OutputStream(samplerate=c.sample_rate, channels=1, dtype="int16") as o:
                    if "line" in LIVE: LIVE["line"].played(a / 32768, c.sample_rate)
                    for i in range(0, len(a), n):
                        if HUSH.is_set(): o.abort(); return True
                        win.voice(float(np.sqrt(np.mean((a[i:i + n] / 32768.0) ** 2)))); o.write(a[i:i + n].reshape(-1, 1))
            return True
    except Exception as e: print("голос Windows, потому что:", e, flush=True); piper = lambda text, lang: False
    sapi = []
    def windows(text, lang):
        """Голос самой Windows на нужном языке. Такого нет - молчим: слова видны на карточке."""
        import comtypes, comtypes.client
        if not sapi: comtypes.CoInitialize(); sapi.append(comtypes.client.CreateObject("SAPI.SpVoice"))
        w = sapi[0]; have = next((v for c in LCID.get(lang, "").split(";") if c and (v := w.GetVoices("Language=" + c)).Count), None)
        if have is None: print("голос: в Windows нет голоса для", lang, flush=True); return
        w.Voice = have.Item(0); w.Speak(text, 1)
        while not w.WaitUntilDone(60):
            if HUSH.is_set(): w.Speak("", 3); break
    while True:
        text, lang, ev = says.get()
        try: piper(text, lang) or windows(text, lang)
        except Exception: traceback.print_exc()
        ev.set()
def beep(kind):                                         # короткий звук вместо слов
    import sounds
    sounds.play(kind)
hush = HUSH.set                                         # оборвать речь на полуслове
def speak(t):
    HUSH.clear(); ev = threading.Event(); line = LIVE.get("line"); line and line.saying(t)
    try: says.put((t, tongues.voice_for(t, LIVE["ears"].lang if "ears" in LIVE else S.HOME), ev)); ev.wait(30); time.sleep(0.15)
    finally: line and line.saying("")

class Moved(Exception):
    """Windows сменила главный микрофон."""
def drain(q):
    while not q.empty(): q.get_nowait()
def nomic(ears):
    """Микрофона нет: сказать причину на карточке, а не молчать."""
    if hello.first(os.path.exists(SEEN)) and not ears.hello.on and not LIVE.get("up"): ears.hello.start()
    if ears.hello.on: return ears.hello.lost()
    if ears.state in ("сон", "слушаю"): show("ошибка", W("Микрофон недоступен. Подключи его или разреши доступ: Параметры Windows, Конфиденциальность, Микрофон"))
def arms(hands):
    """Руки запускаются секунд пятнадцать, а на занятом компьютере дольше. Если в это время Windows показала своё тёмное окно с вопросом, они закрываются: просто запустить ещё раз."""
    for n in range(3):
        try: return hands.start()
        except (RuntimeError, OSError) as e: print("руки:", str(e)[:120] + (", запускаю ещё раз" if n < 2 else ""), flush=True); time.sleep(5)
class Reopen(Exception): pass
def stumbled(trips, now):
    trips[:] = [t for t in trips if now - t < 60] + [now]
    if len(trips) == 6: raise Reopen
    if len(trips) > 6: raise RuntimeError("слух не восстановился")
def listen():
    try:
        show("загрузка", "Ещё несколько секунд..."); pc, hands = PC(), Hands()
        threading.Thread(target=arms, args=(hands,), daemon=True).start()
        line = LIVE["line"] = answer.Line(); ears = Ears(lambda *a: Brain(pc, hands, *a), pc, speak, line.screen(show), beep, line); line.wire(ears); ears.brain.wire(line.ask, ears.done, ears.step); ears.brain.proof = line.said_send; q = queue.Queue(); LIVE["ears"] = ears; ears.hush = hush; ears.direct = LIVE["direct"] = direct.Direct(ears); ears.direct.leave = lambda: ui.put(("exit",)); ears.direct.shown = lambda t: setattr(win, "due", t); ears.brain.on_limit = lambda t: show("заметка", t); threading.Thread(target=lambda: (pc.store(), routes.warm()), daemon=True).start()
        ears.level = lambda v: setattr(win, "level", v)
        def second():                                   # не включилась - сказать сразу, а не ждать, пока он начнёт путать слова
            if tongues.more() and not line.third.load() and tongues.deaf(line.third.why): ui.put(("новость", tongues.DEAF[line.third.why]))
        threading.Timer(4, second).start()
        def later():
            """Починка отложена до сброса лимита: один будильник на это время, а не постоянные проверки."""
            at = repair.retry_at(ears.brain.limits); wait = at - time.time() + 60
            if not 0 < wait < 8 * 86400: return
            if LIVE.get("later") and LIVE.get("reset") != at: LIVE.pop("later").cancel()
            LIVE["reset"] = at
            if not LIVE.get("later"): LIVE["later"] = t = threading.Timer(wait, lambda: (LIVE.pop("later", None), ears.state == "сон" and learn())); t.daemon = True; t.start()
        def learn():                                    # после «отбой»: работа над ошибками, потом починка кода
            if WAIT.locked(): return
            with WAIT: FIXING.acquire()                       # починка из разговора ещё идёт: дождаться её. Пока это идёт, выключение тоже подождёт
            try:
                start, MARK[0] = MARK[0], LOG.tell(); lessons.learn(start); repair.write(SEEN, str(MARK[0])); threading.Thread(target=share.nightly, daemon=True).start()      # помощь автору: только с согласия и только во сне
                with open(S.HERE + "/log.txt", encoding="utf-8", errors="replace") as f: f.seek(start); text = f.read()
                new = False
                for n in range(8):                      # не всё вышло с первого раза - пробует ещё, другим способом
                    if n and not ears.brain.refresh_limits(): break
                    if n and (CLOSING.is_set() or ears.state != "сон"): break
                    ok = repair.repair(text, ears.brain.limits)
                    if ok is None: later(); break           # лимита мало: вернуться, когда сбросится
                    if ok and (CLOSING.is_set() or not LIVE["live"].apply()): new = True
                    if CLOSING.is_set() or ears.state != "сон" or not repair.waiting(): break
                if not new and not LIVE["live"].restart: return
                if CLOSING.is_set(): return             # новая версия включится при следующем запуске
                LIVE["live"].restart = True
                for _ in range(10):
                    time.sleep(1)
                    if ears.state != "сон" or craft.busy(): return    # не перезапускаться посреди разговора: в другой раз, когда уснёт
                print(time.strftime("%H:%M:%S"), "перезапуск после починки", flush=True); LIVE["direct"].carry(); stay(); LOG.flush(); os._exit(7)
            except Exception: traceback.print_exc()
            finally: FIXING.release()
        def turned(l):
            win.lang = l
            if "voice" in LIVE: threading.Thread(target=LIVE["voice"], args=(l,), daemon=True).start()
        def fresh(quiet=False):
            """Поставить новую версию и перезапуститься. Не завелась - сторож вернёт прежнюю. quiet - сам, пока спит: молча."""
            if not update.look(): return "Новее версии нет."
            def go():
                with FIXING:
                    try: update.go(); ok = True
                    except Exception: traceback.print_exc(); ok = False
                    if not ok:
                        if not quiet: ears.talk("Обновиться не вышло, работаю на прежней версии.")
                        return
                    while ears.speaking or ears.state in ("работаю", "вопрос") or craft.busy() or quiet and ears.state != "сон": time.sleep(0.3)
                    if CLOSING.is_set(): return                  # человек выключил программу: новая версия включится при следующем запуске
                    print(time.strftime("%H:%M:%S"), "перезапуск после обновления", flush=True); LIVE["direct"].carry(); stay(); LOG.flush(); os._exit(7)
            if quiet: return go()
            threading.Timer(3, go).start(); return "Обновляюсь, вернусь через минуту."
        def news():
            """Вышла ли новая версия. Разрешено обновляться самому - ставит во сне; нет или не вышло - один раз показывает уведомление Windows."""
            v = update.look()
            if not v: return
            LIVE["new"] = v; tried, told = os.path.join(S.HERE, "backup", "tried.txt"), os.path.join(S.HERE, "backup", "told.txt")
            if S.ME.get("auto_update") and repair.read(tried).strip() != v:
                calm = 0
                while calm < 60: time.sleep(1); calm = calm + 1 if ears.state == "сон" and not craft.busy() and not FIXING.locked() and not CLOSING.is_set() else 0      # минута тишины
                repair.write(tried, v); print("обновляюсь сам до", v, flush=True); fresh(True)      # вышло - сюда уже не вернёмся
            if repair.read(told).strip() != v: repair.write(told, v); ui.put(("новость", W("Вышла версия {0}", v))); print("есть новая версия:", v, flush=True)
        def watch():
            if not S.ME.get("dev"): update.keep_base()
            d = repair.pending()
            if d.get("update") == S.VERSION and not d.get("said"): d["said"] = True; repair.write(repair.NEW, repair.json.dumps(d)); ui.put(("новость", W("Обновился до версии {0}", S.VERSION)))
            while True:
                try: news()
                except Exception: traceback.print_exc()
                time.sleep(12 * 3600)
        pc.update = fresh; LIVE["fresh"] = fresh; threading.Timer(60, watch).start()
        ears.on_lang = turned; craft.ears = ears; LIVE["live"] = live.Live(ears, FIXING, lambda: MARK[0], CLOSING); LIVE["live"].redraw = redraw; ears.on_sleep = learn; pc.clear = win.clear; pc.go = lambda u: routes.site(pc, hands, u)
        old = repair.read(SEEN).strip()
        if old.isdigit() and int(old) < MARK[0] - 300:  # прошлый разговор оборвался, не дойдя до «отбой»: разобрать сейчас
            MARK[0] = int(old); old = ""; threading.Timer(20, lambda: ears.state == "сон" and learn()).start()
        elif repair.waiting(): threading.Timer(20, lambda: ears.state == "сон" and learn()).start()         # прошлую починку прервали: начать заново
        trips = []; ears.hello = hello.Hello(ears, show); old = os.path.exists(SEEN)
        repair.alive()                                          # программа поднялась. Микрофона может ещё не быть: это не повод возвращать прежнюю версию
        while True:
            while CLOSING.is_set(): time.sleep(0.3)             # выключают, а починка ещё идёт: микрофон уже закрыт
            try:
                with sd.RawInputStream(samplerate=RATE, blocksize=1600, dtype="int16", channels=1, callback=lambda d, *a: q.put((time.monotonic(), bytes(d)))):
                    ears.hello.on or show(ears.state, W("скажи «Клод, привет»") if ears.state == "сон" else ""); ears.hello.back()
                    if not LIVE.get("up"): LIVE["up"] = True; ears.direct.resume(); hello.first(old) and not ears.hello.on and ears.hello.start()      # назначенное выключение переживает только перезапуск самой программы
                    mic, n = pcs.microphone(), 0
                    while True:
                        at, x = q.get(timeout=5); n += 1
                        if n % 30 == 0 and (now := pcs.microphone()) and mic and now != mic: raise Moved(now)      # подключили или отключили наушники: Windows сменила главный микрофон, идём за ней
                        if CLOSING.is_set(): drain(q); break
                        try: line.take(x, ears.hello.feed if ears.hello.on else ears.feed, at)      # идёт вопрос - слушает только line
                        except Exception as e:          # ошибка на одной фразе не должна лишать его слуха насовсем
                            traceback.print_exc(); stumbled(trips, time.monotonic())
                            ears.recover(); ears.brain.crashed(e)
            except Reopen:
                print("сбой слуха, открываю микрофон заново", flush=True); drain(q); ears.lost_ear(); ears.recover()
                with AUDIO: sd._terminate(); sd._initialize()
            except Moved:
                print("микрофон сменился, слушаю новый", flush=True); drain(q); ears.lost_ear()
                with AUDIO: sd._terminate(); sd._initialize()
            except (sd.PortAudioError, queue.Empty) as e:       # сразу после входа в Windows или после отключения наушников микрофона может не быть
                print("микрофон недоступен, жду:", e, flush=True); ears.lost_ear(); nomic(ears); time.sleep(2 if LIVE.get("up") else 5); drain(q)
                with AUDIO: sd._terminate(); sd._initialize()
    except Exception:
        traceback.print_exc(); show("ошибка", W("Запуск не удался, подробности в log.txt"))
        if not CLOSING.is_set(): ui.put(("fatal",))

def bye():
    """Выключение. Если Claude как раз чинит код, окно прячется сразу, а починка доводится до конца."""
    craft.cancel(); "direct" in LIVE and LIVE["direct"].drop(); ears = LIVE.get("ears"); talked = ears is not None and ears.state != "сон"
    print(time.strftime("%H:%M:%S"), "выключаюсь" + (", сначала закончу разбор и починку" if FIXING.locked() or talked else ""), flush=True)
    if not FIXING.locked() and not talked: return app.quit()
    CLOSING.set(); win.hide(); win.grip.hide(); tray.hide()
    def rest():
        if talked: ears.sleep(); time.sleep(0.5)         # выключил посреди разговора, без «отбой»: разобрать его сейчас
        while FIXING.locked():
            time.sleep(0.5)
            if os.path.exists(AGAIN): os.remove(AGAIN); CLOSING.clear(); ui.put(("вернись", "")); print(time.strftime("%H:%M:%S"), "запустили снова, остаюсь", flush=True); return
        LOG.flush(); os._exit(0)
    threading.Thread(target=rest, daemon=True).start()
SPOT = os.path.join(S.HERE, "backup", "spot.json")
def stay():
    """Перезапуск после починки - для человека не новый запуск: шар должен остаться там, куда его поставили."""
    if win.at is not None: repair.write(SPOT, repair.json.dumps({"x": win.at.x(), "y": win.at.y(), "t": time.time()}))
def stood():
    """Обычный запуск - обычное место; только что был перезапуск - прежнее."""
    try:
        d = repair.json.loads(repair.read(SPOT) or "{}"); os.path.exists(SPOT) and os.remove(SPOT)
        if d and 0 <= time.time() - d["t"] < 600: win.drag(QtCore.QPoint(d["x"], d["y"]))
    except Exception: traceback.print_exc()
CLOSING = threading.Event()
LIVE = {}; TUNE = threading.Lock(); FIXING, WAIT = threading.Lock(), threading.Lock()
app = QtWidgets.QApplication(sys.argv); app.setQuitOnLastWindowClosed(False); win = Window(); stood(); win.show()
icon = QtGui.QIcon(os.path.join(S.HERE, "ui", "orb.ico")); tray = QtWidgets.QSystemTrayIcon(icon); menu = QtWidgets.QMenu()
def bed():
    if "ears" in LIVE and LIVE["ears"].state != "сон": threading.Thread(target=LIVE["ears"].sleep, daemon=True).start()
nap = menu.addAction(tongues.tr("Усыпить", S.HOME), bed); menu.addAction(tongues.tr("Выключить полностью", S.HOME), bye); autostart.first()
def newer():
    if "new" in LIVE: threading.Thread(target=lambda: LIVE["ears"].talk(LIVE["fresh"]()), daemon=True).start()
renew = menu.addAction("", newer); renew.setVisible(False); tray.messageClicked.connect(newer)
menu.aboutToShow.connect(lambda: (renew.setVisible("new" in LIVE), renew.setText(tongues.tr(W("Обновить до {0}", LIVE.get("new")), S.HOME))))      # пункт виден, только когда есть что ставить
menu.aboutToShow.connect(lambda: nap.setEnabled("ears" in LIVE and LIVE["ears"].state != "сон"))
tray.setContextMenu(menu); tray.setToolTip(f"{S.TITLE} {S.VERSION}"); tray.show()
def pump():
    while not ui.empty():
        x = ui.get()
        if x[0] == "вернись": win.show(); tray.show()
        elif x[0] == "exit": bye()
        elif x[0] == "fatal": app.exit(1)
        elif x[0] == "окошко":
            try: new_window(); x[2].append(1)
            except Exception: traceback.print_exc()
            x[1].set()
        elif x[0] == "новость": tray.showMessage(S.TITLE, str(tongues.tr(x[1], S.HOME)) + ("" if not x[1].startswith("Вышла") else ". " + tongues.tr("Скажи «обновись» или нажми сюда. Всё, чему я научился у тебя, останется", S.HOME) + "."), icon, 15000)
        else: win.put(*x)
def redraw():
    """Починили окошко: пересоздать его из нового кода прямо сейчас. Зовётся из чужого потока."""
    done, ok = threading.Event(), []; ui.put(("окошко", done, ok)); done.wait(8); return bool(ok)
def new_window():
    global win
    import importlib, ui_window
    old, was = win, dict(ui_window.__dict__)
    try:
        importlib.reload(ui_window); w = ui_window.Window()
        for k in ("heard", "state", "main", "sub", "level", "lv", "bars", "angle", "h", "w", "fade", "col", "until", "loud", "said_at", "out", "note", "due", "head", "since", "woke"):
            if hasattr(old, k): setattr(w, k, getattr(old, k))
        if old.at is not None: w.drag(old.at)
        w.measure(); im = QtGui.QImage(w.size(), QtGui.QImage.Format_ARGB32_Premultiplied); p = QtGui.QPainter(im)      # пробный рисунок: ошибка видна до замены
        try: w.draw(p)
        finally: p.end()
        w.tick()
    except Exception: ui_window.__dict__.clear(); ui_window.__dict__.update(was); raise
    win = w; old.timer.stop(); old.grip.hide(); old.hide(); old.grip.deleteLater(); old.deleteLater(); win.show()
    if "ears" in LIVE: LIVE["ears"].pc.clear = win.clear
timer = QtCore.QTimer(); timer.timeout.connect(pump); timer.start(40)
for f in (voice, listen): threading.Thread(target=f, daemon=True).start()
code = app.exec(); LOG.flush(); os._exit(code)
