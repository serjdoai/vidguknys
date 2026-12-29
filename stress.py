"""Ударения для голосов. Правила, по которым голос читает, в украинском ставят их наугад: «запИсав», «лагОджу», неверно примерно каждое третье слово.
   В немецком неверно каждое двенадцатое («jEdoch» вместо «jedOch»), в русском - редкие, они в MORE. Остальные языки проверены по словарям, там ошибок почти нет.
   Файлы uk-stress.bin и de-stress.bin - только те слова, где правила ошибаются. Украинский составлен из словаря ukrainian-word-stress
   (лицензия MIT, Copyright (c) 2022 lang-uk, github.com/lang-uk/ukrainian-word-stress), немецкий - по ударениям из Викисловаря (kaikki.org).
   Жалоба «неправильное ударение в слове»: добавить слово в EXTRA, плюс стоит перед ударной буквой. EXTRA главнее словаря.
   Для русского и других языков - в MORE: язык, слово и на каком по счёту гласном звуке ударение."""
import os, re, sys, zlib
import numpy as np
V, N = "аеиіоуяюєїыэё", "aɛiɪouʌɔɐəeɑʊyæøœɒɚɜɝɞɤɨɯɵɶʉʏɘ"                            # гласные буквы и гласные звуки
WORD = r"[^\W\d_]+(?:['’ʼ`-][^\W\d_]+)*"
# слова с двумя возможными ударениями (берём то, что нужно в разговоре) и новые слова, которых нет в словаре
EXTRA = {w.replace("+", ""): sum(c in V for c in w[:w.index("+")]) + 1 for w in """знайд+у вимик+аю стор+інки лист+ом тр+охи п+еред з+араз дощ+у м+іста слов+а р+ечення прогр+ами том+у гр+оші ц+іни д+якую
прош+у зайд+и натиск+аю адр+еса адр+есу адр+еси р+уки прав+а д+обрий ус+і вс+і всьог+о усьог+о їхн+ій грош+ей ак+аунт ак+аунта ак+аунту ак+аунти ак+аунтів ак+аунті налаштув+ань інстагр+ам інстагр+амі тв+іттер тв+ітер тв+іттері тв+ітері
ют+уб ют+убі спотіф+ай репозит+орій скринш+от скринш+оти підтверд+и надісл+алося дослух+овую повтор+и телегр+ам телегр+амі відгукн+ись пос+илання
с+аме кол+и чом+у чом+усь нік+оли мен+е теб+е себ+е тоб+і соб+і якщ+о зн+ову б+ільше так+ож завжд+и пом+илка пом+илку пом+илки м+узика м+узику м+узики
запис+ав л+агоджу л+агодити уж+е відповід+аю укра+їнською повід+омлення повід+омлень над+іслане над+іслано надісл+ав відпр+авив н+абрано н+абране натисн+и
в+ийшло р+адий закр+ив перейш+ов з+айву вкл+адку пост+авив переймен+овував пом+ітив розч+ув л+аска ніч+ого вигляд+атиме скаж+и сказ+ав запит+ання повт+орні
розум+ію зверт+аєшся п+аузу тво+ю мо+ю теп+ер гот+ово ув+ага в+иправив зробл+ю зр+облено відкр+ив відкрив+аю закрив+аю прац+юю шук+аю знайш+ов
гар+азд д+обре нем+ає м+ожу м+ожеш х+очеш вікн+о п+існя в+имкнув увімкн+ув налаштув+ання бр+аузер в+ідео докум+енти заван+таження пог+ода хвил+ин""".split()}
MORE = {"ru": {"перед": 1, "берег": 1, "моему": 3, "твоему": 3, "своему": 3}, "de": {}}
_T = {}
def table(lang):
    if lang not in _T:
        f = os.path.join(os.path.dirname(os.path.abspath(__file__)), lang + "-stress.bin")
        a = np.fromfile(f, np.uint8) if os.path.exists(f) else np.zeros(0, np.uint8); n = len(a) // 5
        _T[lang] = a[:n * 4].view("<u4"), a[n * 4:]
    return _T[lang]
def syllable(w, lang="uk"):
    """На каком по счёту гласном ударение, если правила голоса ставят его неверно. None - поправлять нечего."""
    w = re.sub("['’ʼ`]", "'", w.lower())
    if lang != "de" and sum(c in V for c in w) < 2: return None
    if lang == "uk" and w in EXTRA: return EXTRA[w]
    if w in MORE.get(lang, {}): return MORE[lang][w]
    keys, at = table(lang); h = zlib.crc32(w.encode()); i = int(np.searchsorted(keys, np.uint32(h)))
    return int(at[i]) if i < len(keys) and keys[i] == h else None
def move(ph, n):
    """Переставить ударение в звуках одного слова на гласный номер n."""
    out, k = [], 0
    for c in ph:
        if c in "ˈˌ": continue
        if c in N: k += 1; out += ["ˈ"] if k == n else []
        out.append("ɛ" if c == "ə" and k == n else c)            # ударного «ə» не бывает: Hotel, seitdem
    return out if k >= n else ph
def fix(raw, text, lang="uk"):
    """Звуки фразы с верными ударениями. raw - чем голос превращает текст в звуки."""
    text = re.sub(r"(?<=[^\W\d_])['’`](?=[^\W\d_])", "ʼ", text.replace("\u0301", "")); text = re.sub(r"(?<=\d):(?=\d\d)", " ", text)
    got = raw(text); toks = re.findall(rf"{WORD}|\d+", text)
    if not any(syllable(w, lang) for t in toks for w in t.split("-")): return got
    groups = sum(len(words(s)) for s in got); size = [1 if not t[0].isdigit() else sum(len(words(s)) for s in raw(t)) for t in toks]
    if sum(size) != groups:                                    # правила склеили или разбили слова: читаем каждое отдельно
        size = [sum(len(words(s)) for s in raw(t)) for t in toks]
        if sum(size) != groups: return got
    plan = [syllable(t, lang) if s == 1 else None for t, s in zip(toks, size) for _ in range(s)]; i = 0; out = []
    for s in got:
        new = []
        for g in split(s):
            if g != [" "] and any(c not in " .,!?:;-–—()\"«»" for c in g): new += move(g, plan[i]) if plan[i] else g; i += 1
            else: new += g
        out.append(new)
    return out
def split(s):
    """Звуки предложения по словам, пробелы отдельно."""
    out = [[]]
    for c in s:
        if c == " ": out += [[c], []]
        else: out[-1].append(c)
    return [g for g in out if g]
def words(s): return [g for g in split(s) if g != [" "] and any(c not in " .,!?:;-–—()\"«»" for c in g)]
def native(voice, lang="uk"):
    """Научить голос Piper ставить ударения по словарю."""
    raw = voice.phonemize; voice.phonemize = lambda text: sys.modules[__name__].fix(raw, text, lang); return voice      # через модуль: исправленное ударение звучит сразу, без перезапуска
