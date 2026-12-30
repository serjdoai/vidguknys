"""Ответ на вопрос «можно?». Отдельный короткий путь: звук -> модели -> таблица фраз (consent.py) -> решение.
Обычное распознавание (ears.py, tongues.py, commands.py) сюда не заходит: что бы в нём ни починили, «ні» не станет «так».
Снаружи можно только спросить (ask), отказать (refuse) и дать звук (take). Самопочинка этот файл менять не может."""
import collections, concurrent.futures, os, queue, re, threading, time
import numpy as np
import asks, consent, settings as S
RATE, FR = 16000, 512
FIRST, SHORT, THIRD = "gigaam-multilingual-v2-rnnt", "gigaam-v4-rnnt", "nemo-parakeet-tdt-0.6b-v3"      # фразы на русском и английском; короткие русские слова; украинский и ещё двадцать языков
DIR = os.path.join(S.HERE, "models", "parakeet-v3")
STOP = re.compile(r"(?:клод )?(?:стоп|стой|стий|отмена|остановись|зупинись|хватит|досить|stop|cancel)(?: клод| стоп)*")
SLEEP = re.compile(r"(?:клод )?(?:(?:ну|все|а|теперь|давай|я|же|кажу|говорю) )*(?:спать|спи|усни|усны|засни|засинай|засыпай|спати)(?: клод)?")

class VAD:
    """Silero VAD: вероятность, что в кусочке звука есть речь."""
    def __init__(self):
        import onnxruntime as ort
        from huggingface_hub import hf_hub_download
        o = ort.SessionOptions(); o.intra_op_num_threads = 1; o.log_severity_level = 3
        self.s = ort.InferenceSession(hf_hub_download("onnx-community/silero-vad", "onnx/model.onnx"), o, providers=["CPUExecutionProvider"]); self.reset()
    def reset(self): self.st = np.zeros((2, 1, 128), np.float32); self.ctx = np.zeros(64, np.float32)
    level = 0.0
    def lift(self, x):
        """Тихий микрофон или говорят издалека: поднять громкость перед определителем речи. Громкость последних секунд помнится, поэтому тишина между словами не взлетает."""
        r = float(np.sqrt(np.mean(x * x))); self.level = max(r, self.level * 0.995); return np.clip(x * min(12.0, max(1.0, 0.08 / max(self.level, 1e-4))), -1, 1).astype(np.float32)
    def __call__(self, x):
        x = self.lift(x)
        y, self.st = self.s.run(None, {"input": np.concatenate([self.ctx, x])[None], "state": self.st, "sr": np.array(RATE, np.int64)})
        self.ctx = x[-64:]; return float(y[0, 0])
def calm():
    """Потоки модели, закончив, сразу отдыхают, а не крутятся в ожидании: процессора уходит в 2-4 раза меньше, фраза разбирается быстрее, текст тот же."""
    import onnxruntime as ort
    o = ort.SessionOptions(); o.log_severity_level = 3; o.add_session_config_entry("session.intra_op.allow_spinning", "0"); return o
def memory():
    """Свободная память в ГБ."""
    try:
        import ctypes
        class M(ctypes.Structure): _fields_ = [("n", ctypes.c_ulong), ("load", ctypes.c_ulong), *[(x, ctypes.c_ulonglong) for x in ("all", "free", "page", "pagefree", "virt", "virtfree", "ext")]]
        m = M(); m.n = ctypes.sizeof(M); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return m.free / 2 ** 30
    except Exception: return None
class Second:
    """Вторая модель (Parakeet): украинский и другие языки. Грузится после запуска, в фоне. why - почему её нет: «файлы», «память», «сбой»."""
    def __init__(self): self.model = None; self.mu = threading.Lock(); self.why = ""; self.busy = threading.Lock()
    def load(self):
        with self.busy:
            if self.model is not None: return True
            try:
                if not os.path.exists(os.path.join(DIR, "encoder-model.int8.onnx")): self.why = "файлы"; print("языки: второй модели нет на диске, слышу русский и английский", flush=True); return False
                free = memory()
                if free is not None and free < 1.6: self.why = "память"; print(f"языки: свободно {free:.1f} ГБ памяти, вторую модель не загружаю", flush=True); return False
                import onnx_asr; t0 = time.time(); m = onnx_asr.load_model(THIRD, DIR, quantization="int8", sess_options=calm()); m.recognize(np.zeros(RATE, np.float32), sample_rate=RATE); self.model = m; self.why = ""
                print(f"языки: вторая модель готова, {time.time()-t0:.0f} c", flush=True); return True
            except Exception as e: self.why = "сбой"; print("языки: вторая модель не загрузилась,", type(e).__name__, str(e)[:200], flush=True); return False
    def __call__(self, a):
        if self.model is None: return ""
        with self.mu: return re.sub(r"\s*<unk>\s*", " ", self.model.recognize(a, sample_rate=RATE)).strip()

def loud(a):
    """Тихий микрофон: поднимаем громкость записи."""
    p = float(np.abs(a).max()) if len(a) else 0; return a * min(8.0, 0.6 / p) if 0.005 < p < 0.6 else a

class Line:
    """Телефонная линия для одного ответа. Пока вопрос открыт, микрофон слышит только она."""
    def __init__(self):
        import onnx_asr
        self.first = onnx_asr.load_model(FIRST, quantization="int8", sess_options=calm()); self.first.recognize(np.zeros(RATE, np.float32), sample_rate=RATE)
        self.short = onnx_asr.load_model(SHORT, quantization="int8", sess_options=calm()); self.short.recognize(np.zeros(RATE, np.float32), sample_rate=RATE)
        self.third = Second(); self.vad = VAD(); self.mu = threading.RLock(); self.one = threading.Lock(); self.pool = concurrent.futures.ThreadPoolExecutor(3)
        self._got = queue.Queue(); self.on = False; self.q = "Отправить"; self.asked = False; self.tries = 0; self.voice = []; self.out = []; self.tape = collections.deque(maxlen=400)
        self.rest = np.zeros(0, np.float32); self._clean()
        # что делать вокруг ответа: показать вопрос, сказать вслух, замолчать, выполнить побочную просьбу, записать поправку. Ответ «да» отсюда не приходит
        self.lang = lambda: S.HOME; self.show = lambda q: None; self.talk = lambda t: None; self.hush = lambda: None; self.side = lambda said: False; self.stop = lambda: None; self.sleep = lambda: None; self.retell = lambda a: ""; self.level = lambda v: None; self.kept = lambda a, t: None; self.closed = lambda: None
    def wire(self, e):
        """Кому отдавать всё, кроме решения. Имена ищутся в миг вызова: после починки на ходу у ушей уже новый код."""
        self.lang = lambda: e.lang; self.show = lambda q: e.set("вопрос", q); self.talk = lambda t: e.talk(t); self.hush = lambda: e.quiet_now(); self.side = lambda said: e.aside(said); self.stop = lambda: e.halt()
        self.sleep = lambda: e.goodnight(); self.retell = lambda a: e.write(a); self.level = lambda v: e.level(v); self.kept = lambda a, t: e.kept(a, t); self.closed = lambda: e.set("работаю") if e.state == "вопрос" else None
        def others(): self.chat = ", ".join(getattr(e.pc, "chatter", lambda: [])() or []); return bool(self.chat)
        self.others = others
    others = staticmethod(lambda: False); chat = ""                  # звучит ли сейчас что-то кроме самого помощника
    def _clean(self): self.seg = None; self.quiet = 0.0; self.pre = collections.deque(maxlen=12); self.t0 = 0.0
    # --- вопрос
    def begin(self, q):
        with self.mu:                                           # ответ на прошлый вопрос, который ещё разбирается, дождёмся и выбросим
            while not self._got.empty(): self._got.get()
            self.asked = False; self.tries = 0; self.q = q; self._clean(); self.vad.reset(); self.born = time.monotonic(); self.rest = np.zeros(0, np.float32); self.on = True
    def ask(self, q, show="", say=None):
        """Спросить и дождаться ответа: True, False, (слова, False) или None - не ответил. Вопросы идут по одному: ответ на один не достанется другому."""
        with self.one: return self._ask(q, show, say)
    def _ask(self, q, show, say):
        self.begin(q); l = self._safe(self.lang); card, say = asks.card(q, show, l), asks.voice(say or q, l, show)
        try:
            try: self.show(card)
            except Exception as e: print("ответ: вопрос не показался, значит, нет:", type(e).__name__, str(e)[:150], flush=True); return False      # согласие только на то, что человек видел
            self._safe(self.talk, say)      # говорим и слушаем одновременно. Суть вопроса на карточке целиком: переводит её asks.py, починка туда не достаёт
            try: r = self._got.get(timeout=asks.time_for(max(card, say, key=len)))
            except queue.Empty: r = None
            while r is None and self.asked and time.monotonic() - self.asked < 25:      # переспросил под конец: дать время ответить
                try: r = self._got.get(timeout=20)
                except queue.Empty: r = None
            return r
        finally:
            with self.mu: self.on = False; self._clean(); held, self.held = self.held, None
            if held: self._safe(held[0], *held[1])               # что показывали другие, пока шёл вопрос
            self._safe(self.hush); self._safe(self.closed)
    held = None; TRIES = 2                                       # сколько раз переспросить, прежде чем отказаться
    def screen(self, show):
        """Показ на карточке. Пока вопрос открыт, на ней только он: чужой ответ не может закрыть его, иначе «да» прозвучит о том, чего уже не видно."""
        def go(s, t=""):
            with self.mu:
                if self.on and s not in ("вопрос", "заметка"): self.held = (show, (s, t)); return
            show(s, t)
        return go
    def refuse(self): self._got.put(False)
    @staticmethod
    def _safe(f, *a):
        try: return f(*a)
        except Exception as e: print("ответ:", type(e).__name__, str(e)[:150], flush=True)
    # --- звук
    born = 0.0                                                   # когда появился вопрос
    def take(self, pcm, other, at=None):
        """Кусочек звука с микрофона. Идёт вопрос - слушает линия, иначе other (обычный слух). at - когда записан: сказанное до вопроса ответом не считается."""
        self.tape.append(pcm)
        with self.mu: mine, late = self.on, at is not None and at < self.born
        if not mine: return other(pcm)
        if late: return
        self.rest = np.concatenate([self.rest, np.frombuffer(pcm, np.int16).astype(np.float32) / 32768])
        while len(self.rest) >= FR:
            x, self.rest = self.rest[:FR], self.rest[FR:]
            with self.mu: self._frame(x) if self.on else None
    def _frame(self, x):
        dt = FR / RATE; p = self.vad(x); self._safe(self.level, float(np.sqrt(np.mean(x * x))) if p > 0.3 else 0.0)
        if self.seg is None:
            self.pre.append(x)
            if p > 0.5: self.seg = list(self.pre); self.pre.clear(); self.quiet = 0.0; self.t0 = time.monotonic() - len(self.seg) * dt
            return
        self.seg.append(x); self.quiet = 0.0 if p > 0.35 else self.quiet + dt
        if self.quiet >= 0.6 or len(self.seg) * dt > 25:
            seg, t0 = self.seg, self.t0; self._clean(); own = self.spoken(t0)
            self.hear(np.concatenate(seg), own, min(self.own_echo(seg), self.own_echo(seg[-55:])) if own else 0.0)
    def saying(self, t):
        """Программа начала говорить эти слова. Пусто - замолчала."""
        now = time.monotonic(); self.voice = [(w, a, b if b else now + 0.4) for w, a, b in self.voice[-20:]]
        if t: self.voice.append((consent.flat(t).split(), now, None))
    def spoken(self, since): return [w for ws, a, b in list(self.voice) if b is None or b >= since for w in ws] or None
    def played(self, a, rate):
        """Что именно сейчас звучит из колонок: огибающая громкости с отметкой времени."""
        n = int(rate * FR / RATE); k = len(a) // n
        self.out = [x for x in self.out if time.monotonic() - x[0] < 40] + [(time.monotonic(), np.sqrt(np.mean(np.asarray(a[:k * n], np.float32).reshape(k, n) ** 2, axis=1)))] if k else self.out
    def own_echo(self, seg):
        """0..1: насколько громкость в микрофоне повторяет то, что проигрывал он сам. Слова в эхе разобрать нельзя, а ритм совпадает."""
        if not self.out or len(seg) < 8: return 0.0
        dt = FR / RATE; m = np.sqrt(np.array([float(np.mean(x * x)) for x in seg])); pad = 28; line = np.zeros(len(m) + 2 * pad); t0 = time.monotonic() - (len(m) + pad) * dt
        for t, env in self.out:
            i = round((t - t0) / dt); a, b = max(i, 0), min(i + len(env), len(line))
            if b > a: line[a:b] = env[a - i:b - i]
        best = 0.0; m = np.sqrt(m); m = m - m.mean(); nm = np.sqrt((m * m).sum()) + 1e-9
        for s in range(2 * pad + 1):
            w = np.sqrt(line[s:s + len(m)]); w = w - w.mean(); nw = np.sqrt((w * w).sum())
            if nw > 1e-3: best = max(best, float((w * m).sum() / (nw * nm)))
        return best
    # --- решение
    def listen(self, a):
        """(что услышала каждая модель, все ли ответили). Вторая модель последняя: её слово главное для украинского."""
        x = loud(a); z = np.zeros(3200, np.float32); third = self.pool.submit(self.third, x) if self.third.model is not None else None
        heard = [self.short.recognize(np.concatenate([z, x, z]), sample_rate=RATE), self.first.recognize(x, sample_rate=RATE, language="ru-en")]; ok = True
        if third:
            try: heard.append(third.result(6))
            except Exception as e: ok = False; print("    вторая модель не ответила:", type(e).__name__, flush=True)
        return [" ".join(str(t or "").split()) for t in heard], ok
    def hear(self, a, own=None, same=0.0):
        """Одна фраза, сказанная в ответ. own - слова, которые в этот миг говорила сама программа, same - насколько звук похож на её голос."""
        if own and same >= 0.8: return                          # это она сама из колонок, а не Хозяин
        heard, ok = self.listen(a); v = consent.judge(heard, self.q, own, self._safe(self.lang)); said = [consent.flat(t) for t in heard]
        if v == "": return
        print(f"    услышал ответ: {' / '.join(heard)}" + (" (пока говорил сам)" if own else ""), flush=True); self._safe(self.kept, a, heard[-1] or heard[0])
        halt = any(STOP.fullmatch(t) for t in said)
        if v is True and (not ok or halt): v = None                  # не дослушали того, кто знает украинский
        if v is not None and v is not True and halt:
            if own: return self._safe(self.hush)                 # «стоп», пока говорит: замолчать, а вопрос оставить
            self.refuse(); return self._safe(self.stop)
        if v is not True and not own and any(SLEEP.fullmatch(t) for t in said): self.refuse(); return self._safe(self.sleep)
        if (v is None or isinstance(v, tuple)) and self._safe(self.side, heard):      # «выключи музыку» посреди вопроса - отдельная просьба: уже выполнена
            if any(consent.refuses(t) for t in heard): self.refuse()
            return
        if v is True and not own and not any(consent.named(t, self.q) for t in heard) and self._safe(self.others):      # рядом звучит видео, а услышано одно «так»: это мог сказать и человек в ролике
            print("    рядом звучит", self.chat, "- одного «да» мало", flush=True)
            if self.tries >= self.TRIES: self._got.put((heard[-1] or heard[0], False)); return
            self.tries += 1; self.asked = time.monotonic(); self._safe(self.hush); self._safe(self.talk, asks.Own(asks.T["fuller"][asks.lang_of(self._safe(self.lang))])); return
        if v is None:
            if self.tries >= self.TRIES: self._got.put((heard[-1] or heard[0], False)); return      # переспросил дважды, и всё непонятно: слова получит Claude, нажатия не будет
            self.tries += 1; self.asked = time.monotonic(); self._safe(self.hush); self._safe(self.talk, asks.again(self._safe(self.lang))); return
        if isinstance(v, tuple): v = (str((not own and self._safe(self.retell, a)) or v[0]), False)
        self._got.put(v)
    # --- «отправь» отдельной просьбой
    def said_send(self):
        """Обычный слух расслышал «отправь». Переслушать ту же запись самим. Вернёт функцию: True - правда сказано только это."""
        tape = b"".join(list(self.tape)[-120:]); f = self.pool.submit(self._send, tape)
        def sure():
            try: return f.result(6) is True
            except Exception as e: print("    «отправь» не подтвердилось:", type(e).__name__, flush=True); return False
        return sure
    def _send(self, tape):
        a = self.last_words(np.frombuffer(tape, np.int16).astype(np.float32) / 32768)
        if a is None: return False
        heard, ok = self.listen(a); r = ok and consent.judge(heard, "Отправить") is True and any(consent.says_send(t) for t in heard)
        print(f"    переслушал «отправь»: {' / '.join(heard)} - {'да' if r else 'нет, спрошу'}", flush=True); return r
    def last_words(self, a):
        """Последняя речь на записи вместе со всем, что сказано до неё с паузой короче полутора секунд: «не... отправляй» не разрывается."""
        v = VAD(); p = [v(a[i:i + FR]) for i in range(0, len(a) - FR + 1, FR)]; talk = [i for i, x in enumerate(p) if x > 0.35]
        if not talk or max(p) < 0.5: return None
        i = len(talk) - 1; gap = int(1.5 * RATE / FR)
        while i and talk[i] - talk[i - 1] <= gap: i -= 1
        return a[max(0, talk[i] - 10) * FR:(talk[-1] + 10) * FR]
