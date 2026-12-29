"""Знакомство при первом запуске: около минуты, на языке человека, без Claude и без трат лимита. Каждый шаг ждёт успеха.
Пока оно идёт, микрофон слышит только оно. «Пропусти» - закончить, «покажи ещё раз» - сначала. Прошёл или пропустил - само больше не появляется (met в me.json)."""
import collections, difflib, re, threading, time
import numpy as np
import answer, commands, direct, ears as E, settings as S, tongues
from labels import L, W
RATE, FR = answer.RATE, answer.FR
HINT = "«пропусти» - закончить, «покажи ещё раз» - повторить"
STEPS = (("Скажи что-нибудь, проверю микрофон", 1), ("Теперь позови меня. Скажи: «Клод, привет»", 2), ("Первая команда. Скажи: «Открой YouTube»", 3),
         ("Сообщения пишу по смыслу. Ты говоришь: «Скажи начальнику, что у меня отпуск с 10-го». Я пишу: «Добрый день! Предупреждаю, что с 10-го числа я в отпуске». Перед отправкой всегда спрашиваю. Понятно? Скажи «дальше»", 4),
         ("Спроси меня: «Что здесь?»", 5), ("Так я рассказываю, что на экране. А если что-то не так, скажи: «Это ошибка»", 5))
BYE = "Вот и всё. Когда нужен, зови: «Клод, привет»"
WANT = (None, "Клод, привет", "Открой YouTube", "Дальше", "Что здесь?", "Это ошибка")      # что человек должен сказать на каждом шаге
SKIP = {direct.plain(x) for x in "пропусти|пропустить|пропуск|пропустити|skip|skip it|salta|saltar|sáltalo|passe|passer|überspringen|überspring|saltalo|pomiń|pomin|salta isso|pula|pular".split("|")}
AGAIN = {direct.plain(x) for x in "покажи ещё раз|покажи ще раз|ещё раз|ще раз|покажи знакомство|покажи знайомство|покажи знакомство ещё раз|покажи знайомство ще раз|show it again|show again|show me again|muéstralo otra vez|otra vez|montre encore une fois|encore une fois|zeig es noch einmal|noch einmal|mostralo di nuovo|di nuovo|pokaż jeszcze raz|jeszcze raz|mostra outra vez|outra vez".split("|")}
OKAY = {direct.plain(x) for x in "дальше|далі|дали|понятно|зрозуміло|ясно|да|так|next|clear|yes|okay|siguiente|entendido|sí|suivant|oui|compris|weiter|verstanden|ja|avanti|chiaro|sì|dalej|jasne|tak|seguinte|percebido|entendi|sim".split("|")}
near = lambda a, b: difflib.SequenceMatcher(None, a.replace(" ", ""), b.replace(" ", ""), autojunk=False).ratio()
def first(seen): return "met" not in S.ME and not seen         # seen - программа здесь уже разговаривала: это не первый запуск
def plain(t): return direct.plain(t)
def same(heard, key, lang): return any(near(plain(h), plain(L(key, l))) >= 0.72 for h in heard if h for l in {lang, "ru"})
def fits(n, heard, lang):
    """Сказано ли то, чего ждёт шаг n. heard - что расслышала каждая модель."""
    heard = [h for h in heard if h.strip()]
    if not heard: return False
    if n == 0: return any(len(plain(h)) > 1 for h in heard)
    if n == 1:
        N = [commands.norm(h) for h in heard]; N += [tongues.russian(x, l) for x in N for l in {lang, *tongues.more()} if l in tongues.YESNO]
        return any(E.awake(x) is not None for x in N) or same(heard, WANT[1], lang)
    if n == 2: return any(re.search(r"youtube|you tube|ютуб|ютюб|ютьюб|ютьюб", plain(h)) or near(plain(h), plain(L(WANT[2], lang))) >= 0.75 for h in heard)
    if n == 3 and any(plain(h) in OKAY for h in heard): return True
    return same(heard, WANT[n], lang)

class Hello:
    QUIET, FAINT = 6.0, 14.0                                    # через сколько секунд говорить про полную тишину и про звук без слов
    def __init__(self, ears, show, save=direct.remember):
        self.e, self.show, self.save = ears, show, save; self.on = False; self.n = 0; self.vad = None; self.ended = -9999.0; self.mu = threading.RLock()
    # --- ход
    def start(self):
        self.vad = self.vad or answer.VAD(); self.on = True; self.go(0)
    def go(self, n):
        with self.mu: self.n = n; self.rest = np.zeros(0, np.float32); self.clean(); self.peak = 0.0; self.idle = 0.0; self.told = set()
        self.put(STEPS[n][0])
    def clean(self): self.seg = None; self.quiet = 0.0; self.pre = collections.deque(maxlen=12); self.vad.reset()
    def put(self, key, *a, talk=True):
        """Показать шаг на карточке и сказать вслух."""
        t = W(key, *a); t.head = W("ЗНАКОМСТВО, ШАГ {0} ИЗ 5", STEPS[self.n][1]); t.sub = W(HINT); self.show("знакомство", t)
        if talk: self.e.quiet_now(); self.e.talk(t)
    def finish(self, how):
        self.on = False; self.ended = time.monotonic(); self.save("met", True); print("знакомство:", how, flush=True); self.e.quiet_now(); self.show("знакомство", W(BYE)); self.e.talk(W(BYE))      # не «ответ»: тот сменился бы на «слушаю», а он спит
        threading.Timer(6, lambda: self.on or self.e.state != "сон" or self.show("сон")).start()
    def again(self, *said):
        """«Покажи ещё раз» вскоре после конца или «покажи знакомство» когда угодно."""
        if self.on or not any(plain(t) in AGAIN and (time.monotonic() - self.ended < 600 or re.search("знаком|знаиом", plain(t))) for t in said if t): return False
        if self.e.state != "сон": self.e.sleep("знакомство")
        self.start(); return True
    def lost(self):
        """Микрофона нет: сказать причину. Появится - продолжим с того же шага."""
        if self.on: self.put("Не вижу микрофона. Подключи его, и я продолжу сам", talk="lost" not in self.told); self.told.add("lost")
    def back(self):
        if self.on and "lost" in self.told: self.go(self.n)
    # --- звук
    def feed(self, pcm):
        self.rest = np.concatenate([self.rest, np.frombuffer(pcm, np.int16).astype(np.float32) / 32768])
        while self.on and len(self.rest) >= FR:
            x, self.rest = self.rest[:FR], self.rest[FR:]
            with self.mu: self.frame(x)
    def frame(self, x):
        dt = FR / RATE; p = self.vad(x); mine = self.e.speaking; self.peak = max(self.peak, float(np.abs(x).max())); self.e.level(float(np.sqrt(np.mean(x * x))))      # полоска громкости живая и без речи
        if self.seg is None:
            self.pre.append(x); self.idle = 0.0 if mine else self.idle + dt
            if p > 0.5: self.seg = list(self.pre); self.pre.clear(); self.quiet = 0.0; self.echo = mine
            elif self.n == 0: self.trouble()
            return
        self.seg.append(x); self.quiet = 0.0 if p > 0.35 else self.quiet + dt; self.echo |= mine
        if self.quiet >= 0.6 or len(self.seg) * dt > 12:
            a, echo = np.concatenate(self.seg), self.echo; self.clean(); self.hear(self.e.line.listen(a)[0], echo)
    def trouble(self):
        """Первый шаг, а речи всё нет: назвать причину, один раз каждую."""
        if self.idle >= self.QUIET and self.peak < 0.0005 and "тишина" not in self.told: self.told.add("тишина"); self.put("Полная тишина. Проверь, что микрофон включён, а в Параметрах Windows, Конфиденциальность, Микрофон доступ разрешён")
        elif self.idle >= self.FAINT and self.peak >= 0.0005 and "тихо" not in self.told: self.told.add("тихо"); self.put("Звук есть, но слов не слышу. Говори ближе к микрофону или прибавь его громкость в Windows")
    def hear(self, heard, echo=False):
        """Фраза. echo - началась, пока говорил он сам: в его же подсказке есть нужные слова, поэтому шаг она не проходит."""
        lang = self.e.lang; P = {plain(h) for h in heard if h}; print("    знакомство, услышал:", " / ".join(heard)[:120], flush=True)
        if P & SKIP: return self.finish("пропущено")
        if P & AGAIN: return self.go(0)
        if echo: return
        if not fits(self.n, heard, lang):
            if P and P != {""} and WANT[self.n] and not self.e.speaking: self.idle = 0.0; self.put("Сейчас не слышу «{0}». Скажи ещё раз", W(WANT[self.n]), talk=False)
            return
        self.e.beep("ok")
        if self.n == 2: threading.Thread(target=lambda: self.e.pc.site(S.SITES["ютуб"]), daemon=True).start()
        self.finish("пройдено") if self.n + 1 == len(STEPS) else self.go(self.n + 1)
