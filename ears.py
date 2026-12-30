"""Уши. Детектор речи ловит начало и конец фразы, модели записывают её текстом. Всё на ноутбуке, без интернета.
Ответ на вопрос «можно?» сюда не приходит: его слушает answer.py."""
import collections, concurrent.futures, difflib, os, re, threading, time
import numpy as np
import settings as S, answer, commands, heard, tongues
from answer import VAD, loud
from labels import Label, W
from consent import verdict            # что считать согласием, решает consent.py

RATE, FR = 16000, 512
CUT = {"топ","стопа","штоп","да","ага","нет","стоп","стой","хватит","клод","подожди","погоди","отправляй","тихо","замолчи","понял","ладно","короче","yes","no","stop","okay"}      # на этих словах помощник замолкает
STOP = r"(клод )?(стоп|стой|отмена|остановись|хватит|stop|cancel|топ|top|stock|stuff)( клод| стоп)*"
HALT = rf"((ой|ну|нет|ни|не|а|но|no|oh|клод|claude) )*(({STOP}|подожди|погоди|wait|hold on|отставить|прекрати) ?)+((не|ни|нет|это|так|то|те|та|того|туда|сюда|тот|надо|там|все|я|передумал\w*|not|no|that|this|there|it) ?)*"      # «ні, стоп, не те»: пока он работает, остановиться сразу
NAMED = r"(клод[аеу]?|клот|клоуд|клодт|claud\w*|cloud|clod)"                                             # точно его имя
ALIKE = r"(плод|лод|лот|кот|код|квот|од|от|ход|глод|клад|клуб|хлод|под|вот|год|блод|плат|клон|клэд|клед|флот|lod|plod|code|called)"   # так может послышаться, если проглочено начало
HELLO = r"(привет\w*|здравствуй\w*|здорово|хай|хей|эй|алло|ау|добр\w+ (день|вечер|утро)|доброе утро|доброго|hi|hey|hello|yo|good (morning|evening))"
ROUSE = r"в[іиi]д ?гукни(ся|сь|с|з)|откликнись|отзовись|пр[оаы] ?к[иіы]нь? ?(ся|сь|са|ца|ця|цо|це)|пр[оаы] ?к[иіы] ?дай ?(ся|сь|са|ца|ця)|прокиньтеся|прокинтеся|просн[иы]ся"            # украинские формы побудки, в том числе как их слышит русская модель
UP = rf"(просыпайся|проснись|вставай|{ROUSE}|подъем|слушай|слышишь|ты (тут|здесь)|на связи|включайся|включись|поехали|начинаем( работ\w+)?|работаем|давай работать|wake up|listen|are you there)"
OD = r"([a-zа-я]{0,2}(од|от|ат|ад|уд|ot|od|oat|oud|aud|aude|ud|lot|lord)|([кпбгфхт]л|cl|pl|bl|fl|gl)[a-zа-я]{1,4}|кай)"                                      # похоже на «Клод» по звуку, русскими или латинскими буквами
LAT = str.maketrans(dict(zip("abcdefghijklmnopqrstuvwxyz", ["а","б","к","д","е","ф","г","х","и","ж","к","л","м","н","о","п","к","р","с","т","у","в","в","кс","и","з"])))
def sound(t):
    """Как фраза звучит целиком, без пробелов: «код привод» и «клод привет» почти одно и то же."""
    return commands.key(re.sub("claude|cloud", "клод", t).replace("ck", "к").translate(LAT).replace(" ", ""))
CALLS = [sound(x) for x in ("клод привет", "привет клод", "клод приветик", "клод просыпайся", "клод ты тут")]
like = lambda t: max(difflib.SequenceMatcher(None, sound(t), x, autojunk=False).ratio() for x in CALLS)
def awake(t):
    """None - не звали. Иначе - команда, сказанная той же фразой, или пустая строка."""
    m = re.match(rf"(?:ну |так |а |о |окей |ок )*(?:{HELLO} (?:мой )?(?:{NAMED}|{ALIKE}\b(?=$| {UP}))|{NAMED}[ ,]*(?:{HELLO}|{UP})|{NAMED}$|{UP} {NAMED})(?: {HELLO}| {UP})*", t) \
        or re.fullmatch(rf"{ALIKE} (привет\w*|{UP})", t) or re.fullmatch(rf"(привет\w*|эй|хей|hey) {ALIKE}", t) or re.fullmatch(rf"{OD} (привет|просыпайся|проснись|ты тут)|привет {OD}", t) or re.fullmatch(rf"{NAMED} \S{{1,7}}", t) \
        or re.fullmatch(r"(э|хе)й?(клод|лод|код|под)|клото тут", t)
    if m and re.fullmatch(rf"{NAMED} \S{{1,7}}", t) and not re.match(rf"{NAMED} ({HELLO}|{UP})$", t): return ""     # второе слово не расслышал
    if m: return t[m.end():].strip()
    if 1 <= len(t.split()) <= 3 and like(t) >= 0.8: return ""
    return "" if len(t.split()) <= 6 and re.search(rf"\b{NAMED}\b", t) and re.search(rf"\b({HELLO}|{UP})\b", t) else None
INSIDE = (rf"\b((привет|приветик|эй|хей|hey|hi|hello) {NAMED}|{NAMED} (привет|приветик|просыпайся|проснись|{ROUSE}|ты (тут|здесь))|(просыпайся|проснись|{ROUSE}) {NAMED})\b"
          r"|\b(привет (плод|лод|код|кот|клад|клуб|хлод|глод|блод|лот)|(плод|лод|клад|хлод|глод|блод) привет)$")      # в самом конце фразы имя может расслышаться и так
RISE = rf"(ну |клод |а )?(просыпайся|проснись|вставай|wake up|{ROUSE})( клод)?"
TUNE = (r"(включи |давай )?(следующ\w+|предыдущ\w+) (трек|песн\w+)|(переключи|смени|поменяй) (трек|песню)|(поставь на )?пауз[ау]|(выключи|останови) музыку|продолжи музыку|"
        r"(сделай )?(музыку (по)?(громче|тише)|(по)?(громче|тише) музыку)|сделай (по)?(громче|тише)|(next|previous) (track|song)")      # это он выполняет и во сне, пока играет Spotify
def called(t):
    """«...а потом резко привет клод»: позвали посреди фразы. None - нет, иначе сказанное после зова."""
    m = re.search(INSIDE, t)
    return None if not m or re.search(r"\b(переда\w*( \S+){0,3}|(скажи|напиши)\w*( \S+)?) $", t[:m.start()]) else t[m.end():].strip()
NAME = r"(эй |hey )?(клод\b|(плод|код|кот|ход|квот|лот|лод) (?=(не|нет|стой|подожди|лучше|напиши|а|ни)\b))"      # как может послышаться «Клод, ...»

OPEN_END = (r"\b(включи|включил|включить|открой|открыл|найди|нашел|напиши|написал|отправь|отправил|перенеси|скажи|сделай|поставь|выбери|покажи|чтобы|чтоб|ты|мне|нужно|надо|хочу|любой|любую|любого|исполнителя|группу|певца|певицу|"
            r"з|із|зі|від|щоб|чи|або|але|бо|коли|якщо|чомусь|замість|"
            r"про|без|під|над|перед|при|їй|йому|мій|свою|який|які|де|куди|треба|потрібно|"
            r"и|а|но|или|не|в|во|на|с|к|по|из|для|у|от|до|что|который|которая|которые|которых|которым|если|когда|потому|как|типа|ей|ему|им|еще|the|a|to|in|on|and|for|open|find|send|play)$")

OFF = r"(клод )?((ну|все|а|тогда|теперь|давай|так|и|можешь) )*(выключись|выключайся|выключиться|отключись|отключайся|отключиться|вырубись|усни|засни|спи)( (тогда|уже|теперь|пожалуйста|клод))*"      # просьба уснуть с добавочными словами: «выключись тогда»
BYE = (r"\b(^" + OFF + r"$|отбой|конец работы|на сегодня (все|хватит|достаточно)|(все|хватит|достаточно) на сегодня|закрывайся|закройся|закрой(ся)? клод|закрыть клод|клод закрой(ся)?|закрой себя|(заканчиваем|закончили|закончим|кончаем) (работу|работать|на сегодня)|(все|всё) заканчиваем|"
       r"выключайся|отключайся|засыпай|иди спать|усн[иы]|можешь (идти|отдыхать|спать|быть свободен)|ты свободен|я закончил|на этом все|больше не нужен|до завтра|до свидания|(клод|ну все) пока|пока клод|"
       r"клод (спи|спать|спокойной ночи)|go to sleep|good ?night клод|that s all( for today)?|we re done|shut down клод|"
       r"(\S{0,2}[ао]жу|говорю)( тоб[іи])?( же)? (за ?сн[иыіе]й?|засинай)$)\b")
DICTATE = r"^(клод )?((и|а|ну|теперь|еще) )*(напиши|скажи|передай|ответь|отправь|добавь|спроси)\b (?!погод|сколько|который)"        # диктует сообщение: паузы между словами длиннее
DOING = r"^(клод )?(напиши|отправь|ответь|включи|открой|найди|скажи|переведи|write|send|open|find|play)\b"
SPAT = r"(клод )?((ну|все|а|теперь|давай|я|же|кажу|говорю|коротко) )*(спать|сп[иыі]|[ув] ?сн[иыі]|усне|[оа]сн[иыі]|за ?сн[иыіе]й?|засинай|за ?синай|спати|спаты|usn[iy]|zasn[iy])( клод)?( пожалуйста| будь ласка)?"      # одно слово «спать»: только если во фразе нет ничего другого
ACT = r"\b(удали|удалить|сотри|очисти|убери|закрой|сверни|разверни|открой|включи|выключи|останови|поставь|напиши|отправь|найди|запусти|перейди|пролистай|прокрути|нажми|сохрани|скопируй|вставь|переключи|создай|покажи|ответь|видали|зитри|delete|erase|close|minimize|open|type|send|pause)\b"      # дело, которое надо сделать до сна
bye = lambda t: len(t.split()) <= 9 and (re.search(BYE, t) or re.fullmatch(SPAT, t)) and not re.search(DOING, t) and not re.search(ACT, re.sub(BYE, " ", t))      # «удали сообщение, а потом усни»: сначала дело, уснёт Claude словом «Сплю»

class Ears:
    def __init__(self, make_brain, pc, speak, show=lambda state, text="": None, beep=lambda kind: None, line=None):
        self.beep = beep; self.on_sleep = None; self.level = lambda v: None
        self.mu = threading.RLock(); self.vad = VAD()
        self.line = line or answer.Line()                       # модели грузит она, слушаем ими по очереди
        self.asr, self.asr2, self.second_ear = self.line.first, self.line.short, self.line.third
        self.pc, self._speak, self.show = pc, speak, show
        self.voice_mu = threading.Lock()
        self.cuts = 0
        self.state = "сон"; self.rest = np.zeros(0, np.float32); self.pre = collections.deque(maxlen=12); self.seg = None
        self.quiet = self.idle = 0.0; self.speaking = False; self.saying = ([], 0.0); self.mask = None; self.expect = 0.0; self.extra = 0; self.hold = None; self.pause = S.PAUSE; self.tail = []; self.when = -9.0
        self.topic = (None, 0.0); self.last_text = None; self.same = 0.0; self.near = []; self.own = self.load_own(); self.last_fast = None; self.checked = self.hits = 0; self.hush = lambda: None; self.history = []
        self.serial = 0; self.lang_mu = threading.Lock(); self.pool2 = concurrent.futures.ThreadPoolExecutor(1); self.tongue = (None, -9999.0); self.lang = S.HOME; self.on_lang = lambda l: None
        self.line.wire(self); self.brain = make_brain(self.line.ask, self.done, self.step); self.brain.tell = self.talk; self.spec = None; self.ahead = None; self.held = ""; self.noisy = 0.0; self.early = None; self.pool = concurrent.futures.ThreadPoolExecutor(1); self.set("сон")
        if hasattr(self.brain, "unfinished"): self.brain.unfinished = self.unfinished
    OWN = os.path.join(S.HERE, "wake.txt")
    COMMON = set("привет приветик вот и а ну тут там ты как так это что кто да нет всем пока мой моя наш от под код кот год где уже еще просыпайся hello hi hey".split())
    def load_own(self):
        """Как этот микрофон слышит Хозяина: искажения «Клод, привет», которые помощник запомнил сам."""
        try: return {l.strip() for l in open(self.OWN, encoding="utf-8") if l.strip()}
        except OSError: return set()
    def learn_wake(self):
        """Не проснулся, а через несколько секунд его позвали снова: значит, и в первый раз звали его."""
        new = {t for w, two in self.near if time.monotonic() - w < 15 for t in two if 2 <= len(t.split()) <= 3 and like(t) >= 0.6 or len(t.split()) == 1 and len(t) >= 6 and like(t) >= 0.6}
        new = {t for t in new if not set(t.split()) <= self.COMMON} - self.own          # обычные слова сами по себе будить не должны
        self.near = []
        if new:
            self.own |= new
            with open(self.OWN, "w", encoding="utf-8") as f: f.write("\n".join(sorted(self.own)[-60:]) + "\n")
            print("    теперь просыпаюсь и на:", ", ".join(sorted(new)), flush=True)
    def step(self, s):
        """Claude ещё делает следующую просьбу: окошко и уши должны это знать."""
        if self.state == "сон": return
        if self.state == "слушаю" and not self.brain.stopped: self.set("работаю", s)
        else: self.show("работаю", s)
    def set(self, s, text=""):
        with self.mu:
            if s == "сон": self.next_phrase()
            keep = self.seg is not None and s not in ("вопрос", "сон") and self.state != "сон"      # Хозяин как раз говорит: не терять начало фразы
            self.state = s; self.idle = 0.0; self.hold = None
            if not keep: self.seg = None; self.quiet = 0.0; self.pre.clear(); self.vad.reset()
        self.history.append((s, text)); self.show(s, text)
    def speak(self, t):
        if not t: return
        t = re.sub(r"(?=\S*\d)(?:[0-9A-Fa-f]{4,}-?){3,}\S*", "файл", t)             # коды из имён файлов вслух не читаем
        cuts = self.cuts
        with self.voice_mu:                                  # фраза идёт кусками: чужая не должна вклиниться между ними
            if cuts != self.cuts: return
            self.saying = (commands.norm(t).split(), time.monotonic() + 60); self.speaking = True; self.checked = self.hits = 0
            try:
                for part in tongues.pieces(t, self.lang):
                    if cuts != self.cuts: break              # перебили: остальные куски не договариваем
                    self._speak(part)
            finally: self.speaking = False; self.saying = (self.saying[0], time.monotonic() + 0.4)
    def own_echo(self, seg): return self.line.own_echo(seg)
    def quiet_now(self):
        """Замолчать сразу."""
        if self.speaking: self.cuts += 1; self.hush()
    def barge(self):
        """Хозяин перебивает: проверяем последние две секунды, пока помощник ещё говорит."""
        if self.own_echo(self.seg[-62:]) >= 0.8: self.hits = 0; return
        a = self.loud(np.concatenate(self.seg)[-RATE * 2:]); own = {commands.key(x) for x in self.saying[0]}
        if "та" in own: own.add("да")                               # своё «та» распознаётся как «да»
        hit = lambda t: {x for x in commands.norm(t).split() if x in CUT and x not in ("ok", "okay", "ладно", "короче", "понял") and commands.key(x) not in own and x not in own}
        one = hit(self.asr2.recognize(a, sample_rate=RATE)); two = one and hit(self.asr.recognize(a, sample_rate=RATE, language=S.LANG))
        if not two: self.hits = 0; return                        # в эхе из колонок одной модели часто мерещится «да» или «okay»: верим только обеим
        self.hits += 1
        if self.hits > 1 or one & two & {"стоп", "стой", "хватит", "клод", "подожди", "погоди", "тихо", "замолчи", "stop"}: self.quiet_now()
    def talk(self, t):
        t = self.last_said = self.phrased(t); threading.Thread(target=self.speak, args=(t,), daemon=True).start()
    last_said = None
    SAY_AGAIN = r"(клод )?((а|ну|еще раз) )*(повтори(те)?( еще раз)?|скажи еще раз|что т[ыи] (сейчас |щойно )?сказа(л|ла|в)|не расслышал\w*|repeat( that| it)?|say (that|it) again|what did you say)( пожалуйста| please)?( что т[ыи] (сейчас |щойно )?сказа(л|ла|в)| what you said)?"
    def phrased(self, t): return tongues.Said(tongues.tr(t, self.lang)) if t else t
    def aside(self, heard):
        """Посреди вопроса сказано не «да» и не «нет». «Выключи музыку» - отдельная просьба: выполнить сразу. True - это была она."""
        bare = [y for t in heard if len((y := re.sub(r"^(нет|да|ні|так) ", "", commands.norm(t))).split()) > 1]; f = next((f for f in (self.quick(self.ru(y)) for y in reversed(bare)) if f), None)
        if not f: return False
        try: self.told(bare[-1], f())
        except Exception as e: print("ошибка:", e)
        self.beep("ok"); print("    посреди вопроса выполнил:", bare[-1], flush=True); return True
    def kept(self, a, t):
        """Последние фразы - на диск, если Хозяин это включил."""
        heard.keep(a, t)
    def mine(self, t):
        """Пока помощник говорит, микрофон слышит и его. Вычеркиваем его слова, остаётся ответ Хозяина."""
        if not self.mask: return t
        w = commands.norm(t).split(); own = [commands.key(x) for x in self.mask]; near = lambda k: next(iter(difflib.get_close_matches(k, own, 1, 0.75)), k)
        if verdict(commands.norm(t)) in (True, False): return t
        if len(w) <= 2 and w != self.mask[-len(w):]: return t      # короткий ответ («первую») на его же вопрос - это Хозяин
        b = [m for m in difflib.SequenceMatcher(None, [near(commands.key(x)) for x in w], own, autojunk=False).get_matching_blocks() if m.size]
        if not b or sum(m.size for m in b) / len(w) < 0.4 and b[0].a: return t
        rest = w[b[-1].a + b[-1].size:]                             # сначала звучал он сам, потом Хозяин: остаётся конец
        return " ".join(rest) if len(rest) >= 2 or rest and verdict(rest[0]) in (True, False) else ""
    def done(self, text):
        s, self.spec = self.spec, None
        if self.state == "сон": return                      # ответ опоздал: уснувший не заговаривает и не начинает слушать
        if s and s.get("full") and not isinstance(text, Label): self.set("работаю", s.get("heard") or s["full"]); return self.brain.say("Это была только часть фразы. Целиком: " + s["full"])
        return self._done(text)
    ASKS = (r"\?|\b(?:расскажи|розкажи|розповіси?|подскажи|підкажи|скажи (?:мне|мені)|прочитай|прочти|озвучь?|переведи|переклади|объясни|поясни|перечисли|перелічи|назови|назви|опиши|посчитай|порахуй|"
            r"tell me|read|translate|explain|describe|dime|léeme|traduce|dis-moi|traduis|sag mir|übersetze?|dimmi|traduci|leggi|powiedz mi|przeczytaj|przetłumacz|diz-me|traduz)\b|"
            r"^(?:(?:а|и|і|й|ну|так|слушай|слухай|клод|ок|окей|and|so|ok|okay|hey|claude|y|et|und|e|i)[ ,]+)*(?:что|шо|що|чи|ли|как\w*|як\w*|сколько|скільки|кто|хто|где|де|когда|коли|куда|куди|откуда|звідки|почему|чому|зачем|навіщо|есть ли|чей|чий|"
            r"what\w*|which|who|where|when|why|how|is|are|do|does|qué|cuál|cuánt\w*|quién|dónde|cuándo|cómo|quel\w*|combien|qui|où|quand|pourquoi|comment|was|welche\w*|wie|wer|wo|wann|warum|cosa|quale|quant\w*|chi|dove|come|co|jak\w*|ile|kto|gdzie|kiedy|dlaczego|czy|qual|quant\w*|quem|onde|quando|como)\b")
    wish = ""                                                   # последняя просьба: вопрос или дело
    def aloud(self, text, sign):
        """Говорить ли это вслух. Да: ответ на вопрос, встречный вопрос, беда. Отчёт о сделанном - только на карточке, вместо слов мягкий звук."""
        return sign or text.strip().endswith("?") or text.strip(" .!") in tongues.WORDS or bool(re.search(self.ASKS, self.wish.lower()))
    def _done(self, text):
        sign = isinstance(text, Label)                          # надпись самой программы: сбой, лимит, вход в Claude
        if not sign and text.lstrip().startswith(">>"): sign = True; text = text.lstrip()[2:].lstrip()      # так Claude помечает то, что нужно услышать
        if isinstance(text, Label): text = tongues.tr(text, self.lang)
        else: text = re.sub(r"(?<=\S)\s*\n\s*Готово\W*$", "", text)
        t = text.strip(" .!…").lower(); self.set("слушаю", text)
        if t == "": return                                  # обрывок фразы: молча слушаем дальше
        if t == "сплю": return self.sleep()
        if t in ("готово", "done"): return self.beep("ok")
        if text.strip().endswith("?"): self.expect = time.monotonic() + 90        # ждём ответ, даже из одного слова
        if self.aloud(text, sign): return self.talk(text)
        self.last_said = self.phrased(text); self.beep("ok")     # «повтори» прочитает и то, что было только на карточке
    loud = staticmethod(loud)
    def write(self, a):
        """Звук -> текст с правильными именами."""
        return self.tidy(self.raw(a))
    def raw(self, a): t = self.last_text = commands.app_names(self.both(a)); return t
    def next_phrase(self):
        with self.lang_mu: self.serial += 1; return self.serial
    def both(self, a):
        """Слушают обе модели сразу. Украинский и другие языки главная слышит вторая, русский и английский - первая."""
        number = self.next_phrase(); a = self.loud(a); two = self.pool2.submit(self.second_ear, a) if self.second_ear.model is not None and self.state != "сон" and tongues.more() else None
        t = self.asr.recognize(a, sample_rate=RATE, language=S.LANG).strip()
        if two is None:
            if self.state != "сон": self.hears(t, "")              # во сне говорят не ему: язык по чужим словам не меняем
            return t
        try: return self.pick(t, two.result(4 if self.spoke() or S.HOME not in ("ru", "en") else 0.6))
        except concurrent.futures.TimeoutError:                     # ноутбук занят: эту фразу берём как есть, а язык узнаем к следующей
            def late(f):
                with self.lang_mu:
                    if number == self.serial and self.state != "сон" and not f.cancelled() and not f.exception(): self.pick(t, f.result())
            two.add_done_callback(late); return t
        except Exception as e: print("языки:", type(e).__name__, str(e)[:120], flush=True); return t
    def spoke(self):
        """Язык недавних фраз, если это не русский и не английский."""
        return self.tongue[0] if time.monotonic() - self.tongue[1] < 300 else None
    def pick(self, t, x):
        """Верная запись, и на языке разговора: в украинском - украинскими буквами, а название программы латиницей, если первая модель его расслышала."""
        y = self.choose(t, x)
        if self.lang != "uk" or self.state == "вопрос" or time.monotonic() < self.expect or re.search(r"напиш|надішл|надсил|відправ|отправ|передай|перекла|перевед|допиш|встав|друк|печат|диктую|скаж", (t + " " + x).lower()): return y      # диктует или отвечает: его слова не трогаем
        k = [bool(re.search("[а-яёіїєґ]", w.lower())) for w in x.split()]
        if y == t and sum(k) * 2 > len(k): y = x                 # украинский слышит только вторая
        if not re.search("[а-яёіїєґ]", y.lower()): return y
        w = re.findall(r"[A-Za-z][\w'-]*", t); own = re.findall(r"[^\W\d_]+", y)
        if w and re.search(r"[A-Za-z][\w' -]*$", t) and t.lower().endswith(" ".join(w).lower()) and (len(w) > 1 or len(own) == 2) and len(own) > len(w) and not re.search("[A-Za-z]", y) and tongues.sounds(" ".join(own[-len(w):]), " ".join(w)):
            y = y[:[m.start() for m in re.finditer(r"[^\W\d_]+", y)][-len(w)]] + " ".join(w) + (y[-1] if y[-1] in ".!?" else "")
        return tongues.ukrainian(y)
    def choose(self, t, x):
        """Что из двух записей верно: русскую и английскую речь лучше слышит первая модель, остальные языки - только вторая."""
        w = commands.norm(x).split(); home = "uk" in S.LANGS and "uk" in (self.lang, self.spoke(), S.HOME)
        if "uk" in S.LANGS and "ў" in (t + x).lower():      # белорусские буквы: модель так записала украинскую речь
            y = next((s for s in (x, t) if "ў" not in s.lower() and tongues.ukr(s)), "") or tongues.unbelarus(x if "ў" in x.lower() else t)
            self.tongue = ("uk", time.monotonic()); self.turn("uk"); return y
        if home and (y := tongues.cyrillic(x)): x = y; lang = "uk"      # украинскую речь вторая модель изредка пишет латиницей
        else: lang = tongues.which(t, x, self.spoke(), self.lang)
        if lang not in (None, "uk", "ru") and home and self.spoke() and re.search("[а-я]", t.lower()) and len(w) < 5 and not tongues.said(lang, x) and not tongues.greeted(x) and not re.search(tongues.SIGN.get(lang, r"(?!)"), x.lower()): lang = None      # обрывок украинской речи «похож» на португальский: язык не меняем
        if "ru" not in S.LANGS and lang in (None, "ru") and x and re.search("[а-яёіїєґ]", t.lower()) and not (tongues.english(x) and "en" in S.LANGS):      # человек по-русски не говорит: русская запись первой модели - ослышка, берём вторую
            if self.spoke() or S.HOME not in ("ru", "en"): self.turn(self.spoke() or S.HOME)
            return x
        if lang == "ru" and (tongues.hail(t) or tongues.hail(x)): lang = None           # один оклик «привет, Клод» язык не выдаёт
        if lang == "ru":
            if len(w) > 1 and not self.unsure(f"{t} {x}", len(w)) and not (self.spoke() and (self.state == "вопрос" or len(w) < 4 and tongues.rus(x, True) < 2)) and self.turn("ru", t): self.tongue = (None, -9999.0)      # перешёл на русский. Одно русское слово в короткой фразе язык разговора не меняет
            return t
        if lang: self.tongue = (lang, time.monotonic()); self.turn(lang); return x
        if self.spoke() and tongues.same(t, x): return x           # «так», «погода завтра»: слова общие, разговор идёт дальше на своём языке
        if self.hears(t, x): self.tongue = (None, -9999.0)
        return t
    def hears(self, t, x):
        """Русская или английская фраза: на каком языке теперь отвечать. Короткое и неясное язык не меняет. True - сказано уверенно."""
        a = commands.norm(t); w = a.split(); same = tongues.same(t, x)
        if "uk" in S.LANGS and tongues.language(t) == "uk": self.tongue = ("uk", time.monotonic()); self.turn("uk"); return False
        if self.state == "вопрос" and self.spoke(): return False      # ответ посреди украинского разговора: дальше всё равно по-украински
        if tongues.english(t) and (same or len(set(w) & tongues.ENGLISH) > 1): return self.turn("en", t)
        if self.spoke() and (not same or len(w) < 4): return False      # одна неясная фраза посреди разговора язык не меняет: чаще это ослышка
        if self.unsure(a, len(w)): return False
        if len(w) > 1 and re.search("[а-я]", a) and not tongues.hail(a) and not tongues.hail(x) and (len(w) > 3 or same or not x): return self.turn("ru", t)
        return False
    def unsure(self, t, n):
        """Дома говорят по-украински: короткая фраза без единого ясно русского слова («открый google browser») на русский не переводит."""
        return self.lang == "uk" == S.HOME and n < 4 and not tongues.rus(t, True)
    almost = None                                             # на каком языке была прошлая короткая фраза, если он не совпал с языком разговора
    def turn(self, lang, t=""):
        """Перейти на другой язык. t - сама фраза, если её мало: одна короткая или с одним названием программы («закрой HitmanPro») разговор не переключает. Два ясно русских слова («что нажать») или вторая такая фраза подряд - да. True - теперь говорим на нём."""
        was, self.almost = self.almost, None
        if lang == self.lang: return True
        w = commands.norm(t).split(); n = sum(x in tongues.ENGLISH for x in w) if lang == "en" else len(re.findall(r"\b[а-яё]+\b", " ".join(w)))
        if t and n < 4 and tongues.rus(t, True) < 2 and was != lang and lang in S.LANGS and not self.mask: self.almost = lang; return False
        if self.mask or lang not in S.LANGS: return False      # на языке, которого человек не называл, программа не заговорит; mask: это мог быть он сам из колонок
        self.lang = lang; print("    язык:", tongues.REPLY[lang], flush=True); self.on_lang(lang); return True
    def ru(self, t):
        """Фраза на другом языке -> русская команда, чтобы частые просьбы выполнялись сразу. Русская и английская не меняются."""
        lang = tongues.language(t, self.spoke()) or ((self.spoke() or (self.lang if self.lang not in ("ru", "en") and not re.search("[a-z]", t) else None)) if len(t.split()) <= 3 else None)
        if not lang and not re.search("[а-яіїєґ]", t) and (r := tongues.said("en", t)): return r
        r = tongues.russian(t, lang) if lang else t
        return t if r == tongues.flat(t) else r                  # переводить было нечего: русские слова оставить как есть, с «ы»
    def tidy(self, t): return self.mine(commands.fix_names(t))
    def short(self, a):
        """Короткое слово слушают обе модели."""
        a = self.loud(a); z = np.zeros(3200, np.float32)
        one, two = self.mine(commands.norm(self.asr2.recognize(np.concatenate([z, a, z]), sample_rate=RATE))), commands.norm(self.write(a))
        if self.state == "сон" or not (self.spoke() or tongues.language(two)): return [one, two]
        two = self.ru(two); return [one, two] if self.mask else [two, two]      # короткие слова других языков первая модель не знает

    def feed(self, pcm):
        """Кусочек звука с микрофона (16 кГц, 16 бит)."""
        self.rest = np.concatenate([self.rest, np.frombuffer(pcm, np.int16).astype(np.float32) / 32768])
        while len(self.rest) >= FR:
            x, self.rest = self.rest[:FR], self.rest[FR:]
            with self.mu: self._frame(x)
    def lost_ear(self):
        """Микрофон пропал или сменился посреди фразы: её обрывок забыть, иначе к нему приклеится то, что скажут потом."""
        with self.mu: self.seg = self.hold = self.spec = self.early = self.ahead = self.mask = None; self.quiet = 0.0; self.rest = self.rest[:0]; self.pre.clear(); self.vad.reset()
        self.level(0.0)
        with self.line.mu: self.line._clean(); self.line.rest = self.line.rest[:0]; self.line.vad.reset()
    def recover(self):
        """После сбоя на одной фразе: забыть её и слушать дальше."""
        with self.mu: self.seg = self.hold = self.spec = self.early = self.ahead = self.mask = None; self.quiet = 0.0; self.rest = self.rest[:0]; self.pre.clear(); self.vad.reset()
        if self.state == "слушаю": self.show("слушаю", "Повтори, пожалуйста")
    def _frame(self, x):
        dt = FR / RATE; p = self.vad(x)
        if self.state != "сон": self.level(float(np.sqrt(np.mean(x * x))) if p > 0.3 else 0.0)
        if self.seg is None:
            self.pre.append(x); self.idle += dt
            if p > 0.5: self.next_phrase(); self.seg = list(self.pre); self.pre.clear(); self.quiet = 0.0; self.echo = time.monotonic() < self.saying[1]
            elif self.hold is not None and self.idle >= self.pause: a, self.hold = self.hold, None; self.task(self.held, a)
            elif self.state == "слушаю" and not self.speaking and self.idle > (max(90, S.SLEEP_AFTER) if time.monotonic() < self.expect else S.SLEEP_AFTER): self.sleep(f"тишина {self.idle:.0f} c")
            return
        self.seg.append(x); self.quiet = 0.0 if p > 0.35 else self.quiet + dt
        if self.state == "слушаю" and not self.speaking:        # распознавать начинаем уже в паузе, не дожидаясь её конца
            if self.quiet == 0.0: self.ahead = None
            elif self.quiet >= 0.18 and self.ahead is None: a = np.concatenate(self.seg); self.ahead = (len(a), self.pool.submit(self.raw, a if self.hold is None else np.concatenate([self.hold, a])))
        if self.speaking:
            self.echo = True; self.checked += 1
            if self.checked >= 14 and len(self.seg) > 12: self.checked = 0; self.barge()
        if self.quiet >= 0.45 or len(self.seg) * dt > 25:
            if self.spec and self.state == "работаю": self.spec["busy"] = True          # действие подождёт, пока разберём продолжение
            self.same = min(self.own_echo(self.seg), self.own_echo(self.seg[-55:])) if self.echo or time.monotonic() < self.saying[1] else 0.0
            a = np.concatenate(self.seg); self.seg = None; self.idle = 0.0; self.early, self.ahead = self.ahead, None
            self.mask = self.saying[0] if self.echo or time.monotonic() < self.saying[1] else None
            try: self.phrase(a)
            finally: self.mask = None

    def phrase(self, a):
        if self.state == "вопрос": return self.line.hear(a)      # согласие разбирается отдельно
        if self.mask and self.same >= 0.8: self.early = None; return      # это он сам из колонок, а не Хозяин
        try: self.listen(a)
        finally:
            t, self.last_text = self.last_text, None
            if t and not self.mask: self.kept(a, t)
    def listen(self, a):
        if self.state == "сон":
            now = time.monotonic(); two = self.short(a[:RATE * 5]); left = next((x for x in map(awake, two) if x is not None), None)
            if left is None and self.own & set(two): left = ""
            more = list(self.tail) if now - self.when < 4 else []
            if left is None and len(a) < RATE * 3.5 and any(two):                  # ещё один взгляд: строго по-русски
                ru = commands.norm(self.asr.recognize(self.loud(a), sample_rate=RATE, language="ru")); two.append(ru); left = awake(ru)
            if left is None and now - self.when < 4: left = next((x for x in (awake(f"{p} {t}") for p in self.tail for t in two) if x is not None), None)      # «Клод» ... «привет»
            if left is None: left = next((x for x in map(called, two) if x is not None), None)
            if left is None: left = self.asleep(two, now, len(a) < RATE * 4)
            if left is None and len(a) < RATE * 6 and self.second_ear.model is not None:      # «Клод, привіт», «hola Claude»
                x = commands.norm(self.second_ear(self.loud(a)))
                def which(y): k = tongues.language(y) or tongues.greeted(y); return [k] if k in tongues.YESNO else [l for l in tongues.more() if l in tongues.YESNO]
                for x, lang in [(y, l) for y in dict.fromkeys([x, *two]) if y and len(y.split()) <= 10 for l in which(y)]:
                    r = tongues.russian(x, lang); left = awake(r)
                    if left is None and re.fullmatch(RISE, r) and now - self.slept < 300: left = ""      # «прокинься», «despierta» - как «проснись»
                    if left is None and re.fullmatch(rf"(клод |ну |а )?({ROUSE})", x): left = ""      # ясное «прокинься» от украинской модели будит, сколько бы он ни спал
                    if left is not None:
                        more.append(r); self.tongue = (lang, time.monotonic()); self.turn(lang); break
            if left is False: return
            if left is None and len(a) > RATE * 5:                                # длинная фраза: выше слушали только начало, а позвать могли в середине или в конце
                full = commands.norm(self.asr2.recognize(self.loud(a), sample_rate=RATE)); left = called(full); more.append(full)
                if left is None and re.search(rf"\b({NAMED}|{HELLO})\b", full): left = called(commands.norm(self.write(a)))
            if left is None:
                self.near =[x for x in self.near if now - x[0] < 15] + [(now, two)]
                self.tail, self.when = [x if len(x.split()) <= 2 else x.split()[-1] for x in (two if len(a) <= RATE * 5 else [full]) if len(x.split()) <= 2 or re.fullmatch(rf"{NAMED}|{HELLO}", x.split()[-1])], now      # «...и тут говорю привет» - пауза - «клод»
                if len(a) > RATE * 5 or any(len(x.split()) > 5 for x in two):      # звали посреди длинной фразы, но не разобрал: в журнал только соседние слова
                    near = next((m[0] for x in ([full] if len(a) > RATE * 5 else two) if (m := re.search(rf"(\S+ )?\b({NAMED}|просыпайся|проснись|привет( \S{{1,5}})?$)( |$)(\S+)?", x))), None)
                    if near: print(time.strftime("%H:%M:%S"), "не проснулся посреди фразы | ..." + near + "...", flush=True)
                if any(len(x.split()) <= 5 and re.search(rf"\b({NAMED}|{ALIKE}|{HELLO}|{UP})\b", x) for x in two): print(time.strftime("%H:%M:%S"), "не проснулся |", " / ".join(two), flush=True)
                return
            heard = [x for x in (*two, *more) if x]
            if self.calm > -999.0 and not any(re.search(rf"\b{NAMED}\b", x) or re.fullmatch(RISE, x) for x in heard):      # сам попросил уснуть: одного похожего слова мало
                late = now - self.calm >= 60                      # позже минуты: ясная просьба или повторный зов тоже будят, имя ведь может расслышаться криво
                again = late and (now - self.knock < 10 or bool(left) and bool(self.quick(left))); self.knock = now
                if not again and len(a) < RATE * 5 and self.second_ear.model is not None:      # имя расслышано криво: спросить вторую модель
                    x = commands.norm(self.second_ear(self.loud(a))); again = any((r := tongues.russian(x, l)) and re.search(rf"\b{NAMED}\b", r) and awake(r) is not None for l in tongues.more() if l in tongues.YESNO)
                if not again: print("    просил уснуть, не просыпаюсь на:", " / ".join(heard)[:100], flush=True); return
            print("    проснулся на:", " / ".join(heard)[:100], flush=True)
            self.learn_wake(); self.tail = []; self.set("слушаю"); own = left; self.last_text = self.last_text or next((x for x in heard if x), "")
            if left:                                                  # «привіт, Клод, відкрий Spotify»: проснулся, а просьбу слушаем заново, на её языке
                t = self.write(a); r = self.ru(commands.norm(t)); r = awake(r) or called(r)
                if r: left, own = r, self.after(t)
            if self.second_ear.model is not None and len(a) < RATE * 5: self.pool2.submit(self.greet, a)
            elif self.second_ear.model is None and getattr(self.second_ear, "why", "") and tongues.deaf(self.second_ear.why): threading.Thread(target=self.deaf, args=(" ".join(two),), daemon=True).start()
            try: self.brain.start()
            except Exception as e: print("Claude:", e)
            self.beep("on")
            if len(left.split()) > 1: self.command(own if not self.quick(left) else left, None, own)              # «Клод, привет, открой Spotify» одной фразой
            return
        if self.state == "работаю" and self.sleepy(a): return self.goodnight()
        s = self.spec      # пока слушаем обе модели, другой поток может забрать фразу: держим свою ссылку
        if self.state == "работаю" and s and time.monotonic() - s["t0"] < 6 and not any(re.fullmatch(STOP, x) or re.fullmatch(SPAT, x) or re.fullmatch(OFF, x) for x in self.short(a)) and self.spec is s:
            both = np.concatenate([s["audio"], a]); full = tongues.Heard(self.write(both)); s["heard"] = full; s["full"] = self.second(full, both); self.show("работаю", full)      # пометки для Claude на карточку не идут
            time.sleep(0.05)
            if self.spec is not s and self.state == "слушаю": self.set("работаю", full); self.brain.say("Это была только часть фразы. Целиком: " + s["full"]); return      # ответ пришёл, пока дослушивали
            if self.spec is s: s["audio"] = np.concatenate([s["audio"], a]); s.pop("busy", None)      # Claude ещё думает: полную фразу он получит перед первым действием
            return
        if self.state == "работаю":
            two = self.short(a) if len(a) < RATE * 3 else []
            if any(re.fullmatch(HALT, x) for x in two): return self.halt()
            if any(re.fullmatch(SPAT, x) for x in two): return self.goodnight()
            t = tongues.Heard(self.write(a)); n = self.ru(commands.norm(t))
            self.brain.lang = self.lang                          # отвечать на языке последней фразы, а не той, с которой началось дело
            if re.fullmatch(SPAT, n) or re.fullmatch(OFF, n): return self.goodnight()
            if bye(n) and "клод" in n: return self.sleep()
            if re.fullmatch(HALT, n): self.halt()
            elif self.direct and self.direct.hear(t, n): self.show("работаю", t)
            elif re.match(NAME, n) or re.match(NAME, self.short(a)[0]): self.brain.say("Поправка: " + t); self.show("работаю", t)
            elif len(n.split()) >= 2 and (self.extra < 3 or "отправ" in n):    # сказано без имени, но, скорее всего, ему
                self.extra += 1; self.show("работаю", t)
                self.brain.say(f"Пока ты работал, Хозяин сказал: «{t}». Обычно это уточнение, ответ тебе или следующая просьба: учти и выполни. Если сказано явно не тебе, не обращай внимания.")
            return
        if self.hold is not None and not re.match(DICTATE, commands.norm(self.held)) and self.sleepy(a):      # «спи» после оборванной фразы - это просьба уснуть, а не её конец
            self.hold = self.early = None; return self.goodnight()
        if self.hold is not None: a = np.concatenate([self.hold, a]); self.hold = None      # продолжение после паузы
        try: t = self.tidy(self.early[1].result(5)) if self.early else self.write(a)
        except Exception: t = self.write(a)
        self.early = None; self.command(t, a)
    @staticmethod
    def after(t):
        """Что сказано после оклика, теми же словами: «Привіт, Клод, відкрий Spotify» -> «Відкрий Spotify»."""
        m = list(re.finditer(rf"(?i)\b(?:{NAMED}|кл[оа]у?д\w*)\b", t)); x = t[m[-1].end():] if m else t; x = re.sub(rf"(?i)^(?:[\s,.!?-]*(?:{HELLO}|{UP}|привіт\w*)\b)*[\s,.!?-]*", "", x).strip(); x = x or t; return x[:1].upper() + x[1:]
    def deaf(self, said=""):
        """Вторая модель не включилась: попробовать ещё раз, а не вышло - сказать понятно, один раз за полчаса. said - чем разбудили: без второй модели слышны только русский и английский, на нём и говорить, а не на языке прошлого разговора."""
        if self.second_ear.load() or time.monotonic() - self.moaned < 1800: return
        if tongues.english(said): self.turn("en")
        elif re.search("[а-яё]", said.lower()) and not re.search("[іїєґ]", said.lower()): self.turn("ru")
        self.moaned = time.monotonic(); t = self.phrased(tongues.DEAF.get(self.second_ear.why, tongues.DEAF["сбой"]) + "."); self.show("слушаю", t) if self.state == "слушаю" else None; self.talk(t)
    moaned = -9999.0
    direct = hello = None                                              # прямые просьбы человека: даёт main.py
    def greet(self, a):
        """На каком языке позвали: первые же надписи и ответы на нём."""
        t0 = time.monotonic(); x = self.second_ear(self.loud(a)); lang = tongues.language(x) or tongues.greeted(x)
        if lang == "ru" and not tongues.rus(re.sub(r"\bпривет\w*", "", x.lower())): lang = None      # из русских слов одно «привет»: надписи остаются на прежнем языке
        if lang and self.state != "сон" and self.tongue[1] < t0: self.tongue = (lang, t0) if lang not in ("ru", "en") else (None, -9999.0); self.turn(lang)
    def asleep(self, two, now, brief):
        """Во сне, когда «Клод» не расслышан. Строка - проснуться, False - выполнил и сплю дальше, None - не ему."""
        rest = [m[1] for x in two if (m := re.match(r"(?:\S{1,3} )?(?:привет\w*|эй) (.+)", x))]
        if len(rest) >= 2 and any(self.quick(x) for x in rest): return next(x for x in rest if self.quick(x))      # «(Клод,) привет, следующий трек»: имя проглочено, но просьба ясная
        if not brief: return None
        rouse = sum(bool(re.fullmatch(rf"(клод |ну |а )?({ROUSE})", x)) for x in two)
        if rouse > 1: return ""                                  # «прокинься» расслышали обе модели: звали его, когда бы он ни уснул
        if (sum(bool(re.fullmatch(RISE, x)) for x in two) > 1 or rouse) and now - self.slept < 300: return ""      # «проснись» вскоре после того, как уснул
        if all(re.fullmatch(TUNE, x) for x in two[:2]) and any(e == "spotify.exe" and " - " in t for _, t, e in self.pc.windows()) or re.fullmatch("продолжи музыку", two[0]) and two[0] == two[1] and any(e == "spotify.exe" for _, _, e in self.pc.windows()):
            f = self.quick(two[1]) or self.quick(two[0])
            if f:
                try: f(); self.beep("ok"); print("    во сне выполнил:", two[1], flush=True)
                except Exception as e: print("ошибка:", e, flush=True)
                return False
        return None
    slept = -999.0
    calm = -999.0                                               # когда Хозяин сам попросил уснуть
    knock = -999.0                                              # когда в последний раз звали неразборчиво
    def command(self, t, audio, own=None):
        """own - что показать на карточке, если t уже переведено на русский."""
        t = tongues.Heard(t); n = self.ru(commands.norm(t)); clean = re.sub(r"^(эй |hey )?клод ", "", n)
        rest = next((x for x in (called(clean), awake(n)) if x and x != clean and self.quick(x)), None)
        if rest: clean = rest; own = own or self.after(t); t = tongues.Heard(rest); audio = None      # говорил с кем-то, а потом «привет Клод, следующий трек»: выполнить только то, что после зова
        if self.speaking:
            if not clean: return                                 # это был конец его собственного предложения, а не Хозяин
            if self.mask and audio is not None:
                other = commands.key(self.short(audio)[0].replace(" ", ""))
                if difflib.SequenceMatcher(None, commands.key(clean.replace(" ", "")), other).ratio() < 0.5: return      # две модели услышали разное: снова эхо
            self.quiet_now()
            if re.fullmatch(STOP, clean) or clean in ("тихо", "замолчи", "понял", "ладно"): return
        if self.hello and self.hello.again(own or t): return
        if self.last_said and re.fullmatch(self.SAY_AGAIN, clean): return self.talk(self.last_said)      # «повтори»: ещё раз сказать то же самое, без Claude
        if self.direct and self.direct.hear(own or t, n): return      # компьютер, доступ администратора: только по прямой просьбе, мимо Claude
        # одиночное «спать» первая модель может расслышать иначе: короткое слово проверяют обе
        if re.fullmatch(SPAT, clean) or audio is not None and len(clean.split()) == 1 and len(audio) < RATE * 2.5 and (any(re.fullmatch(SPAT, x) for x in self.short(audio)) or not self.quick(clean) and self.sleepy(audio)): return self.goodnight()
        if bye(clean if rest else n) or re.fullmatch(r"(пока|спи|отбой) \w{0,2}(лод|лад|лот|код|кот|от)", clean) or re.fullmatch(r"(клод )?(пока|спи|до свидания|bye|goodbye|sleep)( клод)?", clean): return self.sleep()
        fast = self.quick(clean)
        if not fast and self.lang == "uk" and (m := tongues.mend(t)) and m != clean and not re.search(r"закрой|выключи|удали|отправь|напиши|выключайся", m) and (fast := self.quick(m)): clean = m      # модель ошиблась на букву: безобидную команду узнаём и так
        if fast: self.last_fast = (fast, time.monotonic()) if commands.AGAIN_OK.search(clean) else None
        elif self.last_fast and time.monotonic() - self.last_fast[1] < 60 and commands.AGAIN.fullmatch(clean): fast = self.last_fast[0]; self.last_fast = (fast, time.monotonic())
        if fast and not (audio is not None and clean.startswith(("зайди", "найди", "go"))):       # за «зайди в ...» обычно следует продолжение
            try: r = fast()
            except Exception as e: r = commands.Say("Не получилось."); print("ошибка:", e)
            if r is False: self.wish = t; return self.think(t, audio)      # быстро не вышло (такой вкладки нет, звука не слышно): разберётся Claude
            self.history.append(("быстро", clean))
            self.told(clean, r); print("    выполнил сам, без Claude:", clean, flush=True)
            self.shown(own or t, r); self.reply(r); return
        if not clean or len(clean.split()) < 2 and time.monotonic() > self.expect and not commands.STEP.fullmatch(clean) and clean != "закрой": return
        self.expect = 0.0
        if audio is None: return self.task(t)
        whole = not re.search(OPEN_END, clean) and called(clean) != "" and not re.match(DICTATE, clean) and not clean.startswith(("зайди", "найди", "go"))
        if whole and len(clean.split()) >= 2:                   # фраза похожа на законченную: отдаём сразу. Если Хозяин продолжит, действие его дождётся
            self.spec = {"audio": audio, "t0": time.monotonic()}; return self.task(t, audio)
        self.held = t
        self.hold = audio; self.show("слушаю", tongues.Heard(t + " ..."))
        self.pause = 3.0 if re.search(OPEN_END, clean) else 1.3 if re.match(DICTATE, clean) or called(clean) == "" else S.PAUSE         # фраза явно не закончена - ждём дольше
    def unfinished(self):
        """Перед первым действием: не говорит ли Хозяин дальше? Вернёт полную фразу, если он её продолжил."""
        s = self.spec
        if not s: return None
        end = time.monotonic() + (0.5 if time.monotonic() < self.noisy else 2.5)
        while self.spec is s and self.seg is not None and len(self.seg) > 6 and time.monotonic() < end: time.sleep(0.02)
        if self.seg is not None and time.monotonic() >= end: self.noisy = time.monotonic() + 120       # это не он, а стрим или музыка: дальше почти не ждём
        end = time.monotonic() + 2.5
        while s.get("busy") and "full" not in s and time.monotonic() < end: time.sleep(0.02)
        self.spec = None; return s.get("full")
    def quick(self, t):
        """Быстрая команда без Claude. Помнит тему: после погоды «а завтра?» - тоже про погоду."""
        commands.TOWN[0] = self.lang if self.lang in tongues.VOICES else S.HOME      # город назвать на языке разговора
        return commands.match(t, self.pc, self.topic[0] if time.monotonic() - self.topic[1] < 180 else None)
    def told(self, t, r):
        """Claude не слышит быстрых команд, поэтому они записываются в общую память разговора."""
        self.topic = ("погода" if isinstance(r, commands.Say) and commands.ask_weather(commands.norm(t), "погода") else None, time.monotonic())
        if hasattr(self.brain, "saw"): self.brain.saw(t, str(r) if isinstance(r, commands.Say) else "")
    def second(self, t, audio):
        """Показать Claude и вторую запись: в музыке и поиске первая модель проглатывает имена, а в короткой просьбе может подменить само действие."""
        lang = tongues.language(t)
        if lang: return f"{t} (сказано {tongues.NAMES[lang]})" if lang == self.lang else t      # язык ответа один: тот же, что на карточке и в голосе
        music = re.search(r"трек|песн|музык|исполнител|групп|спотиф|spotif|найди|поищи|стрим", t.lower())
        if audio is None or len(audio) > RATE * 12 or not music and len(t.split()) > 6: return t
        two = " ".join(self.asr2.recognize(self.loud(audio), sample_rate=RATE).split())
        if re.search(r"отправ|send", f"{t} {two}".lower()): return t          # просьбы об отправке передаём только как есть
        k = lambda s: {commands.key(x) for x in commands.norm(s).split()}
        verb = lambda s: commands.key(next((x for x in commands.norm(s).split() if x != "клод"), ""))
        other = bool(two) and (not k(two) <= k(t) if music else difflib.SequenceMatcher(None, verb(t), verb(two)).ratio() < 0.5)
        return f"{t} (вторая запись той же фразы на слух: «{two}»)" if other else t
    def task(self, t, audio=None):
        self.wish = t
        fast = self.quick(self.ru(commands.norm(t)))
        if fast and (r := fast()) is not False: self.told(t, r); self.shown(t, r); self.reply(r); return
        self.think(t, audio)
    def think(self, t, audio=None):
        """Отдать просьбу Claude."""
        self.topic = (None, 0.0); self.brain.lang = self.lang
        self.set("работаю", t); self.extra = 0; self.last_fast = None
        try: self.brain.say(self.second(t, audio))
        except Exception as e: print("Claude:", e, flush=True); self.done(W("Не могу запустить Claude. {0}", e.args[0] if e.args and isinstance(e.args[0], Label) else type(e).__name__))
    def sleep(self, why="попросил"):
        self.slept = time.monotonic(); print("    уснул:", why, flush=True)
        self.calm = self.slept if why == "попросил" else -999.0
        self.brain.stop(); self.set("сон"); self.beep("off")
        if hasattr(self.brain, "rest"): self.brain.rest()      # память разговора остаётся, разрешения - нет
        if self.on_sleep: threading.Thread(target=self.on_sleep, daemon=True).start()
    def sleepy(self, a):
        """Короткое «усни», «засни», «спи»: хватит, чтобы его расслышала хотя бы одна модель. Свой голос из колонок не в счёт."""
        if self.mask or len(a) >= RATE * 2.5: return False
        a = self.loud(a); z = np.zeros(3200, np.float32)
        for ear in (lambda: self.asr2.recognize(np.concatenate([z, a, z]), sample_rate=RATE), lambda: self.second_ear(a) if self.second_ear.model is not None else ""):
            t = ear()
            if re.fullmatch(SPAT, commands.norm(t)): self.last_text = t; return True
        return False
    def goodnight(self):
        """Сказано «спать»: уснуть. Слов не нужно, играет мягкий звук."""
        self.sleep()
    def sheet(self, rows):
        """Список на карточку, на языке разговора."""
        return tongues.Said("\n".join(tongues.tr(W(k), self.lang) for k in rows))
    def shown(self, t, r):
        """Быстрая команда выполнена. На карточке список, ответ или «Готово», а не то, что расслышал."""
        if getattr(r, "card", ()): self.show("ответ", self.sheet(r.card))
        elif isinstance(r, commands.Say) and str(r).strip(): self.show("ответ", self.phrased(r))
        else: self.show("слушаю", tongues.Heard(t))
    def reply(self, r):
        """Вслух только то, что ты спросил."""
        if isinstance(r, commands.Say): self.talk(r)
        else: self.beep("ok")
    def halt(self): self.brain.stop(); self.line.refuse(); self.set("слушаю", "остановился"); self.beep("stop")
