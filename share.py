"""Помощь автору. Одно согласие при установке (share в me.json), дальше само, во сне. Без согласия не уходит ничего. Выключить голосом: «не делись с автором».
Уходят только слова: что было не так и что помогло, и номер версии программы. Код, переписка, имена, звук и снимки не уходят. Есть сомнение, личное ли это, - не уходит.
Карточки видит только автор: приёмник (папка receiver) работает лишь с закрытым репозиторием. Адреса нет - копится здесь, не больше KEEP штук, и молчит. Самопочинка этот файл менять не может."""
import hashlib, json, os, re, sys, threading, urllib.request, uuid
import lessons, release, repair, settings as S, update
SENT, OUT = repair.P("backup", "shared.json"), repair.P("backup", "outbox.json")
KEEP, PACK = 60, 20
where = lambda: update.info().get("share_to") or ""        # адрес приёмника автора, задаётся при выпуске; пусто - отправлять некуда
def on(): return S.ME.get("share") is True and not S.ME.get("dev")
mark = lambda x: hashlib.sha256((x["text"] + x["helped"]).encode()).hexdigest()[:16]
def _load(f):
    try: d = json.loads(repair.read(f) or "[]"); return d if isinstance(d, list) else []
    except ValueError: return []
def _save(f, d): os.makedirs(os.path.dirname(f), exist_ok=True); repair.atomic(f, json.dumps(d, ensure_ascii=False))
# слова с большой буквы и латиницей, которые точно не имена: программы и части интерфейса
KNOWN = set("хозяин хозяина хозяину хозяином клод claude code windows spotify telegram instagram youtube google chrome edge firefox opera brave discord twitch notion gmail twitter capcut photoshop excel word powerpoint blender steam whatsapp viber netflix github figma microsoft enter esc tab ctrl alt shift space backspace home end pageup pagedown delete ok html url gif emoji powershell mcp json python cpu ram usb pdf mp3 mp4 png jpg click dblclick point hover type key scroll window volume screen screenshot wait do open app site search liked send play pause next draft done true false id what say here clear times telegram_send telegram_open instagram_send open_app open_url click_at find_files move_file remember weather bug create min max restore close focus move".split())
PRIVATE = re.compile(r"\b(?:мам|пап(?!к)|брат(?!ь)|сестр|жен[аеуы]|муж|сын|доч|дочк|друг(?!о|и[емх]|ую|ая)|подруг|начальник|шеф|босс|коллег|врач|доктор|болезн|болит|диагноз|лекарств|деньг|зарплат|долг(?!о)|кредит|карт[аыу] \w*банк|банк|адрес\w* (?:дома|проживания)|живёт|живет|паспорт|телефон|номер\w* |пароль|парол|чоловік|дружин|подруж|лікар|гроші|мати|батьк)\w*", re.I)
_own = []
NAMES = set("оля оле олі олю олей оли ольга олег олегу настя насте насті дима димой діма петренко марічка джон джону ігор ігорю игорь клавдии иван ивану петров".split())      # имена из примеров в самой программе
PLAIN = """ушла ушёл ушли ушло просил просила попросил сказал сказала говорил ищет искал листает листал листать прокрутил открывает открывал закрывает закрыл включает включил выключил выключает нажимает нажал набирает набрал пишет написал слышит услышал понял понимает путает перепутал забыл забывает сделал делает работает работал сломался сломалось перестал появился появляется исчез пропал пропадает остался
очень слишком долго дольше медленно быстро быстрее часто редко опять снова всегда никогда иногда дважды трижды несколько раз сразу потом затем вместо кроме вверх вниз ниже выше влево вправо слева справа большой маленький громче тише громко тихо пусто лишний лишнее лишняя нужный нужное нужная другой другая другое чужой чужая чужое неправильно неверно правильно верно плохо хорошо лучше хуже ничего ничто нигде кнопка кнопку страница страницу вкладка вкладку окно окна карточка карточке карточку чат чате чата чатов список списка списке надпись надписи музыка музыку громкость экран экране секунд секунды минуту минут"""
def vocabulary():
    """Слова самой программы: из кода, справки и надписей. Слово, которого там нет, может оказаться чем угодно - именем, болезнью, чужой новостью."""
    if not _own:
        w = set(PLAIN.split())
        for f in sorted(os.listdir(S.HERE)):
            if f.endswith(".py") and f not in ("proofs.py", "phrases.py") or f in ("README.uk.md", "INSTALL.uk.md", "skills.md", "labels.txt"): w |= set(re.findall(r"[^\W\d_]+", repair.read(repair.P(f)).lower()))
        _own.append({x[:5] for x in w - NAMES})
    return _own[0]
def doubt(t):
    """Может ли это быть личным. Почта, ссылки, пути, номера, имена и чужие слова в кавычках - да; незнакомое слово с большой буквы или латиницей - тоже да."""
    if release.personal(t) or PRIVATE.search(t) or re.search(r"@|https?:|www\.|[A-Za-z]:\\|\\\\|/\w+/|\d{3,}|\d+[.:/-]\d+", t): return True
    if t.count("«") != t.count("»") or t.count("“") != t.count("”") or t.count('"') % 2: return True      # цитата оборвана: где кончаются чужие слова, не видно
    if re.search(r"\b(?:я|меня|мене|мне|мені|мой|моя|моё|мое|мои|моей|мій|моє|мої)\b", t, re.I) or any(w[:5] not in vocabulary() for w in re.findall(r"[^\W\d_]+", t.lower())): return True
    low = {w.lower()[:5] for w in release.mine() if len(w) > 3}
    for m in re.finditer(r"[^\W\d_][\w'’-]*", t):
        w = m[0]; start = not t[:m.start()].strip() or re.search(r"[.!?:\n]\s*\W*$", t[:m.start()])      # с большой буквы в начале предложения - ещё не имя
        if w.lower() in KNOWN: continue
        if len(w) > 3 and w.lower()[:5] in low or re.search("[A-Za-z]", w) or w[0].isupper() and not start: return True
    return False
def bare(t): return " ".join(re.sub(r"«[^»]*»|“[^”]*”|\"[^\"]*\"|'[^']*'|„[^“”]*[“”]", "«…»", re.sub(r"\[[^\]]*\]", " ", t)).split())      # сказанное и написанное человеком - в кавычках: само содержание не уходит
def items():
    """Новое, что можно отдать: {"kind": правило | путь | починка, "text", "helped"}."""
    d = lessons.load(); out = [{"kind": k, "text": x.replace("(Хозяин) ", ""), "helped": ""} for k, L in (("правило", d[lessons.RULES]), ("путь", d[lessons.WAYS])) for x in L]; did = {}
    for l in repair.read(repair.DONE).splitlines():
        if m := re.match(r"- (\d\d\.\d\d \d\d:\d\d) (?!последнюю починку отменил)(.+)", l): did.setdefault(m[1], []).append(m[2])
    for l in repair.read(repair.FIX).splitlines():          # починено здесь: на что жаловались и что изменилось
        m = re.match(r"- [\d.]+ [\d:]+ (?:\((?:Хозяин|сам)\) )?(.+?) \[готово (\d\d\.\d\d \d\d:\d\d)\]", l)
        if m and "Сбой в коде" not in l and "Программа упала" not in l and "[повтор" not in l: out.append({"kind": "починка", "text": m[1], "helped": "; ".join(did.get(m[2], []))})
        elif "[нужен Claude в чате" in l and (m := re.match(r"- [\d.]+ [\d:]+ (?:\((?:Хозяин|сам)\) )?(.+?) \[", l)): out.append({"kind": "починка", "text": m[1], "helped": ""})      # сама исправить не может: пусть узнает автор
    old = set(_load(SENT)); seen = set(); new = []
    for x in out:
        x = {"kind": x["kind"], "text": bare(x["text"])[:400], "helped": bare(x["helped"])[:300]}; h = mark(x)
        if h in old or h in seen or len(x["text"]) < 12 or doubt(x["text"]): continue
        if doubt(x["helped"]): x["helped"] = ""
        seen.add(mark(x)); mark(x) in old or new.append(x)
    return new
def send(L, url):
    """Отправить автору. Бросает ошибку, если не дошло: тогда уйдёт в следующий раз."""
    if not on(): raise RuntimeError("согласия нет")
    if not re.match(r"https://|http://127\.0\.0\.1:", url): raise RuntimeError("адрес автора не годится")      # второе - поддельный приёмник в проверке
    body = json.dumps({"version": update.info().get("version", "?"), "items": L}, ensure_ascii=False).encode()
    if not on(): raise RuntimeError("согласие отозвано")
    with urllib.request.urlopen(urllib.request.Request(url, body, {"Content-Type": "application/json; charset=utf-8"}), timeout=60) as r: got = json.loads(r.read() or "{}")
    if not got.get("ok"): raise RuntimeError("приёмник не принял")
_mu = threading.Lock()
def nightly():
    """Во сне. Ничего не говорит и не показывает; что вышло - только в журнале."""
    if not on():
        if os.path.exists(OUT): os.remove(OUT)                 # передумал: и накопленное не нужно
        return
    with _mu:
        try:
            sent = set(_load(SENT)); box = [x for x in _load(OUT) if mark(x) not in sent]; have = {mark(x) for x in box}
            box = (box + [x for x in items() if mark(x) not in have])[:KEEP]
            for x in box:
                if not re.fullmatch("[0-9a-f]{32}", str(x.get("id"))): x["id"] = uuid.uuid4().hex
            if not on(): return
            _save(OUT, box); url = where()
            while box and url and on():
                send(box[:PACK], url); _save(SENT, sorted(set(_load(SENT)) | {mark(x) for x in box[:PACK]})[-2000:]); print(f"помощь автору: отправил {len(box[:PACK])}", flush=True); box = box[PACK:]; on() and _save(OUT, box)
        except Exception as e: print("помощь автору: не вышло, попробую в другой раз,", type(e).__name__, str(e)[:120], flush=True)
if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); print("\n".join(f"[{x['kind']}] {x['text']}" + (f"\n    помогло: {x['helped']}" if x["helped"] else "") for x in items()) or "Отдавать нечего")
