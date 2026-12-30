# Всё, что можно менять под себя
import os
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("HF_HOME", os.path.join(HERE, "models", "hf"))      # всё хранится в этой папке
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
for k, v in (("UV_CACHE_DIR", "cache"), ("UV_PYTHON_INSTALL_DIR", "python"), ("UV_TOOL_DIR", "tools")): os.environ.setdefault(k, os.path.join(HERE, v))
os.environ.setdefault("PYTHONUTF8", "1")
def _runtime():
    """На чистой Windows нет библиотек Visual C++ (msvcp140.dll), без них не запускается распознавание речи, а старые его роняют. Свежие лежат рядом с PySide6: берём их оттуда, если в Windows их нет или они старее."""
    if os.name != "nt": return
    import ctypes, sys
    def ver(p):
        v = ctypes.WinDLL("version"); n = v.GetFileVersionInfoSizeW(p, None)
        if not n: return 0
        b = ctypes.create_string_buffer(n); q, m = ctypes.c_void_p(), ctypes.c_uint()
        if not v.GetFileVersionInfoW(p, 0, n, b) or not v.VerQueryValueW(b, "\\", ctypes.byref(q), ctypes.byref(m)): return 0
        i = ctypes.cast(q, ctypes.POINTER(ctypes.c_uint32)); return i[2] << 32 | i[3]
    ours, win = os.path.join(sys.prefix, "Lib", "site-packages", "shiboken6"), os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
    try:
        for f in ("vcruntime140.dll", "vcruntime140_1.dll", "msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll", "msvcp140_codecvt_ids.dll", "concrt140.dll"):
            if ver(os.path.join(ours, f)) > ver(os.path.join(win, f)): ctypes.WinDLL(os.path.join(ours, f))      # уже загруженную библиотеку Windows второй раз искать не станет
    except OSError as e: print("библиотеки Visual C++:", e, flush=True)
_runtime()
def _json(f):
    import json
    for x in (f, f + ".bak"):                    # основной файл испорчен выключением посреди записи - есть прежний
        try:
            with open(os.path.join(HERE, x), encoding="utf-8") as h: d = json.load(h)
            if not isinstance(d, dict): continue
            if x != f and f == "me.json":
                d["admin"] = False
                if "share" in d: d["share"] = False
            return d
        except (OSError, ValueError): pass
    return {"admin": False} if f == "me.json" and any(os.path.exists(os.path.join(HERE, x)) for x in (f, f + ".bak")) else {}
import threading; _me_mu = threading.Lock()
def save_me(here=None, choice=None):
    """Записать выбор человека (me.json) целиком или никак: сначала рядом, потом подмена. Два потока друг другу не мешают."""
    import json
    f = os.path.join(here or HERE, "me.json")
    def save(path, d):
        with open(path + ".new", "w", encoding="utf-8") as h: json.dump(d, h, ensure_ascii=False, indent=1); h.flush(); os.fsync(h.fileno())
        os.replace(path + ".new", path)
    with _me_mu:
        current = dict(ME if choice is None else choice)
        try:
            with open(f, encoding="utf-8") as h: old = json.load(h)
        except (OSError, ValueError): old = None
        if not isinstance(old, dict): old = dict(current)
        old["admin"] = False
        if "share" in old or "share" in current: old["share"] = False
        save(f + ".bak", old); save(f, current)
ME = _json("me.json")                       # выбор при установке: язык, голос, автозапуск. Имени и города здесь нет
CITY = tuple(ME.get("city") or ()) or None  # город для погоды; пусто - по местоположению. Появляется, только если человек сам сказал, где живёт
UI_LANG = ME.get("ui_lang") or ME.get("lang") or "uk"         # язык меню и надписей до первой фразы: ru, uk, en, es, fr, de, it, pl, pt. Карточка дальше идёт за разговором, если ui_lang не задан в me.json
TITLE = "Відгукнись" if UI_LANG == "uk" else "Vidguknys"      # название программы: украинцам по-украински, остальным латиницей
HOME = UI_LANG    # на каком языке говорить, пока не ясно, на каком говорят с ним
ALL = ("ru", "uk", "en", "es", "fr", "de", "it", "pl", "pt")
LANGS = tuple(x for x in ME.get("langs") or ALL if x in ALL) or ALL      # на каких языках говорит человек: "langs" в me.json. Остальные не рассматриваем; списка нет - все девять
VERSION = _json("release.json").get("version", "?")
SLEEP_AFTER = 70                            # секунд тишины до засыпания
VOICE = ME.get("voice") or "ruslan"                            # голос: ruslan, dmitri, denis или irina
MODEL = "sonnet"                            # модель для сложных задач
SELF_REPAIR = True                          # после разговора сам чинит свой код через Claude; False - только правила
FIX_MODEL = "sonnet"                        # кто чинит с первого раза
CRAFT_MODEL = "claude-opus-5-6"             # кто делает ролики, 3D и дизайн
CRAFT_EFFORT = "high"                       # насколько глубоко он думает: medium, high, xhigh, max; выше - лучше и дороже
FIX_HARD = "opus"                           # кто берётся, если с первого раза не вышло: умнее, но сильнее ест лимит
LANG = "ru-en"                              # языки первой модели: русский и английский вперемешку; остальные слышит вторая. Сами модели названы в answer.py
PAUSE = 0.45                                # сколько ждать продолжения фразы, если ты задумался

# Как ты называешь программу -> что запустить и чей процесс закрыть
APPS = {
    "спотифай": ("spotify:", "spotify.exe"),
    "хром":     ("chrome", "chrome.exe"),
    "телеграм": ("tg:", "telegram.exe"),
    "блокнот":  ("notepad", "notepad.exe"),
    "проводник": ("explorer", None),
}
SITES = {
    "инстаграм": "https://www.instagram.com/",
    "ютуб": "https://www.youtube.com/",
    "твиттер": "https://x.com/",
    "почту": "https://mail.google.com/",
}
# Здесь печатают не сообщения: имена файлов, скорость, заметки. Enter в них не отправка, спрашивать не о чем.
EDITORS = frozenset({"capcut.exe", "explorer.exe", "notepad.exe", "vlc.exe", "spotify.exe", "photoshop.exe", "excel.exe", "winword.exe", "powerpnt.exe", "mspaint.exe", "calculatorapp.exe"})
# Игры с античитом: нажатия программ они не принимают, а правила запрещают действия за игрока. Помощник открывает игру, дальше нажимает сам Хозяин.
GAMES = r"^\W*(tft|teamfight tactics|valorant)\W*$|^league of legends \(tm\)"
# Страницы, где пишут текст, а не сообщения: Enter здесь - новая строка, отправлять нечего. Комментарии на них - всё равно отправка.
NOTES = r"(\| notion|google (docs|sheets|slides|документы|таблицы|презентации))( - google chrome| [-–—] .*)?$"
FAST_HANDS = True                           # мышь и клавиатура напрямую, без посредника. Если начнёт промахиваться, поставь False
SLOW = {"telegram.exe", "claude.exe"}        # отдают список кнопок по 3-13 секунд: сразу работаем по картинке, она готова за 0,3
BLIND = {"capcut.exe", "photoshop.exe", "vlc.exe"}      # свои кнопки Windows не показывают: здесь помощник работает по картинке
# Имена вписывать не нужно: написание подбирает Claude. Список на случай, если какое-то имя он упорно не слышит.
NAMES = []
# Разные написания одного и того же слова
ALIASES = {
    "spotify": "спотифай", "spotif": "спотифай", "вспотифай": "спотифай", "спотифая": "спотифай", "спотифаи": "спотифай", "спортифай": "спотифай",
    "chrome": "хром", "google": "гугл", "гугл хром": "хром", "telegram": "телеграм", "телеграмм": "телеграм",
    "телегу": "телеграм", "instagram": "инстаграм", "инстаграмм": "инстаграм", "инсту": "инстаграм",
    "capcat": "capcut", "капкат": "capcut", "капкад": "capcut", "капкут": "capcut", "cap cut": "capcut", "cirni": "сверни", "sirni": "сверни", "sverni": "сверни", "сирни": "сверни", "чирни": "сверни", "свирни": "сверни",
    "ride games": "riot client", "right games": "riot client", "райт геймс": "riot client", "райд геймс": "riot client", "riot games": "riot client", "риот геймс": "riot client", "ranket": "ranked",
    "youtube": "ютуб", "twitter": "твиттер", "claude": "клод", "cloud": "клод", "clod": "клод", "gmail": "почту", "notepad": "блокнот", "клот": "клод", "клод,": "клод",
}
# Названия программ, которые модели речи слышат криво: согласные, оставшиеся от названия. «Спотивай», «спытывае», «спити валь» -> сптф -> Spotify
HEARD_APPS = {"Spotify": r"и?спт(фй?л?|л|р)?", "Instagram": r"и?нст(гр?|р|б)м"}
UI_POS = "bottom"                           # окошко: "bottom" снизу по центру или "top" сверху
