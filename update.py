"""Обновления. Новая версия берётся из репозитория автора (release.json), и только когда человек сам нажал «Обновить» или попросил голосом.
То, чему помощник научился здесь, остаётся: опыт, личное и настройки обновление не трогает, а свои починки кода переносятся в новую версию.
Не перенеслось - код берётся новый, а поломка открывается заново, и помощник чинит её сам. Новая версия не завелась - сторож вернёт прежнюю."""
import difflib, io, json, os, re, shutil, subprocess, sys, time, urllib.request, zipfile
import repair, settings as S
P = repair.P; BASE = P("base")                              # какой программа была при установке: без этого не отличить свои починки от чужих правок
code = lambda d: sorted(f for f in os.listdir(d) if f.endswith((".py", ".bat", ".ps1", ".toml", ".txt", ".md")) and f in names(d))
def names(d):
    """Файлы программы по списку из release.json: личного среди них нет."""
    try: return set(json.load(open(os.path.join(d, "release.json"), encoding="utf-8"))["files"])
    except (OSError, ValueError, KeyError): return set()
def info(d=None):
    try: return json.load(open(os.path.join(d or S.HERE, "release.json"), encoding="utf-8"))
    except (OSError, ValueError): return {}
def newer(a, b):
    n = lambda v: [int(x) for x in re.findall(r"\d+", v or "0")]; return n(a) > n(b)
def keep_base():
    """Запомнить установленную версию. Один раз, сразу после установки."""
    if not names(S.HERE) or os.path.isdir(BASE) and info(BASE).get("version") == info().get("version"): return      # другая версия: новую распаковали поверх старой
    shutil.rmtree(BASE, ignore_errors=True); os.makedirs(BASE)
    for f in names(S.HERE) | {"release.json"}:
        if os.path.exists(P(f)) and os.sep not in f and "/" not in f: shutil.copy(P(f), BASE)
def look():
    """Номер новой версии или пусто. Своя, разработческая копия обновлений не ищет."""
    me = info(); repo = me.get("repo")
    if S.ME.get("dev") or not repo: return ""
    try: v = json.load(urllib.request.urlopen(f"https://raw.githubusercontent.com/{repo}/main/release.json", timeout=15)).get("version", "")
    except (OSError, ValueError): return ""
    return v if newer(v, me.get("version")) else ""
def download(to):
    shutil.rmtree(to, ignore_errors=True); os.makedirs(to); repo = info()["repo"]
    z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(f"https://codeload.github.com/{repo}/zip/refs/heads/main", timeout=120).read()))
    for n in z.namelist():
        rel = n.split("/", 1)[-1]
        if not rel or n.endswith("/") or ".." in rel or rel.startswith(("/", "\\")) or ":" in rel: continue
        q = os.path.join(to, *rel.split("/")); os.makedirs(os.path.dirname(q), exist_ok=True); open(q, "wb").write(z.read(n))
def merge(base, mine, new):
    """Соединить две правки одного файла. None - правки задели одно место."""
    B, M, N = base.splitlines(True), mine.splitlines(True), new.splitlines(True)
    def edits(a, b): return [(i, j, b[k:l]) for t, i, j, k, l in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if t != "equal"]
    X = sorted([(*e, 0) for e in edits(B, M)] + [(*e, 1) for e in edits(B, N)], key=lambda e: (e[0], e[1])); out = []; at = 0; last = None
    for i, j, text, who in X:
        if last and (i < last[1] or i == last[0] or i == last[1] and (i == j or last[0] == last[1])):
            if (i, j, text) == last[:3]: continue                       # обе стороны поправили одинаково
            if who != last[3]: return None
        out += B[at:i] + text; at = j; last = (i, j, text, who)
    return "".join(out + B[at:])
def plan(new, work):
    """Собрать в work новую версию вместе с починками, сделанными здесь. Возвращает файлы, где починки не перенеслись."""
    shutil.rmtree(work, ignore_errors=True); os.makedirs(work); lost = []
    for f in names(new):
        q = os.path.join(work, *f.split("/")); os.makedirs(os.path.dirname(q), exist_ok=True); src = os.path.join(new, *f.split("/")); shutil.copy(src, q)
        if not f.endswith(".py") or not os.path.exists(P(f)) or not os.path.exists(os.path.join(BASE, f)): continue
        b, m, n = repair.read(os.path.join(BASE, f)), repair.read(P(f)), repair.read(src)
        if m == b or m == n: continue
        t = merge(b, m, n)
        try: compile(t or "(", f, "exec"); repair.write(q, t)
        except SyntaxError: lost.append(f)
    shutil.copy(os.path.join(new, "release.json"), work); return lost
def cases(work):
    """Прежние проверки на новом коде: какие починки уцелели."""
    bad = []
    for f in sorted(os.listdir(P("cases"))) if os.path.isdir(P("cases")) else []:
        if f.endswith(".py") and any(repair.run_case(work, P("cases", f)).values()): bad.append(f)
    return bad
def reopen(bad, why):
    """Починка не пережила обновление: пусть помощник сделает её заново."""
    t = repair.read(repair.FIX)
    for f in bad:
        try: stamp = time.strftime("%d.%m %H:%M", time.strptime(f[:15], "%Y%m%d-%H%M%S"))
        except ValueError: continue
        t = t.replace(f"[готово {stamp}]", f"[попытка {repair.now()}: {why}]")
    repair.write(repair.FIX, t)
def apply(new):
    """Поставить версию из папки new. Возвращает, что сказать человеку; бросает ошибку, если не вышло."""
    keep_base(); work = P("backup", "update"); lost = plan(new, work); bad = cases(work)
    why = repair.selftest(work)
    if why:                                                                # чужие правки не подружились: берём новую версию как есть
        for f in names(new): shutil.copy(os.path.join(new, *f.split("/")), os.path.join(work, *f.split("/")))
        lost = ["всё"]; bad = cases(work); why = repair.selftest(work)
        if why: raise RuntimeError("новая версия не прошла проверку: " + why)
    old, now = info().get("version", "?"), info(new).get("version", "?"); keep = P("backup", "before-" + old); shutil.rmtree(keep, ignore_errors=True); os.makedirs(keep); files = sorted(names(new) | {"release.json"})
    if repair.read(os.path.join(work, "requirements.txt")) != repair.read(P("requirements.txt")) and os.path.exists(P("uv", "uv.exe")):
        r = subprocess.run([P("uv", "uv.exe"), "pip", "install", "--python", sys.executable.replace("pythonw", "python"), "-r", os.path.join(work, "requirements.txt")], capture_output=True, text=True, encoding="utf-8", timeout=900, creationflags=repair.FLAGS)
        if r.returncode: raise RuntimeError("библиотеки не поставились: " + r.stderr[-200:])
    had = [f for f in files if os.path.exists(P(*f.split("/")))]
    for f in had: q = os.path.join(keep, *f.split("/")); os.makedirs(os.path.dirname(q), exist_ok=True); shutil.copy(P(*f.split("/")), q)
    basekeep = P("backup", "base-" + old); shutil.rmtree(basekeep, ignore_errors=True); os.path.isdir(BASE) and shutil.copytree(BASE, basekeep)
    note = {"from": keep, "files": had, "trial": True, "stamp": repair.now(), "update": now, "base": basekeep}
    repair.write(repair.NEW, json.dumps({**note, "half": True}))           # выключится посреди замены - при запуске сторож вернёт прежнюю версию целиком
    try:
        for f in files: q = P(*f.split("/")); os.makedirs(os.path.dirname(q), exist_ok=True); shutil.copy(os.path.join(work, *f.split("/")), q)
    except OSError: repair.back("обновление не дописалось"); raise
    shutil.rmtree(BASE, ignore_errors=True); os.makedirs(BASE)
    for f in files:
        if "/" not in f: shutil.copy(os.path.join(new, f), BASE)
    for f in bad: os.makedirs(os.path.join(keep, "cases"), exist_ok=True); shutil.move(P("cases", f), os.path.join(keep, "cases", f))
    try:                                                                   # что стало общим умением, в своём опыте больше не нужно
        import lessons; d, k = lessons.load(), lessons.load(lessons.SKILLS); n = [[x for x in d[s] if not lessons.same(x, k[s])] for s in (lessons.RULES, lessons.WAYS)]
        if n != [d[lessons.RULES], d[lessons.WAYS]]: d[lessons.RULES], d[lessons.WAYS] = n; lessons.save(d)
    except Exception as e: print("опыт после обновления:", e, flush=True)
    if bad: reopen(bad, "код заменило обновление, сделай заново")
    repair.write(repair.NEW, json.dumps(note))
    print(time.strftime("%H:%M:%S"), f"обновление: {old} -> {now}, не перенеслось: {', '.join(lost) or 'ничего'}, починок заново: {len(bad)}", flush=True)
    return f"Обновился до версии {now}." + (" Часть своих починок сделаю заново." if bad else "")
def go():
    new = P("backup", "download"); download(new)
    if not newer(info(new).get("version"), info().get("version")): return ""
    return apply(new)
if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--base" in sys.argv: keep_base()
    elif "--from" in sys.argv: print(apply(os.path.abspath(sys.argv[sys.argv.index("--from") + 1])))
    else: print(go() or "Новее ничего нет")
