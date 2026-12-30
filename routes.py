"""Готовые маршруты: частое действие целиком, без размышлений Claude на каждом шаге."""
import difflib, json, os, re, time
import settings as S, consent
CYR = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюяіїєґ", "a b v g d e e zh z i i k l m n o p r s t u f h ts ch sh sch _ i _ e iu ia i i e g".split()))

def latin(s): return "".join(CYR.get(c, c) for c in s.lower()).replace("_", "")
def sound(w):
    """Одинаково для кириллицы и латиницы: Петренко = Petrenko."""
    w = latin(w)
    for a, b in (("sch","sh"),("tz","ts"),("kh","h"),("ph","f"),("ck","k"),("w","v"),("x","ks"),("yo","e"),("ya","ia"),("yu","iu"),("y","i"),("j","i"),("o","a"),("e","i"),("ts","c")): w = w.replace(a, b)
    return re.sub(r"[^a-z]", "", re.sub(r"(.)\1+", r"\1", w))
def score(person, label):
    """Насколько подпись на экране похожа на имя. 0..1"""
    have = [sound(w) for w in re.findall(r"[^\W\d_]{2,}", label)][:6]; want = [sound(w) for w in person.split()]
    if not have or not want: return 0
    best = [max(difflib.SequenceMatcher(None, w, h).ratio() for h in have) for w in want]
    return sum(best) / len(best) if min(best) > 0.55 else 0
def sure(person, label):
    """Каждое слово имени совпадает почти буква в букву (с учётом звучания и латиницы)."""
    have = [sound(w) for w in re.findall(r"[^\W\d_]{2,}", label)][:6]; want = [sound(w) for w in person.split()]
    return bool(have and want) and all(any(difflib.SequenceMatcher(None, w, h).ratio() >= 0.88 for h in have) for w in want)

FIND = r"search|поиск|пошук|buscar"
WRITE = r"messag|сообщени|повідомл|mensaje"
def field(b, rx): return next((i for i, e in b.h.items.items() if e["kind"] == "поле" and re.search(rx, e["name"], re.I) and not re.search(r"address|адрес|вкладк|tabs", e["name"], re.I)), None)
def wait(b, rx, sec):
    end = time.time() + sec
    while time.time() < end:
        b.check(); b.h.look(); i = field(b, rx)
        if i is not None: return i
        time.sleep(0.4)

def people(b): return [(i, e["name"]) for i, e in b.h.items.items() if e["kind"] in ("кнопка", "строка", "ссылка") and e["name"]]
def who(label): return re.split(r"[·•|,\n]", label)[0].strip().lower()

def instagram_send(b, person, text, variants=(), exact=None):
    fail = lambda why: f"{why}\n{b.h.screen()}"
    b.step({"action":"open_url","text":"https://www.instagram.com/direct/inbox/"})
    if wait(b, FIND, 12) is None: return fail("Не вижу поле поиска, дальше сам.")
    b.h.settled(); base = {n for _, n in people(b)}; names = list(dict.fromkeys([exact] if exact else [person, *variants])); seen = {}
    # сначала чаты, которые уже видны, потом поиск: полные варианты, фамилии, имена
    words = [n.split() for n in names]
    queries = [None, *dict.fromkeys([names[0], *names[1:4], *[w[-1] for w in words if len(w) > 1], *[w[0] for w in words], latin(person)])][:14]
    pick = None
    for q in queries:
        if q:
            i = field(b, FIND)
            if i is None: return fail("Поле поиска пропало, дальше сам.")
            b.step({"action":"type","id":i,"text":q,"clear":True}); b.forget(q); b.h.settled()
        now = [(1.0 if exact and n == exact else max(score(v, n) for v in names), i, n) for i, n in people(b)]
        for s_, _, n in now:
            if s_ >= 0.4 or (q and n not in base): seen[n] = max(s_, seen.get(n, 0))
        good = sorted((h for h in now if h[2] == exact or (not exact and any(sure(v, h[2]) for v in names))), reverse=True)
        if good:
            rivals = {who(n) for _, _, n in good}
            if len(rivals) > 1 and not exact: break                 # несколько подходящих: решает Claude
            pick = good[0]; break
    if not pick:
        if not seen: return fail(f"Ничего не отправлено. Никого похожего на «{person}» не нашёл.")
        top = sorted(seen, key=seen.get, reverse=True)[:15]
        return ("Ничего не отправлено, выбери сам. Если один из них явно тот человек, вызови instagram_send ещё раз с exact = его подпись целиком. "
                "Если подходят несколько или никто, спроси Хозяина.\n" + "\n".join("- " + n[:90] for n in top))
    b.step({"action":"click","id":pick[1]}); i = wait(b, WRITE, 6)
    if i is None: return fail("Чат открыл, но не вижу поле сообщения, дальше сам.")
    b.step({"action":"type","id":i,"text":text,"clear":True}); b.step({"action":"key","text":"enter"}); b.h.settled()
    i = field(b, WRITE); left = b.h.items[i]["meta"] if i is not None else ""
    if text[:40] in left: return fail("Похоже, не отправилось: текст остался в поле.")
    if i is None: return fail(f"Отправку нажал ({pick[2][:50]}), но поля больше не вижу. Посмотри screenshot: сообщение в переписке - ответь «Готово», иначе скажи, что не отправилось.")
    return f"Отправлено: {pick[2][:50]}, текст «{text}»."

# --- Telegram. Читать его экран долго (до 10 секунд), поэтому открытый чат узнаём по заголовку окна: «Иван @ Имя Аккаунта (12)»
def tg_title(b):
    """(открытый чат, аккаунт). Telegram пишет в заголовке «(3) Иван @ Имя Аккаунта (12)», а без открытого чата только аккаунт."""
    t = next((t for _, t, e in b.pc.windows() if e == "telegram.exe"), "")
    t = re.sub(r"^\(\d+\)\s*", "", re.sub(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]", "", t)).strip(); a, at, c = t.rpartition(" @ ")
    return (a.strip() if at else ""), re.sub(r"\s*(\(\d+\)|[-–] .*)?$", "", c).strip()
def chat(b): return tg_title(b)[0]
def until(b, ok, sec):
    end = time.time() + sec
    while time.time() < end:
        b.check()
        if ok(): return True
        time.sleep(0.03)
    return ok()
def tg_keys(b, names, same):
    """Esc закрывает чат, вставка попадает в поиск, Enter открывает первого найденного. Каждый шаг сверяем с заголовком:
    пока там открыт чужой чат, ничего не печатаем, иначе текст ушёл бы в него."""
    here = lambda: b.app() == "telegram.exe"
    if not chat(b) and not getattr(b, "tg_ok", False):           # видно ли вообще имя чата в заголовке? Проверяем на «Избранном»
        b.pc.press("ctrl+0")
        if not until(b, lambda: chat(b), 0.8): return False
    b.tg_ok = True
    for q in names[:5]:
        for _ in range(4):
            if not here(): return False
            if not chat(b): break
            b.pc.press("esc"); until(b, lambda: not chat(b), 0.35)
        if chat(b) or not here(): return False
        b.pc.press("esc"); time.sleep(0.06)                      # стереть прошлый поиск
        if chat(b) or not here(): return False
        b.pc.write(q); time.sleep(0.45)
        if chat(b) or not here(): return False
        b.pc.press("enter")
        if until(b, lambda: chat(b), 1.5) and same(chat(b)): return True
    return False
PLACES = os.path.join(S.HERE, "places.json")               # где в окне Telegram меню и строки аккаунтов: узнаём один раз
def places(new=None):
    try: d = json.load(open(PLACES, encoding="utf-8"))
    except Exception: d = {}
    if new is not None:
        d.update(new)
        try:
            with open(PLACES, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False)
        except OSError: pass
    return d
def tg_learn(b, x, y):
    """Claude нажал в меню аккаунтов. Если аккаунт сменился, запомнить место: в следующий раз обойдёмся без него."""
    was = b.tg_want
    if b.app() != "telegram.exe" or time.time() - was[1] > 40: b.tg_want = None; return
    if until(b, lambda: tg_title(b)[1] not in ("", was[0]), 0.8):
        r = b.pc.rect(); places({"accounts": {**places().get("accounts", {}), tg_title(b)[1]: [x - r[0], y - r[1]]}}); b.tg_want = None
MENU = r"main menu|главное меню|головне меню|menú principal"
def tg_menu(b):
    """Кнопка меню по точкам в левом верхнем углу: весь список кнопок Telegram читается по 12 секунд. [x, y] от угла окна или None."""
    import comtypes, comtypes.client, ctypes.wintypes
    comtypes.CoInitialize(); comtypes.client.GetModule("UIAutomationCore.dll"); from comtypes.gen import UIAutomationClient as U
    ui = comtypes.client.CreateObject("{ff48dba4-60ef-4201-aa87-54103eef594e}", interface=U.IUIAutomation); r = b.pc.rect()
    for y in range(24, 130, 14):
        for x in (24, 40):
            e = ui.ElementFromPoint(ctypes.wintypes.POINT(r[0] + x, r[1] + y))
            if e and re.search(MENU, e.CurrentName or "", re.I):
                q = e.CurrentBoundingRectangle; return [(q.left + q.right) // 2 - r[0], (q.top + q.bottom) // 2 - r[1]]
def tg_account(b, account):
    """Нужный аккаунт. None - он уже открыт, иначе картинка меню: дальше выбирает Claude."""
    if score(account, tg_title(b)[1]) > 0.65: return None      # «Иван Петров» и «Ivan Petrov» - один аккаунт
    r = b.pc.rect(); spot = places().get("menu"); was = tg_title(b)[1]; b.tg_want = None
    if not spot:
        spot = soon(lambda: tg_menu(b), 2.0)
        if spot: places({"menu": spot})
    if not spot:
        b.h.look(); i = next((i for i, e in b.h.items.items() if re.search(MENU, e["name"], re.I)), None)
        if i is None: return "Не вижу кнопку меню Telegram, дальше сам.\n" + b.h.screen()
        x, y = b.h.items[i]["xy"]; spot = [x - r[0], y - r[1]]; places({"menu": spot})
    known = places().get("accounts", {}); name = max(known, key=lambda n: score(account, n), default=None)
    for go in (1, 0):
        b.hand("Click", loc=[r[0] + spot[0], r[1] + spot[1]]); time.sleep(0.45)
        if not go or not name or score(account, name) <= 0.65: break
        b.hand("Click", loc=[r[0] + known[name][0], r[1] + known[name][1]])
        if until(b, lambda: score(account, tg_title(b)[1]) > 0.65, 1.8): time.sleep(0.2); return None
        known.pop(name); places({"accounts": known}); was = tg_title(b)[1]      # строка переехала: узнаем место заново
        b.pc.press("esc"); time.sleep(0.4)
    b.tg_want = (was, time.time()); b.h.items = {}; p = b.shot()
    p[0]["text"] = f"Сейчас открыт аккаунт «{tg_title(b)[1]}», нужен «{account}». Меню открыто. Если список аккаунтов свёрнут, нажми стрелку у имени, потом строку нужного аккаунта (point, без вопросов), и вызови этот инструмент ещё раз. " + p[0]["text"]; return p
def tg_rows(b):
    """[(имя, x, y сверху, y снизу)] чатов из списка слева и его видимая часть. Спрашиваем только список: вся переписка читается по 12 секунд."""
    import comtypes, comtypes.client, ctypes.wintypes
    comtypes.CoInitialize(); comtypes.client.GetModule("UIAutomationCore.dll"); from comtypes.gen import UIAutomationClient as U
    ui = comtypes.client.CreateObject("{ff48dba4-60ef-4201-aa87-54103eef594e}", interface=U.IUIAutomation); r = b.pc.rect(); walk = ui.RawViewWalker; box = None
    for x, y in ((150, 0.5), (230, 0.5), (110, 0.7), (300, 0.4)):
        e = ui.ElementFromPoint(ctypes.wintypes.POINT(r[0] + x, int(r[1] + (r[3] - r[1]) * y)))
        for _ in range(6):
            if not e: break
            if re.search(r"Dialogs.*InnerWidget", e.CurrentClassName or ""): box = e; break
            e = walk.GetParentElement(e)
        if box: break
    if not box: return [], r
    c = ui.CreateCacheRequest(); c.AddProperty(30005); c.AddProperty(30001); L = box.FindAllBuildCache(2, ui.CreateTrueCondition(), c); out = []      # имя и место каждой строки одним запросом
    for i in range(min(L.Length, 400)):
        e = L.GetElement(i); q = e.CachedBoundingRectangle
        if e.CachedName and q.bottom > q.top: out.append((e.CachedName, (q.left + q.right) // 2, q.top, q.bottom))
    p = walk.GetParentElement(box); q = p.CurrentBoundingRectangle if p else box.CurrentBoundingRectangle
    return out, [max(q.left, r[0]), max(q.top, r[1]), min(q.right, r[2]), min(q.bottom, r[3])]
def warm():
    """Заранее, при запуске: первое обращение к списку чатов готовится пару секунд."""
    try: import comtypes, comtypes.client; comtypes.CoInitialize(); comtypes.client.GetModule("UIAutomationCore.dll")
    except Exception as e: print("    список чатов будет недоступен:", str(e)[:150], flush=True)
def soon(f, sec):
    """Выполнить, но ждать не дольше sec: чужая программа может задуматься."""
    import threading
    box = []
    def run():
        try: box.append(f())
        except Exception as e: print("    не вышло:", type(e).__name__, str(e)[:150], flush=True)
    t = threading.Thread(target=run, daemon=True); t.start(); t.join(sec); return box[0] if box else None
def tg_list(b, names, same):
    """Чат из списка слева: виден - кликнуть, чуть ниже - прокрутить и кликнуть. False - в списке нет или список не читается."""
    if getattr(b, "tg_blind", 0) > 1: return False
    asked = None
    for go in range(6):
        b.check(); t0 = time.time(); got = soon(lambda: tg_rows(b), 2.0)
        if go == 0: print(f"    список чатов: {len(got[0]) if got else 'не ответил'}, {time.time()-t0:.1f} c", flush=True)
        if not got or not got[0]: b.tg_blind = getattr(b, "tg_blind", 0) + 1; return False
        b.tg_blind = 0; rows, (l, t, r, d) = got; hit = [x for x in rows if any(sure(v, who(x[0])) for v in names)]
        exact = [x for x in hit if who(x[0]) in [n.lower() for n in names]]; hit = exact or hit
        if len({who(x[0]) for x in hit}) != 1: return False
        _, x, y0, y1 = hit[0]; mid = (y0 + y1) // 2
        if asked and abs(asked[0]) > 40 and 0.05 < (asked[1] - mid) / asked[0] < 8: b.tg_k = getattr(b, "tg_k", 1.0) * (asked[1] - mid) / asked[0]      # на сколько на самом деле проехал список
        screens = (mid - d) / max(d - t, 1)
        if t + 4 <= mid <= d - 4:
            b.check(); b.hand("Click", loc=[x, mid]); return until(b, lambda: same(chat(b)), 1.5)
        if screens > 4: return False                             # слишком далеко, поиском быстрее
        asked = (mid - (t + d) // 2, mid); b.pc.corner = (0, 0); b.pc.roll(asked[0] / getattr(b, "tg_k", 1.0), (l + r) // 2, (t + d) // 2); time.sleep(0.35)
    return False
PARTS = {"direct": r"^(messages|direct|messenger|chats?|сообщени|повідомлен|mensajes)", "messages": r"^(messages|chats?|direct|сообщени|повідомлен|mensajes)", "notifications": r"^(notifications|уведомлени|сповіщен|notificaciones)", "home": r"^(home|главная|головна|inicio)", "explore": r"^(explore|search|поиск|обзор|пошук)", "subscriptions": r"^(subscriptions|подписки|підписки)"}
ODD = {"mail.google": ("gmail",), "docs.google": ("googledocs", "googlesheets", "googleslides", "googleдокументы", "googleтаблицы", "googleпрезентации", "googleдокументи", "googleтаблиці", "googleпрезентації"), "drive.google": ("googledrive", "googleдиск"), "calendar.google": ("googlecalendar", "googleкалендарь"), "google": ("googlesearch", "поисквgoogle", "google"), "twitter": ("x", "twitter")}      # в названии вкладки не то же слово, что в адресе
SIGNS = {v for k, vs in ODD.items() if k != "twitter" for v in vs} | {"youtube"}      # так вкладку подписывает сам сервис: всё перед этим - название документа или ролика
def names(title):
    """Из каких частей состоит название вкладки: «(2) Home / X - Google Chrome - Memory usage - 90 MB» -> [home, x]"""
    t = re.sub(r"(\s+[-–—]\s+(google chrome|microsoft.? edge|mozilla firefox|opera|brave|memory usage.*|использование памяти.*|audio playing|audio muted|воспроизводится звук|звук отключен|part of group.*|в группе.*|inactive tab.*|pinned))+\s*$", "", title.strip(), flags=re.I)
    return [x for x in (re.sub(r"[^\w.]+", "", re.sub(r"^\(\d+\+?\)\s*", "", p).lower()) for p in re.split(r"\s+[-–—|/•·:]\s+|:\s|\s\|\s", t)) if x]
def address(url):
    """https://www.github.com/a -> («github.com», «github», «a»)"""
    from urllib.parse import urlparse
    u = urlparse(url); h = re.sub(r"^(www|m|web|app|open|my|account|accounts)\.", "", u.netloc.lower()); p = h.split("."); n = 3 if len(p) > 2 and p[-2] in ("co", "com", "org") else 2
    sub = ".".join(p[-n - 1:-n + 1]) if len(p) > n else ""; return h, sub if sub in ODD else p[-n] if len(p) >= n else h, u.path.strip("/")
def same_site(title, url, known=None):
    """Эта вкладка - этот сайт? По слову из адреса, а если оно в название не входит - по тому, что запомнили, когда открывали."""
    host, word, _ = address(url); have = names(title); want = {*ODD.get(word, (word,)), *((known or {}).get(host) or ())}
    if have and have[-1] in SIGNS: have = have[-1:]             # «X - документы - Google Таблицы» - это таблица, а не X
    return any((x in want or "." in x and x.split(".")[0] in want) and (len(x) > 2 or i > 0 or len(have) == 1) for i, x in enumerate(have))      # одна-две буквы в начале названия - ещё не сайт: он подписывается после
def learn_site(pc, url, sec=6):
    """Открыли новый сайт: запомнить, как он подписывает свои вкладки. Делается в стороне, ответа не задерживает."""
    import threading
    def go():
        try:
            time.sleep(sec); t = pc.title()[1]; host, word, _ = address(url); N = names(t); known = places().get("sites", {})
            if not pc.is_browser() or not N or N[-1] in SIGNS or same_site(t, url, known) or len(N) < 2 or not 2 <= len(N[-1]) <= 25 or re.fullmatch(r"home|главная|login|вход|dashboard|newtab|новаявкладка|untitled", N[-1]): return
            places({"sites": {**known, host: (known.get(host, []) + [N[-1]])[-3:]}})
        except Exception as e: print("    вкладка:", str(e)[:100], flush=True)
    threading.Thread(target=go, daemon=True).start()
def site(pc, h, url):
    """Любой сайт: уже открыт во вкладке любого окна браузера - перейти в неё, раздел открыть кликом по странице. False - вкладки нет, открывать как обычно."""
    import pc as P
    if url.startswith("tab:"): return named_tab(pc, h, url[4:])      # «включи вкладку <название>»
    part = address(url)[2]; first = part.split("/")[0].lower(); known = places().get("sites", {}); here = lambda: same_site((pc.title() or (0, ""))[1], url, known)
    wins = [(w, t) for w, t, e in pc.windows() if e in P.BROWSERS]
    if not wins or not pc.front(None): return False
    if not here():
        start = pc.active()[0]      # сначала окно, где сайт уже на виду, потом вкладки того, что впереди, потом остальных окон
        for w, _ in sorted(wins, key=lambda x: (not same_site(x[1], url, known), x[0] != start))[:6]:
            if w != pc.active()[0] and not pc.focus(w): continue
            if here(): break
            h.look(); tab = next((e for e in h.items.values() if e["kind"] == "вкладка" and same_site(e["name"], url, known)), None); h.items = {}
            if not tab: continue
            pc.click(*tab["xy"]); end = time.time() + 1.5
            while not here() and time.time() < end: time.sleep(0.05)
            if here(): break
        else:
            if pc.active()[0] != start: pc.focus(start)         # нигде нет: новая вкладка там же, где и раньше
            learn_site(pc, url); return False
        time.sleep(0.15)
    if not part or first == "home" and "home" in names(pc.title()[1])[:1]: return True
    word = PARTS["subscriptions"] if part == "feed/subscriptions" else PARTS.get(first) if part.count("/") == 0 or part == "direct/inbox" else None
    if "?" not in url and (word or part.count("/") == 0 and len(first) > 3 and first.isalpha()):      # раздел: ищем его ссылку на самой странице
        h.look(); word = word or rf"^{re.escape(first)}\b"
        e = next((e for e in h.items.values() if e["kind"] in ("ссылка", "кнопка", "меню") and re.search(word, e["name"], re.I) and not same_site(e["name"], url, known)), None); h.items = {}
        if e: was = pc.title(); pc.click(*e["xy"]); pc.changed(was, 1.2); return True
    pc.press("ctrl+l"); time.sleep(0.08); pc.write(url); was = pc.title(); pc.press("enter"); pc.changed(was, 1.5); return True      # значка нет: адрес в этой же вкладке
def named_tab(pc, h, name):
    """Вкладка по названию в любом окне браузера: все сказанные слова есть в её подписи (или это известный сайт). False - такой нет."""
    import difflib, pc as P, commands as C
    words = lambda s: C.norm(s).replace("гугл", "google").split()
    said, known = words(name), places().get("sites", {}); url = S.SITES.get(C.known_app(name)) if len(said) == 1 else None
    tail = r"\s[-–—]\s(google chrome|microsoft.? edge|mozilla firefox|opera|brave)$"      # имя браузера в конце заголовка - не имя вкладки
    def fits(t): return all(any(difflib.SequenceMatcher(None, w, x).ratio() >= 0.75 for x in words(re.sub(tail, "", t, flags=re.I))) for w in said) or bool(url) and same_site(t, url, known)
    wins = [w for w, _, e in pc.windows() if e in P.BROWSERS]
    if not said or not wins or not pc.front(None): return False
    start = pc.active()[0]
    for w in sorted(wins, key=lambda x: x != start)[:6]:
        if w != pc.active()[0] and not pc.focus(w): continue
        if fits((pc.title() or (0, ""))[1]): return True
        h.look(); tab = next((e for e in h.items.values() if e["kind"] == "вкладка" and fits(e["name"])), None); h.items = {}
        if tab: pc.click(*tab["xy"]); return True
    if pc.active()[0] != start: pc.focus(start)
    return False
def tg_field(b):
    """Поле сообщения открытого чата: (x, y) на экране или None. Весь экран Telegram читается по 13 секунд,
    поэтому спрашиваем только элемент с курсором и несколько точек внизу окна."""
    if b.app() != "telegram.exe": return None
    import comtypes, comtypes.client, ctypes.wintypes
    comtypes.CoInitialize(); comtypes.client.GetModule("UIAutomationCore.dll"); from comtypes.gen import UIAutomationClient as U
    ui = comtypes.client.CreateObject("{ff48dba4-60ef-4201-aa87-54103eef594e}", interface=U.IUIAutomation); b.pc.clear(); l, t, r, d = b.pc.rect(); walk = ui.RawViewWalker
    def seen():
        yield ui.GetFocusedElement()
        for up in (22, 34, 48, 66, 90):
            for part in (0.42, 0.6, 0.85): yield ui.ElementFromPoint(ctypes.wintypes.POINT(int(l + (r - l) * part), d - up))
    for e in seen():
        for _ in range(4):
            if not e: break
            if e.CurrentControlType == 50004:                    # поле ввода
                q = e.CurrentBoundingRectangle; x, y = (q.left + q.right) // 2, (q.top + q.bottom) // 2
                if l < x < r and (t + d) // 2 < y < d and not re.search(FIND, e.CurrentName or "", re.I): return (x, y)
                break
            e = walk.GetParentElement(e)
def tg_chat(b, person, variants):
    """Открыть чат. True или объяснение, почему не вышло."""
    names = list(dict.fromkeys([person, *variants])); same = lambda c: bool(c) and any(sure(v, c) for v in names)
    if same(chat(b)):                                            # чат уже открыт: сразу находим поле, чтобы не читать ради него весь экран
        t0 = time.time(); spot = soon(lambda: tg_field(b), 3.0)      # запасной путь - 13 секунд, так что три секунды здесь выгоднее
        print(f"    поле сообщения: {'нашёл' if spot else 'не нашёл'}, {time.time()-t0:.1f} c", flush=True)
        if spot: b.tg = (b.pc.rect(), spot)
        return True
    try:
        if tg_list(b, names, same): b.fresh_chat = True; return True
    except Exception as e:
        if b.stopped: raise
        print("    список чатов:", str(e)[:150], flush=True); b.tg_blind = getattr(b, "tg_blind", 0) + 1
    if tg_keys(b, names, same): b.fresh_chat = True; return True
    good = {}
    for q in (None, *names[:3]):                                 # запасной путь: через список на экране
        if q:
            i = field(b, FIND)
            if i is None: return "Не вижу поиск в Telegram, дальше сам.\n" + b.h.screen()
            b.step({"action":"type","id":i,"text":q,"clear":True}); b.forget(q); time.sleep(1.2)
        b.h.look(); good = {}
        for i, n in people(b):
            if any(sure(v, who(n)) for v in names): good.setdefault(who(n), i)
        if len(good) > 1 and person.lower() in good: good = {person.lower(): good[person.lower()]}      # подпись совпала буква в букву
        if len(good) > 1: return "Подходят несколько, спроси Хозяина, кто нужен: " + ", ".join(list(good)[:8])
        if good: break
    if not good: return f"Никого похожего на «{person}» в аккаунте «{tg_title(b)[1]}» не нашёл."
    b.step({"action":"click","id":next(iter(good.values()))})
    if not until(b, lambda: same(chat(b)), 5): return f"Открылся чат «{chat(b)}», это не {person}."
    b.fresh_chat = True; return True
def telegram_open(b, person="", variants=(), account=""):
    b.step({"action":"open_app","text":"телеграм"})
    if account and (p := tg_account(b, account)): return p
    if person:
        ok = tg_chat(b, person, variants)
        if ok is not True: return ok
    time.sleep(0.4); b.h.items = {}; p = b.shot(); p[0]["text"] = f"Открыт чат «{chat(b) or 'нет'}», аккаунт «{tg_title(b)[1]}». Сообщения слева написал собеседник, справа Хозяин. " + p[0]["text"]; return p
def telegram_send(b, person, text, variants=(), account="", draft=False):
    text = " ".join(text.split()); b.route = True; b.fresh_chat = False
    try:
        b.step({"action":"open_app","text":"телеграм"})
        if account and (p := tg_account(b, account)): return p
        ok = tg_chat(b, person, variants)
        if ok is not True: return "Не отправлено. " + ok
        opened, name = b.fresh_chat, chat(b)
        r = b.pc.rect(); spot = getattr(b, "tg", None)
        if not opened:                                          # чат уже был открыт: ставим курсор в поле. Где оно, запоминаем
            if not spot or spot[0] != r:
                i = wait(b, WRITE, 15)
                if i is None: return "Не отправлено: не вижу поле сообщения, дальше сам."
                spot = b.tg = (r, b.h.items[i]["xy"])
            b.before_type(spot[1], "поле сообщения"); b.hand("Click", loc=list(spot[1]))
        time.sleep(0.08)
        if b.app() != "telegram.exe" or chat(b) != name: return "Не отправлено: пока готовился, открылось другое окно или чат. Вызови ещё раз."
        def type_here(xy):
            b.check(); at = b.place(); b.pc.patience = 0.25      # обычно поле пустое: долго не ждём
            try: old = b.reads()
            finally: b.pc.patience = 0.6
            d = b.draft()
            if at[1] != "telegram.exe" or chat(b) != name or b.place() != at: raise RuntimeError("Не отправлено: не смог сверить поле сообщения, оставь его как есть.")
            if old is None or old and not (d and d["at"] == at and d["whole"] and d["text"] == old):
                b.need("Заменить текст в поле сообщения")
                if b.place() != at or b.reads() != old or b.place() != at: raise RuntimeError("Не отправлено: чат или текст изменился, оставь его как есть.")
            b.check(); b.wrote(text, True, xy, name); return b.pc.typed(text)
        ok = type_here(spot[1] if spot and spot[0] == r else None)
        if not ok:                                              # курсор был не в поле: найдём его и повторим один раз
            i = wait(b, WRITE, 12)
            if i is None: return "Не отправлено: не вижу поле сообщения, дальше сам."
            b.tg = (r, b.h.items[i]["xy"]); b.before_type(b.tg[1], "поле сообщения"); b.hand("Click", loc=list(b.tg[1])); ok = type_here(b.tg[1])
        if not ok: return "Не отправлено: текст в поле лёг не полностью, отправку не нажимал. Посмотри screenshot."
        if draft: b.mem(f"Набрано и НЕ отправлено, чат «{name}»: «{text}»"); return f"Набрано в чате «{name}», не отправлено. Проверять не нужно, ответь: Готово. Когда Хозяин скажет «отправь», вызови этот инструмент с тем же текстом без draft."
        b.who, b.reply = name, ""
        try: b.before_key("enter")                                # Хозяин уже видит набранный текст в чате
        except RuntimeError as e:
            if consent.says_wipe(b.reply) and not b.stopped and b.app() == "telegram.exe" and chat(b) == name and b.reads() == text:
                b.pc.press("ctrl+a"); b.pc.press("backspace"); b.forget(text); return "Не отправлено, набранный текст стёр, как он и просил. Больше ничего не делай, ответь: Готово."
            raise RuntimeError(f"{str(e).rstrip(chr(46))}. Текст остался набранным в чате и не отправлен. Если Хозяин просит пока только написать, больше ничего не делай и ответь: Готово.")
        if b.app() != "telegram.exe" or chat(b) != name: return "Не отправлено: в последний момент переключилось окно, текст мог остаться в поле."
        b.hand("Shortcut", shortcut="enter"); b.who = ""         # здесь gate ещё раз сверит текст, чат и разрешение
        time.sleep(0.25); left = b.reads() if b.app() == "telegram.exe" and chat(b) == name else None      # ушло - поле пустое
        if left and text[:40] in left: return "Не отправлено: Enter нажат, а текст остался в поле. Посмотри screenshot: может быть, отправка здесь по другой клавише."
        if left is None: return f"Отправку в чат «{name}» нажал, но поле прочитать не смог. Посмотри screenshot: сообщение справа внизу переписки - ответь «Готово», иначе скажи, что не отправилось."
        return f"Отправлено в чат «{name}»: «{text}»."
    finally: b.route = False

def spotify(b, what, query=""):
    """Один вызов вместо пяти: открыть, найти, включить."""
    import random, urllib.parse
    name = lambda: next((t for _, t, e in b.pc.windows() if e == "spotify.exe"), ""); live = lambda: " - " in name(); was = name()
    if what == "search":                                         # быстрый поиск самого Spotify: Ctrl+K, запрос, Shift+Enter включает первого. Экран читать не нужно
        b.step({"action":"open_app","text":"спотифай"})
        if b.app() == "spotify.exe":
            with b.pc.latin(): b.pc.press("ctrl+k"); time.sleep(0.4)
            b.pc.write(query); time.sleep(0.9); b.check()
            if b.app() == "spotify.exe": b.pc.press("shift+enter")
            if until(b, lambda: live() and name() != was, 2.5): return f"Включил: {name()}. Искал «{query}»."
            b.pc.press("esc")
    b.step({"action":"open_url","text":"spotify:collection:tracks" if what == "liked" else "spotify:search:" + urllib.parse.quote(query)}); rows = []
    def button():
        try: return b.pc.green_button()
        except Exception as e: print("    кнопка:", repr(e)[:120], flush=True)
    if what == "liked" and b.app() == "spotify.exe":             # быстрый путь: большая кнопка «Слушать» по снимку. Список кнопок Spotify читается по 5-15 секунд
        time.sleep(0.6); spot = None
        for _ in range(8):
            b.check(); got = button()
            if got and got == spot: break                        # два раза на одном месте: страница уже открылась
            spot = got; time.sleep(0.2)
        else: spot = None
        if spot and b.app() == "spotify.exe":
            if not spot[2]:                                      # на кнопке пауза - любимые уже играют, нажимать не надо
                was = name(); b.hand("Click", loc=list(spot[:2])); until(b, lambda: live() and name() != was, 2.5)
            if live():
                for _ in range(random.randint(1, 6)): b.pc.media("next"); time.sleep(0.12)
                time.sleep(0.6)
                if live(): return f"Включил, сейчас: {name()}."
    end = time.time() + 9; time.sleep(0.7)
    while time.time() < end and not rows:
        b.check(); b.h.look(); I = b.h.items; low = b.pc.rect(); low = low[1] + (low[3] - low[1]) * 0.8          # ниже - пульт плеера, там своя кнопка «Слушать»
        rows = [(i, e["name"]) for i, e in I.items() if re.search(r"^(\d+ )?(включить трек|play) .+(исполнител|by )", e["name"], re.I)]
        play = next((i for i, e in I.items() if e["kind"] == "кнопка" and e["xy"][1] < low and (re.search(r"^(слушать|play)\b.*(любим|liked)", e["name"], re.I) if what == "liked" else
                     re.fullmatch(r"(слушать|play|воспроизвести)( .*)?", e["name"], re.I) and (" " not in e["name"].strip() or score(query, e["name"]) > 0.6))), None)
        if play is not None and (what == "search" or not rows):  # строки подписаны по-разному, а кнопка «Слушать» есть всегда
            was = name(); b.step({"action":"click","id":play}); until(b, lambda: live() and name() != was, 2.5)
            if what == "liked":
                for _ in range(random.randint(1, 6)): b.pc.media("next"); time.sleep(0.12)
                time.sleep(0.6)
            if live(): return f"Включил, сейчас: {name()}." + (f" Искал «{query}»." if query else "")
        if not rows and what == "search": rows = [x for x in ((i, e["name"]) for i, e in I.items() if e["kind"] == "строка") if score(query, x[1]) > 0.75]
        if not rows: time.sleep(0.4)
    if not rows: return "Список треков не появился, дальше сам.\n" + b.h.screen()
    near = lambda x: difflib.SequenceMatcher(None, "".join(map(sound, query.split())), "".join(map(sound, re.sub(r"(?i)^\d+ |включить трек|исполнителя|play | by |[«»]", " ", x[1]).split()))).ratio()
    best = max(rows, key=near); i, n = random.choice(rows) if what == "liked" else best if near(best) > 0.5 else rows[0]      # ничего похожего: первый в выдаче Spotify
    was = name(); b.step({"action":"dblclick" if b.h.items[i]["kind"] == "строка" else "click","id":i}); until(b, lambda: live() and name() != was, 3)
    return f"Включил: {n[:90]}. Сейчас в Spotify: {name()}" if live() else f"Нажал «{n[:90]}», но не вижу, что играет. Проверь screen."
