"""Какое окно имел в виду Хозяин: «спотифай», «хром», «стрим», «тфт академи»."""
import re
import settings as S
KNOWN = {"стрим": r"twitch|kick\.com|stream|стрим|live|youtube", "браузер": r"chrome|edge|firefox|opera|brave", "игру": r"game|league|tft", "инстаграм": "instagram", "твиттер": r" / x\b|on x:|twitter", "ютуб": "youtube", "почту": "gmail|mail"}
def own_window(q, wins):
    """Открытое окно самой программы, названной на слух: «дискорд» - discord.exe. Заголовки не смотрим."""
    import commands
    b = commands.bones(q)
    return next(((h, t) for h, t, e in wins if len(b) >= 3 and commands.bones(e.replace(".exe", "")) == b), None)
def window(q, wins):
    import commands, routes
    q = commands.norm(q); q = "клод" if q in ("лод", "плод", "лот", "клод код") else q; app = commands.known_app(q)
    exe = (S.APPS.get(app) or (0, None))[1]
    for h, t, e in wins:
        if exe and e == exe: return h, t
    for h, t, e in wins:                                # сама программа важнее папки или страницы с её именем в заголовке
        if commands.norm(e.replace(".exe", "")) == q: return h, t
    if own := own_window(q, wins): return own
    rx = KNOWN.get(q) or KNOWN.get(app)
    if rx:
        for h, t, e in wins:
            if re.search(rx, t.lower()) or q == "браузер" and re.search(rx, e): return h, t
    best = max(((1.0 if q in commands.norm(t) else routes.score(q, t + " " + e.replace(".exe", "")), -i, h, t) for i, (h, t, e) in enumerate(wins)), default=None)
    return (best[2], best[3]) if best and best[0] >= 0.8 else None
