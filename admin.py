"""Окна, запущенные от администратора. Windows не пускает к ним обычные программы, поэтому для них есть отдельный маленький помощник (папка admin):
он с правами администратора, но умеет только нажать, напечатать, закрыть окно и запустить программу из своего списка: какую можно, решает он сам (Fit в helper.cs), а не этот файл. Сама программа и Claude остаются с обычными правами.
Согласие одно: человек отвечает при установке, дальше его не спрашивают ни про программы, ни про окна. Сказал «нет» - помощник не используется, даже если установлен. Windows спросит разрешение один раз. Дальше запускается сам, когда нужен, и через 15 минут без дела выключается.
Не отвечает (папку программы перенесли, сборка сломалась) - ready() сама ставит его заново и ведёт дело дальше. Самопочинка этот файл менять не может."""
import base64, ctypes, difflib, os, re, subprocess, threading, time, unicodedata
import settings as S
PIPE, TASK = r"\\.\pipe\otzovis-admin", "OtzovisAdmin"
WANT, VER = "2", [""]                                          # какая версия помощника нужна для запуска программ (VERSION в helper.cs) и какая ответила
NEVER = float("-inf")
DEAD, NO, MISSED = [NEVER], [NEVER], [NEVER]                   # когда помощник не ответил; до какого времени не спрашивать снова; когда просьба Хозяина упёрлась в доступ
ALIEN = [False]                                             # помощник жив, но поставлен для другой папки
HOST = [None]                                               # кто говорит с человеком: direct.Direct
GATE = threading.Lock()
def exe(): return os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Otzovis", "OtzovisAdmin.exe")
def installed(): return os.name == "nt" and os.path.exists(exe())
def ask(line):
    """Одна просьба помощнику. Ответ «ok ...» или ошибка."""
    end = time.time() + 1.5
    while True:
        try:
            import _winapi as w
            f = w.CreateFile(PIPE, 0xC0000000, 0, 0, 3, 0, 0)     # читать и писать, только существующий
            try:
                w.WriteFile(f, (line + "\n").encode("ascii")); r = b""
                while not r.endswith(b"\n"): r += w.ReadFile(f, 4096)[0]
            finally: w.CloseHandle(f)
            break
        except OSError as e:                                     # занят предыдущей просьбой: чуть подождать
            if getattr(e, "winerror", 0) != 231 or time.time() > end: raise
            time.sleep(0.02)
    r = r.decode("utf-8", "replace").strip()
    if not r.startswith("ok"):
        why = r[3:]
        raise RuntimeError("командные строки, реестр и системные консоли с правами администратора помощник не трогает, это делает сам Хозяин" if why == "forbidden" else f"в окне администратора не получилось: {why or 'нет ответа'}")
    return r
def alive():
    if os.name != "nt": return False
    try: VER[0] = ask("ping")[3:]; return True
    except RuntimeError as e: ALIEN[0] = "stranger" in str(e); return False
    except OSError: return False
def wake(force=False):
    """Помощник готов? Включён, но спит - разбудить. Человек отказался - не готов, даже если установлен; force - он сам просит включить."""
    ALIEN[0] = False
    if S.ME.get("admin") is False and not force: return False
    if alive(): return True
    if not installed() or time.monotonic() - DEAD[0] < 30: return False      # только что не ответил: не ждать его перед каждым нажатием
    subprocess.run(["schtasks", "/run", "/tn", TASK], capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    end = time.time() + 5
    while time.time() < end:
        if alive(): return True
        if ALIEN[0]: break
        time.sleep(0.1)
    DEAD[0] = time.monotonic(); print("    помощник для окон администратора", "поставлен для другой папки" if ALIEN[0] else "не ответил", flush=True); return False
def ready(asked=False, new=False):
    """Помощник готов действовать? Установлен, но не отвечает - поставить заново: согласие уже было. Не установлен - ставить, если человек уже согласился, иначе сначала спросить голосом. asked - человек сам просит включить. new - нужна нынешняя версия: старую переставить.
    Ждёт человека, поэтому из потока, который подаёт звук, не вызывать: для него later()."""
    with GATE:
        if wake() and (not new or VER[0] == WANT): return True
        if not asked and (S.ME.get("admin") is False or time.monotonic() < NO[0]) or not HOST[0]: MISSED[0] = time.monotonic(); return False
        if S.ME.get("admin") or installed() and S.ME.get("admin") is not False:
            DEAD[0] = NEVER
            if not ALIEN[0] and wake() and (not new or VER[0] == WANT): return True         # компьютер был занят, помощник просто не успел проснуться
        else:
            r = HOST[0].question()
            if r is not True: NO[0] = float("inf") if r is False else time.monotonic() + 600; MISSED[0] = time.monotonic(); return False      # «ні» - до перезапуска больше не предлагать, молчание - десять минут
        HOST[0].press(); ok = setup()
        if ok: HOST[0].saving("admin", True)
        else: NO[0] = time.monotonic() + 600; MISSED[0] = time.monotonic()
        return ok
def later(f):
    """То же, не задерживая уши: сделать f, когда помощник будет готов. False - доступ выключен человеком, ждать нечего."""
    if S.ME.get("admin") is False or time.monotonic() < NO[0] or not HOST[0]: return False
    def go():
        try: f() if ready() else HOST[0].tell("Ничего не сделал")
        except Exception as e: print("окно администратора:", str(e)[:200], flush=True); HOST[0].tell("Ничего не сделал")
    threading.Thread(target=go, daemon=True).start(); return True
def setup(off=False, wait=90):
    """Включить или выключить. Windows покажет своё окно с вопросом, «Да» в нём нажимает только человек: программы туда не пускают."""
    user = os.environ.get("USERDOMAIN", ".") + "\\" + os.environ.get("USERNAME", "")
    args = f'-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "{os.path.join(S.HERE, "admin", "install.ps1")}" -User "{user}"' + (" -Off" if off else "")
    ps = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    f = ctypes.windll.shell32.ShellExecuteW; f.restype = ctypes.c_void_p
    if (f(None, "runas", ps, args, None, 0) or 0) <= 32: return False      # нажали «Нет»
    end = time.time() + wait
    while time.time() < end:
        if off and not installed() or not off and alive() and VER[0] == WANT: DEAD[0] = NO[0] = NEVER; ALIEN[0] = False; print("доступ к окнам администратора:", "выключен" if off else "включён", flush=True); return True
        time.sleep(0.3)
    print("доступ к окнам администратора: не вышло", flush=True); return False
def click(x, y, n=1): ask(f"click {int(x)} {int(y)} {n}")
def move(x, y): ask(f"move {int(x)} {int(y)}")
def wheel(x, y, n): ask(f"wheel {int(x)} {int(y)} {int(n)}")
def keys(codes, times=1): ask("keys " + ",".join(f"{c}:{e}" for c, e in codes) + f" {times}")
def text(t): [ask("text " + base64.b64encode(t[i:i + 500].encode()).decode()) for i in range(0, len(t), 500)]
def win(what, h): ask(f"win {what} {int(h)}")

# ---------------------------------------------------------------- запуск программ, которым нужны права администратора
EARS = [None]                                               # поток, который подаёт звук: ждать ответа человека в нём нельзя
def bones(t, short=True):
    """Как слово звучит, без гласных: «хітмен про», «Хитмэн про» и «HitmanPro» - одно и то же. short=False - с гласными, для коротких названий."""
    t = "".join(c for c in unicodedata.normalize("NFD", str(t).lower().replace("й", "и").replace("ї", "и")) if not unicodedata.combining(c))
    for a, b in zip("абвгґдеёжзиіклмнопрстуфхцчшщъыьэюяє", "a b v h h d e e zh s i i k l m n o p r s t u f h ts ch sh sh  i  e u a e".split(" ")): t = t.replace(a, b)
    for a, b in (("ph", "f"), ("ck", "k"), ("x", "ks"), ("q", "k"), ("w", "v"), ("z", "s"), ("ch", "h"), ("c", "k"), ("kh", "h"), ("g", "h"), ("j", "")): t = t.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", re.sub(r"[^a-z0-9]|[aeiouy]" if short else r"[^a-z0-9]", "", t))
def named(said, names):
    """Названа ли в этих словах программа."""
    w = re.findall(r"\w+", str(said)); want = {b for n in names for x in [n, *(y for y in re.findall(r"[^\W\d_]{5,}", n))] if len(b := bones(x)) >= 3}
    tiny = [bones(n, False) for n in names if len(bones(n)) < 3 <= len(str(n))]
    if any(difflib.SequenceMatcher(None, bones(x, False), n).ratio() >= 0.75 for x in w for n in tiny): return True
    return any(difflib.SequenceMatcher(None, bones(" ".join(w[i:i + k])), b).ratio() > (0.99 if len(b) < 5 else 0.85) for i in range(len(w)) for k in range(1, 5) for b in want)
def target(what):
    """(программа, ждёт ли ярлык параметров). Не ярлык и не программа - пусто."""
    p = str(what); ext = os.path.splitext(p)[1].lower()
    if os.name != "nt" or ext not in (".lnk", ".exe") or not os.path.isfile(p): return "", False
    if ext == ".exe": return p, False
    try:
        import comtypes, comtypes.client; comtypes.CoInitialize(); s = comtypes.client.CreateObject("WScript.Shell", dynamic=True).CreateShortcut(p); t = os.path.expandvars(s.TargetPath or "")
        return (t, bool((s.Arguments or "").strip())) if t.lower().endswith(".exe") and os.path.isfile(t) else ("", False)
    except Exception as e: print("ярлык:", type(e).__name__, str(e)[:120], flush=True); return "", False
def needs(exe):
    """Просит ли программа права администратора: так написано в ней самой. Не просит - открывается как обычно."""
    k = ctypes.WinDLL("kernel32"); V = ctypes.c_void_p
    for f, a in (("LoadLibraryExW", [ctypes.c_wchar_p, V, ctypes.c_uint32]), ("FindResourceW", [V, V, V]), ("LoadResource", [V, V]), ("LockResource", [V])): getattr(k, f).argtypes, getattr(k, f).restype = a, V
    k.SizeofResource.argtypes, k.FreeLibrary.argtypes = [V, V], [V]; m = k.LoadLibraryExW(exe, None, 0x22)      # только данные: ничего из программы не выполняется
    if not m: return False
    try:
        r = k.FindResourceW(m, 1, 24); d = r and k.LockResource(k.LoadResource(m, r)); t = ctypes.string_at(d, k.SizeofResource(m, r)) if d else b""
        return bool(re.search(rb"level\s*=\s*[\"'](?:requireAdministrator|highestAvailable)", t.replace(b"\0", b"")))
    finally: k.FreeLibrary(m)
class Unnamed(RuntimeError): pass                           # Хозяин сам эту программу не называл
b64 = lambda p: base64.b64encode(p.encode()).decode()
def order(what, p):
    """Просьба помощнику про программу: (ответ, почему нет)."""
    try: return ask(f"{what} {b64(p)}")[3:], ""
    except RuntimeError as e: return "", str(e).rsplit(": ", 1)[-1]
def launch(what, plain, after=lambda exe: None):
    """Открыть программу, которой нужны права администратора, без окна Windows. False - это не такая программа, открывай как обычно.
    Согласие дано при установке, поэтому без вопроса, но только если Хозяин сам её сейчас назвал. plain - открыть обычным путём, с окном Windows."""
    p, extra = target(what)
    if not p or not needs(p) or not HOST[0]: return False
    host = HOST[0]; label = os.path.splitext(os.path.basename(str(what)))[0]; mine = host.asked((label, os.path.splitext(os.path.basename(p))[0]))
    def hands(key): host.tell(key, label); plain()             # помощник её не запустит: сказать об этом и открыть с окном Windows
    def go():
        if extra or not ready(new=True): return hands("{0} открывает только сама Windows: нажми «Да» в её окне")
        real, why = order("fit", p)
        if not real: print("    помощник не запускает:", why, p, flush=True); return hands("У {0} нет надёжной подписи издателя. Нажми «Да» в окне Windows, только если доверяешь этой программе" if why == "unsigned" else "{0} открывает только сама Windows: нажми «Да» в её окне")
        if not mine: raise Unnamed(f"{label} открывается с правами администратора, а это только по прямой просьбе Хозяина. Другими способами не пробуй. Скажи ему одной фразой: пусть назовёт программу сам, «открой {label}»")
        order("allow", p); pid, why = order("run", p)
        if not pid: raise RuntimeError(f"{label} не открылась: {why}")
        print("    открыл с правами администратора:", label, flush=True); after(os.path.basename(real).lower())
    if threading.get_ident() != EARS[0]: go(); return True
    def aside():
        try: go()
        except Unnamed: host.tell("Скажи так: «Открой {0}»", label)
        except Exception as e: print("открыть программу:", str(e)[:200], flush=True); host.tell("Ничего не сделал")
    threading.Thread(target=aside, daemon=True).start(); return True
