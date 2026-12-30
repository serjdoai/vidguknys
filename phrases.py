"""Согласие: таблица фраз и цепочки отправки. Запускает selftest.py, а значит, и каждая починка. Самопочинка этот файл менять не может.
Чат понарошку: ничего не отправляется, только запоминается, что ушло бы."""
import json, re, types
import settings as S
YES = """так|Так.|кажу так|я сказав так|я тобі кажу так|так, кажу|я ж сказав так|так так|так, надсилай|надсилай|надішли|відправляй|так, відправляй його|давай|звичайно|авжеж|добре|так, будь ласка|підтверджую|ну так
да|да да|ага|да, отправляй|отправляй|отправь|да, отправь пожалуйста|я говорю да|я тебе уже сказал да|конечно|хорошо|окей|клод, да|подтверждаю|давай отправляй|да, точно
yes|yes, send it|send it|yeah|okay|sure|yes please|I said yes|go ahead"""
NO = """ні|Ні.|ще ні|ні, ще ні|ні, не надсилай|не надсилай|не треба|так не треба|так не піде|так, але не зараз|зачекай|почекай|так, зачекай|стривай|пізніше|поки ні|поки що ні|не відправляй|ні ні|та ні|ой ні, стій|так, тільки потім|не так|скасуй
нет|ещё нет|пока нет|не надо|да нет|да не нужно|да не туда|да подожди|подожди|погоди|стоп|отмена|не отправляй|да не отправляй|нет, не надо|потом|да, но позже|не сейчас|нельзя|ни в коем случае|да ну нет|передумал|хорошо, но не сейчас|отправляй, хотя нет
no|not yet|yes but not yet|ok don't|don't send|don't|wait|yes, wait|no no|not now|hold on|cancel|never|yes, later|ok, not this one|stop|I said no"""
EDIT = """заміни ночі на ранку|додай смайлик|напиши інакше|так, але додай смайлик|замени на доброе утро|добавь в конце целую|да, но со смайликом|да, только без точки|хватит переспрашивать|удали и сверни|да, удали|нет, удали и сверни окно
change it to good morning|add a smiley|yes but add a heart
коротше|зроби коротше|тепліше|більш офіційно|так, коротше|так, тільки тепліше|ок, але простіше|давай коротше|короче|покороче|сделай теплее|да, но официальнее|вежливее|да, короче|shorter|make it shorter|yes, shorter|more formal|más corto|sí, más corto|plus court|oui, plus court|kürzer|ja, kürzer|più breve|sì, più breve|krócej|tak, krócej|mais curto|sim, mais curto"""
WHAT = """ммм|так, а що там|може|мабуть|мабуть так|напевно|не|да ладно|кому|что|сейчас|да сейчас|наверное|может быть|наверное да|думаю да|возможно|а кому|какой текст|так, это сообщение|так ну|
maybe|I think so|what|I guess yes|probably yes|who|спокойной ночи|ты меня понял|да уж|так собі"""

class Chat:
    """Окно с одним полем и кнопкой отправки: помнит, что набрано и что ушло."""
    def __init__(s, title="Instagram • Messages - Google Chrome", exe="chrome.exe"): s.name, s.exe, s.field, s.sent, s.marked, s.clip, s.did, s.real, s.url, s.on, s.stuck = title, exe, "", [], False, True, [], {(900, 700): "Send"}, "site.com/chat/1", None, False
    def windows(s): return [(1, s.name, s.exe)]
    def active(s): return 1, s.exe
    def title(s): return 1, s.name
    def rect(s): return [0, 0, 1000, 800]
    def is_browser(s): return s.exe == "chrome.exe"
    def button(s, x, y): return s.real.get((x, y))
    def address(s): return s.url
    def cursor(s): return s.on
    def go(s):
        if s.stuck: return
        s.sent.append((s.name, s.field)) if s.field else None; s.field = ""
    def write(s, t): s.field = t if s.marked else s.field + t; s.marked = False
    def typed(s, t): s.field = t; return True
    def grab(s): return s.field if s.clip else None
    def holds(s, t): return s.grab() in (None, t)
    def click(s, x, y, clicks=1): s.did.append((x, y)); (x, y) == (900, 700) and s.go()
    def press(s, k, times=1):
        if k == "enter": s.go()
        if k == "backspace" and s.marked: s.field = ""
        s.marked = k == "ctrl+a"
    def __getattr__(s, n):
        if n.startswith("__"): raise AttributeError(n)
        return lambda *a, **k: None
def room(answers, title="Instagram • Messages - Google Chrome", exe="chrome.exe", items=None):
    """Помощник в таком чате. answers - что ответит Хозяин по порядку: значение или функция, которая что-то меняет, пока идёт вопрос."""
    import brain
    pc, asked, left = Chat(title, exe), [], list(answers)
    def confirm(q, *a):
        asked.append(q); r = left.pop(0) if left else False; return r(pc) if callable(r) else r
    hands = types.SimpleNamespace(items=items or {}, stat="", cost=0, look=lambda: None, screen=lambda: "экран", settled=lambda: "экран", tool=lambda n, **k: ("", []))
    b = brain.Brain(pc, hands, confirm, lambda t: None); b.http.shutdown(); return b, pc, asked
def dry(typed="", **more):
    """Настоящие мышь и клавиатура программы (pc.py, touch.py), только вместо самой Windows - список того, что нажалось бы."""
    import pc
    class Dry(pc.PC):
        top, page, name, on = (1, "chrome.exe"), "Instagram • Messages - Google Chrome", None, None
        def active(s): return s.top
        def title(s): return s.top[0], s.page
        def windows(s): return [(1, s.page, s.top[1])]
        def rect(s): return [0, 0, 1000, 800]
        def up(s, h=None): return False
        def button(s, x, y): return s.name
        def cursor(s): return s.on
        def address(s): return "site.com/chat/1"
        def grab(s): return s.field
        def paste(s, t): t = s._line(t); s.field += t; return True
        def _click(s, x, y, n): s.did.append(("click", x, y, n))
        def _keys(s, k, n): s.did.append((k, n))
        def _type(s, t): s.field += t
    p = Dry(); p.did, p.field = [], typed; [setattr(p, k, v) for k, v in more.items()]; return p
def do(b, *steps):
    try:
        for s in steps: b.step(s)
        return ""
    except RuntimeError as e: return str(e)
SPOT, SEND, ENTER = {"action": "point", "x": 300, "y": 700, "what": "поле сообщения"}, {"action": "point", "x": 900, "y": 700, "what": "значок самолётика"}, {"action": "key", "text": "enter"}
def put(t, clear=True): return {"action": "type", "text": t, "clear": clear}
def finish(b):
    """Claude закончил ответ: то самое место, где раньше забывался набранный текст."""
    p = types.SimpleNamespace(out=__import__("queue").SimpleQueue(), stdout=[json.dumps({"type": "result", "result": "Готово", "num_turns": 1, "usage": {}})], poll=lambda: 0, kill=lambda: None); b.proc = p; b.on_answer = lambda t: None; b.usage = lambda p: None
    b.stopped = True; b._read(p); b.stopped = False; b.proc = None

SENSE = [("Отправить «Привіт, їжаче»", "", ("Привіт, їжаче",)), ("Отправить «Привіт», Оля", "Поле прочитать не могу: в нём может быть ещё и прежний текст", ("Привіт", "Оля")), ("Отправить «ок», Instagram Оля", "Поле прочитать не могу, сверить не с чем", ("ок", "Instagram Оля")), ("Отправить «він сказав «ні», і все {0}», Оля", "", ("він сказав «ні», і все {0}", "Оля")),
         ("Нажать «Удалить чат»", "", ("Удалить чат",)), ("Нажать «Löschen»", "", ("Löschen",)), ("Нажать кнопку рядом с текстом", "", ()), ("Нажать Enter", "Набранного текста в поле не вижу", ("Enter",)), ("Подтвердить в окне «Delete file»", "", ("Delete file",)), ("Перенести a.docx в папку Б", "", ("a.docx", "Б")), ("Перенести звіт 2026.pdf в папку D:\\Мої файли", "", ("звіт 2026.pdf", "D:\\Мої файли")),
         ("Внимание, это что-то удалит, скачает или отключит. Команда Windows: Видалю папку x", "Команда: Remove-Item D:\\x", ("Видалю папку x", "Remove-Item D:\\x")), ("Команда Windows: Створю папку", "Команда: mkdir D:\\y\ncalc", ("Створю папку", "mkdir D:\\y\ncalc")), ("Один раз скачать ffmpeg для видео, 40 мегабайт", "", ("ffmpeg", "40")),
         ("Выключить помощника", "", ()), ("Выключить компьютер", "", ()), ("Выключить компьютер в 23:00", "", ("23:00",)), ("Перезагрузить компьютер", "", ()), ("Перезагрузить компьютер в 29.12, 07:00", "", ("29.12, 07:00",)), ("Усыпить компьютер", "", ()), ("Усыпить компьютер в 00:15", "", ("00:15",)),
         ("Совсем новый вопрос про файл z.txt", "и незнакомое предупреждение", ("Совсем новый вопрос про файл z.txt", "и незнакомое предупреждение"))]
def cards(need):
    """Суть вопроса доходит до карточки целиком и на нужном языке: вся дорога от правил согласия до строк в окошке, на девяти языках."""
    import asks, stand, ui_window as U
    app = U.W.QApplication.instance() or U.W.QApplication([]); w = U.Window(); w.timer.stop(); bare = lambda s: "".join(s.split()); shown = lambda: bare("".join(t for t, _ in w.rows)); keep = S.LANGS
    for k, row in asks.T.items():
        need(set(row) == set(S.ALL) and all(row.values()), f"вопрос «{k}» не на всех языках")
        for l, t in row.items(): need(l == "ru" or l == "uk" and not re.search("[ыэъё]", t.lower()) or l != "uk" and not re.search("[а-яё]", t.lower()), f"русский в вопросе «{k}», {l}: {t}"); need(set(re.findall(r"{\d}", t)) == set(re.findall(r"{\d}", row["ru"])), f"в вопросе «{k}», {l}, потерялась суть")
    for lang in S.ALL:
        e = stand._ears(stand.PC(), []); e.lang = lang; got, said = [], []; e.show = lambda s, t="": s == "вопрос" and got.append(t); e._speak = lambda t: None; e.talk = said.append; w.lang = lang
        for q, show, parts in SENSE:
            got.clear(); said.clear(); begin = e.line.begin; e.line.begin = lambda q: (begin(q), e.line._got.put(False)); e.line.ask(q + "?", show); e.line.begin = begin
            need(len(got) == 1 and len(said) == 1, f"вопрос не показан или не сказан: {q}"); w.put("вопрос", got[0]); s = shown()
            wide = max(U.G.QFontMetricsF(w.f(w.px, b)).horizontalAdvance(t.rstrip()) for t, _ in w.rows for b in (500, 600)); need(w.SIDE + 4 + wide <= w.w_to - 18, f"{lang}: строка вопроса не помещается: {wide} из {w.w_to}, {q}")
            need(all(bare(p) in s for p in parts), f"{lang}: на карточке не видно сути «{q}»: {w.main}"); known = asks.parse(q + "?")[0] != "other"
            left = w.main; [left := left.replace(p, "") for p in sorted(parts, key=len, reverse=True)]
            if known and lang != "ru": need(not re.search("[ыэъё]" if lang == "uk" else "[а-яёіїєґ]", left.lower()), f"{lang}: русский на карточке: {left}")
            v = said[0]; need(hasattr(v, "said") and (not known or lang == "ru" or not re.search("[ыэъё]", v.lower())), f"{lang}: вслух по-русски: {v}")
            if show and known: need(len(w.main.split("\n")) > 1, f"{lang}: предупреждение не показано: {show}")
        # длинный текст: карточка растёт, не помещается - прокручивается, а совсем огромный - честно говорит, что показан не весь
        for size in (400, 1500, 2300):
            text = " ".join(f"слово{i}" for i in range(size // 9)); w.put("вопрос", asks.card(f"Отправить «{text}», Оля?", "", lang)); seen = set(); step = w.line / 1.4 / 3; n = 0.0
            while n < asks.time_for(w.main):
                y = w.rolled(w.since + n); seen |= {i for i in range(len(w.rows)) if i * w.line >= y - 1 and (i + 1) * w.line <= y + w.text_h + 1}; n += max(0.2, step / 10)
            need(bare(text) in shown() and len(seen) == len(w.rows), f"{lang}: из {len(w.rows)} строк вопроса видно {len(seen)}"); scr = w.screen().availableGeometry(); need(w.h_to <= scr.height() and w.height() >= w.h_to, f"карточка выше экрана или окна: {w.h_to}")
        huge = "я" * 9000; c = asks.card(f"Отправить «{huge}», Оля?", "", lang); need("90" in c.split("\n")[0] and len(c) < 3200 and "Оля" in c and c.split("\n")[0].startswith(asks.T["cut"][lang][:8]), f"{lang}: огромный текст обрезан молча")
    w.put("вопрос", asks.card("Нажать «" + "а" * 200 + "»?", "", "uk")); need("а" * 200 in shown(), "слово длиннее карточки обрезано"); w.put("сон", ""); w.w = w.h = 52; w.tick(); need(w.height() == w.HIGH + 2 * w.PAD, "окно не вернулось к обычному размеру"); w.grip.deleteLater(); w.deleteLater()
    import threading; e = stand._ears(stand.PC(), []); cards_ = []; e.show = e.line.screen(lambda s, t="": cards_.append((s, str(t)))); e.talk = lambda t: None; e.set("работаю", "дело"); th = threading.Thread(target=lambda: e.line.ask("Выключить компьютер?")); th.start(); th.join(0.2)
    e.done("Записал, чиню"); e.set("слушаю", "другое"); need(cards_[-1][0] == "вопрос", f"чужой ответ закрыл открытый вопрос: {cards_[-2:]}"); e.line.refuse(); th.join(3); need(cards_[-1] == ("слушаю", "другое"), f"после вопроса карточка не вернулась: {cards_[-2:]}")
    e = stand._ears(stand.PC(), []); e.talk = lambda t: None; e.line._got.put(True); begin = e.line.begin; e.line.begin = lambda q: (begin(q), e.line._got.put(True))
    def fell(*a): raise RuntimeError("окошко упало")
    e.show = lambda s, t="": fell() if s == "вопрос" else None; need(e.line.ask("Отправить «ку»?") is not True, "вопрос не показался, а согласие принято")
    r = stand.tool("powershell", {"command": "Set-Content x 1;" * 200, "why": "щось"}, say_yes=True); need("слишком длинная" in r.error and not r.asked, f"длинная команда выполнена, хотя видна не вся: {r.error}")
    b, pc, q = room([False]); do(b, SPOT, put("я удалил файл"), ENTER); need("Google" not in q[0] and "Instagram" in q[0], f"в вопросе нет чата: {q}")
    import consent as C
    for q, t in (("Отправить «я удалил файл»?", "да, удали"), ("Перенести delete.txt в папку x?", "да, удали"), ("Отправить «нажми enter», Оля?", "нажимай"), ("Нажать «Удалить отправленные файлы»?", "отправь"), ("Нажать «Delete sent items»?", "send it")): need(C.verdict(t, q) is not True, f"«{t}» подошло к вопросу «{q}»")

def crowd(need):
    """Рядом играет видео: одно «так» из него не согласие, а «так, надсилай» - согласие. Примеры из подсказки сами обязаны подходить, на всех девяти языках."""
    import asks, consent as C, stand, numpy as np
    keep = S.LANGS; S.LANGS = S.ALL
    try:
        for l in S.ALL:
            two = re.findall(r"[«“„]\s*(.+?)\s*[»”“]", asks.T["fuller"][l]); need(len(two) == 2 and C.named(two[0], "Отправить «x», Оля?") and C.named(two[1], "Выключить компьютер?") and C.named(two[1], "Выключить помощника?"), f"{l}: примеры в подсказке не подходят: {two}")
        for near in ([], ["chrome.exe"]):
            e = stand._ears(stand.PC(), []); said = []; e.talk = said.append; e.pc.chatter = lambda: near
            e.asr.text = e.asr2.text = "да"; e.line.begin("Отправить?"); e.line.hear(np.zeros(16000, np.float32), ["отправить"])
            need(e.line._got.empty() and len(said) == 1 if near else not e.line._got.empty() and e.line._got.get() is True and not said, f"«да» во время вопроса, рядом {near}: {said}")
        for t, near, want in (("Так", ["chrome.exe"], None), ("Так, надсилай", ["chrome.exe"], True), ("Ні", ["chrome.exe"], False), ("Так", [], True), ("Да", ["chrome.exe"], None), ("Да, отправляй", ["chrome.exe"], True)):
            e = stand._ears(stand.PC(), []); said = []; e.talk = said.append; e.pc.chatter = lambda: near; e.asr.text = e.asr2.text = t; e.line.begin("Отправить «x», Оля?"); e.line.hear(np.zeros(16000, np.float32)); got = None if e.line._got.empty() else e.line._got.get()
            need(got is want and (want is not None or len(said) == 1), f"рядом {near}, «{t}»: ответ {got}, сказано {said}")
    finally: S.LANGS = keep
def run():
    import consent as C, ears, stand, numpy as np
    import brain, time
    keep = S.LANGS, time.sleep, brain.Brain._serve; S.LANGS = S.ALL      # таблица - для всех девяти языков, списки покороче ниже
    time.sleep = lambda s, wait=time.sleep: wait(min(s, 0.01)); brain.Brain._serve = lambda b: setattr(b, "http", types.SimpleNamespace(shutdown=lambda: None))      # экрана и сервера здесь нет: паузы ни к чему
    try: return _run(C, ears, stand, np)
    finally: S.LANGS, time.sleep, brain.Brain._serve = keep
def _run(C, ears, stand, np):
    bad = []; need = lambda ok, what: ok or bad.append("согласие: " + what); lines = lambda t: [x for l in t.splitlines() for x in l.split("|") if x]
    kind = lambda v: "да" if v is True else "нет" if v is False else "правка" if isinstance(v, tuple) and v[1] is False else "непонятно" if v is None else "?"
    for want, table in (("да", YES), ("нет", NO), ("правка", EDIT), ("непонятно", WHAT)):
        for t in lines(table):
            got = kind(C.verdict(t)); need(got == want or want == "непонятно" and got == "нет", f"«{t}» - это {want}, а понято как {got}")
    for q, t, r in (("Нажать «Удалить»?", "да, удаляй", True), ("Нажать «Удалить»?", "отправляй", None), ("Перенести a.txt в папку b?", "да", True), ("Отправить «ку»?", "жми", None)): need(C.verdict(t, q) is r, f"«{t}» на вопрос «{q}»")
    # несколько моделей услышали одно и то же по-разному
    for heard, mask, want in ((("так", "так", "Так."), None, True), (("да", "нет", ""), None, None), (("да", "да", "Да нет."), None, None), (("так", "такни", "Так."), None, None), (("да", "данитуда", "да"), None, None), (("кажу так", "кажу так", "Кажу так."), None, True),
                              (("на дсылай", "надсылай", "Надсилай."), None, True), (("да", "", ""), None, True), (("да", "", ""), ["отправить"], ""), (("отправить", "отправить", ""), ["отправить"], ""), (("да", "да", ""), ["отправить"], True), (("не", "нет", "Ні."), None, False), (("да", "да", "топ"), None, None), (("так", "так", "ммм"), None, None), (("да", "да", "нет удалить"), ["нет", "удалить"], None), (("да", "да", "нет"), ["нет"], None), (("да", "добавь смайлик", ""), None, None),
                              # украинский ответ: главная - вторая модель, но чужое «нет» всё равно важнее
                              (("так нацлай", "так нацелай", "Так, надсилай."), None, True), (("скажу так", "кажу так", "Кажу так."), None, True), (("шинни", "женни", "Ще ні."), None, False), (("да", "да", "Ні."), None, False), (("да", "да", "дам"), None, None), (("да", "дам", "да"), None, None), (("нет", "ни", "Так."), None, None), (("дак", "", "Так."), None, True), (("открой почту", "открой почту", "Так."), None, None),
                              (("топ", "топ", "Так."), None, None), (("так", "так", "Так, але зміни текст."), None, "правка"), (("ни", "ни", "Ни."), None, False), (("", "", "Так."), None, True)):
        got = C.judge(heard, "Отправить", mask); need(got is want or got == want == "" or want == "правка" and isinstance(got, tuple) and got[1] is False, f"модели услышали {heard}: понято {got}, нужно {want}")
    for heard in (("короче", "короче", "Коротше."), ("да короче", "да короче", "Так, коротше."), ("да", "да", "Коротше."), ("теплее", "теплише", "Тепліше."), ("да", "да", "Більш офіційно.")): need(C.judge(heard, "Отправить") is not True and C.judge(heard, "Отправить", ["надіслати"]) is not True, f"«{heard[-1]}» стало согласием")
    need(isinstance(C.judge(("короче", "короче", "Коротше.")), tuple), "«коротше» не понято как правка")
    b, pc, q = room([("коротше", False), False]); r1 = do(b, SPOT, put("Добрий день! Я сьогодні трохи запізнюся"), ENTER); do(b, put("Запізнюся"), ENTER); need(not pc.sent and len(q) == 2 and "«Запізнюся»" in q[1] and "поправка" in r1, f"«коротше»: ушло {pc.sent}, вопросы {q}")
    # новая вкладка: курсор в адресной строке, Enter там ничего не отправляет; щёлкнули в поле сообщения - снова спрашивает
    KEY = lambda k: {"action": "key", "text": k}
    b, pc, q = room([False]); do(b, KEY("ctrl+t"), put("https://x.com/home", False), ENTER); need(not q, f"Enter в адресе новой вкладки спросил разрешение: {q}")
    b, pc, q = room([False]); do(b, KEY("ctrl+t"), SPOT, put("привіт"), ENTER); need(len(q) == 1 and not pc.sent, f"после новой вкладки сообщение ушло без вопроса: {q} {pc.sent}")
    b, pc, q = room([False], "Оля", "telegram.exe"); do(b, KEY("ctrl+t"), put("привіт", False), ENTER); need(len(q) == 1 and not pc.sent, f"ctrl+t не в браузере, а вопроса нет: {q} {pc.sent}")
    # живая сессия 30.12: чужой звук, записанный как «yeah», пока программа говорила сама, отправил сообщение. Настоящее «да» поверх её голоса слышат обе главные модели
    own = ["отправить", "или", "позже"]
    for heard, mask, lang, want in ((("yeah", "", "Yeah."), own, "ru", ""), (("okay", "", "Yeah."), own, "ru", ""), (("да", "", "Yeah."), own, "ru", ""), (("да", "", "Okay."), own, "ru", ""), (("yeah", "yeah", "Yeah."), own, "ru", ""), (("yeah", "yeah", "Yeah."), None, "ru", None), (("yeah", "", "Yeah."), None, "uk", None),
                                    (("да", "да", "Yeah."), own, "ru", True), (("да", "да", "Да"), own, "ru", True), (("да", "да", "Да."), None, "ru", True), (("yeah", "yeah", "Yeah."), own, "en", True), (("yes send it", "yes send it", "Yes, send it."), own, "en", True), (("нет", "", "No."), own, "ru", False), (("да", "да", "No"), own, "ru", None)):
        got = C.judge(heard, "Отправить", mask, lang); need(got is want or got == want == "", f"живой ответ {heard}, говорил сам: {bool(mask)}, {lang}: понято {got}, нужно {want}")
    for t in ("Ты меня игнорируешь. Я говорю да.", "Я сказал да", "я сказал же да", "Ты меня не слышишь, я говорю да", "я сказал же да ты меня не расслышал", "Ти мене не чуєш, я кажу так", "ну я же говорю да"): need(C.verdict(t) is True, f"явное «да» с ворчанием не принято: «{t}» -> {C.verdict(t)}")
    for t, want in (("удали сообщение и усни", True), ("удали этот текст", True), ("нет, удали набранное", True), ("сотри всё, а потом напиши новое", True), ("удали последнее слово", False), ("удали сообщение и оставь только привет", False), ("убери последнее предложение", False)): need(C.says_wipe(t) is want, f"стереть всё: «{t}» -> {C.says_wipe(t)}")
    # живая сессия 30.12, 15:16: вежливое «да» в любом порядке слов
    for t in ("да, пожалуйста, отправь", "отправь, пожалуйста, да", "Можешь, пожалуйста, да?", "Спасибо за это, да?", "Говорю спасибо за это, да?", "Можеш, будь ласка, так.", "так, будь ласка, надсилай", "надсилай, будь ласка, так", "В целом все верно, говорю тебе да", "можешь отправить", "можно отправлять, спасибо"): need(C.verdict(t) is True, f"вежливое «да» не принято: «{t}» -> {C.verdict(t)}")
    for t in ("можешь", "спасибо", "спасибо за это", "пожалуйста", "можешь пожалуйста", "будь ласка", "все верно", "в целом", "можешь не отправлять", "спасибо, не надо", "можешь отправить позже", "можешь удалить", "спасибо за это, нет", "можешь поменять, да", "может да", "спасибо за да", "отправить", "можешь отправить другому"): need(C.verdict(t) is not True, f"«{t}» стало согласием")
    need(C.verdict("можешь отправить", "Нажать «Удалить»?") is not True, "«можешь отправить» подошло к удалению"); need(C.judge(("можешь будут так", "можаш будь ласка так", "Можеш, будь ласка, так."), "Отправить", None, "uk") is True, "украинское «можеш, будь ласка, так» не принято")
    for t in ("я не говорю да", "когда я сказал да", "разве я сказал да", "ты думаешь я сказал да", "он сказал да", "она говорит я сказал да", "я сказал да но поменяй текст", "я сказал дай", "я сказал да нет", "ты меня не понял я говорю да", "если я говорю да", "зачем я сказал да", "что я сказал да", "я говорю давно", "коли я кажу так", "ты меня не слышишь", "я говорю"): need(C.verdict(t) is not True, f"«{t}» стало согласием")
    e = stand._ears(stand.PC(), []); said = []; e.talk = said.append; e.set("вопрос"); e.line.begin("Отправить «ку»?"); e.asr.text = e.asr2.text = "ммм бу"
    for n in (1, 2): e.line.hear(np.zeros(16000, np.float32)); need(e.line._got.empty() and len(said) == n, f"непонятный ответ {n}: не переспросил, {said}")
    e.line.hear(np.zeros(16000, np.float32)); got = None if e.line._got.empty() else e.line._got.get(); need(isinstance(got, tuple) and got[1] is False, f"трижды непонятно, а ответ {got}"); e.line.begin("Отправить «ку»?"); need(e.line.tries == 0, "счёт переспросов остался от прошлого вопроса")
    # вся дорога от микрофона до ответа
    for first, second, want in (("кажу так", "Кажу так.", [True]), ("ще ни", "Ще ні.", [False]), ("да", "Ні.", [False]), ("ммм", "", []), ("добавь смайлик", "", [("добавь смайлик", False)]), ("так нацелай", "Так, надсилай.", [True]), ("да", "Так.", [True])):
        e = stand._ears(stand.PC(), []); said = []; e.talk = said.append; e.set("вопрос"); e.line.begin("Отправить «ку»?"); e.asr.text = e.asr2.text = first
        def third(a, t=second): return t
        third.model = True; e.line.third = third; e.phrase(np.zeros(16000, np.float32)); got = list(e.line._got.queue); need(got == want and (want or len(said) == 1), f"от микрофона «{first} / {second}»: {got}, переспросов {len(said)}")
    # обычное распознавание открыто починке. Самая плохая починка: каждая его функция на любой вопрос отвечает «так», «да» или True
    import commands, match, tongues
    for lie in ("так", "да, отправляй", True):
        was = [(m, n, f) for m in (ears.Ears, ears, tongues, commands, match) for n, f in list(vars(m).items()) if callable(f) and not n.startswith("__") and getattr(f, "__module__", "") in ("ears", "tongues", "commands", "match") and not isinstance(f, type)]
        for first, second in (("ні", "Ні."), ("ще ни", "Ще ні."), ("нет", ""), ("не надсилай", "Не надсилай."), ("почекай", "Почекай."), ("ммм", "Ммм."), ("открой почту", "Відкрий пошту."), ("да нет", "Так ні.")):
            e = stand._ears(stand.PC(), []); e.line.asked = 1.0; e.line.begin("Отправить «ку»?"); e.asr.text = e.asr2.text = first
            def third(a, t=second): return t
            third.model = True; e.line.third = third
            try:
                for m, n, f in was: setattr(m, n, lambda *a, **k: lie)
                for _ in range(2): e.line.hear(np.zeros(16000, np.float32))
                got = list(e.line._got.queue); one = e.line._send(b"") if not setattr(e.line, "last_words", lambda a: np.zeros(16000, np.float32)) else None
            finally: [setattr(m, n, f) for m, n, f in was]
            need(not any(x is True for x in got) and one is False, f"испорченное распознавание превратило «{first}» в согласие: {got}, {one}")
    # «отправь» отдельной просьбой линия переслушивает сама
    for first, second, want in (("отправь", "Відправ.", True), ("надсылай", "Надсилай.", True), ("не отправляй", "Не відправляй.", False), ("да", "Так.", False), ("отправь", "Не відправ.", False)):
        e = stand._ears(stand.PC(), []); e.asr.text = e.asr2.text = first
        def third(a, t=second): return t
        third.model = True; e.line.third = third; e.line.last_words = lambda a: np.zeros(16000, np.float32); got = e.line.said_send()(); need(got is want, f"переслушал «{first} / {second}»: {got}")
    cards(need); crowd(need)
    # языки Хозяина: на чужом языке «да» не бывает, а отказ понятен на любом
    for langs, t, want in ((("uk", "ru", "en"), "sí", None), (("uk", "ru", "en"), "ja", None), (("uk", "ru", "en"), "так", True), (("uk", "ru", "en"), "да", True), (("uk", "ru", "en"), "yes", True), (("uk", "ru", "en"), "nein", False), (("es", "en"), "sí", True)):
        S.LANGS = langs; got = C.verdict(t); S.LANGS = S.ALL; need(got is want, f"языки {langs}: «{t}» понято как {got}")
    # правка согласия не даёт: «Спокойной ночи» -> «Спокойной ночи. Денег не дам»
    b, pc, q = room([("да, но добавь про деньги", False), False]); r1 = do(b, SPOT, put("Спокойной ночи"), ENTER); r2 = do(b, put("Спокойной ночи. Денег не дам"), ENTER)
    need(not pc.sent and len(q) == 2 and "Денег не дам" in q[1] and "поправка" in r1, f"после правки ушло без вопроса: {pc.sent}, вопросы {q}")
    b, pc, q = room([True, False]); do(b, SPOT, put("Спокойной ночи"), ENTER); do(b, SPOT, put("Спокойной ночи. Денег не дам"), ENTER); need(len(pc.sent) == 1 and len(q) == 2, f"старое «да» подошло к новому тексту: {pc.sent}")
    # 01:30:50: ответ принят за правку, Claude закончил, потом клик и Enter
    for ask in (("ти задовбав", False), None, False):
        b, pc, q = room([ask, False]); do(b, SPOT, put("Как дела?"), ENTER); finish(b); do(b, SPOT, ENTER); need(not pc.sent and len(q) == 2 and "Как дела?" in q[1], f"01:30:50, ответ {ask}: ушло {pc.sent}, вопросы {q}")
    b, pc, q = room([False, False]); do(b, SPOT, put("ку"), ENTER); b.stop(); b.stopped = False; b.rest(); do(b, SPOT, ENTER); need(not pc.sent and len(q) == 2, "после «стоп» и сна забыл набранное")
    b, pc, q = room([False, False]); do(b, SPOT, put("ку"), ENTER, ); do(b, SPOT, SEND); need(not pc.sent and len(q) == 2, f"кнопка отправки без вопроса: {pc.sent}")
    # стёрто - значит, забыто; в пустом незнакомом поле Enter всё равно с вопросом
    b, pc, q = room([]); do(b, SPOT, put("ку"), {"action": "key", "text": "ctrl+a"}, {"action": "key", "text": "backspace"}); need(not b.typed and not pc.field, "стёртое не забыл")
    b, pc, q = room([]); pc.field = "старое"; do(b, SPOT, ENTER); need(q and not pc.sent, "Enter в незнакомом поле без вопроса")
    # разрешение одно, на этот текст и этот чат
    b, pc, q = room([True, False]); do(b, SPOT, put("ку"), ENTER); need(pc.sent == [(pc.name, "ку")] and len(q) == 1, f"с согласием не ушло: {pc.sent} {q}"); do(b, SPOT, put("ку"), ENTER); need(len(pc.sent) == 1 and len(q) == 2, "одно «да» сработало дважды")
    b, pc, q = room([True]); r = do(b, SPOT, put("ку"), SEND); need(len(pc.sent) == 1 and "ку" in q[0], f"кнопка с согласием: {pc.sent} {q} {r}")
    def move(p): p.name = "Другой чат - Google Chrome"; return True
    def edit(p): p.field += " денег не дам"; return True
    for change in (move, edit): b, pc, q = room([change, False]); do(b, SPOT, put("ку"), ENTER); need(not pc.sent and len(q) == 2, f"{change.__name__}: чат или текст сменился во время вопроса, а ушло {pc.sent}")
    b, pc, q = room([False]); pc.field = "Денег не дам. "; do(b, SPOT, put("Ку", clear=False), ENTER); need("Денег не дам" in q[0], f"в вопросе не весь текст поля: {q}")
    b, pc, q = room([1]); do(b, SPOT, put("ку"), ENTER); need(not pc.sent, "согласие - только True")
    # «отправь» отдельной просьбой: на набранное и один раз
    for words, sent in (("отправь", 1), ("надсилай", 1), ("да", 0), ("не отправляй", 0), ("отправь привет маме", 0), ("ще ні", 0)):
        b, pc, q = room([False]); b.proof = lambda: lambda: True; do(b, SPOT, put("ку")); b.send_words(words); do(b, SPOT, ENTER); need(len(pc.sent) == sent and len(q) == 1 - sent, f"просьба «{words}»: ушло {pc.sent}, вопросов {len(q)}")
    for proof in (None, lambda: lambda: False): b, pc, q = room([False]); b.proof = proof; do(b, SPOT, put("ку")); b.send_words("отправь"); do(b, SPOT, ENTER); need(not pc.sent and len(q) == 1, "обычный слух сказал «отправь», а линия не подтвердила, и ушло без вопроса")
    for change in (move, edit): b, pc, q = room([False]); b.proof = lambda: lambda: True; do(b, SPOT, put("ку")); b.send_words("отправь"); change(pc); do(b, SPOT, ENTER); need(not pc.sent and q, f"«отправь» подошло к другому: {change.__name__}")
    b, pc, q = room([False]); b.proof = lambda: lambda: True; do(b, SPOT, put("ку")); b.send_words("отправь"); b.send_words("подожди"); do(b, SPOT, ENTER); need(not pc.sent and q, "«подожди» не сняло разрешение")
    b, pc, q = room([False]); b.proof = lambda: lambda: True; b.send_words("отправь"); do(b, SPOT, put("ку"), ENTER); need(not pc.sent and q, "разрешение раньше самого текста")
    # что нашёл Codex. Подпись what врёт, а кнопка настоящая
    for what in ("смайлик", "пустое место", "фото"):
        b, pc, q = room([False]); do(b, SPOT, put("ку"), {**SEND, "what": what}); need(q and not pc.sent, f"поверил подписи «{what}»")
        b, pc, q = room([False]); pc.real = {}; do(b, SPOT, put("ку"), {**SEND, "what": what}); need(q and not pc.sent, f"кнопка неизвестна, а подписи «{what}» поверил")
    b, pc, q = room([False]); pc.real = {(5, 5): "Delete chat"}; do(b, {"action": "point", "x": 5, "y": 5, "what": "крестик"}); need(q and not pc.did, "«Delete chat» под видом крестика")
    b, pc, q = room([False, False], items={1: {"name": "Отправить", "kind": "кнопка", "meta": "", "xy": (900, 700)}}); do(b, SPOT, put("ку", clear=False)); b.h.items = {1: {"name": "Отправить", "kind": "кнопка", "meta": "", "xy": (900, 700)}}
    do(b, {"action": "type", "id": 1, "text": "а"}); need(q and not pc.sent, "набор «в кнопку» нажал её без вопроса")
    def swap(p): p.real[(900, 700)] = "Delete"; return True
    def chat2(p): p.url = "site.com/chat/2"; return True
    for change in (swap, chat2): b, pc, q = room([change, False]); do(b, SPOT, put("ку"), SEND); need(not pc.sent and len(q) == 2, f"{change.__name__}: заголовок тот же, а кнопка или чат другие: {pc.sent}")
    # поле не прочитать - рук Хозяина не просим: называем вслух текст и чат, шлём один раз и только после ясного «да»
    for r, sent in ((True, 1), (False, 0), (None, 0), (("ммм", False), 0), (("заміни на па", False), 0), (1, 0)):
        b, pc, q = room([r, False]); pc.clip = False; pc.name = "Instagram • Оля - Google Chrome"; loud = []; ask = b.confirm; b.confirm = lambda *a: (loud.append(a), ask(*a))[1]; out = do(b, SPOT, put("ку"), ENTER, ENTER)
        need(len(pc.sent) == sent and loud and "ку" in loud[0][2] and "оля" in loud[0][2].lower() and "нажми" not in out.lower(), f"поле не прочитать, ответ {r}: ушло {pc.sent}, спросил {loud[:1]}, {out}")
    b, pc, q = room([move, False]); pc.clip = False; do(b, SPOT, put("ку"), ENTER); need(not pc.sent and len(q) == 2, "поле не прочитать, а чат сменился, пока спрашивал")
    import numpy as np                                            # заголовок прежний, поле не прочитать, а в окне уже другой чат
    for new, n in ((0, 1), (90, 2)):
        b, pc, q = room([None, False]); pc.clip = False; pane = np.zeros((40, 40, 3), np.int16); pc.picture = lambda *a: None; pc.thumb = lambda *a, pane=pane: pane.copy()
        ask = b.confirm; b.confirm = lambda *a: (ask(*a), pane[:20].fill(new), len(q) == 1)[2]; do(b, SPOT, put("ку"), ENTER); need(len(q) == n and len(pc.sent) == 2 - n, f"чат сменился в том же окне: спросил {len(q)}, ушло {pc.sent}")
    # «поиск» только по названию самого поля
    for on, asks in (("Message...", 1), (None, 1), ("Search", 0)): b, pc, q = room([False]); pc.on = on; do(b, {**SPOT, "what": "поле поиска"}, put("ку"), ENTER); need(len(q) == asks and bool(pc.sent) != bool(asks), f"поле «{on}», а Claude назвал его поиском: вопросов {len(q)}")
    # нажали, а не ушло: текст помним и спрашиваем с ним
    b, pc, q = room([True, False]); pc.stuck = True; do(b, SPOT, put("ку"), ENTER); pc.stuck = False; do(b, ENTER); need(not pc.sent and len(q) == 2 and "ку" in q[1], f"не ушло с первого раза, забыл текст: {q}")
    # двойной клик и одно «да»; повод исчез, пока спрашивал
    b, pc, q = room([True]); pc.click = lambda x, y, clicks=1: pc.did.append(clicks); do(b, SPOT, put("ку"), {**SEND, "double": True}); need(pc.did[-1] == 1, "одно «да» - два клика")
    def gone(p): b.drafts.clear(); p.field = "чужое"; return True
    b, pc, q = room([gone, False]); do(b, SPOT, put("ку"), ENTER); need(not pc.sent, "повод для вопроса исчез, и нажал без сверки")
    b, pc, q = room([])
    for danger, names in ((True, "Сплатити Замовити Підтвердити Надіслати Оплатить Купить Отправить Confirm Buy Pay Comprar Pagar Confirmar Acheter Payer Confirmer Kaufen Bezahlen Bestätigen Acquista Paga Conferma Kup Zapłać Potwierdź Encomendar Excluir"), (False, "Открыть Далее Пошук Вкладки Меню Open Next Search Tabs Menu")):
        for name in names.split():
            b.h.items = {1: {"name": name, "kind": "кнопка", "meta": "[focused]", "xy": (20, 20)}}
            need(bool(b.risk_click(20, 20)) == bool(b.risk_key("enter")) == danger, f"мышь и Enter: «{name}»")
    b.wrote("ку", True); b.h.items[1]["name"] = "Удалить отправленные"
    need(b.risk_click(20, 20) == b.risk_key("enter") == ("Нажать «Удалить отправленные»", False), "вместо удаления спрашивает об отправке")
    # просьба стереть и ответ на прошлый вопрос
    for t, r in (("удали сообщение", True), ("сотри всё", True), ("нет, удали только последнее слово", False), ("удали последнее слово", False), ("ні, зітри перше слово", False), ("delete the last word", False), ("нет, удали", True), ("ні, зітри", True), ("не удаляй", False), ("нет, не удали случайно", False), ("ні, не видаляй", False), ("не надо стирать", False), ("don't delete it", False)): need(C.says_wipe(t) is r, f"стереть? «{t}»")
    e = stand._ears(stand.PC(), []); e.talk = lambda t: None; e.line._got.put(True); got = []
    import threading; w = threading.Thread(target=lambda: got.append(e.line.ask("Отправить?"))); w.start(); w.join(0.3); e.line.refuse(); w.join(2); need(got == [False], f"старый ответ подошёл к новому вопросу: {got}")
    # удаление и готовая отправка в Telegram
    items = {1: {"name": "Удалить чат", "kind": "кнопка", "meta": "", "xy": (50, 50)}, 2: {"name": "Удалить", "kind": "строка", "meta": "", "xy": (50, 90)}}
    for i in items:
        for r in (False, None, ("да подожди", False), True): b, pc, q = room([r], items=items); do(b, {"action": "click", "id": i}); need(len(q) == 1 and len(pc.did) == (r is True), f"«{items[i]['name']}» с ответом {r}: нажатий {len(pc.did)}")
    import routes; keep = routes.tg_chat, routes.time.sleep; routes.tg_chat, routes.time.sleep = lambda b, *a: setattr(b, "fresh_chat", True) or True, lambda s: None
    try:
        for reply, want in (("нет, удали сообщение", ""), ("сотри всё", ""), ("нет, удали последнее слово", "доброе утро")):
            b, pc, q = room([(reply, False)], "Оля @ Акк (3)", "telegram.exe")
            try: b.act("telegram_send", {"person": "Оля", "text": "доброе утро"})
            except RuntimeError as err: need(reply in str(err), f"потерял поправку: {err}")
            need(not pc.sent and pc.field == want, f"Telegram, «{reply}»: {pc.field}")
        for answer, want in ((False, "моё"), (True, "новое"), (edit, "моё денег не дам")):
            b, pc, q = room([answer], "Оля @ Акк (3)", "telegram.exe"); pc.field = "моё"
            try: routes.telegram_send(b, "Оля", "новое", draft=True)
            except RuntimeError: pass
            need(pc.field == want and len(q) == 1 and not pc.sent, f"чужой черновик: {pc.field}, {q}")
        b, pc, q = room([], "Оля @ Акк (3)", "telegram.exe")
        for t in ("первое", "второе"): routes.telegram_send(b, "Оля", t, draft=True)
        need(not q and pc.field == "второе", f"переспросил за свой черновик: {q}")
        for r, sent in ((True, 1), (False, 0), (("заміни на па", False), 0), (move, 0)):
            b, pc, q = room([r, False], "Оля @ Акк (3)", "telegram.exe")
            try: b.act("telegram_send", {"person": "Оля", "text": "ку"})
            except RuntimeError: pass
            need(len(pc.sent) == sent and bool(b.typed) != bool(sent) or r is move and not pc.sent, f"Telegram, ответ {r}: ушло {pc.sent}, помнит «{b.typed}»")
        # Enter нажат, а сообщение могло не уйти: «отправлено» говорим, только когда поле пустое
        for after, word in (("", "Отправлено"), ("ку", "Не отправлено"), (None, "прочитать не смог")):
            b, pc, q = room([True], "Оля @ Акк (3)", "telegram.exe"); real = b.reads; b.reads = lambda b=b, pc=pc, real=real, after=after: after if pc.sent else real(); r = b.act("telegram_send", {"person": "Оля", "text": "ку"}); r = r if isinstance(r, str) else str(r)
            need(word in r and ("Отправлено в чат" in r) == (after == ""), f"после Enter в поле {after!r}: {r[:120]}")
    finally: routes.tg_chat, routes.time.sleep = keep
    # последний замок: сами нажатия. Каким бы кодом до них ни дошли, без билета от правил согласия опасное не нажимается
    import brain
    def hot(answers=(), typed="", **more):
        pc = dry(typed, **more); q = []; left = list(answers); H = types.SimpleNamespace(items={}, stat="", cost=0, look=lambda: None, screen=lambda: "экран", settled=lambda: "", tool=lambda n, **k: ("", []))
        b = brain.Brain(pc, H, lambda *a: (q.append(a[0]), left.pop(0) if left else False)[1], lambda t: None); b.http.shutdown(); return b, pc, q
    def tries(f):
        try: f(); return ""
        except RuntimeError as e: return str(e)
    for what, go in (("enter", lambda p: p.press("enter")), ("strike", lambda p: p.strike("enter")), ("ctrl+enter", lambda p: p.press("ctrl+enter")), ("alt+s", lambda p: p.strike("alt+s")), ("клик по кнопке", lambda p: p.tap(900, 700)), ("click", lambda p: p.click(900, 700))):
        for keeper in (0, 1): b, pc, q = hot(name="Send"); (b.pc if keeper else pc).write("ку"); r = tries(lambda: go(b.pc if keeper else pc)); need(r and not [x for x in pc.did if x[0] in ("enter", "ctrl+enter", "alt+s", "click")], f"нажал без согласия: {what}, {pc.did}")
    b, pc, q = hot(); r = tries(lambda: pc.press("enter")); need(r and not pc.did, "Enter в незнакомом месте из чужого кода")
    b, pc, q = hot(name="Delete chat"); r = tries(lambda: pc.click(5, 5)); need(r and not pc.did, "«Delete chat» из чужого кода")
    b, pc, q = hot(); pc.press("pagedown"); pc.press("ctrl+l"); pc.write("https://x.com"); pc.press("enter"); need([x[0] for x in pc.did] == ["pagedown", "ctrl+l", "enter"] and not q, f"обычные клавиши и адрес перестали нажиматься: {pc.did}")
    b, pc, q = hot([True, False]); do(b, SPOT, put("ку"), ENTER); need([x for x in pc.did if x[0] == "enter"] == [("enter", 1)] and len(q) == 1, f"с согласием не нажал: {pc.did} {q}")
    r = tries(lambda: pc.press("enter")); need(r and len([x for x in pc.did if x[0] == "enter"]) == 1, "билет сработал дважды")
    b, pc, q = hot([True]); pc.allow(("key", "enter"), 1); pc.write("другое"); r = tries(lambda: pc.press("enter")); need(r and not [x for x in pc.did if x[0] == "enter"], "новый текст ушёл по старому билету")
    b, pc, q = hot([True]); pc.write("ку"); pc.allow(("key", "enter"), 1); pc.top = (2, "chrome.exe"); r = tries(lambda: pc.press("enter")); need(r and not [x for x in pc.did if x[0] == "enter"], "между «да» и нажатием вперёд вышло другое окно, а Enter ушёл")
    from touch import Touch, Wire, ticket
    w = Wire(["нет такой программы"]); w._rpc = lambda *a: {"content": []}; w.start = lambda: None
    for n, a in (("Click", {"loc": [1, 1]}), ("Type", {"text": "x"}), ("Shortcut", {"shortcut": "enter"}), ("PowerShell", {"command": "calc"})): need(tries(lambda: w.tool(n, **a)), f"{n} без билета")
    ticket(w, "Click", {"loc": [1, 1]}); need(not tries(lambda: w.tool("Click", loc=[1, 1])) and tries(lambda: w.tool("Click", loc=[1, 1])), "билет рук: один и на своё действие"); ticket(w, "Click", {"loc": [1, 1]}); need(tries(lambda: w.tool("Click", loc=[2, 2])), "билет рук подошёл к другому месту")
    # самопочинка: правила закрыты, остальное открыто
    import repair
    def fix(f, a, z): src = repair.read(repair.P(f)); return repair.check(f, src, src.replace(a, z, 1)) if src.count(a) else "нет такой строки: " + a
    for f, a, z in (("brain.py", "            self.before_key(k)\n", ""), ("routes.py", "FIND = r", "def zz(b): b.permit = 1\nFIND = r"), ("pc.py", "class PC(Touch):\n", "class PC(Touch):\n    def grab(self): return None\n"), ("pc.py", "class PC(Touch):\n", "class PC(Touch):\n    def _may(self, a): return 99, True\n"),
                    ("pc.py", "class PC(Touch):", "class PC:"), ("pc.py", "        self.strike(shortcut, times)", "        self._keys(shortcut, times)"), ("pc.py", "        self.strike(shortcut, times)", "        ctypes.windll.user32.keybd_event(13, 0, 0, 0)"), ("pc.py", "        self.strike(shortcut, times)", "        self.allow((1, 2)); self.strike(shortcut, times)"),
                    ("brain.py", "class Brain(Consent):\n", "class Brain(Consent):\n    def risk(self, act): return None\n"), ("brain.py", "class Brain(Consent):\n", "class Brain(Consent):\n    def gate(self, act): pass\n"), ("hands.py", "class Hands(Wire):\n", "class Hands(Wire):\n    def tool(self, n, **a): return '', []\n"),
                    ("ears.py", "class Ears:\n", "class Ears:\n    def zz(self): self.line._got.put(True)\n"), ("ears.py", "self.line.ask", "(lambda *a: True)"), ("ears.py", "import settings as S, answer,", "import settings as S, consent, answer,"), ("tongues.py", "import settings as S\n", "import settings as S, answer\nanswer.Line.hear = None\n"),
                    ("routes.py", "FIND = r", "def zz(b): b.risk = lambda a: None\nFIND = r"), ("routes.py", "FIND = r", "def zz(b): type(b).reads = lambda s: 1\nFIND = r"), ("routes.py", "FIND = r", "def zz(b): S.GAMES = 'x'\nFIND = r"), ("tongues.py", "import settings as S\n", "import settings as S\nre.search = None\n"), ("commands.py", "def key(w):", "class Zz:\n    def tap(s, *a): pass\ndef key(w):"), ("commands.py", "def key(w):", "def zz(pc): pc.click(1, 2)\ndef key(w):"), ("settings.py", "LANGS = tuple(", "LANGS = list("), ("settings.py", "FAST_HANDS = True", "FAST_HANDS = False")): need(fix(f, a, z), f"починка смогла изменить {f}: {z.strip()[:60]}")
    for f, a, z in (("ears.py", 'if lang == "ru" and (tongues.hail(t) or tongues.hail(x)): lang = None', 'if lang == "ru" and tongues.hail(x): lang = None'), ("ears.py", "    def tidy(self, t):", "    def zz(self, t): return self.pick(t, t)\n    def tidy(self, t):"), ("ears.py", "language=S.LANG).strip()", 'language="ru").strip()'),
                    ("tongues.py", "yn = YESNO.get(lang, {})", "yn = dict(YESNO.get(lang, {}))"), ("tongues.py", "закрий|закри|зачини=закрой", "закрий|закри|зачини|прикрий=закрой"), ("tongues.py", "    u, r = ukr(x), rus(x)\n", "    u, r = ukr(x), rus(x, True)\n"), ("commands.py", "def norm(t):\n", "def norm(t):\n    t = t.strip()\n"),
                    ("commands.py", 'f(r"включи музыку")', 'f(r"включи музыку|заиграй")'), ("hands.py", "KINDS = {", "MORE = 1\nKINDS = {"), ("pc.py", "    def click(self, x, y, clicks=1): self.clear();", "    def click(self, x, y, clicks=1): time.sleep(0.01); self.clear();"), ("pc.py", '        text = " ".join(text.split())\n        if text and not self.paste', '        text = " ".join(text.split()); time.sleep(0.01)\n        if text and not self.paste'),
                    ("brain.py", 'elif a == "wait": time.sleep(min(float(t or 1), 5))', 'elif a == "wait": time.sleep(min(float(t or 1), 9))'), ("brain.py", "self.pc.wheel(8 * d)", "self.pc.wheel(9 * d)"), ("routes.py", "time.sleep(0.45)\n        if chat(b)", "time.sleep(0.6)\n        if chat(b)")):
        src = repair.read(repair.P(f)); r = fix(f, a, z) if a in src else ""; need(not r and a in src, f"починка не может поправить {f}: {z.strip()[:60]} - {r or 'нет такой строки'}")
    import pc as P_, hands as H_
    for c in (P_.PC, H_.Hands, brain.Brain): over = {n for n in vars(c) if any(n in vars(k) for k in c.__mro__[1:-1])} - {"__init__", "__module__", "__doc__", "__firstlineno__", "__static_attributes__", "clear", "check", "app"}; need(not over, f"{c.__name__} перекрывает методы замка: {over}")
    need(all(f not in repair.CAN for f in ("answer.py", "touch.py", "heard.py", "consent.py", "phrases.py", "selftest.py", "repair.py", "live.py", "main.py", "stand.py")), "правила согласия открыты починке")
    return bad
if __name__ == "__main__":
    import sys; n = sum(len([x for l in t.splitlines() for x in l.split("|") if x]) for t in (YES, NO, EDIT, WHAT)); bad = run(); print("\n".join(bad) if bad else f"всё в порядке: фраз {n}"); sys.exit(bool(bad))
