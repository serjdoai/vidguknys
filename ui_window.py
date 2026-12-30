"""Окошко помощника: живой шар (сделан в Magnific) и карточка с текстом. Клики проходят сквозь него. Его можно перетащить мышкой за шар, и во сне тоже.
Состояние видно по форме вокруг шара, а не только по цвету: спит - веко опущено, слушает - лучи голоса, думает - три точки, делает - бегущая дуга, говорит - волны, спрашивает - знак вопроса на белой карточке, ошибка - разорванное кольцо. Поэтому подписей «Слушаю», «Говорю» на карточке нет: только само дело.
В тишине карточка сворачивается в шар, но слушает; заговорили - раскрывается."""
import math, os, re, time
from PySide6 import QtCore, QtGui, QtWidgets
import labels, settings as S, tongues
Q, G, W = QtCore.Qt, QtGui, QtWidgets
COL = {"загрузка":"#A79FCB","сон":"#A79FCB","слушаю":"#CBBFF8","знакомство":"#CBBFF8","работаю":"#B3BFFF","вопрос":"#E0457E","ответ":"#F7BDD2","ошибка":"#FF86B0"}      # цвета взяты из самого шара
INK, ASK, DARK, PINK, DEEP = "#1D1738", "#FFFFFF", "#1D1738", "#E0457E", "#B4265B"      # карточка; карточка вопроса белая с розовым краем: заметнее всего остального
STEPS = ((r"open_url .*instagram", "Открываю {0}", "Instagram"), (r"open_url .*youtu", "Открываю {0}", "YouTube"), (r"open_url spotify|open_app спот", "Открываю {0}", "Spotify"), (r"open_url", "Открываю сайт"), (r"open_app (.+)", "Открываю {0}"),
         (r"type (.+)", "Печатаю «{0}»"), (r"key enter", "Подтверждаю"), (r"(?:dbl)?click (.+)", "Нажимаю «{0}»"), (r"(?:dbl)?click", "Нажимаю"), (r"scroll", "Листаю"), (r"screenshot|^screen$|^do$", "Смотрю на экран"),
         (r"instagram_send", "Ищу человека"), (r"remember", "Запоминаю"), (r"find_files", "Ищу файлы"), (r"move_file", "Переношу файл"), (r"powershell", "Проверяю систему"), (r"volume", "Меняю громкость"), (r"wait", "Жду загрузку"),
         (r"(?:point|click_at)(?: |$)", "Нажимаю"), (r"hover(?: |$)", "Навожу мышь"), (r"key(?: |$)", "Нажимаю клавишу"), (r"window(?: |$)", "Переключаю окно"), (r"type\s*$", "Печатаю"), (r"open_app\s*$", "Открываю программу"), (r"bug$", "Записываю поломку"),
         (r"slow$", "Claude отвечает дольше обычного"), (r"telegram_(?:send|open)$", "Открываю {0}", "Telegram"), (r"spotify$", "Открываю {0}", "Spotify"), (r"weather$", "Смотрю погоду"), (r"create$", "Передаю в мастерскую"))
def nice(t):
    """Служебное название шага -> понятная надпись."""
    for rx, key, *what in STEPS:
        if m := re.match(rx, t): return labels.W(key, *(what or [g for g in m.groups() if g]))
    return None

class Grip(W.QWidget):
    dud = 0.0; moved = False
    """Невидимая ручка поверх шара. Появляется, только когда мышь стоит на шаре: в остальное время под окошком всё нажимается как обычно."""
    def __init__(self, win):
        super().__init__(None, Q.FramelessWindowHint | Q.WindowStaysOnTopHint | Q.Tool | Q.WindowDoesNotAcceptFocus); self.win = win; self.off = None
        self.setAttribute(Q.WA_TranslucentBackground); self.setAttribute(Q.WA_ShowWithoutActivating); self.resize(70, 70); self.setCursor(Q.OpenHandCursor)
    def paintEvent(self, _):
        p = G.QPainter(self); p.setPen(Q.NoPen); p.setBrush(G.QColor(0, 0, 0, 2)); p.drawEllipse(self.rect()); p.end()      # совсем прозрачную точку Windows не ловит
    def mousePressEvent(self, e):
        self.moved = False
        if e.button() == Q.LeftButton: self.off = e.globalPosition().toPoint() - self.win.orb_at(); self.setCursor(Q.ClosedHandCursor)
    def mouseMoveEvent(self, e):
        if self.off is not None: self.moved = True; self.win.drag(e.globalPosition().toPoint() - self.off)
    def mouseReleaseEvent(self, e):
        if self.off is not None: self.off = None; self.setCursor(Q.OpenHandCursor)
        if not self.moved: self.dud = time.time() + 3; self.win.near = 0.0; self.hide(); self.win.gripped = False      # не тащили, а нажали: ручка уходит, следующий клик достанется окну под шаром

class Window(W.QWidget):
    heard = ""                                              # язык разговора: его сообщают уши
    lang = property(lambda self: S.ME.get("ui_lang") or self.heard or S.HOME, lambda self, l: setattr(self, "heard", l))      # язык надписей: на каком обращаются; пока молчат - домашний, выбор в me.json сильнее
    WD, PAD = 600, 26                                       # ширина карточки и место под тень
    def __init__(self):
        super().__init__(None, Q.FramelessWindowHint | Q.WindowStaysOnTopHint | Q.Tool | Q.WindowDoesNotAcceptFocus | Q.WindowTransparentForInput)
        self.setAttribute(Q.WA_TranslucentBackground); self.setAttribute(Q.WA_ShowWithoutActivating)
        self.orb = G.QPixmap(os.path.join(S.HERE, "ui", "orb.png")).scaled(150, 150, Q.KeepAspectRatio, Q.SmoothTransformation); fam = G.QFontDatabase.families()
        self.swirl = G.QPixmap(self.orb); m = G.QRadialGradient(75, 75, 75); m.setColorAt(0.5, G.QColor(0, 0, 0, 255)); m.setColorAt(0.8, G.QColor(0, 0, 0, 0)); q = G.QPainter(self.swirl); q.setCompositionMode(G.QPainter.CompositionMode_DestinationIn); q.fillRect(self.swirl.rect(), m); q.end()      # крутится только вихрь внутри, блики на стекле стоят
        for f in ("FixelDisplay-SemiBold", "FixelDisplay-Bold", "FixelText-Medium", "FixelText-SemiBold"): G.QFontDatabase.addApplicationFont(os.path.join(S.HERE, "ui", f + ".ttf"))      # Fixel, MacPaw, OFL
        fam = G.QFontDatabase.families()
        self.fam = next((f for f in ("Fixel Text", "Segoe UI Variable Text", "Segoe UI", "Inter", "Noto Sans", "DejaVu Sans") if f in fam), self.font().family())
        self.big = "Fixel Display" if "Fixel Display" in fam else self.fam
        self.state, self.main, self.sub = "загрузка", self.label("Ещё несколько секунд..."), ""; self.level = self.lv = 0.0; self.bars = [0.0] * 26
        QtCore.QTimer.singleShot(0, self.menus)             # меню у часов создаётся сразу после окошка
        self.angle = 0.0; self.h = self.h_to = 68.0; self.w = self.w_to = 340.0; self.fade = 1.0; self.col = G.QColor(COL["загрузка"]); self.until = 0; self.t = time.time()
        self.px = 19; self.text_h = 24; self.at = None; self.flip = False; self.hold = self.near = 0.0; self.measure(); self.resize(self.WD + self.PAD * 2, 300 + self.PAD * 2); self.place(); self.grip = Grip(self); a = W.QApplication.instance(); a.screenRemoved.connect(self.rescue); a.primaryScreenChanged.connect(self.rescue); G.QGuiApplication.primaryScreen().availableGeometryChanged.connect(self.rescue); self.timer = QtCore.QTimer(self, timeout=self.tick); self.timer.start(25)
    def place(self):
        """Своё место: всегда одно и то же, куда бы его ни перетащили в прошлый раз."""
        self.at = None; self.flip = self.up = False; self.settle()
    def settle(self):
        r = G.QGuiApplication.primaryScreen().availableGeometry(); x = r.center().x() - self.width() // 2
        self.move(x, r.top() - self.PAD + 14 if S.UI_POS == "top" else r.bottom() - self.height() + self.PAD - 14)
    def drag(self, at):
        """Поставить шар в эту точку экрана. Карточка раскрывается туда, где есть место."""
        r = (G.QGuiApplication.screenAt(at) or G.QGuiApplication.primaryScreen()).availableGeometry()
        self.at = QtCore.QPoint(max(r.left() + 60, min(at.x(), r.right() - 60)), max(r.top() + 50, min(at.y(), r.bottom() - 50)))
        self.flip = self.at.x() - 44 + self.WD > r.right(); self.up = self.at.y() > r.center().y()
        self.lx = self.width() - self.PAD - 44 if self.flip else self.PAD + 44; self.ly = self.height() - self.PAD - 52 if self.up else self.PAD + 52
        self.move(self.at.x() - self.lx, self.at.y() - self.ly); self.update()
    def geom(self):
        """Карточка (x, y) и центр шара (cx, cy) внутри окна."""
        w, h = self.w, self.h; open_ = min(1, max(0, (w - 52) / 200)); tall = min(1, max(0, (h - 68) / 40)) * open_; off = 26 + (8 + 6 * tall) * open_; dy = min(h / 2, 34 + 6 * tall)      # у высокой карточки шар отходит от угла
        if self.at is None: x = (self.width() - w) / 2; y = self.PAD if S.UI_POS == "top" else self.height() - self.PAD - h; return x, y, x + off, y + dy
        return (self.lx + off - w if self.flip else self.lx - off), (self.ly + dy - h if self.up else self.ly - dy), self.lx, self.ly
    def orb_at(self): _, _, cx, cy = self.geom(); return self.pos() + QtCore.QPoint(round(cx), round(cy))
    def clear(self):
        """Помощник сейчас сам нажмёт мышкой: убрать ручку, чтобы клик не попал в неё. Зовётся из другого потока."""
        self.hold = time.time() + 0.8; end = time.time() + 0.2
        while self.gripped and time.time() < end: time.sleep(0.005)
    gripped = False; was = QtCore.QPoint()
    def hand(self, n):
        if self.grip.off is not None: self.grip.move(self.orb_at() - QtCore.QPoint(35, 35)); return      # тащит прямо сейчас
        d = G.QCursor.pos() - self.orb_at(); over = self.state != "загрузка" and d.x() ** 2 + d.y() ** 2 < 33 ** 2 and n > self.hold
        if not over: self.near = 0.0
        elif not self.near: self.near = n
        rest = self.state == "сон"
        if rest and over and self.grip.dud > n: over = False     # только что нажали мимо шара, на то, что под ним: не мешаем
        if rest and over and not self.gripped and (d - self.was).manhattanLength() > 2: self.near = n      # во сне ручка ждёт, пока мышь постоит на шаре: обычный клик проходит к тому, что под ним
        self.was = d; on = over and n - self.near > (0.6 if rest else 0.08)
        if on: self.grip.move(self.orb_at() - QtCore.QPoint(35, 35))
        if on != self.gripped:
            self.grip.setVisible(on)
            if on: self.grip.raise_()
            self.gripped = on

    def f(self, px, weight=400, sp=0):
        f = G.QFont(self.big if px >= 18 and weight >= 600 else self.fam); weight = max(weight, 500); f.setPixelSize(px); f.setWeight(G.QFont.Weight(weight)); f.setLetterSpacing(G.QFont.AbsoluteSpacing, sp); f.setHintingPreference(G.QFont.PreferNoHinting); return f      # без подгонки к точкам: на 125% буквы не пляшут

    def label(self, t):
        """Готовая надпись программы на языке интерфейса. Слова Хозяина и ответы Claude не меняются."""
        if self.lang not in tongues.LANGS: return t
        body = t.rstrip(" .!?")
        if body in tongues.WORDS: return tongues.WORDS[body][self.lang] + t[len(body):]
        m = re.fullmatch(r"Открываю (\S+)", body)
        return f"{tongues.WORDS['Открываю'][self.lang]} {m[1]}{t[len(body):]}" if m else t
    def menus(self):
        for m in W.QApplication.topLevelWidgets():
            if isinstance(m, W.QMenu):
                for a in m.actions(): a.setText(self.label(a.text()))

    def put(self, s, t=""):
        head, sub = tongues.tr(getattr(t, "head", ""), self.lang), tongues.tr(getattr(t, "sub", ""), self.lang); self.head = head; self.step = int((getattr(getattr(t, "head", ""), "args", ()) or (0,))[0])      # у шагов знакомства своя шапка и подсказка
        t = tongues.tr(t, self.lang) if getattr(t, "key", "") else t; own = hasattr(t, "said"); heard = hasattr(t, "heard"); t = t.strip()                 # слова самого Хозяина: показываем, как сказал, не переводим
        if s == "заметка":                                      # предупреждение: показать под «слушаю», не теряя того, что уже на карточке
            self.note = t
            if self.state != "слушаю": return
            s, t, own = "слушаю", self.main, True
        if s == "работаю":
            step = nice(t) if t and not own else None
            if heard: self.main, self.sub = "", tongues.tr("Думаю", self.lang)      # что расслышал, не показываем: только что сейчас делает
            elif step and self.state != "работаю": self.main, self.sub = "", tongues.tr(step, self.lang)
            elif step: self.sub = tongues.tr(step, self.lang)
            elif t: self.main, self.sub = t, tongues.tr("Думаю", self.lang)
        elif s == "слушаю":
            more = tongues.tr(self.note or self.due, self.lang)      # лимит или назначенное выключение
            if heard: t, own = "" if t.endswith("...") else "Готово", False
            quiet = t.strip(" .").lower()
            if quiet in ("", "готово", "остановился") and not (own and quiet): self.main, self.sub = {"": "Говори, что сделать", "готово": "Готово", "остановился": "Остановился"}[quiet], ""; self.main = self.label(self.main)
            elif t.endswith("..."): self.main, self.sub = t[:-3].strip() + "…", ""      # ещё говорит: карточка не прыгает по высоте
            else: s, self.main, self.sub = ("ответ" if self.state == "работаю" else "слушаю"), t, ""
        elif s == "знакомство": self.main, self.sub = t, sub
        elif s == "вопрос": self.asked(t); own = True
        elif s == "сон":
            self.main = self.sub = self.note = ""                # засыпает там, где стоит
        else: self.main, self.sub = t, ""
        self.state = s; self.main = self.main[:1].upper() + self.main[1:]; self.main = self.main if own else self.label(self.main); self.until = time.time() + (max(5, len(self.main) / 11) if s == "ответ" else 1e9)
        if self.state == "слушаю" and not self.sub: self.sub = str(more)
        self.since = self.woke = time.time(); self.measure(); self.raise_()
    def asked(self, t):
        """Вопрос о разрешении: показать целиком, со всеми предупреждениями. Ничего не выбрасывать."""
        self.main, self.sub = t, tongues.tr("«да», «нет» или скажи, что поправить", self.lang)
    wt, top_h, sub_px, sub_h = 500, 22, 15, 0; loud = said_at = out = 0.0; still = False; look = None; shade = (None, None)
    def voice(self, v):
        """Громкость собственного голоса, пока он говорит: шар говорит вместе с ним. Зовётся из потока голоса."""
        self.loud, self.said_at = v, time.time()
    head = ""; step = 0; note = ""; due = ""; woke = 0.0; heard_for = 0.0; FOLD = 6.0; since = 0.0; rows = (); line = 24
    def wrap(self, t, px, room):
        """Текст по строкам, без потерь: слово длиннее карточки (путь, ссылка) переносится посередине."""
        f, out = self.f(px, self.wt), []; o = G.QTextOption(); o.setWrapMode(G.QTextOption.WrapAtWordBoundaryOrAnywhere)
        for part in t.split("\n"):
            q = G.QTextLayout(part, f); q.setTextOption(o); q.beginLayout(); raw = part.encode("utf-16-le")      # Qt считает знаки парами байтов, эмодзи - за два
            while (l := q.createLine()).isValid(): l.setLineWidth(room); a, n = l.textStart(), l.textLength(); out.append((raw[2 * a:2 * (a + n)].decode("utf-16-le", "replace"), l.naturalTextWidth()))
            q.endLayout()
        return out or [("", 0)]
    def tall(self):
        """Сколько места по высоте есть для карточки там, где она стоит."""
        r = (G.QGuiApplication.screenAt(self.at) if self.at is not None else None) or G.QGuiApplication.primaryScreen(); r = r.availableGeometry()
        return r.height() - 40 if self.at is None else (self.at.y() - r.top() if self.up else r.bottom() - self.at.y()) + 40
    def measure(self):
        if self.state == "сон": self.w_to, self.h_to = 52, 52; self.rows = (); return
        self.folded = False
        big = self.state in ("вопрос", "ответ", "знакомство"); room = self.WD - self.SIDE - 34; busy = self.state == "работаю"; self.wt = 500 if busy else 600; self.top_h, self.sub_px = (0, 18) if busy else (24 if self.head else 0, 15)      # делаю: сверху приглушённо то, что услышал, под ним крупно - что происходит сейчас
        for self.px in ((20, 16) if self.state in ("вопрос", "знакомство") else (18,) if not busy else (15,)):
            if self.state == "вопрос": self.wt = max((600, 500), key=lambda b: G.QFontMetricsF(self.f(self.px, b)).horizontalAdvance(self.main.replace("\n", " ")))      # то, что уйдёт, написано тоньше: строки меряем по более широкому шрифту, чтобы ничего не обрезать
            self.rows = self.wrap(self.main, self.px, room) if self.main else []; self.line = max(G.QFontMetrics(self.f(self.px, self.wt)).lineSpacing(), round(self.px * 1.36)); fit = max(1, int((self.tall() - 82) // self.line))
            if len(self.rows) <= fit: break
        if not big:                                              # что услышал и что делает - коротко, с многоточием; вопрос и ответ - целиком, не помещаются - прокручиваются
            fit = min(fit, 2 if busy else 4)
            if len(self.rows) > fit:                             # слушает - важнее конец фразы, делает - начало
                if self.state == "слушаю": self.rows = [("… " + self.rows[-fit][0], self.rows[-fit][1])] + self.rows[len(self.rows) - fit + 1:]
                else: last = self.rows[fit - 1][0].rstrip(); self.rows = self.rows[:fit - 1] + [(last.rsplit(" ", 1)[0].rstrip(" ,.") + "…", room)]
        self.sub_h = (38 if self.state == "вопрос" else self.sub_px + 9) if self.sub else 0
        self.w_to = min(self.WD, max(304, self.SIDE + max([w for _, w in self.rows] + [G.QFontMetrics(self.f(self.sub_px, 600)).horizontalAdvance(self.sub) + 30 if self.sub else 0]) + 30))
        self.text_h = min(len(self.rows), fit) * self.line; self.h_to = max(68, 34 + self.top_h + self.text_h + self.sub_h); self.stretch(self.h_to)
    folded = False
    def fold(self, n, dt):
        """Слушает, а вокруг тихо: через несколько секунд карточка сворачивается в шар. Заговорили - раскрывается. Вопрос, ответ и работа не сворачиваются."""
        self.heard_for = self.heard_for + dt if self.level > 0 else 0.0
        if self.state != "слушаю": return
        if self.heard_for > 0.12: self.woke = n; self.folded and self.measure()
        elif not self.folded and n - self.woke > self.FOLD: self.folded = True; self.w_to = self.h_to = 52
    def rescue(self, *_):
        """Монитор отключили или поменялось разрешение: шар возвращается на видимый экран."""
        if self.at is None: return self.settle()
        r = [s.availableGeometry() for s in G.QGuiApplication.screens()]; self.drag(self.at) if any(x.contains(self.at) for x in r) else self.place()
    def rolled(self, n):
        """На сколько точек текст прокручен сейчас: пауза, ровный ход до конца, пауза, сначала."""
        over = len(self.rows) * self.line - self.text_h
        if over <= 0 or self.state not in ("вопрос", "ответ", "знакомство"): return 0.0
        speed = self.line * 1.4; t = (n - self.since) % (5 + over / speed); return max(0.0, min(over, (t - 2.5) * speed))
    HIGH, SIDE = 300, 80                                    # обычная высота окна; отступ текста от края карточки, где шар
    def stretch(self, h):
        """Окно по росту карточки. Обычно оно маленькое, больше - только на время длинного текста."""
        h = int(max(self.HIGH, h)) + self.PAD * 2
        if h == self.height(): return
        self.resize(self.WD + self.PAD * 2, h); self.drag(self.at) if self.at is not None else self.settle()

    def tick(self):
        n = time.time(); dt = min(0.1, n - self.t); self.t = n; k = 1 - math.exp(-dt * 11)
        if n > self.until: self.put("слушаю")
        self.fold(n, dt)
        self.w += (self.w_to - self.w) * k; self.h += (self.h_to - self.h) * k
        c, to = self.col, G.QColor(COL.get(self.state, "#ffffff")); self.col = G.QColor.fromRgbF(*[a + (b - a) * k for a, b in zip(c.getRgbF()[:3], to.getRgbF()[:3])])
        rest = self.state == "сон"; self.fade += ((0.8 if rest else 1.0) - self.fade) * k; ease = lambda was, to: was + (to - was) * (1 - math.exp(-dt * (26 if to > was else 7)))      # вспыхивает сразу, гаснет мягко
        self.lv = ease(self.lv, 0.0 if rest else min(1, self.level * 9)); self.out = ease(self.out, min(1, self.loud * 5) if n - self.said_at < 0.25 else 0.0)
        self.angle += dt * {"работаю": 150, "сон": 6, "слушаю": 24 + 150 * self.lv, "знакомство": 24 + 150 * self.lv}.get(self.state, 30 + 150 * self.out) if not rest else 0
        self.bars = self.bars[1:] + [self.lv * (0.55 + 0.45 * math.sin(n * 23) * math.sin(n * 7.3))]
        if self.height() > self.HIGH + self.PAD * 2 and max(self.h, self.h_to) <= self.HIGH: self.stretch(0)
        self.hand(n); still = rest and abs(self.w - self.w_to) < 0.5 and abs(self.h - self.h_to) < 0.5 and abs(self.fade - 0.8) < 0.01 and self.out < 0.01
        quiet = self.folded and self.lv < 0.02 and self.out < 0.02 and abs(self.w - self.w_to) < 0.5
        self.timer.setInterval(120 if still else 80 if quiet else 33 if self.state in ("вопрос", "ошибка") else 16)
        look = (round(self.w, 1), round(self.h, 1), round(self.fade, 2), self.col.rgb(), self.state, self.main, self.sub, self.head, self.lang, self.out > 0.02, self.height(), self.at, self.rolled(n))
        if look != self.look: self.update()
        elif not (still and self.still):                         # карточка та же - перерисовать только шар; спит - ничего
            _, _, cx, cy = self.geom(); self.update(QtCore.QRect(int(cx) - 54, int(cy) - 54, 108, 108))
        self.still, self.look = still, look

    def paintEvent(self, _):
        p = G.QPainter(self)
        try: self.draw(p)
        finally: p.end()
    def draw(self, p):
        p.setRenderHints(G.QPainter.Antialiasing | G.QPainter.SmoothPixmapTransform | G.QPainter.TextAntialiasing); p.setOpacity(self.fade)
        w, h, c, n = self.w, self.h, self.col, self.t; x, y, cx, cy = self.geom()
        box = QtCore.QRectF(x, y, w, h); tall = min(1, max(0, (h - 68) / 40)); rad = min(h / 2, 34 - 4 * tall); open_ = min(1, max(0, (w - 52) / 200)); ask = self.state == "вопрос"; talk = self.out > 0.02 and self.state not in ("вопрос", "ошибка", "сон")
        if open_ > 0:                                       # карточка: ровный цвет, тонкий край, мягкая тень снизу
            r = self.devicePixelRatioF(); key = (round(w, 1), round(h, 1), round(open_, 2), r)
            if self.shade[0] != key:                        # тень рисуется один раз на размер
                im = G.QPixmap(round((w + 44) * r), round((h + 48) * r)); im.setDevicePixelRatio(r); im.fill(Q.transparent); q = G.QPainter(im); q.setRenderHint(G.QPainter.Antialiasing); q.setPen(Q.NoPen); b = QtCore.QRectF(22, 18, w, h)
                for g in range(18, -4, -2): q.setBrush(G.QColor(10, 6, 30, round((3 + (18 - g) * 0.22) * open_))); q.drawRoundedRect(b.adjusted(-g, -g + 7, g, g + 7), rad + g, rad + g)
                q.end(); self.shade = key, im
            p.drawPixmap(QtCore.QPointF(x - 22, y - 18), self.shade[1])
            bg = G.QColor(ASK if ask else INK); bg.setAlphaF(open_); p.setBrush(bg); p.setPen(G.QPen(G.QColor(PINK), 2) if ask else G.QPen(G.QColor(255, 255, 255, int(30 * open_)), 1)); d = 1 if ask else 0.5; p.drawRoundedRect(box.adjusted(d, d, -d, -d), rad - d, rad - d)
        self.ball(p, cx, cy, 44 + 6 * open_, c, n, talk, open_)
        if open_ < 0.75 or self.state == "сон": return
        p.setOpacity(self.fade * (open_ - 0.75) * 4); side = self.SIDE + 4 * tall; tx = x + (28 if self.flip else side); right = x + w - (side if self.flip else 28); busy = self.state == "работаю"
        ink, soft = (G.QColor(DARK), G.QColor("#5A5276")) if ask else (G.QColor("#FFFFFF"), G.QColor("#B9B1DC"))
        top = y + (h - (self.top_h + self.text_h + self.sub_h)) / 2
        if self.top_h: self.steps(p, tx, top, right, soft)
        top += self.top_h; p.save(); p.setClipRect(QtCore.QRectF(tx - 2, top, right - tx + 6, self.text_h + 4), Q.IntersectClip); y0 = top - self.rolled(n) + (self.line - G.QFontMetricsF(self.f(self.px, 600)).height()) / 2; inside = ""
        said = (500, ink) if ask else (600, G.QColor("#CBBFF8")) if self.state == "знакомство" else None      # слова в кавычках: в вопросе - что именно уйдёт, в знакомстве - что сказать
        for i, (t, _) in enumerate(self.rows):
            ty = y0 + i * self.line; seen = -self.line < ty - top < self.text_h + self.line / 2
            if said: inside = self.words(p, tx, ty, t.rstrip(), self.px, (600, ink), said, inside, seen)
            elif seen: p.setFont(self.f(self.px, self.wt)); p.setPen(soft if busy else ink); p.drawText(QtCore.QRectF(tx, ty, self.WD, self.line + 2), int(Q.TextSingleLine | Q.AlignLeft | Q.AlignTop), t.rstrip())
        p.restore(); ty = top + self.text_h
        if ask and self.sub: self.mic(p, tx + 6, ty + 21); p.setFont(self.f(15, 500)); self.words(p, tx + 22, ty + 13, p.fontMetrics().elidedText(self.sub, Q.ElideRight, int(right - tx - 22)), 15, (500, soft), (700, G.QColor(DEEP)), "", True)
        elif self.sub: p.setFont(self.f(self.sub_px, 600 if busy else 400)); p.setPen(ink if busy else soft); p.drawText(QtCore.QRectF(tx, ty + 3, right - tx, self.sub_h), int(Q.AlignLeft | Q.AlignVCenter), p.fontMetrics().elidedText(self.sub, Q.ElideRight, int(right - tx)))
    def words(self, p, x, y, t, px, usual, quoted, inside, seen):
        """Строка, где слова в кавычках выделены. Кавычка может закрыться на следующей строке: возвращает ещё не закрытые."""
        for part in re.split(r"([«“„»”])", t):
            if part in ("»", "”") or part == "“" and inside[-1:] == "„": inside = inside[:-1]; look = quoted
            elif part in ("«", "„", "“"): inside += part; look = quoted
            else: look = quoted if inside else usual
            if part and seen: p.setFont(self.f(px, look[0])); p.setPen(look[1]); m = p.fontMetrics(); p.drawText(QtCore.QPointF(x, y + m.ascent()), part); x += G.QFontMetricsF(p.font()).horizontalAdvance(part)
        return inside
    def mic(self, p, x, y):
        """Микрофон рядом с тем, что можно ответить: отвечают голосом, нажимать нечего."""
        p.save(); p.setPen(Q.NoPen); p.setBrush(G.QColor(DEEP)); p.drawRoundedRect(QtCore.QRectF(x - 3, y - 8, 6, 10.5), 3, 3); p.setBrush(Q.NoBrush); p.setPen(G.QPen(G.QColor(DEEP), 1.6, Q.SolidLine, Q.RoundCap)); p.drawArc(QtCore.QRectF(x - 5.5, y - 6.5, 11, 11), 180 * 16, 180 * 16); p.drawLine(QtCore.QPointF(x, y + 4.5), QtCore.QPointF(x, y + 7.5)); p.restore()
    def steps(self, p, x, y, right, soft):
        """Шапка знакомства: подпись и две чёрточки, пройденные светлые."""
        p.setFont(self.f(14, 500)); p.setPen(soft); p.drawText(QtCore.QRectF(x, y, right - x, 18), int(Q.AlignLeft | Q.AlignVCenter), self.head.capitalize()); p.setPen(Q.NoPen)
        for i in range(2 if self.step else 0): p.setBrush(G.QColor("#CBBFF8" if i < self.step else "#453A72")); p.drawRoundedRect(QtCore.QRectF(right - 2 * 20 + 4 + i * 20, y + 7, 16, 4), 2, 2)
    def ball(self, p, cx, cy, d, c, n, talk, open_):
        """Шар и знак состояния вокруг него. Каждое состояние - своя форма: видно и без цвета, и когда карточка свёрнута."""
        s, lv = self.state, self.out if talk else self.lv; at = QtCore.QPointF(cx, cy); two = 2 * math.pi; ear = s in ("слушаю", "знакомство") and not talk; R = d / 2 + 4
        pen = lambda a, wd: G.QPen(G.QColor(c.red(), c.green(), c.blue(), int(a)), wd, Q.SolidLine, Q.RoundCap); arc = lambda r, a, span: p.drawArc(QtCore.QRectF(cx - r, cy - r, 2 * r, 2 * r), int(a * 16), int(span * 16))
        if open_ < 1 and s != "сон": p.setPen(Q.NoPen); b = G.QColor(INK); b.setAlphaF(0.86 * (1 - open_)); p.setBrush(b); p.drawEllipse(at, R + 7, R + 7)      # свёрнут: тёмная подложка, чтобы знак читался на светлом
        d *= 1 + (0.012 * math.sin(n * 2.2) if s != "сон" else 0) + 0.10 * lv; r = d / 2; q = QtCore.QRectF(cx - r, cy - r, d, d)
        p.drawPixmap(q, self.orb, QtCore.QRectF(self.orb.rect())); p.save(); p.translate(cx, cy); p.rotate(self.angle); g = QtCore.QRectF(-r, -r, d, d); p.drawPixmap(g, self.swirl, QtCore.QRectF(self.swirl.rect()))
        if lv > 0.02: p.setOpacity(p.opacity() * 0.75 * lv); p.setCompositionMode(G.QPainter.CompositionMode_Plus); p.drawPixmap(g, self.swirl, QtCore.QRectF(self.swirl.rect()))      # громче голос - ярче вихрь
        p.restore(); p.setBrush(Q.NoBrush)
        if s == "сон":                                      # веко: глаз закрыт
            ball = G.QPainterPath(); ball.addEllipse(at, r, r); lid = G.QPainterPath(); lid.moveTo(cx - r - 1, cy - r - 1); lid.lineTo(cx + r + 1, cy - r - 1); lid.lineTo(cx + r + 1, cy + r * 0.12); lid.quadTo(cx, cy + r * 0.95, cx - r - 1, cy + r * 0.12); lid.closeSubpath()
            p.fillPath(ball.intersected(lid), G.QColor(43, 34, 84, 242)); p.setPen(G.QPen(G.QColor(205, 210, 228, 230), 1.6, Q.SolidLine, Q.RoundCap)); e = G.QPainterPath(); e.moveTo(cx - r * 0.93, cy + r * 0.2); e.quadTo(cx, cy + r * 0.93, cx + r * 0.93, cy + r * 0.2); p.drawPath(e); p.setPen(G.QPen(G.QColor(205, 210, 228, 120), 1)); p.drawEllipse(at, r, r)
        elif talk:                                          # говорит: волны расходятся от шара
            for i in range(3): f = (n * 0.9 + i / 3) % 1; p.setPen(pen(230 * (1 - f) * min(1, 0.35 + lv), 2.4 - 1.2 * f)); p.drawEllipse(at, R - 2 + 8 * f, R - 2 + 8 * f)
        elif ear:                                           # слушает: лучи растут от громкости, голос расходится сверху вниз по обе стороны
            N, ring = 84, G.QPainterPath()                      # замкнутая нитка: в тишине почти ровная, от голоса идёт волнами
            for i in range(N + 1):
                k = i % N; j = k * 28 / N; q = min(j, 28 - j); lo = int(q); v = self.bars[-1 - lo] * (1 - q + lo) + self.bars[-1 - min(lo + 1, 25)] * (q - lo); a = two * k / N - math.pi / 2
                L = 0.6 + 0.6 * math.sin(k * two * 7 / N + n * 2) + 4.4 * max(0, v) * (0.55 + 0.45 * math.sin(k * two * 14 / N)); pt = QtCore.QPointF(cx + math.cos(a) * (R + L), cy + math.sin(a) * (R + L)); ring.lineTo(pt) if i else ring.moveTo(pt)
            p.setPen(pen(200 + 55 * min(1, lv), 2.2)); p.drawPath(ring)
        elif s == "работаю" and self.sub == tongues.tr("Думаю", self.lang):      # думает: три точки идут по кругу друг за другом
            p.setPen(Q.NoPen)
            for i in range(3): a = n * 2.4 - i * 0.5; p.setBrush(G.QColor(c.red(), c.green(), c.blue(), 255 - 65 * i)); p.drawEllipse(QtCore.QPointF(cx + math.cos(a) * (R + 2), cy + math.sin(a) * (R + 2)), 3.2 - 0.6 * i, 3.2 - 0.6 * i)
        elif s == "работаю":                                # делает: дуга с хвостом бежит по дорожке
            p.setPen(pen(46, 3)); p.drawEllipse(at, R + 1, R + 1)
            for i in range(10): p.setPen(pen(255 * (1 - i / 10) ** 1.4, 3)); arc(R + 1, -(n * 300 % 360) + i * 17, 17)
        elif s == "загрузка":                               # просыпается: кольцо из чёрточек загорается по кругу
            for i in range(12): p.setPen(pen(60 + 195 * max(0, 1 - ((n * 0.8 - i / 12) % 1) * 1.6), 2.6)); arc(R + 1, 90 - i * 30 - 8, -14)
        elif s == "вопрос": p.setPen(pen(255, 3)); p.drawEllipse(at, R + 1, R + 1); self.sign(p, at, r, "?")
        elif s == "ошибка": p.setPen(pen(255, 3)); [arc(R + 1, a, 62) for a in (59 + 90, 59 + 180, 59 + 270, 59)]; self.sign(p, at, r, "!")
        else: p.setPen(pen(150, 2)); p.drawEllipse(at, R + 1, R + 1)
    def sign(self, p, at, r, t):
        """Крупный знак на шаре: белый на тёмном круге."""
        p.setPen(Q.NoPen); p.setBrush(G.QColor(29, 23, 56, 215)); p.drawEllipse(at, r * 0.72, r * 0.72); p.setPen(G.QColor("#FFFFFF")); p.setFont(self.f(round(r * 1.02), 700)); p.drawText(QtCore.QRectF(at.x() - r, at.y() - r, 2 * r, 2 * r), int(Q.AlignCenter), t)
