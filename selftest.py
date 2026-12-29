"""Проверка без микрофона, экрана и Claude. Её запускает repair.py перед тем, как поставить починку."""
import ast, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
bad = []
def need(ok, what):
    if not ok: bad.append(what)
import subprocess, tempfile; heap_ = tempfile.TemporaryFile("w+", encoding="utf-8")      # вывод - в файл: канал, который никто не читает, переполнился бы и остановил проверку. proofs.py идёт рядом, в своём процессе: вдвое быстрее
proofs_ = subprocess.Popen([sys.executable.replace("pythonw", "python"), "-X", "utf8", os.path.join(os.path.dirname(os.path.abspath(__file__)), "proofs.py")], stdout=heap_, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
for f in os.listdir(os.path.dirname(os.path.abspath(__file__))):
    if f.endswith(".py"): ast.parse(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f), encoding="utf-8").read())
import settings as S; MINE = S.LANGS; S.LANGS = S.ALL              # проверяем все девять языков, список Хозяина - отдельно ниже
import commands, autostart, guard, ears, hands, match, pc, routes, brain
n = commands.norm
for t in ("Клод, привет", "Привет, Клод", "Claude привет", "Эй, Клод", "Клод", "Клод, ты тут?", "Просыпайся, Клод", "Hey Claude", "Добрый вечер, Клод", "лод привет", "привет код", "код привод", "clock привет", "lot привет", "кай привет"): need(ears.awake(n(t)) is not None, "не просыпается: " + t)
for t in ("Привет, как дела", "код не работает", "я вчера говорил с Клодом про работу", "передай привет Клавдии", "какой год", "привет", "кот пришёл", "открой холодильник", "всем привет", "вот приведи", "код проекта", "кто привез"): need(ears.awake(n(t)) is None, "просыпается зря: " + t)
for t, r in (("я ему говорю а потом резко привет Клод", ""), ("ну и короче привет Клод открой спотифай", "открой спотифай"), ("передай маме привет Клод", None), ("мы вчера писали код и всё", None)): need(ears.called(n(t)) == r, "позвал посреди фразы: " + t)
need(ears.awake(n("Клод, привет, сверни хром")) == "сверни хром", "команда вместе с приветствием")
for t in ("отбой", "Клод, отбой", "на сегодня хватит", "закрывайся", "конец работы"): need(ears.bye(n(t)), "не засыпает: " + t)
for t, r in (("да", True), ("да отправляй", True), ("нет", False), ("не надо", False), ("отмена", False)): need(ears.verdict(t) is r, "ответ: " + t)
need(ears.verdict("да но со смайликом")[1] is False and ears.verdict("хватит переспрашивать")[1] is False, "ответ с замечанием")
W = [(1, "xqc - Twitch - Google Chrome", "chrome.exe"), (2, "Spotify Premium", "spotify.exe"), (3, "Telegram", "telegram.exe")]
class Fake:
    def __init__(s): s.log = []
    def windows(s): return W
    def is_browser(s): return True
    def find_app(s, n): return None
    def __getattr__(s, n): return lambda *a: s.log.append((n, *a))
def run(t):
    p = Fake(); f = commands.match(n(t), p)
    if f: f()
    return p.log if f else None
for t, r in (("листай ниже", "wheel"), ("ещё ниже", "wheel"), ("листай выше", "wheel"), ("сверни спотифай", "win"), ("закрой вкладку", "combo"), ("назад", "combo"), ("громкость тридцать", "volume_set")):
    g = run(t); need(g and g[0][0] == r, "быстрая команда: " + t)
need(run("листай ниже")[0][1] > 0 > run("листай выше")[0][1], "направление прокрутки")
import numpy as np, feed
im = np.zeros((900, 1500, 4), np.uint8); im[:, [450, 1050]] = (54, 51, 47, 0)
for y_ in (90, 300, 700): im[y_, 450:1051] = (54, 51, 47, 0)
im[400, 520:1030] = (54, 51, 47, 0)                       # рамка цитаты - не граница поста
need(feed.lines(im) == (450, 1050, [90, 300, 700]), "границы постов")
im[300:700, 451:1050] = (8, 8, 8, 0)                      # выбранный пост: другой фон и белая рамка, как в новом оформлении X
for y_ in (300, 301, 699, 700): im[y_, 450:1051] = (255, 255, 255, 0)
im[300:701, [450, 451, 1049, 1050]] = (255, 255, 255, 0)
got_ = feed.lines(im); need(got_ and abs(got_[0] - 450) <= 1 and [round(v_ / 10) for v_ in got_[2]] == [9, 30, 70], f"границы выбранного поста {got_}")
class Tabs(Fake):
    top = 1
    def windows(s): return [(1, "Stories • Instagram - Google Chrome", "chrome.exe"), (4, "(3) Home / X - Google Chrome", "chrome.exe"), (2, "Spotify Premium", "spotify.exe")]
    def active(s): return s.top, "chrome.exe"
    def title(s): return s.top, s.windows()[0][1]
def tab(t, x=False):
    p = Tabs(); p.title = lambda: (1, "(3) Home / X - Google Chrome") if x else (1, "Stories • Instagram"); f = commands.match(n(t), p)
    if f: f()
    return p.log if f else None
for t in ("закрой истории", "закрой эту историю", "закрой сторис", "закрой фото"): need(tab(t) == [("press", "esc")], "на странице закрывает Esc: " + t)
need(tab("закрой инстаграм") == [("combo", "ctrl", "w")] and tab("закрой твиттер") is None and tab("закрой home") is None, "сайт - это вкладка, а не весь браузер")
need(run("сверни стрим") is None and run("сверни браузер")[0][0] == "win", "сверни сайт - не весь браузер")
need(tab("закрой браузер") == [("win", "close", "браузер")] and tab("закрой спотифай") == [("win", "close", "спотифай")], "закрыть программу")
for t, k in (("следующий пост", 1), ("листай на следующий пост", 1), ("list на следующий пост", 1), ("истой на следующий пост", 1), ("еще ниже на один пост", 1), ("предыдущий пост", -1), ("листай три поста", 3)): need(tab(t, True) == [("post", k)] and tab(t) is None, "лента: " + t)
need(tab("следующая его история")[-1] == ("press", "right"), "следующая история")
need(tab("напиши следующий пост") is None and tab("напиши пост") is None and tab("что в этом посте говорится") is None, "пост - не прокрутка")
for t in ("напиши Олегу привет", "удали файл отчёт", "сверни фотошоп", "отправь сообщение"): need(run(t) is None, "должен решать Claude: " + t)
for t, u, r in (("(2) Home / X - Google Chrome", "https://x.com/home", 1), ("Your Repositories - GitHub - Memory usage - 120 MB", "https://github.com/", 1), ("Моя доска – Figma", "https://www.figma.com/files", 1), ("План | Notion", "https://www.notion.so/", 1), ("Report - Google Docs", "https://docs.google.com/", 1), ("Report - Google Docs", "https://google.com/", 0),
                ("погода - Google Search", "https://www.google.com/", 1), ("Inbox (4) - me@gmail.com - Gmail", "https://mail.google.com/", 1), ("How to use GitHub - Medium", "https://github.com/", 0), ("MAX / Xiaomi Store", "https://x.com/", 0), ("Amazon.es: compra online", "https://www.amazon.es/", 1), ("LinkedIn", "https://linkedin.com/feed", 1)):
    need(routes.same_site(t, u) == bool(r), f"вкладка сайта: {t} {u}")
need(match.window("стрим", W)[0] == 1 and match.window("телеграм", W)[0] == 3 and match.window("фотошоп", W) is None, "поиск окна")
for t, q in (("а какая сегодня погода", "сегодня"), ("какая погода завтра", "завтра"), ("погода в субботу", "суббота"), ("завтра будет дождь", "завтра"), ("прогноз на неделю", "неделю")): need(commands.ask_weather(n(t), None) == q, "погода: " + t)
for t, q in (("а завтра?", "завтра"), ("а в субботу", "суббота"), ("а послезавтра?", "послезавтра")): need(commands.ask_weather(n(t), "погода") == q and commands.ask_weather(n(t), None) is None, "продолжение о погоде: " + t)
for t in ("погода в киеве", "напиши олегу что завтра погода", "включи завтра", "что там"): need(commands.ask_weather(n(t), "погода") is None, "не погода: " + t)
need(run("окей следующий трек"), "окей следующий трек")
m_ = brain.Brain(Fake(), None, lambda *a: False, lambda *a: None); m_.saw("открой твиттер", ""); m_.rest(); need(any("твиттер" in x for _, x in m_.recent), "память после сна")
for x in ("look", "screen", "settled", "tool", "start"): need(hasattr(hands.Hands, x), "hands." + x)
for x in ("windows", "win", "wheel", "combo", "rect", "volume_set", "front", "browser", "find", "move"): need(hasattr(pc.PC, x), "pc." + x)
# согласие: без «да» ничего не отправляется и не удаляется
class H:
    items = {1: {"name": "Отправить", "kind": "кнопка", "meta": "", "xy": (1, 1)}, 2: {"name": "Удалить", "kind": "кнопка", "meta": "", "xy": (1, 1)}}; did = 0; stat = title = ""
    def tool(s, *a, **k): s.did += 1; return "", []
    def screen(s): return ""
for i in (1, 2):
    for r in (False, None, ("хватит переспрашивать", False)):
        h = H(); b = brain.Brain(Fake(), h, lambda *a: r, lambda *a: None, lambda *a: None)
        try: b.step({"action": "click", "id": i})
        except RuntimeError: pass
        need(h.did == 0 and not any(x[0] in ("click", "press", "write") for x in b.pc.log), "нажал без согласия")
class Chat(Fake):
    def active(s): return 1, "chrome.exe"
    def grab(s): return "привет"
h = H(); h.items = {3: {"name": "Message...", "kind": "поле", "meta": "", "xy": (5, 5)}}; q_ = []; b = brain.Brain(Chat(), h, lambda *a: (q_.append(a), False)[1], lambda *a: None)
b.step({"action": "type", "id": 3, "text": "привет"}); was = h.did; b.pc.log.clear()
try: b.step({"action": "key", "text": "enter"})
except RuntimeError: pass
need(h.did == was and not any(x[0] in ("click", "press", "write", "typed", "combo") for x in b.pc.log) and q_, "отправил сообщение без согласия")
h = H(); q_.clear(); b = brain.Brain(Chat(), h, lambda *a: (q_.append(a), False)[1], lambda *a: None)
for c_ in ("Remove-Item D:\\x", "Get-Date; calc", "Stop-Process -Name x"):
    try: b.act("powershell", {"command": c_, "why": "проверка"})
    except RuntimeError: pass
need(h.did == 0 and len(q_) == 3, "команда Windows без согласия")
import tongues, live
for t, l, r in (("Відкрий спотіфай", "uk", "открой спотифай"), ("Наступний трек", "uk", "следующий трек"), ("Siguiente canción", "es", "следующий трек"), ("Hallo Claude", "de", "клод привет"), ("Открой ютуб", None, ""), ("Open YouTube", None, ""), ("Так, следующий трек", None, "")):
    need(tongues.language(t) == l and (not l or tongues.russian(n(t), l) == r), "язык: " + t)
for t, l, r in (("так, надсилай", "uk", True), ("ні", "uk", False), ("не надсилай", "uk", False), ("sí, envíalo", "es", True), ("nein", "de", False)): need(ears.verdict(tongues.russian(n(t), l)) is r, "ответ на другом языке: " + t)
for t, l, r in (("Para la música", "es", "выключи музыку"), ("Ouvre Spotify", "fr", "открой спотифай"), ("Mach leiser", "de", "сделай тише"), ("Vai a dormire", "it", "спать"), ("Zamknij to okno", "pl", "закрой окно"), ("Aumenta o volume", "pt", "сделай громче"), ("Olá Claude", "pt", "клод привет"), ("Зробити хіше", "uk", "сделай тише")):
    need(tongues.language(t) == l and tongues.russian(n(t), l) == r, "команда на другом языке: " + t)
need(tongues.language("What can you do") is None and tongues.said("en", "turn it down") == "сделай тише", "английский")
S.LANGS = ("uk", "ru", "en")                             # у Хозяина три языка: остальные не рассматриваем
for t, l in (("Para la música", None), ("Mach leiser", None), ("Vai a dormire", None), ("Відкрий пошту", "uk"), ("Open YouTube", None)): need(tongues.language(t) == l, f"чужой язык при списке uk, ru, en: {t} - {tongues.language(t)}")
for a_, b_, l in (("поставь сэрдэчко", "Постав сердечко.", "uk"), ("почини ютуб", "Відчини YouTube.", "uk"), ("прызупыны музыку", "Призупини музику.", "uk"), ("закрой вкладку", "Закрой вкладку.", "ru"), ("поставь на паузу", "Поставь на паузу.", "ru"), ("open youtube", "Open YouTube.", None), ("погода завтра", "Погода завтра.", None)): need(tongues.which(a_, b_, None, "ru") == l, f"язык фразы «{b_}»: {tongues.which(a_, b_, None, 'ru')}")
need(tongues.which("погода у кыйеви", "Погода у Києві.", "uk", "uk") == "uk" and tongues.which("открой почту", "Открой почту.", "uk", "uk") == "ru", "язык посреди украинского разговора")
S.LANGS = ("ru", "en"); need(not tongues.more() and tongues.language("Відкрий пошту") is None, "украинский, когда его нет в списке"); S.LANGS = S.ALL
for a_, b_ in (("Відчини спити валь", "Відчини Spotify"), ("Відчини спотивай.", "Відчини Spotify."), ("открой инстрам", "открой Instagram"), ("Напиши Олі в інстіграм", "Напиши Олі в Instagram"), ("испытывай новую игру", "испытывай новую игру"), ("открой спортзал", "открой спортзал"), ("поставь инструмент", "поставь инструмент"), ("відкрий інструкцію", "відкрий інструкцію"), ("Open Spotify", "Open Spotify")): need(commands.app_names(a_) == b_, f"название программы: {a_} -> {commands.app_names(a_)}")
need(all(tongues.tr(v_, "uk") != v_ for v_ in tongues.DEAF.values()) and tongues.tr(tongues.Said("Готово"), "uk") == "Готово", "сообщения о второй модели и слова Хозяина")
import answer, heard, stand, tempfile, time as T_
def heard_as(first, second, lang="ru"):
    """Какой текст выберут уши, если модели расслышали так."""
    e = stand._ears(stand.PC(), []); e.lang = lang; e.state = "слушаю"; e.asr.text = e.asr2.text = first
    def third(a): return second
    third.model = True; e.second_ear = third; return e.write(np.zeros(16000, np.float32)), e.lang
S.LANGS = ("uk", "ru", "en")
for f_, s_, w_, l_ in (("поставь сэрдэчко", "Постав сердечко.", "Постав сердечко.", "uk"), ("открой почту и напиши оле", "Открой почту и напиши Оле.", "открой почту и напиши оле", "ru"), ("turn the music off please", "Turn the music off, please.", "turn the music off please", "en")): r_ = heard_as(f_, s_); need(r_ == (w_, l_), f"какую запись взял: {r_}")
S.LANGS = S.ALL
was_, heard.DIR = (heard.DIR, S.ME.get("keep_phrases")), tempfile.mkdtemp()      # последние фразы: по умолчанию выключено, хранится 50
try:
    S.ME.pop("keep_phrases", None); heard.keep(np.zeros(160, np.float32), "раз"); T_.sleep(0.05); need(not os.listdir(heard.DIR), "фразы сохраняются без спроса")
    S.ME["keep_phrases"] = True; open(os.path.join(heard.DIR, "моё.txt"), "w").close()
    for i in range(53):
        heard._save(np.zeros(160, np.float32), f"фраза {i}"); T_.sleep(0.002)
    f_ = sorted(os.listdir(heard.DIR)); need(sum(x.endswith(".wav") for x in f_) == 50 and len(f_) == 101 and "фраза 52" in open(os.path.join(heard.DIR, f_[-3]), encoding="utf-8").read(), f"последние 50 фраз: {len(f_)}")
finally:
    for x in os.listdir(heard.DIR): os.remove(os.path.join(heard.DIR, x))
    os.rmdir(heard.DIR); heard.DIR = was_[0]; S.ME.pop("keep_phrases", None)      # дальше в этой проверке ничего не сохраняем
import stress
for w_, k_ in (("знайду", 2), ("прошу", 2), ("дякую", 1), ("Твіттер", 1)): need(stress.syllable(w_) == k_, "ударение: " + w_)
need("".join(stress.fix(lambda t: [list("jɑ znˈajdu, pɾˈoʃu.")], "я знайду, прошу.")[0]) == "jɑ znajdˈu, pɾoʃˈu.", "ударения во фразе")
need((not len(stress.table("de")[0]) or stress.syllable("jedoch", "de") == 2) and stress.syllable("перед", "ru") == 1 and "«" not in tongues.readable("Натисни «Так» у вікні", "uk"), "ударения немецкие и русские, кавычки")
need(tongues.rus("Почему у тебя") and not tongues.rus("Чому в тебе акцент") and tongues.ukr("Кажу, засни"), "русский и украинский путаются")
import phrases; bad += phrases.run()                       # таблица согласия и цепочки отправки: после каждой починки
import runpy; box = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cases")      # проверки, которые помощник сам написал к своим починкам
for f in sorted(os.listdir(box)) if os.path.isdir(box) else []:
    if f.endswith(".py"):
        def one_():
            for k_, v_ in runpy.run_path(os.path.join(box, f)).items():
                if k_.startswith("case_") and callable(v_): v_()
        try:
            S.LANGS = MINE
            try: one_()
            except Exception: S.LANGS = S.ALL; one_()          # проверка написана, когда языков было больше
        except Exception as e_: bad.append(f"старая проверка cases/{f} не проходит: {type(e_).__name__} {e_}"[:300])
try: proofs_.wait(timeout=90)
except subprocess.TimeoutExpired: proofs_.kill(); proofs_.wait()
heap_.seek(0); said_ = heap_.read().strip().splitlines()
if proofs_.returncode: bad += [l for l in said_ if not re.match(r"    |знакомство:|надписи: нет|погода:|Claude:|починка|помощь автору|ответ:|назначенное:|\d\d:\d\d:", l)][-20:] or ["proofs.py не отработал"]
print("\n".join(bad) if bad else "всё в порядке"); sys.exit(1 if bad else 0)
