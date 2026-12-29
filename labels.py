"""Надписи программы на девяти языках. Лежат в labels.txt: их читает и установщик, пока Python ещё нет. Первая часть строки - русская, она же имя надписи.
Нет перевода - показывается украинский и пишется строка в журнал, но не русский."""
import os, re
import settings as S
ORDER = ("ru", "uk", "en", "es", "fr", "de", "it", "pl", "pt")
def table():
    try: L = open(os.path.join(S.HERE, "labels.txt"), encoding="utf-8-sig").read().splitlines()
    except OSError as e: print("надписи: нет labels.txt,", e, flush=True); L = []
    return {r[0]: dict(zip(ORDER, r)) for r in (l.split("|") for l in L if l and l[0] != "#")}
WORDS = table()
class Label(str):
    """Надпись с подстановками: помнит своё имя, поэтому переводится в любой момент. Читается как обычная русская строка - для журнала и памяти разговора."""
    key, args, parts, sep = "", (), (), ""
def W(key, *args):
    """W("Открываю {0}", "YouTube")"""
    x = Label(fill(key, args)); x.key, x.args = key, args; return x
def J(sep, parts):
    """Несколько надписей подряд: прогноз на неделю, «лимит. Сбросится в 15:00»."""
    x = Label(sep.join(map(str, parts))); x.parts, x.sep = tuple(parts), sep; return x
def fill(t, args, lang="ru"): return re.sub(r"\{(\d)\}", lambda m: str(to(args[int(m[1])], lang)) if int(m[1]) < len(args) else m[0], t)
def to(t, lang):
    """Надпись на нужном языке. Обычный текст (имя, слова человека) не меняется."""
    return t.sep.join(str(to(p, lang)) for p in t.parts) if getattr(t, "parts", ()) else L(t.key, lang, *t.args) if getattr(t, "key", "") else t
_told = set()
def L(key, lang=None, *args):
    """Готовый текст надписи. Русский появляется, только если просили именно русский."""
    lang = lang if lang in ORDER else "uk"; row = WORDS.get(key) or {}
    if not row and not re.search("[а-яёіїєґ]", key.lower()): return fill(key, args)      # «Claude Code»: переводить нечего
    if lang == "ru": return fill(key, args)
    t = row.get(lang)
    if not t:
        if (key, lang) not in _told: _told.add((key, lang)); print(f"надписи: нет перевода «{key}», {lang}", flush=True)
        t = row.get("uk") or "…"; lang = "uk"
    return fill(t, args, lang)
