"""Починка прямо в разговоре. Хозяин пожаловался - Claude в фоне чинит код, новая версия включается на ходу, без перезапуска.
Если сбой связан с починкой, прежняя версия возвращается сама. Самопочинка этот файл менять не может."""
import ast, importlib, inspect, json, os, re, sys, textwrap, threading, time, traceback
import lessons, repair
HOT = ("settings", "labels", "match", "feed", "commands", "stress", "tongues", "hands", "pc", "routes", "brain", "ears")      # порядок важен: сначала те, от кого зависят другие
say = lambda *a: print(time.strftime("%H:%M:%S"), *a, flush=True)

def fill(o):
    """У живого объекта нет полей, которые новая версия заводит в __init__: добавить их."""
    m = sys.modules[type(o).__module__]
    try: tree = ast.parse(textwrap.dedent(inspect.getsource(type(o).__init__)))
    except (OSError, TypeError, SyntaxError): return
    for n in ast.walk(tree):
        for t in n.targets if isinstance(n, ast.Assign) else []:
            if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == "self" and not hasattr(o, t.attr):
                try: v = eval(compile(ast.Expression(n.value), "init", "eval"), m.__dict__, {"self": o})
                except Exception: v = None
                setattr(o, t.attr, v)

class Live:
    def __init__(self, ears, busy, start, closing):
        self.ears, self.busy, self.start, self.closing = ears, busy, start, closing; self.line = ears.line      # путь ответа «да / нет» починка не меняет
        self.at = 0.0; self.more = self.running = False; self.last = ([], 0.0); lessons.on_bug = self.heard
    def heard(self, by, line):
        """Записана поломка. Жалоба Хозяина и срочное (сбой, не слышит, не отвечает) чинятся посреди разговора, мелочи, замеченные самой программой, ждут сна. Сбой в только что исправленном файле - проверить, виновата ли починка."""
        files, when = self.last
        if by != "Хозяин" and files and time.time() - when < 1200 and any(re.search(rf"\b{re.escape(f)}:\d", line) for f in files): threading.Thread(target=self.undo, daemon=True).start(); return
        if by != "Хозяин" and not repair.urgent(line) or repair.closed(line): return
        self.more = True; self.at = time.time()
        if not self.running: self.running = True; threading.Thread(target=self.work, daemon=True).start()
    def log(self):
        with open(os.path.join(repair.S.HERE, "log.txt"), encoding="utf-8", errors="replace") as f: f.seek(self.start()); return f.read()
    def work(self):
        try:
            for n in range(8):
                self.quiet(); self.more = False                      # минута после последней жалобы: всё, что он успел сказать, чинится одним проходом
                with self.busy:
                    if n and not self.ears.brain.refresh_limits(): break
                    ok = not self.closing.is_set() and repair.repair(self.log(), self.ears.brain.limits, True)
                    if ok: self.apply()
                if self.closing.is_set() or ok is None or not self.more and (not repair.waiting(True) or not ok and n > 3): break      # None - лимита мало, ждём сброса
        except Exception: traceback.print_exc()
        finally:
            self.running = False
            if self.more and not self.closing.is_set(): self.running = True; threading.Timer(1, self.work).start()
    WAIT = 60
    def quiet(self):
        """Дождаться минуты без новых жалоб. Выключают программу - не ждать."""
        end = time.time() + 600
        while not self.closing.is_set() and time.time() < end and (time.time() - self.at < self.WAIT or self.ears.state in ("работаю", "вопрос") and time.time() - self.at < self.WAIT * 3): time.sleep(0.05 if self.WAIT < 1 else 0.5)
    restart = False                                                  # есть починка, которую на ходу не включить: перезапуск, когда уснёт
    def apply(self):
        """Включить починенные файлы. True - уже работают."""
        files = repair.pending().get("files") or []
        cold = [f for f in files if f[:-3] not in HOT]
        if "ui_window.py" in cold and self.redraw: cold.remove("ui_window.py"); fresh_ui = True      # окошко пересоздаётся на ходу, после остальных файлов
        else: fresh_ui = False
        if cold: self.restart = True; say("починка включится после сна:", ", ".join(cold))
        files = [f for f in files if f not in cold]                      # остальное включаем сразу: раньше один такой файл задерживал все починки до перезапуска
        if not files: return False
        if set(files) != {"ui_window.py"} and not self.swap(): self.restart = True; return False
        if fresh_ui and not self.redraw(): self.restart = True; say("окошко на ходу не обновилось, включится после сна"); cold = ["ui_window.py"]
        if not cold: d = repair.pending(); d["trial"] = False; repair.write(repair.NEW, json.dumps(d))
        self.last = (files, time.time())
        say("включил починку на лету:", ", ".join(files)); e = self.ears
        if e.state == "слушаю" and not e.speaking: e.idle = 0.0; e.show("слушаю", "Исправил. Попробуй ещё раз."); e.beep("ok")
        return not cold
    redraw = None                                                    # пересоздать окошко из нового кода: даёт main.py
    def calm(self):
        e = self.ears; return e.state in ("слушаю", "сон") and e.seg is None and e.hold is None and e.spec is None and not e.speaking and not e.brain.lock.locked()
    def swap(self, wait=180):
        """Перечитать код и пересадить на него живые объекты. Слух, память разговора и окна остаются как были."""
        end = time.time() + wait; e = self.ears
        while time.time() < end:
            if self.calm():
                with e.mu:
                    if self.calm(): return self._swap()
            time.sleep(0.1)
        say("починка: не дождался тишины, включу после сна"); return False
    def _swap(self):
        e = self.ears; b = e.brain; pc = b.pc.raw; old = {n: dict(sys.modules[n].__dict__) for n in HOT if n in sys.modules}; was = [(o, type(o)) for o in (e, b, pc, b.h)]
        try:
            for n in HOT: importlib.reload(sys.modules[n]) if n in sys.modules else importlib.import_module(n)
            for o, c in was:
                new = getattr(sys.modules[c.__module__], c.__name__, None) if c.__module__ in HOT else None
                if new: o.__class__ = new; fill(o)
            b.wire(self.line.ask, e.done, e.step); b.unfinished = e.unfinished
            if b.proc: b.renew()                                     # инструкция могла измениться: Claude начинает с ней, помня разговор
            return True
        except Exception:
            traceback.print_exc()
            for n, d in old.items(): sys.modules[n].__dict__.clear(); sys.modules[n].__dict__.update(d)
            for o, c in was: o.__class__ = c
            b.wire(self.line.ask, e.done, e.step); b.unfinished = e.unfinished; say("починка: на ходу не включилась, прежняя версия работает"); return False
    def undo(self):
        """Починка дала сбой: вернуть прежние файлы сразу, поломку открыть заново."""
        with self.busy:
            if not self.last[0]: return
            ui = "ui_window.py" in self.last[0]
            if repair.broken(self.log()): self.last = ([], 0.0); self.swap(); ui and self.redraw and self.redraw(); say("вернул прежнюю версию на ходу"); self.more = True
            elif repair.waiting(True): self.at = time.time(); self.more = True      # другое место: обычная срочная жалоба
        if self.more and not self.running: self.running = True; self.work()
