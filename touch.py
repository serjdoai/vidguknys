"""Последний шаг перед Windows: здесь и только здесь настоящие нажатия, печать, буфер обмена и проверка, что под мышью и курсором.
Клик, Enter и пробел проходят по одноразовому билету, который после сверки выдаёт consent.Keeper. Без билета действие заново судят правила согласия:
опасное не нажимается, каким бы кодом до него ни дошли. Самопочинка этот файл менять не может, а pc.py, который им пользуется, - может."""
import base64, ctypes, itertools, json, os, queue, subprocess, threading, time
import admin, settings as S
BROWSERS = ("chrome.exe", "msedge.exe", "firefox.exe", "opera.exe", "brave.exe")
VK = {"enter":0x0D,"tab":0x09,"esc":0x1B,"backspace":0x08,"space":0x20,"up":0x26,"down":0x28,"left":0x25,"right":0x27,"pageup":0x21,"pagedown":0x22,"home":0x24,"end":0x23,"f5":0x74,"f11":0x7A,"ctrl":0x11,"shift":0x10,"alt":0x12,"win":0x5B}
KNOB = {"mute":0xAD,"voldown":0xAE,"volup":0xAF,"next":0xB0,"prev":0xB1,"play":0xB3}      # громкость и плеер: ничего отправить не могут
FAR = ("up","down","left","right","pageup","pagedown","home","end","win")
_now = threading.local()                                         # билет виден только тому потоку, которому выдан
V = ctypes.c_void_p
def plain_key(k): return k.lower().replace(" ", "")
def elevated(h):
    """Окно с правами администратора, а у помощника их нет: такие окна Windows от него защищает и об этом не сообщает."""
    try:
        if ctypes.windll.shell32.IsUserAnAdmin(): return False
        u, k, a = ctypes.windll.user32, ctypes.windll.kernel32, ctypes.WinDLL("advapi32", use_last_error=True)
        pid = ctypes.c_ulong(); u.GetWindowThreadProcessId(V(h), ctypes.byref(pid)); p = k.OpenProcess(0x1000, False, pid.value) if pid.value else 0
        if not p: return False
        t, on, n = V(), ctypes.c_ulong(), ctypes.c_ulong()
        try:
            if not a.OpenProcessToken(V(p), 8, ctypes.byref(t)): return ctypes.get_last_error() == 5      # даже посмотреть не дают: права выше наших
            a.GetTokenInformation(t, 20, ctypes.byref(on), 4, ctypes.byref(n)); k.CloseHandle(t); return bool(on.value)
        finally: k.CloseHandle(V(p))
    except Exception: return False

class Touch:
    clear = staticmethod(lambda: None)                          # окошко помощника отходит в сторону перед его же кликом
    guard = None                                                # правила согласия: их ставит Keeper
    # --- билет
    def _top(self):
        try: return self.active()[0]
        except Exception: return None
    def allow(self, act, clicks=1): _now.pass_ = (act, clicks, time.monotonic() + 1.5, self._top())
    def _may(self, act):
        """(сколько раз можно нажать, по билету ли). Без билета - только то, о чём правила не спрашивают."""
        t = getattr(_now, "pass_", None); _now.pass_ = None      # билет сгорает на любом нажатии, даже не на своём
        if t and t[0] == act and time.monotonic() < t[2] and t[3] == self._top(): return t[1], True      # вперёд вылезло другое окно - билет не годится
        g = self.guard; last = act[1].split("+")[-1] if act[0] == "key" else ""
        if g is None:
            if act[0] == "click" or last in ("enter", "space"): raise RuntimeError("Не нажато: правила согласия не подключены")
            return 99, False
        if g.risk(act): raise RuntimeError("Не нажато: на это нужно согласие Хозяина, а его здесь не спрашивали")
        return 99, False
    def _after(self, act):
        if self.guard is not None: self.guard.pressed(act)
    # --- нажатия
    def tap(self, x, y, clicks=1):
        """Клик целиком за сотую секунды: подвинуть чужой мышью в промежутке почти невозможно."""
        act = ("click", int(x), int(y)); n, mine = self._may(act); self._click(int(x), int(y), min(clicks, n))
        if not mine: self._after(act)
    def strike(self, shortcut, times=1):
        """Клавиша или сочетание: «ctrl+a», «pagedown»."""
        k = plain_key(shortcut); act = ("key", k); n, mine = self._may(act); self._keys(k, min(times, n, 1 if k.split("+")[-1] in ("enter", "space") else 99))
        if not mine: self._after(act)
    def letters(self, text):
        """Печать по букве. Переводы строк сюда не попадают: в чате это была бы отправка."""
        text = self._line(text); self._type(text) if text else None
    def paste(self, text):
        """Мгновенная печать вставкой, буфер обмена потом возвращается. False - содержимое буфера не сохранить, печатай letters."""
        text = self._line(text)
        if not text: return True
        if not self._borrow(): return False
        try: self._clip(text); self._keys("ctrl+v", 1); time.sleep(0.12)
        finally: self._return_clip()
        return True
    def _line(self, text):
        _now.pass_ = None; text = "".join(c if c.isprintable() or c in "\u200d\ufe0f" else " " for c in str(text)).strip("\r\n")      # новый текст - старый билет не годится
        if text and self.guard is not None: self.guard.noticed(text)
        return text
    def knob(self, name, times=1):
        for _ in range(times):
            for up in (0, 2): ctypes.windll.user32.keybd_event(KNOB[name], 0, 1 | up, 0)
    # --- сама Windows. Проверки подменяют только эти строки
    def _click(self, x, y, n):
        u = ctypes.windll.user32
        if self.up(self.under(x, y)): admin.click(x, y, n); return
        if self.up(): admin.move(x, y)                           # впереди окно администратора, а нажать нужно в обычном
        if not u.SetCursorPos(x, y): raise RuntimeError("Windows не дал подвинуть мышь")
        time.sleep(0.02)                                         # программе нужно заметить мышь над кнопкой
        for _ in range(n): u.mouse_event(2, 0, 0, 0, 0); time.sleep(0.01); u.mouse_event(4, 0, 0, 0, 0); time.sleep(0.03)
    def _keys(self, shortcut, times):
        u = ctypes.windll.user32; k = [(VK.get(x) or ord(x.upper()), 1 if x in FAR else 0) for x in shortcut.split("+")]
        if self.up(): admin.keys(k, times); return
        for n in range(times):
            for c, ext in k: u.keybd_event(c, u.MapVirtualKeyW(c, 0), ext, 0)
            for c, ext in reversed(k): u.keybd_event(c, u.MapVirtualKeyW(c, 0), ext | 2, 0)
            if times > 1: time.sleep(0.015)
    def _type(self, text):
        class K(ctypes.Structure): _fields_ = [("vk", ctypes.c_uint16), ("scan", ctypes.c_uint16), ("flags", ctypes.c_uint32), ("time", ctypes.c_uint32), ("extra", ctypes.c_size_t)]
        class M(ctypes.Structure): _fields_ = [("dx", ctypes.c_int32), ("dy", ctypes.c_int32), ("data", ctypes.c_uint32), ("flags", ctypes.c_uint32), ("time", ctypes.c_uint32), ("extra", ctypes.c_size_t)]
        class U(ctypes.Union): _fields_ = [("k", K), ("m", M)]
        class I(ctypes.Structure): _fields_ = [("type", ctypes.c_uint32), ("u", U)]
        if self.up(): admin.text(text); return
        raw = text.encode("utf-16-le")
        for i in range(0, len(raw), 2):
            c = raw[i] | raw[i + 1] << 8; part = [I(1, U(k=K(0, c, 4 | up, 0, 0))) for up in (0, 2)]
            if ctypes.windll.user32.SendInput(2, (I * 2)(*part), ctypes.sizeof(I)) != 2: raise RuntimeError("Windows не принял текст")
            time.sleep(0.008)
    def spin(self, x, y, n, wait=0.03):
        """Колесо мыши в этой точке. n < 0 - вниз."""
        u = ctypes.windll.user32
        if self.up(): admin.wheel(x, y, n); return
        u.SetCursorPos(int(x), int(y)); time.sleep(wait); u.mouse_event(0x0800, 0, 0, int(n), 0)
    def bye(self, h): return bool(ctypes.windll.user32.PostMessageW(V(h), 0x0010, 0, 0))      # вежливо закрыть окно
    def layout(self, h, new): ctypes.windll.user32.PostMessageW(V(h), 0x0050, 0, V(new))        # раскладка клавиатуры
    def _raise(self, h):
        """Окно вперёд. Без Alt Windows не отдаёт передний план, а пустая клавиша E8 не даёт Alt открыть меню: оно съедало первые буквы."""
        u = ctypes.windll.user32
        if u.GetForegroundWindow() == h.value: return
        u.keybd_event(0x12, 0, 0, 0); u.keybd_event(0xE8, 0, 0, 0); u.keybd_event(0xE8, 0, 2, 0); u.SetForegroundWindow(h); u.keybd_event(0xE8, 0, 0, 0); u.keybd_event(0xE8, 0, 2, 0); u.keybd_event(0x12, 0, 2, 0)
        end = time.time() + 0.4
        while u.GetForegroundWindow() != h.value and time.time() < end: time.sleep(0.01)
        time.sleep(0.07)                                        # окну нужно поставить курсор в поле
    # --- где мы на самом деле: только чтение
    def active(self): h = ctypes.windll.user32.GetForegroundWindow(); return h, (self.exe_of(h) if h else "")
    def exe_of(self, h):
        u, k = ctypes.windll.user32, ctypes.windll.kernel32; pid = ctypes.c_ulong(); u.GetWindowThreadProcessId(V(h), ctypes.byref(pid)); p = k.OpenProcess(0x1000, False, pid.value)
        b = ctypes.create_unicode_buffer(500); n = ctypes.c_ulong(500); ok = p and k.QueryFullProcessImageNameW(V(p), 0, b, ctypes.byref(n))
        if p: k.CloseHandle(V(p))
        return os.path.basename(b.value).lower() if ok else ""
    def title(self): h = self.active()[0]; b = ctypes.create_unicode_buffer(300); ctypes.windll.user32.GetWindowTextW(V(h), b, 300); return h, b.value
    def is_browser(self): return self.active()[1] in BROWSERS
    def rect(self):
        r = (ctypes.c_long * 4)(); u = ctypes.windll.user32; u.GetWindowRect(V(u.GetForegroundWindow()), r)
        x, y, w, h = (u.GetSystemMetrics(i) for i in (76, 77, 78, 79))             # у развёрнутого окна края чуть за экраном
        return [max(r[0], x), max(r[1], y), min(r[2], x + w), min(r[3], y + h)]
    def up(self, h=None):
        """Окно с правами администратора, и помощник для таких окон готов: действовать через него."""
        return elevated(h or ctypes.windll.user32.GetForegroundWindow()) and admin.wake()
    def under(self, x, y):
        """Окно в этой точке экрана."""
        class PT(ctypes.Structure): _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
        u = ctypes.windll.user32; f, g = u.WindowFromPoint, u.GetAncestor; f.argtypes, f.restype, g.restype = [PT], V, V
        h = f(PT(int(x), int(y))); return h and g(V(h), 2) or h
    def _ui(self, f, sec=0.8):
        """Спросить у Windows об элементе и не ждать дольше sec: чужая программа может задуматься."""
        box = []
        def run():
            try:
                import comtypes, comtypes.client
                comtypes.CoInitialize(); comtypes.client.GetModule("UIAutomationCore.dll"); from comtypes.gen import UIAutomationClient as U
                box.append(f(comtypes.client.CreateObject("{ff48dba4-60ef-4201-aa87-54103eef594e}", interface=U.IUIAutomation), U))
            except Exception: pass
        t = threading.Thread(target=run, daemon=True); t.start(); t.join(sec); return box[0] if box else None
    def button(self, x, y):
        """Настоящее название кнопки в этой точке; "" - без названия, None - не кнопка или не узнать."""
        import ctypes.wintypes as W
        self.clear(); time.sleep(0.03)
        def f(ui, U):
            e, walk = ui.ElementFromPoint(W.POINT(int(x), int(y))), ui.ControlViewWalker
            for _ in range(5):
                if not e: return None
                if e.CurrentControlType in (50000, 50005, 50011, 50031): return (e.CurrentName or "").strip()
                e = walk.GetParentElement(e)
        return self._ui(f)
    def cursor(self):
        """Название поля, где стоит курсор. None - не узнать."""
        def f(ui, U): e = ui.GetFocusedElement(); return (e.CurrentName or "").strip() if e and e.CurrentControlType in (50003, 50004, 50030) else None
        return self._ui(f)
    def address(self):
        """Адрес открытой страницы: по нему видно, какой чат открыт на сайте. None - не браузер или не узнать."""
        h, exe = self.active()
        if exe not in BROWSERS: return None
        def f(ui, U):
            e = ui.ElementFromHandle(h).FindFirst(4, ui.CreatePropertyCondition(30003, 50004))
            if e and e.CurrentClassName == "OmniboxViewViews": return e.GetCurrentPattern(10002).QueryInterface(U.IUIAutomationValuePattern).CurrentValue
        return self._ui(f)
    patience = 0.6                                              # сколько ждать текст из поля; пустое поле молчит всё это время
    def grab(self):
        """Весь текст поля под курсором: выделить, скопировать, вернуть буфер. None - содержимое буфера не сохранить, читать поле нельзя."""
        if not self._borrow(): return None
        try:
            self._clip(""); self._keys("ctrl+a", 1); self._keys("ctrl+c", 1); end = time.time() + self.patience; got = ""
            while not got and time.time() < end: time.sleep(0.03); got = self._clip() or ""
            self._keys("end", 1)
        finally: self._return_clip()
        return got
    # --- буфер обмена: занять, а потом вернуть всё, что там было, хоть текст, хоть файлы, хоть картинку
    clip_mu, clip_no, clip_old = threading.Lock(), 0, None
    def _borrow(self):
        """Занять буфер на время. False - там то, чего не сохранить (файлы внутри архива или письма): не трогаем."""
        with self.clip_mu:
            self.clip_no += 1                                    # прежний возврат отменён: два раза подряд печатаем - вернём самое первое
            if self.clip_old is None: self.clip_old = self._keep()
            return self.clip_old is not None
    def _return_clip(self):
        count = ctypes.windll.user32.GetClipboardSequenceNumber
        with self.clip_mu: self.clip_no += 1; n = self.clip_no; mine = count()
        def go():
            with self.clip_mu:
                if n == self.clip_no:
                    old, self.clip_old = self.clip_old, None
                    if count() == mine: self._put(old)           # номер другой - человек сам успел что-то скопировать: это не затираем
        t = threading.Timer(0.8, go); t.daemon = True; t.start()
    def _open(self):
        u, k = ctypes.windll.user32, ctypes.windll.kernel32; k.GlobalSize.restype = ctypes.c_size_t
        for f in (u.GetClipboardData, u.SetClipboardData, k.GlobalAlloc, k.GlobalLock): f.restype = V
        for _ in range(40):                                     # буфер может быть занят другой программой
            if u.OpenClipboard(None): return u, k
            time.sleep(0.01)
        raise RuntimeError("буфер обмена занят")
    def _keep(self):
        """Всё содержимое буфера байтами: [(формат, байты)]. Пустой список - буфер пуст, None - сохранить целиком нельзя."""
        try: u, k = self._open()
        except RuntimeError: return None
        try:
            name = lambda n: (lambda b: b.value if u.GetClipboardFormatNameW(n, b, 100) else "")(ctypes.create_unicode_buffer(100)); F = []; n = 0
            while n := u.EnumClipboardFormats(n): F.append(n)
            if not F: return []
            if 15 not in F and any(name(n) in ("FileContents", "FileGroupDescriptorW") for n in F): return None      # файлы, которых на диске ещё нет
            out, size = [], 0
            for n in F:
                if n in (2, 3, 9, 14) or 0x80 <= n <= 0x8E or 0x200 <= n <= 0x3FF or name(n) in ("DataObject", "Ole Private Data"): continue      # это номера, а не данные; картинка и так есть байтами
                h = u.GetClipboardData(n); m = k.GlobalSize(V(h)) if h else 0
                if not m: continue
                size += m; p = k.GlobalLock(V(h))
                if size > 300_000_000: return None
                if p: out.append((n, ctypes.string_at(p, m))); k.GlobalUnlock(V(h))
            return out or None
        finally: u.CloseClipboard()
    def _put(self, old):
        """Вернуть сохранённое."""
        u, k = self._open()
        try:
            u.EmptyClipboard()
            for n, b in old or (): h = k.GlobalAlloc(2, ctypes.c_size_t(len(b))); p = k.GlobalLock(V(h)); ctypes.memmove(p, b, len(b)); k.GlobalUnlock(V(h)); u.SetClipboardData(n, V(h))
        finally: u.CloseClipboard()
    def _clip(self, new=None):
        """Прочитать текст из буфера ("" - пусто, None - там не текст) или положить новый."""
        if new is not None:
            self._put([(13, new.encode("utf-16-le") + b"\0\0")] if new else [])
            if new and self._clip() is None: raise RuntimeError("буфер обмена не принял текст")
            return
        u, k = self._open()
        try:
            if not u.CountClipboardFormats(): return ""
            h = u.GetClipboardData(13); p = h and k.GlobalLock(V(h))
            if not p: return None
            try: return ctypes.wstring_at(p)
            finally: k.GlobalUnlock(V(h))
        finally: u.CloseClipboard()

class Wire:
    """Связь с Windows MCP. Клик, печать, клавиши и команды Windows - только по билету от правил согласия."""
    MINE = {"Snapshot", "Screenshot"}                            # смотреть можно без билета
    def __init__(self, cmd=None): self.cmd = cmd or self.CMD; self.p = None; self.ids = itertools.count(1); self.wait = {}; self.mu = threading.Lock(); self.pass_ = None
    UV = os.path.join(S.HERE, "uv", "uv.exe")
    CMD = [UV, "tool", "run", "--python", "3.14", "windows-mcp@0.9.1", "serve", "--config", os.path.join(S.HERE, "windows-mcp.toml")]
    def start(self):
        with self.mu:
            if self.p and self.p.poll() is None: return
            env = {**os.environ, "UV_CACHE_DIR":os.path.join(S.HERE,"cache"), "UV_PYTHON_INSTALL_DIR":os.path.join(S.HERE,"python"), "WINDOWS_MCP_TOOLS":"Snapshot,Screenshot,Click,Type,Scroll,Shortcut,PowerShell", "WINDOWS_MCP_MERGE_WORD_NODES":"true", "WINDOWS_MCP_MAX_TREE_ELEMENTS":"350", "ANONYMIZED_TELEMETRY":"false", "PYTHONUTF8":"1"}
            self.p = subprocess.Popen(self.cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                                      env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            threading.Thread(target=self._read, args=(self.p,), daemon=True).start()
            try: self._rpc("initialize", {"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"claude-vidguknys","version":"0.3"}}, 120)
            except RuntimeError: self.p.kill(); raise            # наполовину запущенный мешал бы следующей попытке
            self._send({"jsonrpc":"2.0","method":"notifications/initialized"})
    def _read(self, p):
        for line in p.stdout:
            try: m = json.loads(line)
            except ValueError: continue
            q = self.wait.pop(m.get("id"), None) if "method" not in m else None
            if q: q.put(m)
        for q in list(self.wait.values()): q.put({"error":{"message":"Windows MCP закрылся"}})
    def _send(self, m): self.p.stdin.write(json.dumps(m, ensure_ascii=False) + "\n"); self.p.stdin.flush()
    def _rpc(self, method, params, timeout=40):
        i = next(self.ids); q = self.wait[i] = queue.Queue(); self._send({"jsonrpc":"2.0","id":i,"method":method,"params":params})
        try: m = q.get(timeout=timeout)
        except queue.Empty: self.wait.pop(i, None); raise RuntimeError("Windows MCP не отвечает")
        if "error" in m: raise RuntimeError(m["error"].get("message", "ошибка"))
        return m["result"]
    def tool(self, name, **a):
        p, self.pass_ = self.pass_, None
        if name not in self.MINE and p != (name, json.dumps(a, sort_keys=True, ensure_ascii=False)): raise RuntimeError("Не сделано: на это нужно согласие Хозяина, а его здесь не спрашивали")
        self.start(); t0 = time.time(); r = self._rpc("tools/call", {"name":name,"arguments":a}, 120 if name == "Type" else 40); c = r.get("content", [])
        if time.time() - t0 > 3: print(f"      медленно: {name} {time.time()-t0:.1f} c", flush=True)
        text = "\n".join(x["text"] for x in c if x["type"] == "text")
        if text.startswith("["):                            # сервер упаковывает список экрана в JSON
            try: text = "\n".join(map(str, json.loads(text)))
            except ValueError: pass
        if r.get("isError"): raise RuntimeError(text[:300])
        return text, [base64.b64decode(x["data"]) for x in c if x["type"] == "image"]
def ticket(h, name, a):
    """Разрешить рукам одно действие с этими словами в этом месте. Зовёт только consent.py."""
    if isinstance(h, Wire): h.pass_ = (name, json.dumps(a, sort_keys=True, ensure_ascii=False))
