"""Лента Твиттера: найти на снимке границы постов и поставить следующий пост целиком по центру.
Посты разделены тонкими линиями во всю ширину колонки, сама колонка - двумя вертикальными. По ним и меряем: клавиши и колесо «на глаз» режут посты."""
import time
import numpy as np

def edges(a):
    """Вертикальные линии почти через весь снимок, любого цвета в каждой строке: рамка выбранного поста перекрашивает край колонки. [(начало, конец)]"""
    b = a[len(a) // 7::5].astype(np.int16); W = a.shape[1]; d = lambda p, q: np.abs(p - q).max(2) >= 6; mid = b[:, 5:W - 5]; hit = np.zeros(W, bool)
    hit[5:W - 5] = (d(mid, b[:, :-10]) & d(mid, b[:, 10:])).mean(0) >= 0.6
    x = np.where(hit)[0]; return [(int(g[0]), int(g[-1])) for g in np.split(x, np.where(np.diff(x) > 3)[0] + 1) if 0 < len(g) <= 12]
def lines(a, known=None):
    """Снимок окна -> (левый край колонки, правый край, [высоты границ между постами, их может и не быть]) или None. Рамка вокруг выбранного поста - тоже граница.
    known - колонка с прошлого снимка: если она на месте, другую не ищем."""
    H, W = a.shape[:2]; a = a[:, :, :3]; E = edges(a); best = None; taken = set(); far = lambda p, q: np.abs(p.astype(np.int16) - q.astype(np.int16)).max(-1); t = 6
    for i, (l0, l1) in enumerate(E):
        for r0, r1 in E[i + 1:]:
            if not 380 <= r0 - l1 <= min(1700, W * 0.8) or l0 < 6 or r1 > W - 7 or r0 in taken: continue      # правый край уже занят колонкой пошире: это край картинки внутри неё
            pad = a[:, l1 + 4:l1 + 9].astype(np.int16); m = np.median(pad, axis=1)          # пустое поле слева: какого цвета фон на этой высоте
            if (np.ptp(pad[H // 6:], axis=1).max(-1) <= 6).mean() < 0.55: continue            # там картинка, это не край колонки
            taken.add(r0); z = a[:, l1 + 4:r0 - 3:5].astype(np.int16); c = np.median(z, axis=1); row = (np.abs(z - c[:, None]).max(2) <= 6).mean(1) >= 0.94
            row[:t] = row[-t:] = False; row[t:-t] &= (far(c[t:-t], m[:-2 * t]) >= 8) & (far(c[t:-t], m[2 * t:]) >= 8)      # отличается от фона и сверху, и снизу
            row &= (far(a[:, l0 - 5], c) >= 4) & (far(a[:, r1 + 5], c) >= 4)                    # кончается у краёв колонки, а не идёт дальше
            y = np.where(row)[0]; ys = [int(g[len(g) // 2]) for g in np.split(y, np.where(np.diff(y) > 3)[0] + 1) if 0 < len(g) <= 8]
            rank = (bool(known) and max(abs((l0 + l1) // 2 - known[0]), abs((r0 + r1) // 2 - known[1])) <= 5, min(3, sum(H * 0.12 < v < H * 0.97 for v in ys)), -abs((l0 + r1) / 2 - W * 0.45))      # посты - в середине страницы; длинный пост может не дать ни одной границы
            if best is None or rank > best[1]: best = (((l0 + l1) // 2, (r0 + r1) // 2, ys), rank)
    return best and best[0]

def brinks(pad):
    """Полоска фона слева от сообщений -> (низ шапки, верх нижней панели): там её цвет меняется надолго. Узор фона не мешает: сравниваем середины по 20 строк."""
    H = len(pad); M = np.median(np.lib.stride_tricks.sliding_window_view(pad, 20, axis=0), axis=-1); hop = np.zeros(H); hop[20:H - 19] = np.abs(M[20:] - M[:-20]).max(1)
    up = np.where(hop[:int(H * 0.35)] >= 5)[0]; low = np.where(hop[int(H * 0.65):] >= 5)[0]
    return int(up[-1]) - 10 if len(up) else 0, int(H * 0.65) + int(low[0]) + 10 if len(low) else H

def bubbles(a, known=None):
    """Канал Telegram: широкие плашки с общим левым краем и полосками фона между ними."""
    if not isinstance(a, np.ndarray) or a.ndim != 3 or a.shape[2] < 3: return None
    H, W = a.shape[:2]
    if H < 200 or W < 200: return None
    a = a[:, :, :3].astype(np.int16); far = lambda p, q: np.abs(p - q).max(-1); b = a[H // 6:H * 5 // 6:4]
    x = np.where((far(b[:, :-8], b[:, 8:]) >= 6).mean(0) >= 0.4)[0]
    if not len(x): return None
    edges = [int(g[0]) + 8 for g in np.split(x, np.where(np.diff(x) > 1)[0] + 1)]
    for e in edges:
        if e < 10 or e > W * 0.6 or e + 160 > W or known and abs(e - known[0]) > 5: continue
        pad = np.median(a[:, e - 7:e - 2], axis=1); side = np.median(a[:, e + 2:e + 7], axis=1); top, low = brinks(pad)
        if low - top < max(120, H * 0.4): continue
        contrast = far(pad, side); tol = max(3, min(14, float(np.percentile(contrast[top:low], 70)) / 2))
        paint = far(a[:, e + 14:W - 8:6], pad[:, None]) > tol
        gap = (contrast <= tol) & (paint[:, :23].mean(1) < 0.4)
        y = np.where(gap[top:low])[0] + top
        runs = [g for g in np.split(y, np.where(np.diff(y) > 3)[0] + 1) if len(g) >= 2]
        # Напротив промежутка видно другое сообщение справа: это переписка.
        if any(len(g) > 20 and (paint[g].mean(1) > 0.15).sum() > 15 for g in runs): continue
        starts = [top] + [int(g[-1]) + 1 for g in runs]
        ends = [int(g[0]) for g in runs] + [low]
        posts = [(y, z) for y, z in zip(starts, ends) if z - y >= 16 and paint[y:z, :23].mean() > 0.75]
        if len(posts) < (1 if known else 2): continue      # край списка чатов или сплошной фон
        if any(z - y >= 24 and (y, z) not in posts for y, z in zip(starts, ends)): continue
        return e, min(e + 480, W - 12), [top] + [y for y, z in posts if y > top + 3], low
    return None

def shift(a, b, near=None):
    """На сколько точек картинка колонки уехала вверх между снимками: сдвигаем один по другому и ищем совпадение."""
    H = min(len(a), len(b)); top = int(H * 0.85); best = None
    for m in range(-top, top + 1):
        d = float(np.abs(a[m:H] - b[:H - m]).mean() if m >= 0 else np.abs(a[:H + m] - b[-m:H]).mean()) + (0.002 * abs(m - near) if near is not None else 0)
        if best is None or d < best[0]: best = (d, m)
    return best[1]

class Feed:
    """grab() - снимок окна, scroll(px, x, y) - прокрутить: px > 0 вниз; x, y - где держать мышь."""
    tiny = 70                                                   # ниже этого постов не бывает (при колонке в 600 точек)
    fixed = False                                               # Telegram: низ шапки виден сразу
    foot = 0                                                    # высота панели внизу окна
    size = None
    def __init__(self, grab, scroll, log=lambda *a: None): self.grab, self.scroll, self.log = grab, scroll, log; self.k = 1.0; self.head = {}; self.last = None; self.pic = None; self.col = None
    def find(self, a):
        if not self.fixed: return lines(a, self.col)
        r = bubbles(a, self.col)
        if r and self.size is None: self.size = a.shape; self.foot = len(a) - r[3]      # один раз за просьбу: снимки должны быть одной высоты
        return r and r[:3]
    def look(self):
        """Снимок, когда страница остановилась. Картинку колонки помним: по ней меряем сдвиг."""
        old = None; end = time.time() + 1.2
        while True:
            try: a = self.grab()
            except Exception:
                if self.fixed: return None, None
                raise
            now = self.find(a); pic = None
            if self.fixed and (not now or self.size != a.shape): self.pic = None; return None, None
            if now and self.col and max(abs(now[0] - self.col[0]), abs(now[1] - self.col[1])) <= 5: now = (*self.col, now[2])      # рамка сдвигает край на точку-другую, колонка та же
            if now:
                self.col = now[:2]
                z = a[:len(a) - self.foot, now[0] + 5:now[1] - 4:2, :3].astype(np.float32).mean(2); n = z.shape[1] // 14; pic = z[:, :n * 14].reshape(len(z), n, 14).mean(2)
            calm = old is not None and now and old[0] and (now[2] == old[0][2] and len(now[2]) > 1 or old[1] is not None and pic.shape == old[1].shape and np.abs(pic - old[1]).mean() < 0.4)
            if calm or old is not None and not now and not old[0] and time.time() > end - 0.9 or time.time() > end: self.pic = pic; return a.shape, now
            old = (now, pic); time.sleep(0.06)
    def move(self, px, x, y, head):
        """Прокрутить и вернуть (на сколько уехало на самом деле, новые границы)."""
        was = self.pic; self.scroll(px / self.k, x, y); time.sleep(0.12); _, N = self.look()
        if not N or was is None or self.pic.shape != was.shape: return px, None
        if self.fixed and np.abs(was - self.pic).mean() < 0.4: return 0, N
        m = shift(was[head + 4:], self.pic[head + 4:], px)
        if abs(px) > 150 and 0.3 < m / px < 3: self.k = min(3, max(0.3, self.k * m / px))
        return m, N
    def go(self, d=1):
        """d = 1 следующий пост, -1 предыдущий. True, если пост встал на место."""
        if self.fixed: self.size = self.col = None
        shape, L = self.look()
        if not L: self.log("лента: границ не вижу"); return False
        H, W = shape[0] - self.foot, shape[1]; x0, x1, ys = L; s = (x1 - x0) / 600; key = (shape[0], W, x0, x1); small = self.tiny * s; gap = round(10 * s); px, py = x1 - round(7 * s), H // 2
        head = ys[0] if self.fixed else self.head.get(key) or next((y for y in ys if y < H * 0.3), round(H * 0.1))
        if self.fixed: px, py = x0 + 100, (head + H) // 2
        body = lambda: [y for y in L[2] if abs(y - head) > 3]; view = lambda: H - head
        last = self.last if self.last and self.last[0] == key and time.time() - self.last[2] < 900 else None
        def step(px_):
            """Прокрутить; заодно понять, какая линия стоит на месте: это низ шапки."""
            nonlocal L, head
            lim = view() * 0.7; px_ = max(-lim, min(lim, px_)); was = L[2]; m, N = self.move(px_, px, py, head)      # больше нельзя: снимки перестанут пересекаться
            if N is None or self.fixed and abs(m) < 3: raise LookupError
            L = N; stay = [y for y in L[2] if y < H * 0.35 and any(abs(y - b) <= 1 for b in was)] if abs(m) > 30 and not self.fixed else []
            if stay: self.head[key] = head = max(stay)
            return m
        try:
            top = next((y for y in body() if last and abs(y - last[1]) <= 5), None)                           # пост, который ставили в прошлый раз, ещё на месте
            if top is None: top = max((y for y in body() if head < y <= head + view() / 2), default=head)
            goal = None; tries = 0
            if d > 0:
                goal = next((y for y in body() if y > top + small), None)
                while goal is None and tries < 9:                # пост длиннее экрана: доехать до его конца
                    top -= step(view() * 0.7); tries += 1; goal = next((y for y in body() if y > max(top + small, head)), None)
            else:
                up = lambda: [y for y in body() if head < y < top - small]
                while not up() and tries < 9: top -= step(-view() * 0.6); tries += 1
                goal = max(up(), default=None)
            if goal is None: self.log("лента: соседнего поста не нашёл"); return False
            for _ in range(6):
                end = next((y for y in body() if y > max(goal, head) + small), None); h = end - goal if end else None
                to = head + (round((view() - h) / 2) if h and h <= view() - 8 else gap)      # влезает - по центру, длинный - от начала
                if abs(goal - to) <= 4: break
                goal -= step(goal - to); goal = min((y for y in body() if abs(y - goal) <= 12), key=lambda y: abs(y - goal), default=goal)
        except LookupError: self.log("лента: границы пропали"); return False
        if self.fixed and (abs(goal - to) > 12 or not any(abs(goal - y) <= 5 for y in body())): return False
        self.last = (key, goal, time.time()); end = next((y for y in body() if y > goal + small), None)
        self.log(f"лента: колонка {x0}-{x1}, шапка {head}, пост {goal}-{end or 'ниже экрана'} из {H}, шаг {self.k:.2f}"); return True

def chat(grab, scroll, log):
    """Плашки канала Telegram. Если снимок не удался, просьбу возьмёт Claude."""
    f = Feed(grab, scroll, log); f.fixed = True; f.tiny = 36; return f
