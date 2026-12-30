"""Простые действия Windows без ИИ: громкость, программы, окна, файлы."""
import contextlib, ctypes, difflib, json, os, re, shutil, subprocess, threading, time
import admin
from pathlib import Path
from touch import BROWSERS, Touch, elevated      # сами нажатия, буфер обмена и чтение поля живут там: они под замком согласия
LOCKED = ("это окно запущено с правами администратора, а доступ к таким окнам не включён: Windows не пропускает к нему ни клики, ни клавиши. Другими способами не пробуй. "
          "Остальные окна работают как обычно, перейти к ним - window focus. ")
def program(pid):
    """Имя программы по номеру процесса."""
    k = ctypes.windll.kernel32; h = k.OpenProcess(0x1000, False, pid)
    if not h: return ""
    try: b, n = ctypes.create_unicode_buffer(1024), ctypes.c_uint32(1024); return os.path.basename(b.value).lower() if k.QueryFullProcessImageNameW(h, 0, b, ctypes.byref(n)) else ""
    finally: k.CloseHandle(h)
V = ctypes.c_void_p
class core:
    """Core Audio самой Windows, только чтение. Всё полученное отпускается само."""
    def __enter__(self): self.o = ctypes.windll.ole32; self.own = self.o.CoInitialize(None) in (0, 1); self.got = []; return self
    def __exit__(self, *_):
        for p in reversed(self.got):
            if p: ctypes.WINFUNCTYPE(ctypes.c_uint32, V)(ctypes.cast(p, ctypes.POINTER(ctypes.POINTER(V))).contents[2])(p)
        if self.own: self.o.CoUninitialize()
    def guid(self, s): g = (ctypes.c_byte * 16)(); self.o.CLSIDFromString(ctypes.c_wchar_p("{" + s + "}"), ctypes.byref(g)); return ctypes.byref(g)
    def call(self, p, i, types, *args): ctypes.WINFUNCTYPE(ctypes.HRESULT, V, *types)(ctypes.cast(p, ctypes.POINTER(ctypes.POINTER(V))).contents[i])(p, *args)
    def new(self): self.got.append(V()); return ctypes.byref(self.got[-1])
    def device(self, way):
        """Устройство по умолчанию: 0 - колонки, 1 - микрофон."""
        if self.o.CoCreateInstance(self.guid("BCDE0395-E52F-467C-8E3D-C4579291692E"), None, 23, self.guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), self.new()) < 0: raise OSError("Windows не отдал звуковое устройство")
        self.call(self.got[-1], 4, (ctypes.c_int, ctypes.c_int, V), way, 0 if way else 1, self.new()); return self.got[-1]
    def of(self, p, i, x=None):
        """Следующий объект: по коду (Activate), по номеру или просто."""
        if isinstance(x, str): self.call(p, i, (V, ctypes.c_uint32, V, V), self.guid(x), 23, None, self.new())
        elif x is None: self.call(p, i, (V,), self.new())
        else: self.call(p, i, (ctypes.c_int, V), x, self.new())
        return self.got[-1]
    def ask(self, p, x): self.call(p, 0, (V, V), self.guid(x), self.new()); return self.got[-1]
def microphone():
    """Какой микрофон сейчас главный в Windows. Пусто - ни одного."""
    try:
        with core() as c: s = ctypes.c_wchar_p(); p = V(); c.call(c.device(1), 5, (V,), ctypes.byref(p)); s = ctypes.wstring_at(p.value); c.o.CoTaskMemFree(p); return s
    except OSError: return ""
def nearest(name, apps, by_ear=False):
    """Программа с похожим названием. by_ear - по звуку: «фетеше» и «фотошоп» - это Photoshop, но только если похожа ровно одна."""
    if not by_ear:                                          # сначала слово целиком: «photoshop» - это Adobe Photoshop, а не похожие Photos
        words = name.split(); full = sorted((a for a in apps if words and set(words) <= set(re.findall(r"\w+", a)) and not re.search(r"uninstall|удал|видал", a)), key=len)
        hit = full[:1] or difflib.get_close_matches(name, apps, 1, 0.8); return apps[hit[0]] if hit else None
    b = admin.bones(name)
    if len(b) < 4: return None
    near = {}
    for a, p in apps.items():
        for w in {a, *re.findall(r"[^\W\d_]{4,}", a)}:
            c = admin.bones(w)
            if len(c) >= 4 and c[0] == b[0]: near[p] = max(near.get(p, 0), difflib.SequenceMatcher(None, b, c).ratio())
    top = sorted(near.items(), key=lambda x: -x[1])[:2]
    return top[0][0] if top and top[0][1] >= 0.85 and (len(top) < 2 or top[0][1] - top[1][1] > 0.05) else None
class PC(Touch):
    def front(self, exe=None, sec=4):
        """Вывести окно программы вперёд и дождаться этого. exe=None: браузер по умолчанию."""
        u, k = ctypes.windll.user32, ctypes.windll.kernel32
        exe = (exe or self.browser()).lower()
        def owner(h):
            pid = ctypes.c_ulong(); u.GetWindowThreadProcessId(h, ctypes.byref(pid)); p = k.OpenProcess(0x1000, False, pid.value)
            b = ctypes.create_unicode_buffer(500); n = ctypes.c_ulong(500); ok = p and k.QueryFullProcessImageNameW(p, 0, b, ctypes.byref(n))
            if p: k.CloseHandle(p)
            return os.path.basename(b.value).lower() if ok else ""
        end = time.time() + sec
        while time.time() < end:
            if owner(u.GetForegroundWindow()) == exe: return True
            found = []
            @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
            def each(h, _):
                if u.IsWindowVisible(ctypes.c_void_p(h)) and u.GetWindowTextLengthW(ctypes.c_void_p(h)) and owner(ctypes.c_void_p(h)) == exe: found.append(h); return False
                return True
            u.EnumWindows(each, None)
            if found:
                h = ctypes.c_void_p(found[0])
                if u.IsIconic(h): u.ShowWindow(h, 9)
                self._raise(h)
            time.sleep(0.05)
        return False
    # --- окна
    def windows(self):
        try: return self._windows()
        except Exception as e: print("окна:", e); return []
    def _windows(self):
        """[(номер окна, заголовок, программа)] сверху вниз, без служебных."""
        u, out = ctypes.windll.user32, []
        @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        def each(h, _):
            p = ctypes.c_void_p(h); n = u.GetWindowTextLengthW(p)
            if u.IsWindowVisible(p) and n and not u.GetWindowLongW(p, -20) & 0x80:
                cloak = ctypes.c_int(); ctypes.windll.dwmapi.DwmGetWindowAttribute(p, 14, ctypes.byref(cloak), 4)
                b = ctypes.create_unicode_buffer(n + 1); u.GetWindowTextW(p, b, n + 1)
                if not cloak.value and b.value not in ("Program Manager", "Windows Input Experience"): out.append((h, b.value, self.exe_of(h)))
            return True
        u.EnumWindows(each, None); return out
    def focus(self, h):
        """Именно это окно вперёд, свёрнутое развернуть. False - Windows не пустил."""
        u = ctypes.windll.user32; p = ctypes.c_void_p(h)
        if u.IsIconic(p): u.ShowWindow(p, 9)
        self._raise(p); return u.GetForegroundWindow() == h
    def win(self, what, q=""):
        """min, max, restore, close, focus или move для окна по части названия. Пустое название - активное окно. Для move перед названием монитор."""
        import match
        u = ctypes.windll.user32; W = self.windows(); where = ""
        if what == "move":
            where, _, q = q.strip().partition(" ")
            if not (where in ("big", "small", "next") or where.isdigit()): raise RuntimeError("window move: big, small, next или номер монитора, потом название окна")
        if q.strip().lower() in ("", "active", "окно", "это", "это окно"): h = self.active()[0]; name = next((t for x, t, _ in W if x == h), "")
        else:
            hit = match.window(q, W)
            if not hit: raise RuntimeError(f"нет окна «{q}». Открыты: " + " | ".join(t[:45] for _, t, _ in W[:15]))
            h, name = hit
        p = ctypes.c_void_p(h); exe = self.exe_of(h)
        if what in ("min", "max", "restore", "focus") and self.up(h): admin.win(what, h); return name
        if what == "close" and exe in BROWSERS and not re.search(r"окно|браузер|хром|chrom|edge|firefox|opera|brave", q, re.I):
            raise RuntimeError("это вкладка, а не программа: закрой её key ctrl+w. Всплывшее на странице (история, фото, меню) закрывает key esc. Весь браузер - window close хром, только если Хозяин назвал браузер")
        if what == "close" and exe == "capcut.exe": threading.Thread(target=self._close_all, args=(exe,), daemon=True).start()      # закрываешь проект - открывается стартовое окно
        elif what == "close": self.shut(h)
        elif what == "move": self._move(p, where)
        elif what == "focus":
            if u.IsIconic(p): u.ShowWindow(p, 9)
            self._raise(p)
        else: u.ShowWindow(p, {"min": 6, "max": 3, "restore": 9}[what])
        return name
    def which(self, q):
        """Номер окна по части названия, пусто - активное. None - такого нет."""
        import match
        if q.strip().lower() in ("", "active", "окно", "это", "это окно"): return self.active()[0]
        hit = match.window(q, self.windows()); return hit and hit[0]
    def shut(self, h):
        """Вежливо закрыть окно. Не дошло - сказать об этом, а не молчать."""
        if elevated(h):
            if admin.wake(): admin.win("close", h); return
            if admin.later(lambda: admin.win("close", h)): return      # помощника ставим заново или спрашиваем в стороне: отсюда ждать нельзя, это могут быть уши
            raise RuntimeError(LOCKED)
        if not self.bye(h): raise RuntimeError("Windows не дал закрыть это окно")
    def monitors(self):
        """Рабочие области мониторов [(x, y, x2, y2)]: основной первым, остальные слева направо."""
        from ctypes import wintypes
        u = ctypes.windll.user32; out = []
        class INFO(ctypes.Structure): _fields_ = [("size", wintypes.DWORD), ("all", wintypes.RECT), ("work", wintypes.RECT), ("flags", wintypes.DWORD)]
        @ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
        def each(m, dc, r, d):
            i = INFO(); i.size = ctypes.sizeof(INFO)
            if u.GetMonitorInfoW(ctypes.c_void_p(m), ctypes.byref(i)): w = i.work; out.append((not i.flags & 1, w.left, w.top, w.right, w.bottom))
            return 1
        u.EnumDisplayMonitors(None, None, each, 0)
        return [m[1:] for m in sorted(out)]
    def _move(self, p, where):
        """Перенести окно на другой монитор. Развёрнутое остаётся развёрнутым."""
        from ctypes import wintypes
        u = ctypes.windll.user32; M = self.monitors()
        if len(M) < 2: raise RuntimeError("Windows видит только один монитор")
        if where.isdigit() and not 1 <= int(where) <= len(M): raise RuntimeError(f"мониторов всего {len(M)}")
        if u.IsIconic(p): u.ShowWindow(p, 9)
        full = u.IsZoomed(p)
        if full: u.ShowWindow(p, 9)                              # развёрнутое окно Windows не переносит
        r = wintypes.RECT(); u.GetWindowRect(p, ctypes.byref(r)); cx, cy = (r.left + r.right) // 2, (r.top + r.bottom) // 2
        now = next((n for n, (x, y, x2, y2) in enumerate(M) if x <= cx < x2 and y <= cy < y2), 0)
        area = lambda n: (M[n][2] - M[n][0]) * (M[n][3] - M[n][1])
        n = max(range(len(M)), key=area) if where == "big" else min(range(len(M)), key=area) if where == "small" else (now + 1) % len(M) if where == "next" else int(where) - 1
        x, y, x2, y2 = M[n]; w, h = min(r.right - r.left, x2 - x), min(r.bottom - r.top, y2 - y)
        u.SetWindowPos(p, None, x + (x2 - x - w) // 2, y + (y2 - y - h) // 2, w, h, 0x0014)
        if full: u.ShowWindow(p, 3)
        self._raise(p)
    def _close_all(self, exe):
        for _ in range(4):
            left = [h for h, _, e in self.windows() if e == exe]
            if not left: return
            for h in left: self.bye(h)
            time.sleep(1.5)
        print("не закрылось до конца:", exe, flush=True)
    def folders(self, what):
        """Свернуть или закрыть сразу все открытые папки."""
        W = [h for h, _, e in self.windows() if e == "explorer.exe"]
        for h in W:
            if what == "close": self.bye(h)
            else: ctypes.windll.user32.ShowWindow(ctypes.c_void_p(h), {"min": 6, "max": 3, "restore": 9}[what])
        return len(W)
    def wheel(self, n):
        """Прокрутка колесом в середине активного окна. n > 0 - вниз."""
        self.clear(); l, t, r, b = self.rect(); x, y = (l + r) // 2, (t + b) // 2
        if self.up(): self.spin(x, y, -120 * n); return
        for k in range(abs(n)): self.spin(x, y, -120 if n > 0 else 120, 0.03 if not k else 0.02)
    def strip(self):
        """Три столбика точек через активное окно: по ним видно, на сколько сдвинулась страница."""
        import numpy as np
        l, t, r, b = self.rect(); H = b - t; u, g = ctypes.windll.user32, ctypes.windll.gdi32; V = ctypes.c_void_p
        for f in (u.GetDC, g.CreateCompatibleDC, g.CreateCompatibleBitmap, g.SelectObject): f.restype = V
        d = V(u.GetDC(None)); m = V(g.CreateCompatibleDC(d)); bmp = V(g.CreateCompatibleBitmap(d, 3, H)); old = V(g.SelectObject(m, bmp))
        try:
            for n, x in enumerate((0.42, 0.47, 0.52)): g.BitBlt(m, n, 0, 1, H, d, int(l + (r - l) * x), t, 0x00CC0020)
            g.SelectObject(m, old); h = (ctypes.c_uint32 * 10)(40, 3, (-H) & 0xFFFFFFFF, 1 | 32 << 16); buf = (ctypes.c_uint8 * (12 * H))()
            g.GetDIBits(m, bmp, 0, H, buf, h, 0); return np.frombuffer(buf, np.uint8).reshape(H, 12).astype(np.int16)
        finally: g.DeleteObject(bmp); g.DeleteDC(m); u.ReleaseDC(None, d)
    @staticmethod
    def shift(a, b):
        """На сколько точек страница уехала вверх (со знаком). 0 - не двигалась."""
        import numpy as np
        H = min(len(a), len(b)); cut = H // 8; a, b = a[cut:H], b[cut:H]; H -= cut                     # без шапки сайта: она стоит на месте
        d = lambda k: float(np.abs(a[k:] - b[:H - k]).mean() if k >= 0 else np.abs(a[:k] - b[-k:]).mean())
        still = d(0)
        if still < 1.5: return 0
        best = min((d(k), abs(k), k) for k in range(-int(H * 0.8), int(H * 0.8)) if abs(k) > 3); return best[2] if best[0] < still * 0.7 else 0
    def picture(self, how="window"):
        """Снимок активного окна. window - само окно, без нашего шара поверх; screen - как видно на экране."""
        import numpy as np
        u, g = ctypes.windll.user32, ctypes.windll.gdi32; V = ctypes.c_void_p; h = V(u.GetForegroundWindow()); r = (ctypes.c_long * 4)(); u.GetWindowRect(h, r); W, H = r[2] - r[0], r[3] - r[1]
        for f in (u.GetDC, g.CreateCompatibleDC, g.CreateCompatibleBitmap, g.SelectObject): f.restype = V
        d = V(u.GetDC(None)); m = V(g.CreateCompatibleDC(d)); bmp = V(g.CreateCompatibleBitmap(d, W, H)); old = V(g.SelectObject(m, bmp))
        try:
            if how == "window": u.PrintWindow(h, m, 2)
            else: g.BitBlt(m, 0, 0, W, H, d, r[0], r[1], 0x00CC0020)
            g.SelectObject(m, old); head = (ctypes.c_uint32 * 10)(40, W, (-H) & 0xFFFFFFFF, 1 | 32 << 16); buf = (ctypes.c_uint8 * (4 * W * H))()
            g.GetDIBits(m, bmp, 0, H, buf, head, 0); self.corner = (r[0], r[1]); return np.frombuffer(buf, np.uint8).reshape(H, W, 4)
        finally: g.DeleteObject(bmp); g.DeleteDC(m); u.ReleaseDC(None, d)
    def snap(self, side=1400):
        """Быстрый снимок активного окна для Claude: (jpeg, во сколько раз уменьшен, угол окна, отпечаток для сравнения)."""
        from PySide6 import QtCore, QtGui
        a = self.picture("screen"); H, W = a.shape[:2]; raw = a.tobytes(); im = QtGui.QImage(raw, W, H, W * 4, QtGui.QImage.Format_RGB32); k = max(1.0, max(W, H) / side)
        if k > 1: im = im.scaled(round(W / k), round(H / k), QtCore.Qt.IgnoreAspectRatio, QtCore.Qt.SmoothTransformation)
        buf = QtCore.QBuffer(); buf.open(QtCore.QIODevice.WriteOnly); im.save(buf, "JPG", 82); return bytes(buf.data()), k, self.corner, self.thumb(a)
    def thumb(self, a=None):
        """Грубый отпечаток экрана: понять, изменилось ли что-нибудь."""
        a = self.picture("screen") if a is None else a; return a[4::12, 4::12, :3].astype("int16")
    @staticmethod
    def differs(a, b): return a is None or b is None or a.shape != b.shape or bool((abs(a - b).max(2) > 12).mean() > 0.0015)
    def roll(self, px, x, y):
        """Прокрутить на точное число точек. x, y - где держать мышь, от угла окна."""
        self.clear(); u = ctypes.windll.user32
        try: dpi = u.GetDpiForWindow(ctypes.c_void_p(u.GetForegroundWindow())) or 96
        except Exception: dpi = 96
        self.spin(self.corner[0] + x, self.corner[1] + y, -round(px * 120 * 96 / (100 * dpi)))
    def post(self, n=1):
        """На один пост вниз или вверх. В Твиттере меряем границы постов по снимку (feed.py) и ставим пост целиком по центру."""
        w = 1 if n > 0 else -1; win, exe = self.active()
        for _ in range(min(abs(n), 5)):
            if self.feed(w): continue
            if exe.lower() == "telegram.exe" or self.active()[0] != win: return False
            if re.search(r" / x\b|on x:|twitter", self.title()[1], re.I):
                was = self.strip()
                with self.latin(): self.press("j" if w > 0 else "k")      # запасной путь: j/k ставят пост в начало экрана
                time.sleep(0.45)
                if abs(self.strip() - was).mean() < 1.5: self.wheel(5 * w)      # колесо только если страница не шелохнулась, иначе проскочим пост
            else: return False                                  # другой сайт: границ не видно, пусть посмотрит Claude
        return True
    def feed(self, w):
        import feed
        try:
            say = lambda t: print("    " + t, flush=True)
            win, exe = self.active()
            if exe.lower() == "telegram.exe":
                def roll(px, x, y):
                    if self.active()[0] != win: raise LookupError
                    self.roll(px, x, y)
                if getattr(self, "_chat_win", None) != win:
                    self._chat = [feed.chat(lambda how=how: self.picture(how), roll, say) for how in ("window", "screen")]; self._chat_win = win
                for f in self._chat:
                    if f.go(w): return True
                    if f.size is not None: break                # посты уже видели: второй раз прокручивать нельзя
                return False
            if not hasattr(self, "_feed"):
                self._feed = [feed.Feed(lambda how=how: self.picture(how), self.roll, say) for how in ("window", "screen")]
            for f in list(self._feed):
                if f.go(w): self._feed.sort(key=lambda x: x is not f); return True      # что сработало, пробуем первым
            return False
        except Exception as e: print("    лента:", e, flush=True); return False
    @contextlib.contextmanager
    def latin(self):
        """На время нажатия включить английскую раскладку: клавиши сайтов на русской не работают."""
        u = ctypes.windll.user32; u.GetKeyboardLayout.restype = ctypes.c_void_p; h = ctypes.c_void_p(u.GetForegroundWindow()); now = (u.GetKeyboardLayout(u.GetWindowThreadProcessId(h, None)) or 0) & 0xFFFFFFFF
        n = u.GetKeyboardLayoutList(0, None); L = (ctypes.c_void_p * max(n, 1))(); u.GetKeyboardLayoutList(n, L); en = next((x for x in L if x and x & 0x3FF == 9), None)
        swap = en is not None and now & 0x3FF not in (9, 10)
        if swap: self.layout(h.value, en); time.sleep(0.12)
        try: yield
        finally:
            if swap: time.sleep(0.05); self.layout(h.value, now if now < 0x80000000 else now - 0x100000000)
    def combo(self, *keys): self.press("+".join(keys))
    def browser(self):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice") as key: p = winreg.QueryValueEx(key, "ProgId")[0].lower()
        except OSError: p = "chrome"
        return next((e for w, e in (("chrome","chrome.exe"),("edge","msedge.exe"),("firefox","firefox.exe"),("opera","opera.exe"),("brave","brave.exe")) if w in p), "chrome.exe")
    def media(self, name): self.knob(name)
    def press(self, shortcut, times=1):
        """Клавиша или сочетание, сразу и без ожиданий: «ctrl+a», «pagedown»."""
        self.strike(shortcut, times)
    def click(self, x, y, clicks=1): self.clear(); self.tap(x, y, clicks)
    def hover(self, x, y):
        """Подвести мышь к месту клика заранее, движением: страница успевает заметить её до нажатия."""
        self.clear(); u = ctypes.windll.user32
        if self.up(): admin.move(x - 3, y - 2); time.sleep(0.02); admin.move(x, y); return
        u.SetCursorPos(int(x) - 3, int(y) - 2); time.sleep(0.02); u.SetCursorPos(int(x), int(y))
    def changed(self, was, sec):
        """Дождаться, пока сменится активное окно или его заголовок, но не дольше sec."""
        end = time.time() + sec
        while time.time() < end:
            if self.title() != was: time.sleep(0.15); return True
            time.sleep(0.05)
        return False
    def music_off(self):
        """Пауза. Если Spotify открыт и уже молчит, ничего не нажимаем: та же клавиша включила бы музыку."""
        t = next((t for _, t, e in self.windows() if e == "spotify.exe"), None)
        if t is None or not t.lower().startswith("spotify"): self.media("play")
    def music_on(self):
        """«Включи музыку»: без запущенного плеера клавиша не делает ничего, а при играющем ставит паузу. None - играет, иначе что сказать."""
        name = lambda: next((t for _, t, e in self.windows() if e == "spotify.exe"), None)
        playing = lambda: not (name() or "spotify").lower().startswith("spotify")      # у играющего Spotify в заголовке исполнитель и трек
        if playing(): return None
        if name() is None:
            self.open("spotify:")
            if not self.front("spotify.exe", 8): return "Spotify не открылся."
            time.sleep(2.5)                                     # только что запущенный плеер не сразу принимает клавиши
        self.media("play"); end = time.time() + 3
        while time.time() < end:
            if playing(): return None
            time.sleep(0.1)
        return "В Spotify музыка не заиграла."
    def write(self, text):
        """Печать туда, где курсор: вставкой, буфер обмена потом возвращается. Если его содержимое не сохранить, печатаем по букве."""
        text = " ".join(text.split())
        if text and not self.paste(text): self.letters(text)
    def typed(self, text):
        """Напечатать вместо того, что в поле, и проверить, что текст там целиком: выделить, скопировать, сравнить."""
        self.press("ctrl+a"); self.write(text); return self.holds(text)
    def holds(self, text):
        """В поле под курсором сейчас ровно этот текст?"""
        got = self.grab(); return got is None or " ".join(got.split()) == " ".join(text.split())      # None - буфер занят картинкой: проверить нечем
    def chatter(self):
        """Какие программы звучат прямо сейчас, кроме самого помощника и музыки Spotify: в видео тоже говорят «так». Только чтение."""
        with core() as c:
            s = c.of(c.of(c.device(0), 3, "77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), 5); n = ctypes.c_int(); c.call(s, 3, (V,), ctypes.byref(n)); loud = []
            for i in range(n.value):
                one = c.of(s, 4, i); pid, peak = ctypes.c_uint32(), ctypes.c_float()
                c.call(c.ask(one, "BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D"), 14, (V,), ctypes.byref(pid)); c.call(c.ask(one, "C02216F6-8C67-4B5B-9D00-D008E73E0064"), 3, (V,), ctypes.byref(peak))
                if peak.value > 0.004 and pid.value not in (0, os.getpid()) and (e := program(pid.value)) not in ("spotify.exe", "audiodg.exe"): loud.append(e)      # audiodg - звуковая служба самой Windows, а не видео
            return loud
    def level(self):
        """(системная громкость 0..100, выключен ли звук) - только чтение, через Core Audio самой Windows."""
        with core() as c:
            v = c.of(c.device(0), 3, "5CDF2C82-841E-4546-9722-0CF74078229A"); level, mute = ctypes.c_float(), ctypes.c_int()
            c.call(v, 9, (V,), ctypes.byref(level)); c.call(v, 15, (V,), ctypes.byref(mute)); return round(level.value * 100), bool(mute.value)
    def green_button(self):
        """Большая зелёная круглая кнопка «слушать» в активном окне: (x, y на экране, на ней пауза) или None. Видно по снимку за доли секунды."""
        import numpy as np
        a = self.picture("screen"); H = a.shape[0]; s = a[::2, ::2]
        m = (s[..., 0] >= 60) & (s[..., 0] <= 140) & (s[..., 1] >= 160) & (s[..., 1] <= 240) & (s[..., 2] <= 80)
        m[:H * 3 // 40] = False; m[H * 2 // 5:] = False                  # без верхней панели и нижней части окна
        left = set(zip(*(v.tolist() for v in np.nonzero(m)))); found = []
        while left:
            todo = [left.pop()]; blob = []
            while todo:
                y, x = todo.pop(); blob.append((y, x))
                for p in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                    if p in left: left.remove(p); todo.append(p)
            ys, xs = zip(*blob); x0, x1, y0, y1 = min(xs) * 2, max(xs) * 2 + 2, min(ys) * 2, max(ys) * 2 + 2; w, h = x1 - x0, y1 - y0
            if not (32 <= w <= 130 and abs(w - h) <= 6 and 0.45 < len(blob) * 4 / (w * h) < 0.82): continue      # круг, а не значок и не обложка
            dark = a[(y0 + y1) // 2, x0 + w // 8:x1 - w // 8, :3].astype(int).sum(1) < 200
            bars = int(dark[0]) + int((dark[1:] & ~dark[:-1]).sum())     # треугольник - одно тёмное пятно, пауза - два
            if bars in (1, 2): found.append((y0, self.corner[0] + (x0 + x1) // 2, self.corner[1] + (y0 + y1) // 2, bars == 2))
        return min(found)[1:] if found else None
    def volume(self, d): self.knob("volup" if d > 0 else "voldown", abs(d) // 2)      # одно нажатие = 2%
    def volume_set(self, n): self.knob("voldown", 50); self.knob("volup", n // 2)
    def open(self, what):
        plain = lambda: os.startfile(what)
        if not admin.launch(what, plain, lambda exe: self.front(exe, 6)): plain()      # программе нужны права администратора - её открывает помощник, без окна Windows
    def url(self, u): os.startfile(u)
    update = staticmethod(lambda: "Новее версии нет.")           # main.py: поставить новую версию программы
    go = None                                                   # routes.site: сначала поискать уже открытую вкладку
    def site(self, u):
        try:
            if self.go and self.go(u): return
        except Exception as e: print("    вкладка:", e, flush=True)
        self.url(u); self.front(None, 3)                        # браузер мог открыться позади других окон
    def close(self, exe): subprocess.run(["taskkill", "/IM", exe], capture_output=True, creationflags=0x08000000)   # вежливо, без /F
    def close_window(self): self.shut(ctypes.windll.user32.GetForegroundWindow())
    def minimize_all(self): self.strike("win+d")
    def find_app(self, name):
        """Ярлык из меню Пуск с похожим названием."""
        apps = {}
        for base in (os.environ.get("ProgramData", ""), os.environ.get("APPDATA", "")):
            for p in Path(base, "Microsoft/Windows/Start Menu/Programs").rglob("*.lnk"): apps[p.stem.lower()] = str(p)
        name = re.sub(r"\bклод\b", "claude", name.lower()); return nearest(name, apps) or nearest(name, self.store()) or nearest(name, {**self.store(), **apps}, True)
    def store(self):
        """Программы из магазина Windows (Claude тоже): у них нет ярлыков. Список читается один раз."""
        if not hasattr(self, "_store"):
            self._store = {}
            try:
                r = subprocess.run(["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | ConvertTo-Json -Compress"], capture_output=True, timeout=20, creationflags=0x08000000)
                self._store = {x["Name"].lower(): "shell:AppsFolder\\" + x["AppID"] for x in json.loads(r.stdout.decode("utf-8", "replace"))}
            except Exception as e: print("список программ:", e, flush=True)
        return self._store
    def local(self, t):
        """Папка или обычный документ на этом компьютере. Программы и сетевые пути так не открываются."""
        home = {"загрузки": "Downloads", "downloads": "Downloads", "документы": "Documents", "рабочий стол": "Desktop", "видео": "Videos", "изображения": "Pictures"}.get(t.strip().lower())
        p = Path.home() / home if home else Path(t)
        if not home and not re.match(r"[A-Za-z]:[\\/]", t): return None
        ok = p.is_dir() or p.is_file() and p.suffix.lower() in (".mp4",".mov",".mkv",".avi",".mp3",".wav",".jpg",".jpeg",".png",".gif",".webp",".pdf",".txt",".md",".csv",".docx",".xlsx",".pptx")
        return str(p) if ok else None
    def find(self, part, folder=None):
        home = Path.home(); out = []; end = time.time() + 6
        for r in [Path(folder)] if folder else [home/x for x in ("Desktop","Downloads","Documents","Videos","Pictures")]:
            for d, _, fs in os.walk(r):
                out += [str(Path(d)/f) for f in fs if part.lower() in f.lower()]
                if time.time() > end or len(out) > 40: return out[:40]
        return out
    def move(self, src, folder):
        dst = Path(folder) / Path(src).name
        if dst.exists(): raise ValueError("там уже есть файл с таким именем")
        Path(folder).mkdir(parents=True, exist_ok=True); shutil.move(src, dst); return str(dst)
