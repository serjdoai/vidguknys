"""Быстрые команды: выполняются прямо на ноутбуке, без Claude и без лимитов."""
import difflib, json, re, time, urllib.parse, urllib.request
import settings as S
from labels import J, Label, W

NUM = {"ноль":0,"десять":10,"двадцать":20,"тридцать":30,"сорок":40,"пятьдесят":50,"шестьдесят":60,
       "семьдесят":70,"восемьдесят":80,"девяносто":90,"сто":100}
ENUM = dict(zip("zero ten twenty thirty forty fifty sixty seventy eighty ninety hundred".split(), range(0, 101, 10)))
SKY = {0:"ясно",1:"почти ясно",2:"переменная облачность",3:"пасмурно",45:"туман",48:"туман"}

def norm(t):
    t = re.sub(r"[^\w\s%]", " ", t.lower().replace("ё", "е"))
    t = f" {' '.join(t.split())} ".replace(" гуглхром ", " гугл хром ")
    t = re.sub(r" (?:с )?[сc]?п[оа]т[иы]ф\w* ", " спотифай ", t)
    for a, b in S.ALIASES.items():
        t = t.replace(f" {a} ", f" {b} ")
    return t.strip()

def key(w):
    """Как слово звучит: карова = корова, маладец = молодец."""
    w = w.lower().replace("ё", "е")
    for a, b in (("тся","ца"),("ться","ца"),("ь",""),("ъ",""),("о","а"),("е","и"),("э","и"),("я","и"),("ю","у"),("й","и")): w = w.replace(a, b)
    if w and w[-1] in "бвгджз": w = w[:-1] + "пфктшс"["бвгджз".index(w[-1])]
    return re.sub(r"(.)\1+", r"\1", w)

def fix_names(text):
    """Подставить правильное написание имён из settings.NAMES, если звучит одинаково."""
    known = {key(p): p for n in S.NAMES for p in n.split() if len(p) > 4}
    def one(m):
        k = key(m[0])
        if k in known: return known[k]
        for q, p in known.items():                          # потеряна или лишняя одна буква в редком имени
            if len(q) > 5 and k[0] == q[0] and abs(len(k) - len(q)) == 1 and any(max(k, q, key=len)[:i] + max(k, q, key=len)[i+1:] == min(k, q, key=len) for i in range(len(max(k, q, key=len)))): return p
        return m[0]
    return re.sub(r"[а-яёА-ЯЁ]{5,}", one, text)

_OPEN = r"(?:відчини|відкрий|відкри|увімкни|ввімкни|закрий|згорни|открой|включи|закрой|сверни|зайди в|open|launch|close)"
_LAT = dict(zip("abcdefghijklmnopqrstuvwxyz", "а б к д е ф г х и ж к л м н о п к р с т у в в кс и з".split()))
def bones(w): return re.sub(r"[^бвгджзйклмнпрстфхцчшщи]", "", "".join(_LAT.get(c, c) for c in w.lower().replace("і", "и").replace("ph", "f"))).replace("в", "ф")
WHOLE = ("spotify", "instagram", "telegram", "youtube", "photoshop", "google", "chrome", "github", "discord", "steam", "notion", "whatsapp", "facebook", "twitter", "netflix", "capcut", "premiere", "obsidian", "claude")
_WINDOW = r"(?:відчини|відкрий|відкри|згорни|сверни(?:й)?|сварни(?:й)?|открой|svirny|sverni|sirni|cirni)(?: (?:програму|программу|вікно|окно|вкладку))?"
_KLOD = r"(?:плод|крот|лод|klod|клот)"
def klod(t):
    """«Сверний плод», «svirny klod»: имя Claude после просьбы об окне. «От» - только когда сказано «програму»."""
    t = re.sub(rf"(?i)\b({_WINDOW}\s+)(?:{_KLOD}|(?<=програму )от|(?<=программу )от)(?=[.!?,]|$)", lambda m: m[1] + "Клод", t)
    return re.sub(r"(?i)\b(?:сверний|сварний|сварни|svirny)(?= Клод\b)", "сверни", t)
def app_names(t):
    """Название программы, расслышанное криво, - как оно пишется. Похожие обычные слова («испытывай») - только сразу после «открой»."""
    t = klod(t)
    def fits(w, loose):
        if re.fullmatch(r"(?i)spotify|instagram|спот[иы]фа[йияе]\w*|інстаграм\w*|инстаграм\w*", w.replace(" ", "")): return None
        b = bones(w); b = b[:1] + b[1:].replace("и", ""); return next((n for n, rx in S.HEARD_APPS.items() if re.fullmatch(rx, b) and (loose or re.match(r"(?i)[іиi]нст|inst|сп[оа]т|sp[oa]t", w))), None)
    def after(m):
        n = fits(m[2], True); return m[1] + n + m[3] if n else m[0]
    def whole(m):                                             # «spoтіfy»: одно слово двумя алфавитами
        w = m[0].lower(); k = "".join(dict(zip("абвгґдезиіїйклмнопрстуфхцьяєю", "a b v g g d e z i i i y k l m n o p r s t u f h c _ a e u".split())).get(c, c) for c in w).replace("_", ""); hit = difflib.get_close_matches(k, WHOLE, 1, 0.75); return hit[0].capitalize() if hit else m[0]
    t = re.sub(r"[^\W\d_]*(?:[a-zA-Z][а-яіїєґА-ЯІЇЄҐ]|[а-яіїєґА-ЯІЇЄҐ][a-zA-Z])[^\W\d_]*", whole, t)
    t = re.sub(rf"(?i)\b((?:{_OPEN})\s+)(\w+(?: \w{{2,5}})?)([.!?]?\s*)$", after, t)
    return re.sub(r"[^\W\d_]{6,}", lambda m: fits(m[0], False) or m[0], t)

AGAIN = re.compile(r"(и |а )?(еще( раз| один| одну| разок| чуть чуть| немного)?|повтори|опять|снова|дальше)( пожалуйста)?")      # «ещё один» - повторить прокрутку или звук
AGAIN_OK = re.compile(r"ниже|выше|вниз|вверх|пролист|листай|громче|тише|пост|следующ")
class Say(Label):
    """Ответ, который нужно произнести. Остальное помощник делает молча. Надпись (W) помнит своё имя и переводится на язык разговора. card - что показать на карточке, по строкам."""
    card = ()
    def __new__(cls, t="", card=()): x = str.__new__(cls, t); x.key, x.args, x.parts, x.sep, x.card = getattr(t, "key", ""), getattr(t, "args", ()), getattr(t, "parts", ()), getattr(t, "sep", ""), card; return x
CAN = ("Музыка и звук: «включи музыку», «сделай тише»", "Окна и сайты: «открой YouTube», «сверни окно»", "Сообщения: «напиши Оле, что я опоздаю»", "Файлы: «найди файл с отчётом»", "Погода и время: «какая погода завтра»", "Творчество: «собери ролик из этих видео»", "Компьютер: «выключи компьютер через час»", "Любая программа: «что здесь?», «нажми вот это»")

_Say = Say
MONTHS = [f"{{0}} {m}" for m in "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()]
DAYS = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]
def _get(u):
    for n in (1, 0):
        try: return json.load(urllib.request.urlopen(u, timeout=6))
        except OSError:
            if not n: raise
            time.sleep(1)
def sky(code): return SKY.get(code, "снег" if 71 <= code <= 77 else "дождь" if code < 90 else "гроза")
_spot = []; _guess = [False]; TOWN = [S.HOME]; _town = [""]      # TOWN - на каком языке называть город: язык разговора, его ставят уши
def windows_spot():
    """Местоположение от самой Windows, если человек его разрешил в Параметрах. Точнее, чем по адресу в интернете. (широта, долгота) или None."""
    import subprocess
    ask = ("Add-Type -AssemblyName System.Device; $w = New-Object System.Device.Location.GeoCoordinateWatcher; [void]$w.TryStart($true, [TimeSpan]::FromSeconds(3)); "
           "for ($i = 0; $i -lt 30 -and $w.Position.Location.IsUnknown -and $w.Permission -ne 'Denied'; $i++) { Start-Sleep -Milliseconds 150 }; $p = $w.Position.Location; $c = [cultureinfo]::InvariantCulture; "
           "if (-not $p.IsUnknown) { $p.Latitude.ToString($c) + ';' + $p.Longitude.ToString($c) }")
    try: out = subprocess.run(["powershell", "-NoProfile", "-Command", ask], capture_output=True, text=True, timeout=10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except (OSError, subprocess.TimeoutExpired): return None
    m = re.search(r"(-?\d+(?:\.\d+)?);(-?\d+(?:\.\d+)?)", out or ""); return (round(float(m[1]), 2), round(float(m[2]), 2)) if m else None
def here():
    """Где сейчас компьютер, с точностью до города. На диск не записывается. Адрес в интернете врёт на сотни километров, поэтому он - запасной путь, и об этом говорится вслух."""
    if _spot and _town[0] != TOWN[0]: _spot.clear()             # заговорили на другом языке: спросить название города на нём
    if not _spot:
        _town[0] = TOWN[0]
        p = windows_spot()
        if p:
            try: name = _get(f"https://api.bigdatacloud.net/data/reverse-geocode-client?latitude={p[0]}&longitude={p[1]}&localityLanguage={TOWN[0]}").get("city") or ""
            except (OSError, ValueError): name = ""
            _spot[:] = [name or "Здесь", *p]
        else:
            d = _get("https://ipwho.is/?fields=success,city,latitude,longitude&lang=" + {"ru": "ru", "de": "de", "es": "es", "fr": "fr", "pt": "pt-BR"}.get(TOWN[0], "en"))
            if not d.get("success") or not d.get("city"): raise RuntimeError("не понял, в каком городе компьютер: спроси Хозяина и вызови с city и home: true")
            _spot[:] = [d["city"], d["latitude"], d["longitude"]]; _guess[0] = True
        print("погода: место", "от Windows" if p else "по адресу в интернете", flush=True)
    return tuple(_spot)
def live_in(name, la, lo):
    """Человек сам сказал, где живёт (или местоположение определилось неверно, например из-за VPN)."""
    S.ME["city"] = [name, round(la, 2), round(lo, 2)]; S.CITY = tuple(S.ME["city"]); _guess[0] = False
    S.save_me()
SHOWN = {"спотифай": "Spotify", "хром": "Chrome", "телеграм": "Telegram", "блокнот": "Notepad", "проводник": "Explorer"}
def forecast(city=None, home=False):
    """(город, сейчас, [семь дней]) - только чтение, без Claude и без ключей."""
    name, la, lo = S.CITY or ("", 0, 0) if city else S.CITY or here()
    if city and city.strip().lower() != name.lower():
        r = _get("https://geocoding-api.open-meteo.com/v1/search?count=1&language=" + TOWN[0] + "&name=" + urllib.parse.quote(city.strip())).get("results")
        if not r: raise RuntimeError(f"не знаю город {city}")
        name, la, lo = r[0]["name"], r[0]["latitude"], r[0]["longitude"]
        if home: live_in(name, la, lo)
    d = _get(f"https://api.open-meteo.com/v1/forecast?latitude={la}&longitude={lo}&current=temperature_2m,weather_code&timezone=auto&forecast_days=7"
             "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max")
    y = d["daily"]; return name, d["current"], [dict(day=DAYS[time.strptime(t, "%Y-%m-%d").tm_wday], date=t, sky=sky(y["weather_code"][n]), hi=round(y["temperature_2m_max"][n]),
                                                     lo=round(y["temperature_2m_min"][n]), rain=y["precipitation_probability_max"][n] or 0) for n, t in enumerate(y["time"])]
def weather(when="сегодня"):
    """Ответ о погоде: надписи (W) переводит карточка и голос, на язык разговора."""
    try:
        name, c, D = forecast(); sure = [] if S.CITY or not _guess[0] else [W("Похоже, ты в городе {0}, если нет, назови свой", name)]; _guess[0] = False; name = W(name) if name == "Здесь" else name
        tell = lambda *p: _Say(J(". ", [*sure, *p])); one = lambda d, w: W("{0}: {1}, днём до {2}, ночью {3}. Вероятность дождя {4}%", W(w), W(d["sky"]), d["hi"], d["lo"], d["rain"])
        if when == "сегодня": return tell(W("{0}: сейчас {1}, {2}. Днём до {3}, ночью {4}. Вероятность дождя {5}%", name, round(c["temperature_2m"]), W(sky(c["weather_code"])), D[0]["hi"], D[0]["lo"], D[0]["rain"]))
        if when == "завтра": return tell(one(D[1], "Завтра"))
        if when == "послезавтра": return tell(one(D[2], "Послезавтра"))
        if when == "выходные": return tell(*(one(d, d["day"]) for d in D if d["day"] in DAYS[5:]))
        if when == "неделю": return tell(J("; ", [J(", ", [J(" ", [W(d["day"]), str(d["hi"])]), W(d["sky"])]) for d in D]))
        return tell(next(one(d, d["day"]) for d in D[1:] + D[:1] if d["day"] == when))
    except Exception as e:
        print("погода:", e, flush=True); return _Say("Погода не отвечает.")
WHEN = {"сегодня":"сегодня","сейчас":"сегодня","завтра":"завтра","послезавтра":"послезавтра","выходные":"выходные","выходных":"выходные","неделю":"неделю","неделе":"неделю","среду":"среда","пятницу":"пятница","субботу":"суббота",
        "today":"сегодня","tomorrow":"завтра", **{d: d for d in DAYS}}
ABOUT = {"погода","погоду","погоды","погоде","прогноз","дождь","дождя","снег","weather","rain","snow"}
FILL_W = set("чи будет it will а и ну так скажи мне какая какой какую что там с по будет ли на в во у нас за окном день и же есть ожидается узнай посмотри покажи расскажи теперь тогда the what is s how will be like".split())
def ask_weather(t, topic):
    """«какая погода завтра», а после ответа о погоде и просто «а завтра?», «а в субботу?»"""
    w = t.split(); about = any(x in ABOUT for x in w); day = [WHEN[x] for x in w if x in WHEN]
    if not w or len(w) > 9 or any(x not in ABOUT and x not in WHEN and x not in FILL_W for x in w) or len(day) > 1: return None
    return (day or ["сегодня"])[0] if about or topic == "погода" and day else None

VIEW = re.compile(r"/(?:photo|video)/\d|/photo/?\?|[?&](?:photo|fbid|story_fbid|lightbox|modal)=|#imgrc|/stories/|instagram\.com/(?:[\w.]+/)?p/", re.I)      # адрес, когда поверх страницы открыт просмотр
BROWSERS = ("chrome.exe", "msedge.exe", "firefox.exe", "opera.exe", "brave.exe")
X = re.compile(r" / x\b|on x:|twitter", re.I)
STEP = re.compile(r"(?:(?:включи|покажи|давай) )?(следующ(?:ий|ая|ее|ую)|предыдущ(?:ий|ая|ее|ую))")
POST = set("а и ну теперь давай еще листай пролистай прокрути перейди переходи покажи дальше ниже вниз выше вверх на к один следующий следующему предыдущий предыдущему прошлый этот пост посту чуть".split())
def known_exact(q):
    """Назван ровно сайт («твиттер», «стрим»), а не похожее слово."""
    import match; return q in S.SITES or q in match.KNOWN
def known_app(w):
    """спотифы, статифы, телекран -> название из settings.APPS"""
    if w in S.APPS or w in S.SITES or len(w) < 6: return w
    hit = difflib.get_close_matches(key(w), {key(a): a for a in [*S.APPS, *S.SITES]}, 1, 0.7)
    return next((a for a in [*S.APPS, *S.SITES] if hit and key(a) == hit[0]), w)

def hush(pc, quiet):
    """Выключить или вернуть звук. Клавиша Windows одна на оба дела, поэтому сначала смотрим, как сейчас."""
    try: now = pc.level()[1]
    except Exception: now = not quiet
    if now != quiet: pc.media("mute")
def pause_video(pc):
    """«Останови видео»: клавиша паузы только когда слышно, что видео играет, иначе она его запустит. False - пусть смотрит Claude."""
    try:
        loud = pc.chatter() or []
        music = any(e == "spotify.exe" and not t.lower().startswith("spotify") for _, t, e in pc.windows())      # играет и музыка: клавиша могла бы остановить её
        if music or not any(e in BROWSERS or e == pc.active()[1] for e in loud): return False
    except Exception as e: print("    видео:", e, flush=True); return False
    pc.media("play"); return ""
def already(pc, exe):
    """Браузер просят открыть, а его окно уже есть: вперёд его, новое не заводить. False - окна нет."""
    if exe not in BROWSERS: return False
    own = [h for h, _, e in pc.windows() if e == exe]; return bool(own) and pc.focus(own[0]) is not False
def launch(pc, w):
    """Запустить программу и вывести её окно вперёд: сама Windows часто открывает его позади остальных."""
    what, exe = S.APPS[w]
    if already(pc, exe): return f"Открываю {w}."
    pc.open(what)
    if exe and pc.front(exe) is False: return Say(W("Запустил {0}, но окно не появилось", SHOWN.get(w, w)))
    return f"Открываю {w}."

CHANGED = r"(?:(?:а |но |хотя |хоча |ой |та )*(?:ой|нет|ни|no|not|oh|wait|наоборот|навпаки|the other way|точнее|вернее|то есть|тобто|actually|лучше|краще|хотя|хоча|instead|rather)(?: |$))+"
def changed(t):
    """Передумал на ходу: «громче, нет, наоборот, тише» -> («громче», «тише»). Не передумал - None."""
    m = re.search(rf"(?<=\S )(?:{CHANGED})", t + " "); return (t[:m.start()].strip(), re.sub(r" (?:instead|rather)$", "", t[m.end():].strip())) if m else None
def match(text, pc, topic=None):
    """Вернёт функцию, если фраза ЦЕЛИКОМ совпала с простой командой, иначе None. Передумал посреди фразы - выполняется только последнее; непонятно, что последнее, - решает Claude."""
    c = changed(norm(text))
    if c and _match(c[0], pc, topic): return c[1] and (_match(c[1], pc, topic) or _match(c[0].split()[0] + " " + c[1], pc, topic)) or None
    return _match(text, pc, topic)
def _match(text, pc, topic=None):
    t = re.sub(r"^((пожалуйста|окей|ок|теперь|хорошо|ладно|так|а|ну|нет|давай|слушай|э+|е{2,}|м{2,}|(я )?(тебе )?(уже )?(говорю|говорил|сказал|сказала|сказав)( тебе)?)\s+)+(?=\S+ \S|\S{4})|\s+пожалуйста$", "", norm(text))
    if not t: t = norm(text)
    t = re.sub(r"^[а-яіїєa-z] (?=(?:открой|открый|запусти|включи|выключи|закрой|покажи|найди|сверни|разверни|сделай)\b)", "", t)      # «в открой твиттер»: обрывок звука перед просьбой
    f = lambda p: re.fullmatch(p, t)
    if f(r"(?:а )?(?:что|шо) (?:ты |еще )*(?:умеешь|можешь|умеешь делать|можешь делать)|(?:твои|какие) (?:команды|возможности)|(?:а )?(?:что|шо) (?:я |мне |тебе |еще )*(?:могу|можно) (?:тебе |у тебя )?(?:сказать|говорить|попросить|спросить)|(?:помощь|помоги|подскажи|help|help me|what can i say)|как (?:с |мне |я )?(?:тобой |тобою )(?:пользоваться|управлять|работать|говорить)|how do i use you"): return lambda: Say(W("Вот что я умею, примеры на карточке"), CAN)
    if (day := ask_weather(norm(text), topic)): return lambda: weather(day)
    m = f(r"(?:найди|поищи|find|search|search for) (?:в |in |on )?(?:спотифай )?(.+?)(?: (?:в|in|on) спотифай)?")
    if m and "спотифай" in t.split() and m[1] != "спотифай": return lambda: pc.open("spotify:search:" + urllib.parse.quote(m[1])) or f"Ищу {m[1]}."
    if f(r"(make it |turn it |volume )(quieter|down|lower)|(turn|volume) (the (volume|music|sound) )?down|turn down the (volume|music|sound)"): return lambda: pc.volume(-10) or "Тише."
    if f(r"(make it |turn it |volume )(louder|up|higher)|(turn|volume) (the (volume|music|sound) )?up|turn up the (volume|music|sound)"): return lambda: pc.volume(+10) or "Громче."
    m = f(r"(?:set )?(?:the )?volume (?:to )?(\w+)%?(?: percent)?")
    if m and (m[1] in ENUM or m[1].isdigit() and int(m[1]) <= 100): n = ENUM.get(m[1]) if m[1] in ENUM else int(m[1]); return lambda: pc.volume_set(n) or f"Громкость {n}."
    if f(r"(un)?mute( the sound)?"): return lambda: hush(pc, t.startswith("mute")) or "Готово."
    if f(r"pause|play|resume|(pause|play|stop|resume|unpause) (the |this )?(music|video|song|track)"): return lambda: pc.media("play") or ""
    if f(r"(play )?(the )?next( track| song)?"): return lambda: pc.media("next") or ""
    if f(r"(play )?(the )?previous( track| song)?"): return lambda: pc.media("prev") or ""
    if f(r"what time is it|what s the time"): return lambda: Say(time.strftime("%H:%M"))
    if f(r"close (this |the )?window"): return lambda: pc.close_window() or "Закрыл."
    if f(r"minimize (all|everything|all windows)"): return lambda: pc.minimize_all() or "Свернул."
    t = re.sub(r"^(open|launch|start) (up )?", "открой ", re.sub(r"^close ", "закрой ", t))
    t = re.sub(r"^(открый|адкрый|адкрий)\b", "открой", t)      # так русская модель слышит «відкрий»
    if f(r"(?:открой|запусти|включи) (?:мне )?(?:мой )?(?:гугл )?(?:хром )?(?:браузер|browser)"): return lambda: "" if any(already(pc, e) for e in dict.fromkeys(e for _, _, e in pc.windows())) else launch(pc, "хром")
    if f(r"(?:открой|зайди в|зайди на|покажи) (?:мне )?(?:(?:мою|мой|свою) )?(?:электронную )?(?:почту|пошту|почта|мейл|имейл|mail|email)"): return lambda: pc.site(S.SITES["почту"]) or "Открываю почту."
    if f(r"(сделай |убавь )?(громкость |звук |музыку )?(на ноутбуке |на компьютере )?(по)?тише( на ноутбуке)?|убавь (громкость|звук)|уменьши громкость"):
        return lambda: pc.volume(-10) or "Тише."
    if f(r"(сделай )?(громкость |звук |музыку )?(на ноутбуке |на компьютере )?(по)?громче( на ноутбуке)?|прибавь (громкость|звук)|увеличь громкость"):
        return lambda: pc.volume(+10) or "Громче."
    m = f(r"(?:поставь |сделай )?громкость (?:на )?(\w+)%?(?: процентов)?")
    if m and (m[1] in NUM or m[1].isdigit() and int(m[1]) <= 100):
        n = NUM.get(m[1], None) if m[1] in NUM else int(m[1])
        return lambda: pc.volume_set(n) or f"Громкость {n}."
    if f(r"обновись|обнови себя|онови себе|update yourself|actual[ií]zate|mets toi [aà] jour|aktualisier\w* dich|aggiornati|zaktualizuj si[eę]|atualiza te|(поставь|установи) (новую версию|обновление)"): return lambda: Say(pc.update())
    if f(r"(выключи|включи|убери|верни) звук"): return lambda: hush(pc, t.startswith(("выключи", "убери"))) or "Готово."
    if f(r"включи музыку"): return lambda: Say(e) if (e := pc.music_on()) else ""
    if f(r"(поставь |нажми )?((музыку|видео|ролик|песню|трек|это) )?(на )?пауз[ау]|(сними|убери) ((музыку|видео|ролик|песню|трек) )?[сз] паузы|(сними|убери) паузу|продолжи (музыку|видео|ролик|воспроизведение|песню)"): return lambda: pc.media("play") or ""
    if f(r"(выключи|останови|убери|заглуши|стоп) (эту |мне )?(музыку|трек|песню)|стоп музыка|(stop|pause) (the )?(music|track|song)"): return lambda: pc.music_off() or ""
    if f(r"(поменяй|смени|переключи|включи другой|поставь другой|другой) ?(этот |на другой )?(трек|песню|песня)?|(change|skip|next) (the )?(track|song)") and re.search(r"трек|песн|track|song", t): return lambda: pc.media("next") or ""
    m = STEP.fullmatch(t)
    if m:                                                        # «следующий» без слова «трек» - про то, что перед глазами, а не обязательно про музыку
        d = 1 if m[1].startswith("след") else -1; now = (pc.title() or ("", ""))[1]
        if X.search(now): return lambda: pc.post(d) or ""
        if pc.is_browser() and not re.search(r"youtube|spotify|soundcloud|music|музык", now, re.I): return None      # на другой странице смотрит Claude
    if f(r"(включи )?следующ(ий|ую|ая)( трек| песню| песня)?"): return lambda: pc.media("next") or ""
    if f(r"(включи )?предыдущ(ий|ую|ая)( трек| песню| песня)?"): return lambda: pc.media("prev") or ""
    if f(r"(?:скажи |а )*(?:(?:какое|яке) (?:сегодня|сейчас) число|какая сегодня дата|какой (?:сегодня|сейчас) день(?: недели)?|what day is it(?: today)?|what s (?:the date|today s date|the date today)|what date is it)"):
        n = time.localtime(); return lambda: Say(J(", ", [W(DAYS[n.tm_wday]), W(MONTHS[n.tm_mon - 1], n.tm_mday)]))
    if f(r"(скажи |а )*(сколько (сейчас |там )?времени|который (сейчас |там )?час|которая (сейчас )?час)( сейчас)?"): return lambda: Say(time.strftime("%H:%M"))
    t = re.sub(r"^(открой|покажи) (?:the |my )?(downloads|documents|desktop)$", lambda m: m[1] + " " + {"downloads": "загрузки", "documents": "документы", "desktop": "рабочий стол"}[m[2]], t)
    m = f(r"(?:открой|покажи)(?: мне| мои| мою| папку)* (загрузки|документы|рабочий стол)(?: на (?:компьютере|ноутбуке|диске [cс]))?")
    if m and (p := pc.local(m[1])): return lambda: pc.open(p) or ""
    mine = r"(?:(?:мне|мени|мой|мою|мое|мий|моя|свой|свою|свое|мій|моє) )*"      # «открой мне мой телеграм»: эти слова программу не меняют
    m = f(r"(?:открой|запусти|включи|зайди в) " + mine + r"(?:гугл )?(\w+)")
    if m: w = known_app(m[1])
    if m and w in S.APPS: return lambda: launch(pc, w)
    if m and w in S.SITES: return lambda: pc.site(S.SITES[w]) or f"Открываю {w}."
    prog = f(r"(?:открой|запусти|включи|покажи) " + mine + r"(?:(программу|програму|приложение|застосунок|додаток|окно) )?(.+)")
    if prog and len(prog[2].split()) <= 4 and not re.search(r"(^| )(и|а потом)( |$)", prog[2]):      # программу назвали: открытую - сразу вперёд, закрытую - запустить
        import match as mt
        name = prog[2]; app = known_app(name)
        if prog[1] and app in S.APPS: return lambda: launch(pc, app)
        if own := mt.own_window(name, pc.windows()): return lambda: pc.focus(own[0]) and "" or f"Открываю {name}."
        if prog[1] and prog[1] != "окно" and (p := pc.find_app(name)): return lambda: pc.open(p) or f"Открываю {name}."
    if f(r"сделай (?:это )?(?:окно|программу|програму) на (?:весь|полный) (?:экран|екран)"): return lambda: pc.win("max", "") and "" or ""
    if m and len(m[1]) > 3 and m[0].startswith(("открой", "запусти")) and (p := pc.find_app(m[1])): return lambda: pc.open(p) or f"Открываю {m[1]}."
    if f(r"закрой (это )?окно"): return lambda: pc.close_window() or "Закрыл."
    m = f(r"(?:сделай |поставь )?(?:звук|громкость)(?: на)?(?: компьютер\w*| ноутбук\w*)?(?: на)? (\w+)%?(?: процент\w*)?")
    if m and (m[1] in NUM or m[1].isdigit() and int(m[1]) <= 100): v = NUM[m[1]] if m[1] in NUM else int(m[1]); return lambda: pc.volume_set(v) or f"Громкость {v}."
    m = f(r"(?:а |и |о |теперь |давай |опять |снова |еще раз |пять |чуть чуть )*(?:листай |пролистай |прокрути |листни |скроль |мотай |scroll )?((?:еще |чуть |немного |чуток |пониже |сильно |a bit )*)(ниже|вниз|дальше|выше|вверх|наверх|пониже|повыше|down|up)(?: еще| чуть| чуть чуть| немного| пожалуйста)*")
    if m: n = (4 if "чут" in m[0] or "немн" in m[1] else 14 if "сильно" in m[1] else 8) * (-1 if m[2] in ("выше","вверх","наверх","повыше","up") else 1); return lambda: pc.wheel(n) or ""
    p = ["листай" if x == t.split()[0] and x not in POST and (x in ("list", "лист", "листы") or difflib.SequenceMatcher(None, x, "листай").ratio() > 0.7) else x for x in t.split()]      # «листай на следующий пост», «ещё ниже на один пост», «предыдущий пост»
    if len(p) > 1 and p[-2] in ("следующий","предыдущий") and p[-1] != "поиск" and difflib.SequenceMatcher(None, p[-1], "пост").ratio() >= 0.7 and X.search((pc.title() or ("", ""))[1]): p[-1] = "пост"      # в ленте «следующий поесть» - это расслышанный «пост»
    asked = set(p) & {"открой","включи"}      # «открой мне следующий пост» - тоже прокрутка, а «открой пост ниже» - уже нет
    if len(p) <= 8 and p and p[-1] in ("пост","посту") and set(p) <= POST | {"открой","включи","мне"} and set(p) & {"следующий","следующему","ниже","вниз","дальше","листай","пролистай","прокрути","предыдущий","предыдущему","прошлый","выше","вверх"} and (not asked or set(p) & {"следующий","предыдущий"}):
        d = -1 if set(p) & {"предыдущий","предыдущему","прошлый","выше","вверх"} else 1
        win = pc.active() or ("", "")
        if win[1].lower() == "telegram.exe": return lambda: False if pc.active() != win or pc.post(d) is False else ""      # канал: сразу; не вышло - Claude
        if not X.search((pc.title() or ("", ""))[1]): return None      # на других сайтах посты устроены по-разному: смотрит Claude
        return lambda: pc.post(d) or ""
    m = f(r"(?:листай |пролистай |прокрути |листни )(?:еще )?(?:(один|два|три|четыре|пять|\w+) )?пост(?:а|ов)?(?: ниже| вниз)?")
    if m and (m[1] or "один") in (P := {"один":1,"два":2,"три":3,"четыре":4,"пять":5}): return (lambda: pc.post(P[m[1] or "один"]) or "") if X.search((pc.title() or ("", ""))[1]) else None
    tab = f(r"(?:включи|открой|покажи|перейди на|перейди в|переключись на|переключи на|зайди в) (?:мне )?(?:на )?вкладку (.+)")
    if tab and len(tab[1].split()) <= 4 and not re.search(r"(^| )(следующ\w+|предыдущ\w+|прошл\w+|соседн\w+|нов\w+|перв\w+|втор\w+|треть\w+|четверт\w+|последн\w+|внизу|сверху|слева|справа|и|потом)( |$)", tab[1]):
        return lambda: False if pc.go("tab:" + tab[1]) is False else ""      # вкладка по названию: сразу, без Claude; нет такой - False
    if f(r"(останови|стоп|поставь на паузу) (?:это |эту )?(?:видео|видос|ролик)"): return lambda: pause_video(pc)
    if pc.is_browser():
        if f(r"(сверни|убери) (?:это |эту )?(?:видео|видос|ролик)"): return lambda: pc.press("esc") or ""      # развёрнутое видео сворачивает esc
        bare = f(r"(?:закрой|закрыть)(?: (это|его|ее))?"); turn = f(r"(?:листай |пролистай |включи |покажи |открой |верни |давай |теперь |еще )*(следующ\w+|предыдущ\w+|прошл\w+|попередн\w+|наступн\w+|назад на|назад до) (?:картинк\w+|фото\w*|изображени\w+|снимок)(?: (?:в |этого |этом )*пост\w*)?")
        turn = turn or f(r"(previous|next) (?:photo|picture|image)")
        if (bare or turn) and VIEW.search(str(pc.address() or "")):      # на странице открыта картинка, видео или история: речь о ней, а не о вкладке и не о браузере
            k = "esc" if bare else "left" if turn[1].startswith(("п", "назад", "previous")) else "right"; return lambda: pc.press(k) or ""
        if turn or bare and not bare[1]: return None             # что именно закрыть или листать, не видно: посмотрит Claude. Весь браузер от одного «закрой» не закрываем
        if f(r"(?:закрой|закрыть|убери|выйди из|сверни) (?:эту |эти |его |ее |все |просмотр )*(?:истори\w*|сторис\w*|стори|stories|story|фото|фотографию|картинку|изображение)"): return lambda: pc.press("esc") or ""
        m = f(r"(?:листай |включи |покажи |открой |давай |теперь |его |ее |еще )*(следующ\w+|дальше|предыдущ\w+|прошл\w+) (?:его |ее )?(?:истори\w+|сторис\w*|стори)")
        if m and re.search(r"instagram|инстаграм", (pc.title() or ("", ""))[1], re.I): k = "right" if m[1][0] in "сд" else "left"; return lambda: pc.press(k) or ""
        if f(r"(теперь |листай |вернись |пролистай )*(в |на )(самый |самое )?(верх|начало)( страницы)?"): return lambda: pc.combo("home") or ""
        if f(r"(теперь |листай |пролистай )*(в |на )(самый |самое )(низ|конец)( страницы)?"): return lambda: pc.combo("end") or ""
        if f(r"(закрой |закрыть )(эту |текущую |the |this )?(вкладку|tab)|close (this |the )?tab"): return lambda: pc.combo("ctrl", "w") or "Закрыл вкладку."
        if f(r"(открой )?нов(ую|ая) вкладк[уа]|(open |открой )?(a )?new tab"): return lambda: pc.combo("ctrl", "t") or ""
        if f(r"(открой |перейди на |переключи на )?(следующую|следующая|соседнюю) вкладк[уа]|next tab"): return lambda: pc.combo("ctrl", "tab") or ""
        if f(r"(открой |перейди на |вернись на )?предыдущую вкладку"): return lambda: pc.combo("ctrl", "shift", "tab") or ""
        if f(r"(вернись |иди |go )?(назад|back)"): return lambda: pc.combo("alt", "left") or ""
        if f(r"обнови( эту)?( страницу| ленту| вкладку)?( твиттер\w*| ютуб\w*| инстаграм\w*)?|перезагрузи страницу|(refresh|reload)( the| this)?( page)?"): return lambda: pc.combo("f5") or ""
    m = f(r"(сверни|скрой|убери|разверни|закрой|переключись на|перейди в|minimize|maximize)(?: мне)?(?: окно| программу| програму| приложение| застосунок| додаток| вкладку внизу)?(?: |$)(.*?)(?: с экрана| на экране| окно)?")
    if m and not re.search(r"вкладк|видео|диалог|чат|меню|уведомлен|реклам|звук|и (открой|зайди|найди|включи)", t):
        act = {"сверни":"min","скрой":"min","убери":"min","minimize":"min","разверни":"max","maximize":"max","закрой":"close"}.get(m[1], "focus"); q = m[2].replace("сессию браузера", "браузер").replace("сессию в браузере", "браузер").strip()
        if act == "max": q = re.sub(r"(^| )на (весь|полный) (экран|екран)$", "", q)
        import match as mt
        if act != "focus" and re.fullmatch(r"(все |мои )*(папки|проводник)( все)?", q): return lambda: pc.folders(act) and "" or ""
        if act == "close" and q in ("это", "его") and pc.is_browser(): return lambda: pc.combo("ctrl", "w") or ""
        hit = mt.window(q, pc.windows()) if q and act in ("close", "min") else None
        if act == "min" and hit and next((e for h, _, e in pc.windows() if h == hit[0]), "") in BROWSERS and not re.search(r"браузер|хром|chrome|edge|firefox|opera|окно", q): return None      # «сверни стрим» - это про видео или страницу, а не про весь браузер: решает Claude
        if hit and next((e for h, _, e in pc.windows() if h == hit[0]), "") in BROWSERS and not re.search(r"браузер|хром|chrome|edge|firefox|opera|окно", q):      # назван сайт, а не браузер: закрывать только вкладку
            if hit[0] != pc.active()[0]: return None
            return (lambda: pc.combo("ctrl", "w") or "") if known_exact(q) else None
        if q in ("", "это", "его", "окно") and act != "focus" or q and mt.window(q, pc.windows()): return lambda: pc.win(act, q) and "" or ""
    w = t.split()
    if len(w) <= 5 and set(w) <= {"сделай","сделать","давай","клод","пожалуйста","его","ее","мне","звук","музыку","громкость","чуть","чуток","немного","слегка","еще","можешь","можно","а","ну","и","так","вот","теперь","звука","компьютер","ноутбук","тише","потише","громче","погромче"}:
        if sum(x in ("тише","потише","громче","погромче") for x in w) != 1: return None            # «громче его сделай», «сделай чуть потише»
        if {"громче","погромче"} & set(w): return lambda: pc.volume(+10) or "Громче."
        if {"тише","потише"} & set(w): return lambda: pc.volume(-10) or "Тише."
    m = f(r"закрой (?:гугл )?(\w+)")
    if m: w = known_app(m[1])
    if m and w in S.APPS and S.APPS[w][1]: return lambda: pc.close(S.APPS[w][1]) or f"Закрываю {w}."
    if f(r"сверни (все|все окна)"): return lambda: pc.minimize_all() or "Свернул."
    return None
