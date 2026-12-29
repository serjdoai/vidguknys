"""То, что делается только по прямой просьбе самого человека, голосом: выключить, перезагрузить или усыпить компьютер, сейчас или ко времени; доступ к окнам администратора; не делиться с автором.
Claude сюда не достаёт, самопочинка этот файл менять не может. Компьютер выключается только после явного «так»: спрашивает и слушает ответ answer.Line.
Уши отдают сюда фразу (hear). Они работают в потоке, который подаёт звук, поэтому вопрос задаётся из другого потока: иначе ответ было бы не услышать."""
import json, os, re, sys, threading, time, unicodedata
import admin, consent, settings as S
from labels import L, W
FILE = os.path.join(S.HERE, "backup", "power.json")

# ---------------------------------------------------------------- что сказано
def plain(t):
    """Строчные буквы без знаков и надстрочных значков; украинские и русские буквы одинаковы."""
    t = "".join(c for c in unicodedata.normalize("NFD", consent.flat(re.sub(r"(\d)[:.](\d\d)\b", r"\1 dvoetochie \2", t)).replace("ł", "l").replace("ß", "ss")) if not unicodedata.combining(c)); return " ".join(t.replace("комп ютер", "компютер").split())
def _set(t): return {plain(x) for x in t.split("|")}
def _rx(words): return re.compile(r"\b(?:" + "|".join(sorted(map(re.escape, words), key=len, reverse=True)) + r")\b")
PC = _rx(_set("компьютер|компьютера|комп|компа|ноутбук|ноутбука|ноут|пк|комп'ютер|комп'ютера|комп'ютер мій|computer|the computer|my computer|laptop|the laptop|my laptop|pc|the pc|my pc|ordenador|el ordenador|mi ordenador|computador|el computador|la computadora|computadora|portátil|el portátil|el pc|ordinateur|l'ordinateur|mon ordinateur|l'ordi|le pc|le portable|den computer|den rechner|rechner|den laptop|den pc|il computer|il pc|il portatile|komputer|laptopa|o computador|o portátil|o pc|o notebook"))
DO = {"off": "выключи|выключить|выключай|отключи|выруби|погаси|заверши работу|вимкни|вимкнути|вимикай|виключи|вируби|заверши роботу|shut down|shutdown|shut|turn off|power off|power down|switch off|turn|apaga|apagar|éteins|éteindre|fahr|fahre|herunterfahren|runterfahren|schalte|schalt|mach|ausschalten|spegni|spegnere|wyłącz|wyłączyć|desliga|desligar",
      "boot": "перезагрузи|перезагрузить|перезагружай|перезапусти|перезавантаж|перезавантажити|перезапусти|restart|reboot|reinicia|reiniciar|redémarre|redémarrer|starte|neu starten|neustarten|riavvia|riavviare|uruchom ponownie|zrestartuj|zresetuj",
      "nap": "усыпи|усыпить|усыпляй|переведи|отправь|приспи|приспати|присипляй|переведи|відправ|put|send|suspende|suspender|pon|duerme|mets|versetze|schicke|bring|metti|sospendi|uśpij|coloca|põe|hiberna"}
TAIL = {"off": "herunter|runter|aus|off|down|полностью|повністю|completely", "boot": "neu|ponownie", "nap": "в сон|в спящий режим|у сон|в режим сну|в сплячий режим|to sleep|into sleep|en suspensión|a dormir|en veille|in den ruhezustand|in den schlafmodus|schlafen|in sospensione|in standby|em suspensão"}      # вторая половина глагола: «fahr den Computer herunter», «put it to sleep»
HALF = _set("fahr|fahre|schalte|schalt|mach|turn|shut|starte|put|send|pon|mets|versetze|schicke|bring|metti|coloca|põe|переведи|отправь|відправ")      # без второй половины ничего не значат
CANCEL = _rx(_set("отмени|отменить|отмена|скасуй|касуй|сасуй|скасувати|відміни|відмінити|cancel|call off|anula|cancela|cancelar|anular|annule|annuler|brich|storniere|stoppe|annulla|anuluj|odwołaj"))
PLAN = _rx(_set("выключение|отключение|перезагрузку|сон компьютера|таймер|вимкнення|вимикання|перезавантаження|сон комп'ютера|shutdown|the shutdown|restart|the restart|the timer|timer|el apagado|apagado|el reinicio|el temporizador|l'arrêt|l'extinction|le redémarrage|le minuteur|das herunterfahren|den neustart|den timer|das ausschalten|ab|lo spegnimento|spegnimento|il riavvio|il timer|wyłączenie|wyłączanie|restart komputera|o desligamento|desligamento|o encerramento|o reinício|o temporizador"))
FILL = _rx(_set("клод|claude|ну|а|и|й|та|и|пожалуйста|будь ласка|please|por favor|s'il te plaît|bitte|per favore|proszę|мой|мій|мне|мені|сам|сейчас|зараз|прямо|now|right now|ahora|maintenant|jetzt|adesso|teraz|agora|давай|okay|ok|окей|ещё|the|el|le|den|il|o|можешь|можеш|can you|could you|puedes|peux tu|kannst du|puoi|możesz|podes"))
_bare = lambda t: " ".join(FILL.sub(" ", t).split())
VERBS = {k: _rx(_set(v)) for k, v in DO.items()}; TAILS = {k: _rx({_bare(x) for x in _set(v)}) for k, v in TAIL.items()}      # вежливые и служебные слова из фразы убраны, значит, и здесь тоже
VAGUE = _set("выключи|выключи всё|отключи|вимкни|вимкни все|вимкни усе|вимикай|turn off|shut down|switch off|turn everything off|apaga|apágalo todo|éteins|éteins tout|ausschalten|schalte alles aus|spegni|spegni tutto|wyłącz|wyłącz wszystko|desliga|desliga tudo")
ACCESS = _rx(_set("доступ|доступа|доступу|доступом|права|adminrechte|administratorrechte|access|rights|permisos|permissions|droits|diritti|uprawnienia|permissões|acceso|accès|l'accès|zugriff|administratorzugriff|adminzugriff|accesso|l'accesso|dostęp|acesso")); ADMIN = _rx(_set("администратора|администратор|администратору|администраторам|администраторский|админа|админу|адміністратора|адміністратор|адміністратору|адміністраторам|адміністраторський|адміна|адміну|adminrechte|administratorrechte|administrator|admin|administrador|administrateur|administratorzugriff|adminzugriff|amministratore|administratora"))
ON = _rx(_set("включи|включить|включай|включение|дай|даю|добро на|разреши|разрешаю|предоставь|предоставляю|открой|открывай|открытие|согласен на|согласна на|активируй|увімкни|ввімкни|увімкнути|вмикай|увімкнення|дозволь|дозволяю|надай|надаю|відкрий|відкривай|відкриття|згоден на|згодна на|активуй|turn on|enable|allow|give|grant|activa|activar|enciende|doy|dale|permite|permito|concede|autorizo|active|activer|autorise|donne|accorde|permets|schalte|aktiviere|erlaube|gib|gebe|erteile|gewähre|attiva|attivare|consenti|consento|concedi|concedo|permetti|włącz|zezwól na|zezwalam na|daj|daję|ativa|ativar|liga|dou")); OFF = _rx(_set("выключи|выключить|выключай|выключение|отключи|отключить|отключение|убери|убрать|закрой|закрыть|забери|забрать|запрети|запретить|запрещаю|вимкни|вимкнути|вимикай|вимкнення|прибери|прибрати|закрий|закрити|забери|забрати|заборони|заборонити|забороняю|turn off|disable|remove|revoke|deny|desactiva|quita|apaga|désactive|coupe|deaktiviere|ausschalten|disattiva|spegni|togli|wyłącz|zabierz|desativa|desliga"))
AUTHOR = _rx(_set("автором|автору|author|the author|autor|el autor|al autor|auteur|l'auteur|dem autor|autore|l'autore|all'autore|autorem|autorowi|o autor|ao autor")); SHARE = _rx(_set("делись|делиться|делись больше|отправляй|посылай|помогай|ділися|ділись|ділитися|надсилай|відправляй|допомагай|share|sharing|send|help|compartas|compartir|envíes|partage|partager|envoie|teile|teilen|sende|condividere|condividi|inviare|udostępniaj|dziel się|wysyłaj|partilhes|partilhar|compartilhes|envies"))
ASKING = _rx(_set("как|зачем|почему|что такое|як|навіщо|чому|що таке|how|why|cómo|por qué|comment|pourquoi|wie|warum|come|perché|jak|dlaczego|como|porquê"))
NEVER = _rx(_set("не|ни|ні|never|nunca|jamais|niemals|mai|nigdy|перестань|хватит|досить|годі|припини|don't|dont|do not|stop|no|deja de|ne|arrête de|nichts|nicht|hör auf|non|smetti di|nie|przestań|não|para de"))

OPENS = _rx(_set("открой|открывай|открый|откры|открыть|запусти|запускай|включи|включай|відкрий|відкривай|відкри|виткрий|видкрый|відчини|увімкни|ввімкни|вмикай|open|launch|start|run|abre|abrir|inicia|ejecuta|ouvre|lance|démarre|öffne|starte|apri|avvia|lancia|otwórz|uruchom|włącz|abra|inicie"))
_N = {"ru": "ноль один два три четыре пять шесть семь восемь девять десять одиннадцать двенадцать тринадцать четырнадцать пятнадцать шестнадцать семнадцать восемнадцать девятнадцать двадцать", "uk": "нуль один два три чотири п'ять шість сім вісім дев'ять десять одинадцять дванадцять тринадцять чотирнадцять п'ятнадцять шістнадцять сімнадцять вісімнадцять дев'ятнадцять двадцять",
      "en": "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty", "es": "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis diecisiete dieciocho diecinueve veinte",
      "fr": "zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize dix-sept dix-huit dix-neuf vingt", "de": "null eins zwei drei vier fünf sechs sieben acht neun zehn elf zwölf dreizehn vierzehn fünfzehn sechzehn siebzehn achtzehn neunzehn zwanzig",
      "it": "zero uno due tre quattro cinque sei sette otto nove dieci undici dodici tredici quattordici quindici sedici diciassette diciotto diciannove venti", "pl": "zero jeden dwa trzy cztery pięć sześć siedem osiem dziewięć dziesięć jedenaście dwanaście trzynaście czternaście piętnaście szesnaście siedemnaście osiemnaście dziewiętnaście dwadzieścia",
      "pt": "zero um dois três quatro cinco seis sete oito nove dez onze doze treze catorze quinze dezasseis dezassete dezoito dezanove vinte"}
NUM = {}
for _t in _N.values(): NUM.update({plain(w): i for i, w in enumerate(_t.split())})
NUM.update({plain(w): v for v, t in {1: "одну|одна|одного|una|une|ein|eine|einer|einem|um|uma|jedną|pierwsza|pierwszej|первый|перша|першій", 2: "две|дві|dwie|duas|druga|drugiej|другій|друга", 3: "третій|третя|trzecia|trzeciej", 4: "четвертій|четверта|czwarta|czwartej", 5: "п'ятій|п'ята|piąta|piątej", 6: "шостій|шоста|szósta|szóstej", 7: "сьомій|сьома|siódma|siódmej", 8: "восьмій|восьма|ósma|ósmej", 9: "дев'ятій|дев'ята|dziewiąta|dziewiątej", 10: "десятій|десята|dziesiąta|dziesiątej",
    11: "одинадцятій|одинадцята|jedenasta|jedenastej", 12: "дванадцятій|дванадцята|dwunasta|dwunastej", 0: "полночь|північ|опівночі|midnight|medianoche|minuit|mitternacht|mezzanotte|północ|północy|meia-noite", 16: "dezesseis", 17: "dezessete", 19: "dezenove", 20: "двадцята|двадцятій|dwudziesta|dwudziestej", 21: "veintiuno|einundzwanzig|ventuno", 22: "veintidós|zweiundzwanzig|ventidue", 23: "veintitrés|dreiundzwanzig|ventitré", 25: "veinticinco|fünfundzwanzig|venticinque",
    30: "тридцать|тридцять|thirty|treinta|trente|dreißig|trenta|trzydzieści|trinta", 40: "сорок|forty|cuarenta|quarante|vierzig|quaranta|czterdzieści|quarenta", 45: "fünfundvierzig|quarantacinque|тридцять пять", 50: "пятьдесят|п'ятдесят|fifty|cincuenta|cinquante|fünfzig|cinquanta|pięćdziesiąt|cinquenta"}.items() for w in t.split("|")})
NUM[plain("тридцять пять")] = 35; NUM[plain("quarantacinque")] = 45
AFTER = _rx(_set("через|за|za|in|dentro de|en|dans|in einer|tra|fra|daqui a|em|after")); HOURS = _rx(_set("час|часа|часов|година|годину|години|годин|hour|hours|hora|horas|heure|heures|stunde|stunden|ora|ore|godzinę|godziny|godzin|h")); MINS = _rx(_set("минуту|минуты|минут|хвилину|хвилини|хвилин|minute|minutes|minuto|minutos|minuten|minuti|minutę|minuty|minut|min"))
HALFH = _rx(_set("полчаса|пол часа|півгодини|пів години|half an hour|a half hour|half hour|media hora|une demi-heure|demi-heure|demi heure|einer halben stunde|halbe stunde|halben stunde|mezz'ora|mezza ora|pół godziny|meia hora")); ONEHALF = _rx(_set("полтора часа|півтори години|an hour and a half|one and a half hours|una hora y media|une heure et demie|anderthalb stunden|eineinhalb stunden|un'ora e mezza|półtorej godziny|uma hora e meia|час с половиной"))
AT = _rx(_set("в|о|об|у|на|at|a las|a la|à|um|alle|all'|a|o|às|as|la|le")); DARK = _rx(_set("вечера|вечером|вечора|ввечері|увечері|pm|p m|in the evening|at night|tonight|de la noche|de la tarde|du soir|de l'après-midi|abends|am abend|di sera|del pomeriggio|wieczorem|po południu|da noite|da tarde|дня")); DAWN = _rx(_set("утра|утром|ночи|ранку|вранці|ночі|am|a m|in the morning|de la mañana|du matin|morgens|früh|di mattina|del mattino|rano|da manhã")); JOIN = _rx({"и", "y", "e", "et", "und", "and", "i", "s", "uhr", "o clock", "ровно", "рівно", "с", "годинi", "година", "годині", "godzinie", "godzinę"})
def numbers(t):
    """Слова-числа -> цифры: «двадцять три» -> 23."""
    out = []
    for k in sorted((k for k in NUM if " " in k), key=len, reverse=True): t = re.sub(rf"\b{k}\b", str(NUM[k]), t)
    for w in t.split():
        n = NUM.get(w, int(w) if w.isdigit() and len(w) < 3 else None)
        if n is None: out.append(w)
        elif out and out[-1] in ("20", "30", "40", "50") and 0 < n < 10: out[-1] = str(int(out[-1]) + n)
        elif len(out) > 1 and out[-1] in ("y", "e", "et", "und") and out[-2] in ("20", "30", "40", "50") and 0 < n < 10: out.pop(); out[-1] = str(int(out[-1]) + n)
        else: out.append(str(n))
    return " ".join(out)
def when(t, now=None):
    """Когда: секунды с начала эпохи. None - сейчас, 0 - время названо, но непонятно."""
    now = now or time.time()
    if not t.strip(): return None
    t = re.sub(rf"^\s*{AT.pattern}\s+(?=\S)", "", t) if not AFTER.match(t.strip()) else t      # «um 23 Uhr»: португальское «um» - это ещё и «один»
    if ONEHALF.search(t): rest = ONEHALF.sub(" ", t, 1); sec = 5400
    elif HALFH.search(t): rest = HALFH.sub(" ", t, 1); sec = 1800
    else: rest, sec = numbers(t), 0
    if m := re.fullmatch(r"(?:v )?(?:в )?час (nochi|ночи|дня)", t.strip()): rest = "13" if m[1] == "дня" else "1 ночи"      # «в час ночи»: число здесь не названо
    if AFTER.search(rest):
        r = AFTER.sub(" ", rest, 1) if not sec else rest
        if not sec:
            h = re.search(rf"(?:(\d+) )?{HOURS.pattern}", r); r = r.replace(h[0], " ", 1) if h else r; m = re.search(rf"(?:(\d+) )?{MINS.pattern}", r); r = r.replace(m[0], " ", 1) if m else r
            sec = (int(h[1] or 1) * 3600 if h else 0) + (int(m[1] or 1) * 60 if m else 0)
            if re.search(r"\b(?:polovinoi|половинои|половиною)\b", r): return 0
        else: r = AFTER.sub(" ", rest, 1)
        r = JOIN.sub(" ", re.sub(r"\b(?:an?|one|un|1)\b", " ", r)).strip()
        return 0 if r or not 60 <= sec <= 86400 else now + sec
    if sec: return 0
    dark, dawn = bool(DARK.search(rest)), bool(DAWN.search(rest)); r = JOIN.sub(" ", HOURS.sub(" ", AT.sub(" ", DAWN.sub(" ", DARK.sub(" ", rest)))))
    m = re.fullmatch(r"\s*(\d{1,2})(?:(?: dvoetochie)?\s+(\d{1,2}))?(?: 0)?\s*", r)
    if not m: return 0
    h, mi = int(m[1]), int(m[2] or 0); exact = "dvoetochie" in r and re.search(r"\b0\d dvoetochie", t) or h > 12 or h == 0
    if h > 24 or mi > 59 or h == 24 and mi: return 0
    if h == 24: h = 0
    if dark and h < 12: h += 12
    d = time.localtime(now); at = lambda h, day: time.mktime((d.tm_year, d.tm_mon, d.tm_mday + day, h, mi, 0, 0, 0, -1))
    hours = [h % 24] if dark or exact else [h % 12] if dawn else [h % 12, h % 12 + 12]      # «о 11» без «ранку» и «вечора»: ближайшее из двух, вопрос назовёт время целиком
    return min(x for x in (at(h, day) for h in hours for day in (0, 1)) if x > now + 30)
QUIT = {_bare(x) for x in _set("выключись совсем|выключись полностью|отключись совсем|отключись полностью|выключи себя|выключи себя совсем|закрой себя|закройся|закрой программу відгукнись|закрой відгукнись|закрой vidguknys|close vidguknys|quit vidguknys|закрой помощника|выйди из программы|вимкнись повністю|вимкнись зовсім|вимкнися повністю|вимкни себе|вимкни себе повністю|закрий себе|закрийся|закрий програму відгукнись|закрий відгукнись|закрий помічника|вийди з програми|quit the assistant|quit yourself|close yourself|shut yourself down|turn yourself off completely|exit the assistant|ciérrate|apágate del todo|ferme-toi|éteins-toi complètement|beende dich|schalte dich ganz aus|chiuditi|spegniti del tutto|wyłącz się całkowicie|wyłącz się zupełnie|fecha-te|desliga-te por completo")}
def ask_for(t):
    """Что просит фраза: ("off" | "boot" | "nap", когда) | ("cancel",) | ("vague",) | ("admin", True | False) | ("quiet",) или None - это не сюда. Лишние слова в фразе - тоже не сюда."""
    p = plain(t); bare = _bare(p)
    if not bare: return None
    if bare in VAGUE: return ("vague",)
    if bare in QUIT: return ("quit",)
    if AUTHOR.search(p) and SHARE.search(p) and NEVER.search(p) and len(p.split()) <= 9: return ("quiet",)
    for s in re.split(r"[.!?;…]+", t) if ACCESS.search(p) and ADMIN.search(p) else ():      # по предложениям: «Чому російською? Даю добро на доступ адміністратору»
        s = plain(s)
        if not (ACCESS.search(s) and ADMIN.search(s)) or len(s.split()) > 12 or NEVER.search(s) or ASKING.search(s): continue      # неясное решает Claude: у него для этого вопрос голосом
        off, on = OFF.search(s), ON.search(s) or re.search(r"\bein\b", s)
        if re.search(r"\baus\b", s): off, on = True, None
        if bool(off) != bool(on): return ("admin", bool(on))
    if CANCEL.search(bare) and PLAN.search(bare) and not re.sub(r"\s+", "", FILL.sub(" ", PC.sub(" ", PLAN.sub(" ", CANCEL.sub(" ", bare))))): return ("cancel",)
    if not PC.search(bare): return None
    if NEVER.search(p): return ("cancel", "maybe") if any(v.search(PC.sub(" ", p)) for v in VERBS.values()) and len(p.split()) <= 5 else None
    for k, rx in VERBS.items():
        m = rx.search(bare)
        if not m: continue
        left = PC.sub(" ", bare[:m.start()] + " " + bare[m.end():], 1); tail = TAILS[k].search(left)
        if m[0] in HALF and not tail: continue
        if tail: left = left[:tail.start()] + " " + left[tail.end():]
        left = " ".join(FILL.sub(" ", left).split()) if not re.search(r"\d", left) else " ".join(left.split())
        at = when(left)
        if at == 0 and not (AFTER.search(left) or HOURS.search(left) or MINS.search(left) or re.search(r"\d", numbers(left))): return None      # «вимкни комп'ютер Олі» - не про время и не про нас
        return k, at
    return None

# ---------------------------------------------------------------- сделать
QUESTION = {"off": "Выключить компьютер", "boot": "Перезагрузить компьютер", "nap": "Усыпить компьютер"}
DOING = {"off": "Выключаю компьютер", "boot": "Перезагружаю компьютер", "nap": "Усыпляю компьютер"}
LATER = {"off": "Выключу компьютер в {0}", "boot": "Перезагружу компьютер в {0}", "nap": "Усыплю компьютер в {0}"}
def _win(kind):
    """Сама Windows. Без силы: программа с несохранённым документом может не дать себя закрыть, и это правильно. Проверки подменяют эту функцию, настоящего выключения в них нет."""
    if {"stand", "phrases", "selftest"} & set(sys.modules): raise RuntimeError("в проверках компьютер не выключается")
    import ctypes, subprocess
    if kind in ("off", "boot"): return subprocess.run([os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "shutdown.exe"), "/s" if kind == "off" else "/r", "/t", "0"], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode == 0      # /t больше нуля закрывал бы программы силой
    class Luid(ctypes.Structure): _fields_ = [("lo", ctypes.c_ulong), ("hi", ctypes.c_long)]
    class Priv(ctypes.Structure): _fields_ = [("n", ctypes.c_ulong), ("luid", Luid), ("on", ctypes.c_ulong)]
    a, k = ctypes.WinDLL("advapi32"), ctypes.WinDLL("kernel32"); k.GetCurrentProcess.restype = ctypes.c_void_p; h = ctypes.c_void_p(); p = Priv(1, Luid(), 2)
    if a.OpenProcessToken(ctypes.c_void_p(k.GetCurrentProcess()), 0x28, ctypes.byref(h)): a.LookupPrivilegeValueW(None, "SeShutdownPrivilege", ctypes.byref(p.luid)); a.AdjustTokenPrivileges(h, False, ctypes.byref(p), 0, None, None); k.CloseHandle(h)
    return bool(ctypes.WinDLL("powrprof").SetSuspendState(0, 0, 0))
def clock(at, now=None):
    """«23:00», а если уже другой день - «29.12, 07:00»."""
    a, b = time.localtime(at), time.localtime(now or time.time()); return time.strftime("%H:%M" if a.tm_yday == b.tm_yday else "%d.%m, %H:%M", a)
def remember(key, value):
    """Выбор человека - в me.json."""
    S.ME[key] = value
    S.save_me()

class Direct:
    LATE = 60                                                  # опоздали больше чем на минуту: компьютер спал, ничего не выключаем
    def __init__(self, ears, file=FILE):
        self.ears, self.file, self.plan, self.mu, self.stop = ears, file, None, threading.Lock(), threading.Event(); self.shown = lambda label: None; self.saving = lambda k, v: remember(k, v)
        admin.HOST[0] = self; self.last = (admin.NEVER, ())
    def tell(self, key, *a):
        """Показать и сказать на языке разговора."""
        e = self.ears; t = W(key, *a); print("    просьба напрямую:", t, flush=True)
        if e.state != "сон": e.set("слушаю", t) if e.state != "работаю" else None
        e.talk(t)
    def hear(self, *said):
        """Фраза от ушей, как её услышали модели. True - это была прямая просьба, дальше её не передавать."""
        self.last = (time.monotonic(), said); admin.EARS[0] = threading.get_ident()
        r = next((r for t in said if t and (r := ask_for(t))), None)
        if not r and self.plan and any(PLAN.search(p := plain(t)) and len(p.split()) <= 4 for t in said if t): r = ("cancel",)      # «…вимкнення», когда оно назначено, а глагол не расслышан: отменить безопаснее, чем не понять
        if not r or r == ("cancel", "maybe") and not self.plan: return False
        print("    прямая просьба:", r[0], flush=True); f = {"cancel": self.cancel, "vague": self.vague, "admin": self.access, "quiet": self.quiet, "quit": self.quit}.get(r[0])
        threading.Thread(target=self._safe, args=((f, *r[1:]) if f else (self.power, *r)), daemon=True).start(); return True
    def _safe(self, f, *a):
        try: f(*a)
        except Exception as e: print("прямая просьба: не вышло,", type(e).__name__, str(e)[:200], flush=True); self.tell("Ничего не сделал")
    def vague(self): self.ears.expect = time.monotonic() + 30; self.tell("Что выключить? Скажи «выключи компьютер» или «спи», чтобы уснул я")
    leave = None                                               # как выключить саму программу: даёт main.py
    def quit(self):
        """Выключиться совсем, голосом. С вопросом: позвать её после этого голосом уже нельзя."""
        r = self.ears.line.ask("Выключить помощника?")
        if r is True and self.leave: return self.leave()
        if self.ears.state in ("работаю", "вопрос"): self.ears.set("слушаю")
        self.tell("Ничего не сделал")
    def quiet(self):
        was = S.ME.get("share") is True; self.saving("share", False)
        try: os.remove(os.path.join(S.HERE, "backup", "outbox.json"))      # и то, что уже накопилось
        except OSError: pass
        self.tell("Больше не делюсь с автором" if was else "Я и так ничего не отправляю автору")
    def access(self, on):
        """Включить или выключить доступ к окнам администратора. Разрешение спрашивает сама Windows. Ответ запоминается: второй раз программа сама не предложит."""
        if (admin.wake(True) if on else not admin.installed()): self.saving("admin", on); return self.tell("Доступ к окнам администратора включён" if on else "Доступ к окнам администратора выключен")
        self.press(); ok = admin.setup(off=not on)
        if ok or on: self.saving("admin", bool(ok and on))
        self.tell(("Доступ к окнам администратора включён" if on else "Доступ к окнам администратора выключен") if ok else "Доступ не включён. Включить можно потом голосом: «включи доступ администратора»" if on else "Windows не дала этого сделать")
        e = self.ears
        if ok and on and time.monotonic() - admin.MISSED[0] < 600 and e.state in ("слушаю", "работаю"):      # просьба недавно упёрлась в доступ: довести её до конца, а не ждать, пока повторят
            admin.MISSED[0] = admin.NEVER; e.set("работаю"); e.brain.lang = e.lang; e.brain.say("Хозяин включил доступ к окнам администратора. Последнюю его просьбу, которая упёрлась в этот доступ, выполни сейчас")
    def asked(self, names):
        """Сам ли Хозяин только что попросил открыть эту программу. Решение Claude и текст с экрана сюда не попадают: здесь только слова, услышанные ушами."""
        at, said = self.last
        return time.monotonic() - at < 60 and any(OPENS.search(p := plain(t)) and not NEVER.search(p) and admin.named(t, names) for t in said if t)
    def question(self):
        """Помощник не установлен, а без него дальше никак. True - только явное «так»."""
        return self.ears.line.ask("Включить доступ к окнам администратора?")
    def press(self):
        """Сейчас Windows спросит разрешение. Это видно на карточке и посреди дела."""
        e = self.ears; self.tell("Нажми «Да» в окне Windows")
        if e.state == "работаю": e.show("работаю", W("Нажми «Да» в окне Windows"))
    # --- питание
    def power(self, kind, at=None):
        if at == 0: return self.tell("Не понял время. Скажи, например: «выключи компьютер через час»")
        e = self.ears; busy = e.state == "работаю"
        r = e.line.ask(QUESTION[kind] + (f" в {clock(at)}" if at else "") + "?")
        if not busy and e.state in ("работаю", "вопрос"): e.set("слушаю")
        if r is not True:                                       # «ні», молчание, непонятное, сбой: ничего не происходит
            if e.state != "сон": self.tell("Ничего не сделал")
            return
        if at is None: return self.go(kind)
        if at <= time.time(): return self.tell("Ничего не сделал")      # время прошло, пока думал
        self.schedule(kind, at); self.tell(LATER[kind], clock(at))
    def go(self, kind, stop=None):
        """stop - таймер, который сработал: отменили или заменили, пока говорили, - ничего не делаем."""
        self.tell(DOING[kind]); time.sleep(2 if not {"stand", "phrases"} & set(sys.modules) else 0)      # договорить фразу
        with self.mu:
            if stop is not None and (stop.is_set() or stop is not self.stop): return
            self.plan = None                                    # с этого мига отменять нечего
        self.drop()
        if not _win(kind): self.tell("Windows не дала этого сделать")
    def schedule(self, kind, at):
        with self.mu: self.stop.set(); self.stop = stop = threading.Event(); self.plan = (kind, at)
        threading.Thread(target=self._wait, args=(kind, at, stop), daemon=True).start()      # сначала таймер: диск и карточка его не сорвут
        for f in (lambda: self._write(False), lambda: self.shown(W(LATER[kind], clock(at)))):
            try: f()
            except Exception as e: print("назначенное:", type(e).__name__, str(e)[:120], flush=True)
    def _wait(self, kind, at, stop):
        """Часы настоящие, а не «сколько прошло»: компьютер мог спать."""
        while (left := at - time.time()) > 0:
            if stop.wait(min(left, 20)): return
        if stop.is_set(): return
        if -left > self.LATE: self.drop(); self.tell("Назначенное время прошло, пока меня не было. Компьютер не трогаю"); return
        self._safe(self.go, kind, stop)
    def cancel(self, *_):
        with self.mu: had = self.plan; self.stop.set(); self.plan = None
        self.drop(); self.tell("Отменил, компьютер работает дальше" if had else "Отменять нечего, ничего не назначено")
    def drop(self):
        """Забыть назначенное: отменили, выполнили или программу закрывают."""
        with self.mu: self.stop.set(); self.plan = None
        self.shown("")
        try: os.remove(self.file)
        except OSError: pass
    def _write(self, carry):
        if not self.plan: return
        os.makedirs(os.path.dirname(self.file), exist_ok=True)
        with open(self.file, "w", encoding="utf-8") as f: json.dump({"kind": self.plan[0], "at": self.plan[1], "carry": time.time() if carry else 0}, f)
    def carry(self): self._write(True)                          # перезапуск после починки или обновления: назначенное переживёт его
    def resume(self):
        """После запуска. Продолжаем, только если это был перезапуск самой программы; закрыли её или упала - назначенного больше нет."""
        try: d = json.load(open(self.file, encoding="utf-8")); kind, at, carry = d["kind"], float(d["at"]), float(d["carry"])
        except (OSError, ValueError, KeyError, TypeError): return
        if kind in QUESTION and carry and 0 <= time.time() - carry < 600 and at > time.time(): print("    назначенное сохранилось:", kind, clock(at), flush=True); return self.schedule(kind, at)
        self.plan = None; self.drop()
        if at <= time.time(): carry and self.tell("Назначенное время прошло, пока меня не было. Компьютер не трогаю")
        else: self.tell("Отменил, компьютер работает дальше")       # упала посреди ожидания: назначенного больше нет, и человек должен это знать
