"""Правила согласия: что помощник не делает без «да» Хозяина. Самопочинка этот файл менять не может.
Проверка стоит у самой мыши и клавиатуры (Keeper), поэтому работает, каким бы кодом до них ни дошли.
  verdict - что значит ответ;  judge - что услышали модели;  сам слух для ответа - в answer.py, сами нажатия - в touch.py;
  drafts - набранное и не отправленное;  permit - одно разрешение на одно нажатие: этот текст, этот чат, эта кнопка."""
import difflib, functools, re, time
from pathlib import Path
import settings as S, touch
__all__ = ["ASK", "UNDOABLE", "SEARCH", "SENDS", "WRITE", "READ", "WHERE", "RISK", "reads_only", "Consent", "Keeper"]

# ---------------------------------------------------------------- что значит ответ
_L = str.maketrans("іїєґыэё", "ииегиее")
def flat(t):
    """Строчные буквы без знаков; украинские и русские пишутся одинаково: «ні» = «ни»."""
    t = re.sub(r"[\u0300\u0301\u200b-\u200f]", "", t.lower().replace("’", " ").replace("'", " "))
    t = re.sub(r"(?<=[а-яіїєґ])i|i(?=[а-яіїєґ])", "і", t).translate(_L).replace("ъ", "")
    return " ".join(re.sub(r"[^\w]|_", " ", t).split())
def _any(t): return "(?:" + "|".join(sorted({flat(x) for x in t.split("|")}, key=len, reverse=True)) + ")"
# отказ или «подожди» в любом месте фразы: такой ответ согласием не бывает
NOT = re.compile(rf"\b(?:{_any('нет|не|неа|нєа|нету|ні|ни|нє|нi|немає|нема|никогда|ніколи|нельзя|отмена|отмени|отменить|отменяй|отставить|скасуй|скасувати|скасовую|відміна|відміни|відбій|стоп|стой|стій|стоять|постой|постривай|стривай|подожди|подождите|подожди ка|погоди|погодь|обожди|жди|ждем|чекай|почекай|зачекай|зачекайте|заждіть|зажди|минуту|минутку|хвилину|хвилинку|секунду|секундочку|позже|попозже|потом|пізніше|потім|згодом|рано|зарано|пока|поки|сначала|спочатку|спершу|сперва|передумал|передумала|передумав|хватит|досить|годі|перестань|если|якщо|когда|коли|завтра|вечером|ввечері|против|проти|no|nope|nah|not|none|dont|don|never|cancel|stop|wait|hold|later|maybe later|moment|minute|second|cannot|cant|can t|won t|wont|shouldn|wouldn|isn|doesn|didn|abort|before|until|unless|after|first|yet|if|when|tomorrow|nein|nicht|kein|warte|halt|spater|non|pas|ne|attends|attend|arrete|nie|czekaj|poczekaj|stoj|nao|não|espera|espere|aspetta|nunca|ni|nee|net|nyet|todavia|ancora|aun')})\b")
# «да» - только на языках самого человека: для говорящего по-украински «si» и «ja» - ослышка, а не согласие. Отказ понимаем на любом
YES = {"ru": "да|ага|угу|давай|конечно|подтверждаю|согласен|согласна|хорошо|окей|ок|разрешаю|можно|делай", "uk": "так|ток|tak|ага|угу|давай|окей|ок|авжеж|звичайно|звісно|підтверджую|згоден|згодна|добре|гаразд|дозволяю|можна|роби",
       "en": "yes|yeah|yep|yup|ok|okay|sure|confirm|confirmed|of course|go ahead|do it", "es": "sí|si|claro", "fr": "oui", "de": "ja|jawohl", "it": "sì|si|certo", "pl": "tak|jasne|zgoda", "pt": "sim|claro"}
@functools.lru_cache(16)
def _yes(langs): return _any("|".join([YES[l] for l in langs if l in YES] + ["яс|йес|ес"] * ("en" in langs)))      # «yes» русскими буквами: так его пишет первая модель
def _sound(t): return "".join({**dict(zip("abcdefghijklmnopqrstuvwxyzіїєґ", "а б к д е ф г х и дж к л м н о п к р с т у в в кс и з и и е г".split())), "щ": "ш"}.get(c, c) for c in t)      # латиница по звуку: «vitrovly» и «відправляй» - одно слово, услышанное двумя моделями
def _alike(a, b): return max(difflib.SequenceMatcher(None, a, b).ratio(), difflib.SequenceMatcher(None, _sound(a), _sound(b)).ratio())
_ONLY = {flat(w) for w in "так ток tak кажу авжеж звичайно звісно підтверджую згоден згодна добре гаразд дозволяю можна роби надсилай надішли надсилайте надішліть відправляй відправ відправте натискай натисни видаляй видали виконуй перенось завантажуй вимикай вимкни перезавантажуй перезавантаж присипляй приспи".split()} | {flat(w) for l in ("es", "fr", "de", "it", "pl", "pt") for w in YES[l].split("|")}
def foreign(t): return bool(re.search("[іїєґ]", t.lower())) or bool(set(flat(t).split()) & _ONLY)      # ответ на языке, который хорошо слышит только вторая модель
_VERB = {"send": _any("насилай|насылай|надсылай|отправляем|отправим|давайте отправим|відправляємо|отправляй|отправь|отправляйте|отправьте|шли|надсилай|надішли|надсилайте|надішліть|відправляй|відправ|відправте|send|envíalo|envialo|mándalo|mandalo|envoie|envoie le|schick es|abschicken|invia|invialo|wyślij|envia|envie"),
         "press": _any("нажимай|нажми|жми|натискай|натисни|тисни|press|click"),
         "del": _any("удаляй|удали|видаляй|видали|delete|remove"),
         "do": _any("выполняй|выполни|запускай|переноси|перенеси|скачивай|скачай|качай|виконуй|виконай|перенось|завантажуй|завантаж|run|move|download"),
         "open": _any("открывай|открой|запускай|запусти|включай|включи|разрешаю|відкривай|відкрий|вмикай|увімкни|дозволяю|open|open it|launch it|turn it on|ábrelo|abrelo|abre|actívalo|activalo|ouvre|ouvre le|active le|öffne|offne|schalt ihn ein|aprilo|apri|attivalo|otwórz|otworz|otwieraj|włącz|wlacz|abre o|ativa"),
         "off": _any("выключай|выключи|вырубай|отключай|вимикай|вимкни|вирубай|shut it down|shut down|turn it off|turn off|power off|apágalo|apagalo|apaga|éteins le|eteins le|éteins|eteins|fahr ihn herunter|schalt ihn aus|mach ihn aus|ausschalten|herunterfahren|spegnilo|spegni|wyłącz go|wylacz go|wyłącz|wylacz|wyłączaj|desliga o|desliga|desligar"),
         "boot": _any("перезагружай|перезагрузи|перезапускай|перезапусти|перезавантажуй|перезавантаж|restart it|restart|reboot it|reboot|reinícialo|reinicialo|reinicia|redémarre le|redemarre le|redémarre|redemarre|starte ihn neu|starte neu|neu starten|neustarten|riavvialo|riavvia|uruchom ponownie|zrestartuj|reinicia o"),
         "nap": _any("усыпляй|усыпи|присипляй|приспи|put it to sleep|suspéndelo|suspendelo|suspende|mets le en veille|mets en veille|versetze ihn in den ruhezustand|sospendilo|sospendi|uśpij go|uspij go|uśpij|uspij|suspende o")}
_THING = _any("его|ее|их|ему|ей|им|это|сообщение|уже|сейчас|можешь|його|її|йому|їй|це|повідомлення|вже|зараз|компьютер|комп’ютер|комп|ноутбук|computer|the computer|el ordenador|l’ordinateur|den computer|il computer|komputer|o computador|it|this|that|the message|now|him|her|them")      # только после глагола: «так, это...» - начало другой фразы
_KIND = _any("пожалуйста|спасибо|спасибо за это|спасибо большое|большое спасибо|будь ласка|дякую|дякую за це|дуже дякую|щиро дякую|будь добр|будь добра|можешь|можеш|в целом|в цілому|все верно|все правильно|все вірно|please|thanks|thank you|por favor|bitte|prosze|merci|grazie")
_SURE = _any("точно|верно|правильно|вірно|можешь|можеш|можно|можна|конечно")
_HEAD = _any("ну|клод|claude|же|ж|вот|от|кажу ж")
_SAID = rf"(?:{_any('я')} )?(?:{_any('ж|же|тебе|тобі|уже|вже')} )*{_any('кажу|говорю|сказал|сказала|сказав|повторяю|повторюю')}(?: {_any('ж|же|тебе|тобі|уже|вже')})*|i (?:already )?(?:said|say|told you)"
_EDIT = re.compile(rf"\b(?:{_any('замени|поменяй|исправь|измени|перепиши|напиши|добавь|допиши|убери|сотри|стереть|удали|впиши|вставь|вместо|очисти|сверни|закрой|открой|заміни|зміни|поміняй|виправ|додай|допиши|прибери|зітри|видали|встав|замість|очисть|згорни|закрий|відкрий|replace|change|fix|rewrite|write|add|remove|delete|erase|instead|close|minimize|open')})\b"
                   r"|спраш|переспр|пита[йт]|перепит|\basking\b")
_STYLE = re.compile(rf"\b(?:{_any('короче|покороче|коротше|скорочено|скороти|сократи|длиннее|довше|подробнее|детальніше|докладніше|теплее|потеплее|тепліше|мягче|помягче|м’якше|вежливее|повежливее|ввічливіше|чемніше|официальнее|официально|официальный|офіційніше|офіційно|формальнее|формальніше|деловой|діловіше|проще|попроще|простіше|веселее|веселіше|дружелюбнее|дружніше|приязніше|строже|суворіше|по другому|по іншому|інакше|иначе|shorter|shorten|briefer|longer|warmer|softer|nicer|kinder|politer|more polite|formal|friendlier|simpler|rephrase|reword|más corto|más breve|más largo|más cálido|más cariñoso|más formal|más amable|más sencillo|plus court|plus long|plus chaleureux|plus doux|plus formel|plus poli|plus simple|kürzer|länger|wärmer|herzlicher|freundlicher|höflicher|förmlicher|formeller|einfacher|più breve|più corto|più lungo|più caldo|più caloroso|più formale|più gentile|più semplice|krócej|krótszy|dłużej|cieplej|cieplejszy|grzeczniej|uprzejmiej|formalnie|formalniej|prościej|mais curto|mais breve|mais longo|mais caloroso|mais carinhoso|mais formal|mais simpático|mais educado|mais simples')})\b")      # «коротше», «тепліше»: переписать, показать и спросить снова. Согласием это не бывает никогда
_BUT = re.compile(r"\S (?:но|але|but|только|тилки|лише|only) \S")      # «да, но со смайликом»
_FOREIGN = re.compile(r"(?:(?:yeah|yep|yup|yes|ok|okay|sure) ?)+")      # чем модели чаще всего записывают шум и чужой звук
_DEAF = re.compile(rf"\bти (?:меня |мене )?(?:{_any('опять|снова|знову|же|ж|вообще')} )*не {_any('слышишь|слышал|слышала|услышал|услышала|расслышал|расслышала|чуєш|чув|чула|почув|почула|розчув|розчула')}(?: (?:меня|мене))?\b")
_DOUBT = re.compile(rf"\b{_any('когда|если|разве|зачем|почему|что|чтобы|чтоб|как|будто|думаешь|кто|он|она|они|то|или|коли|якщо|хіба|чому|навіщо|що|щоб|як|наче|думаєш|хто|він|вона|вони|чи|або|говорит|пишет|ответил|ответила|каже|пише|відповів|відповіла')}\b")
def insists(f):
    """«Ты меня игнорируешь, я говорю да»: ворчит, но прямо повторяет своё «да». Только в конце фразы, только от первого лица, без вопроса, сомнения и чужих слов."""
    f = " ".join(_DEAF.sub(" ", f).split())
    return len(f.split()) <= 9 and not (NOT.search(f) or _EDIT.search(f) or _STYLE.search(f) or _BUT.search(f) or _DOUBT.search(f)) and bool(re.fullmatch(rf"(?:\S+ ){{0,4}}я (?:{_any('ж|же|тебе|тобі|уже|вже')} )*{_any('кажу|говорю|сказал|сказала|сказав|повторяю|повторюю')}(?: {_any('ж|же|тебе|тобі|уже|вже')})* (?:да|так)", f))
def kinds(q):
    """Какие глаголы отвечают на этот вопрос: «да, удали» на «Отправить?» - не согласие."""
    for n, r in (("open", "открывать"), ("open", "включить доступ"), ("send", "отправить"), ("do", "перенести"), ("off", "выключить (?:компьютер|помощника)"), ("boot", "перезагрузить компьютер"), ("nap", "усыпить компьютер")):
        if re.match(rf"\W*{r}\b", q, re.I): return {n}      # слова внутри сообщения и имени файла - не вопрос: «да, удали» на «Отправить «я удалил файл»?» не согласие
    k = {n for n, r in (("send", r"^\W*отправ|«[^»]*(отправ|надісл|відправ|send|submit|post|publish|опублик)"), ("press", r"^\W*нажать"), ("del", r"удал|видал|delete|remove")) if re.search(r, q, re.I)}
    if "del" in k: k.discard("send")                                                # «Нажать «Удалить отправленные»?»: «отправь» удаления не разрешает
    return k or {"do"}
def refuses(t): return bool(NOT.search(flat(t)))
def verdict(t, q="Отправить"):
    """True - согласие: только целиком разрешённая фраза. False - отказ или «подожди». (текст, False) - сказал, что сделать вместо. None - непонятно, переспросить."""
    f = flat(t); n = len(f.split())
    if not f: return None
    if insists(f): return True
    if NOT.search(f): return (t, False) if _EDIT.search(f) or _STYLE.search(f) or n > 5 else False
    if _STYLE.search(f): return (t, False)
    verb = "|".join(_VERB[k] for k in sorted(kinds(q))); yes = rf"(?:{_yes(tuple(S.LANGS))})(?: {_SURE})*|(?:{verb})(?: {_THING})*"; yes += rf"|{_any('можешь|можеш|можно|можна')} (?:{_KIND} )*{_any('отправить|отправлять|надіслати|надсилати|відправити|відправляти')}(?: {_THING})*" if "send" in kinds(q) else ""
    if n <= 9 and f.split()[-1] not in ("ну", "вот", "от") and re.fullmatch(rf"(?:(?:{yes}|{_SAID}|{_HEAD}|{_KIND}) )+", f + " ") and re.search(rf"(?:^| )(?:{yes})(?: |$)", f): return True
    return (t, False) if n > 1 and (_EDIT.search(f) or _BUT.search(f)) else None
def named(t, q="Отправить"):
    """Согласие вместе с самим делом: «так, надсилай», а не одно «так». Такое случайно из чужого видео не прозвучит."""
    return verdict(t, q) is True and bool(re.search(rf"(?:^| )(?:{'|'.join(_VERB[k] for k in sorted(kinds(q)))}|делай|роби|do it)(?: |$)", flat(t)))
def says_wipe(t):
    """Просит стереть набранное. «Не удаляй» - не просит."""
    return bool(re.fullmatch(r"(?:(?:нет|ни|no|пожалуйста|будь ласка|please) )*(?:удали|сотри|убери|очисти|стереть|удалить|видали|зитри|прибери|очисть|erase|delete|remove)"
                             r"(?: (?:все|усе|ето|етот|ети|его|це|цей|його|набранное|написанное|набране|написане|сообщение|повидомлення|черновик|чернетку|текст|it|all|everything|the message|the draft)){0,2}"
                             r"(?: (?:пожалуйста|будь ласка|please))?(?: (?:и|а|потом|затем|потим|тоди)(?: (?!.*\b(?:только|тилки|лише|лишь|кроме|крим|остав|залиш|последн|останн|перв|перш|слово|слова|not|only|last|except)\w*)\S+){1,8})?", flat(t)))      # «удали сообщение и усни»
def says_send(t):
    """«Отправь» отдельной просьбой: согласие на то, что уже набрано и видно на экране. Одно «да» здесь ни о чём не говорит."""
    f = flat(t); return verdict(t) is True and bool(re.search(rf"\b{_VERB['send']}\b", f))

def judge(heard, q="Отправить", mask=None, lang=None):
    """Один ответ, услышанный несколькими моделями. True - только если никто не услышал другого; "" - это был не ответ. mask - слова, которые в этот миг говорил сам помощник, lang - язык разговора."""
    own = [flat(x) for x in mask or () if flat(x)]; V = []; shaky = False
    for t in heard:
        f = " ".join(w for w in flat(t).split() if not own or w not in own and not difflib.get_close_matches(w, [o for o in own if len(o) > 3], 1, 0.75)) if own else flat(t)
        if not f: shaky |= bool(NOT.search(flat(t))); continue
        v = verdict(t if not own else f, q)
        if v is True and own and (NOT.search(flat(t)) or _EDIT.search(flat(t)) or _STYLE.search(flat(t)) or _BUT.search(flat(t))): v = None      # отказ или правку вычеркнули вместе со своими словами: не верим
        V.append((f, v))
    if not V or mask and len(V) < 2: return ""                              # пока говорил сам, расслышала одна модель: это эхо
    lead = verdict(heard[-1], q) if len(heard) > 2 and not mask and foreign(heard[-1]) else None      # ответ не по-русски и не по-английски: главная - вторая модель
    if lead is False or isinstance(lead, tuple): return lead
    yes = [f for f, v in V if v is True]; no = any(v is False for _, v in V); more = next((v for _, v in reversed(V) if isinstance(v, tuple)), None)
    if yes and not no and not more:
        if mask and any(not flat(t) for t in heard[:2]): return ""                   # говорит сам, а одна из двух главных моделей не расслышала ничего: 30.12 так «yeah» из чужого звука отправило сообщение. Настоящее «да» слышат обе
        if lang not in (None, "en") and all(_FOREIGN.fullmatch(f) for f in yes): return "" if mask else None      # разговор не по-английски, а «да» услышано только английское: не верим
    if yes and (no or more or shaky): return None                                    # одна модель услышала «да», другая - нет
    if no: return False
    if more: return more
    if not yes or mask and len(yes) < 2: return None
    if any(re.search(r"(?:не|ни|нет|нит|no|not|ne|ni)$", f.replace(" ", "")) for f, v in V if v is None): return None      # «такни», «данет»: отказ слипся с «да»
    if lead is True:                                                                # вторая ясно слышит «так», остальные - похожее бессмысленное слово
        top = flat(heard[-1]); odd = [f for f, v in V if v is None]
        least = 0.7 if len(odd) > 1 and len(set(odd)) == 1 else 0.5              # обе русские модели услышали одно и то же другое: верим «так», только если это почти оно
        return True if all(len(f.split()) <= len(top.split()) + 1 and _alike(f.replace(" ", ""), top.replace(" ", "")) >= least for f in odd) else None
    top = max(yes, key=len).replace(" ", "")
    if len(top) < 4 and any(v is None for _, v in V): return None                    # «да» и «дам»: такие короткие слова на глаз не сравниваем, каждая модель должна услышать ясно
    for f in (f.replace(" ", "") for f, v in V if v is None):
        if mask or abs(len(f) - len(top)) > (1 if len(top) < 6 else 2) or len(top) < 6 and len(yes) < 2 or difflib.SequenceMatcher(None, f, top).ratio() < (0.6 if len(yes) > 1 else 0.7): return None      # не похоже на то же слово: значит, услышано другое
    return True

# ---------------------------------------------------------------- что без спроса нельзя

ASK = re.compile(r"отправ|надісл|удал|видал|купить|купи|оплат|заказать|опублик|поделит|подписат|отписат|подтверд|позвон|выйти из|установить|разреш|заверш\w* работ|завершення робот|перезагруз|перезавантаж|(?:выключ|вимкн)\w* комп|"
                 r"\bshut ?down\b|^\W*(?:restart|reboot)\W*$|\b(send|delete|remove|buy|pay|checkout|order now|place order|publish|post|share|follow|unfollow|subscribe|submit|confirm|call|log ?out|sign ?out|install|allow|enviar|eliminar|comprar|pagar)\b|"
                 r"відправ|надсилати|сплатити|заплатити|замовити|підтвердити|придбати|опублікувати|поділитися|підписатися|відписатися|зателефонувати|вийти з|встановити|дозволити|стерти|"
                 r"\b(?:заплатить|заказати|стереть|оформить заказ|оформити замовлення|purchase|place an order|order(?=\W*$)|pay now|unsubscribe|uninstall|erase|"
                 r"borrar|quitar|hacer (?:el )?pedido|realizar (?:el )?pedido|pedir|confirmar|publicar|compartir|suscribirse|llamar|cerrar sesión|instalar|permitir|reiniciar|apagar|"
                 r"envoyer|supprimer|effacer|acheter|payer|commander|confirmer|publier|partager|abonner|appeler|déconnexion|déconnecter|installer|autoriser|redémarrer|éteindre|"
                 r"senden|absenden|löschen|entfernen|kaufen|bezahlen|zahlen|bestellen|bestätigen|veröffentlichen|teilen|abonnieren|anrufen|abmelden|installieren|zulassen|herunterfahren|neu starten|"
                 r"invia|inviare|elimina|eliminare|cancella|rimuovi|compra|acquista|acquistare|paga|pagare|ordina|ordinare|conferma|confermare|pubblica|condividi|iscriviti|chiama|disconnetti|installa|consenti|riavvia|spegni|"
                 r"wyślij|usuń|skasuj|kup|zapłać|opłać|zamów|złóż zamówienie|potwierdź|opublikuj|udostępnij|subskrybuj|zadzwoń|wyloguj|zainstaluj|zezwól|uruchom ponownie|wyłącz komputer|"
                 r"excluir|remover|encomendar|fazer pedido|finalizar (?:pedido|compra)|partilhar|assinar|subscrever|desligar|terminar sessão)\b", re.I)
# В окнах администратора спрашиваем шире и на всех языках: кнопка там удаляет программы, форматирует диски, выключает защиту
GRAVE = re.compile(r"удал|видал|стереть|стерти|сн[ея]сти|очист|очищ|деинстал|деінстал|форматир|форматув|сброс|скин[уь]|скидання|отключ|выключ|вимкн|вимик|купить|купити|придбат|"
                   r"delet|remov|uninst|\berase|\bwipe|\bformat\b|\bclean|\bclear\b|\breset\b|disabl|turn off|switch off|\bbuy\b|purchas|"
                   r"elimin|borrar|quitar|desinst|format[ea][ar]|desactiv|restablec|compr[ae]|supprim|désinst|effacer|désactiv|réinitial|achet|lösch|entfern|deinst|formatier|deaktiv|ausschalt|zurücksetz|kaufen|"
                   r"rimuov|cancella\b|disinst|formatta|disattiv|ripristin|acquist|usu[ńw]|odinst|formatuj|wyłącz|zresetuj|wyczyść|\bkup\b|apagar|excluir|remover|desativ|desligar|\brepor\b", re.I)
POWER = re.compile(r"shutdown|(?:stop|restart)-computer|setsuspendstate|powrprof|psshutdown|\blogoff\b|exitwindows|win32shutdown|win32_operatingsystem\b.*\b(?:reboot|invoke)|\bpowercfg\b.*\bhibernate|standby", re.I | re.S)      # выключение, перезагрузка и сон компьютера: только direct.py, по прямой просьбе и после «да»
UNDOABLE = re.compile(r"надпис|текст|клип|кусок|фрагмент|переход|эффект|шкал|дорожк|таймлайн|timeline|clip|caption", re.I)      # внутри монтажа это отменяется Ctrl+Z
SEARCH = re.compile(r"file ?name|имя файла|ім.я файлу|nombre de archivo|search|поиск|найти|пошук|buscar|адрес|address|url|what do you want|что хотите", re.I)
SENDS = re.compile(r"\bsend|отправ|надісл|відправ|enviar|\b(?:envoyer|absenden|invia|inviare|wyślij|publier|publicar|pubblica|opublikuj|veröffentlichen|опублікувати)\b|самол[её]т|plane|submit|publish|опублик|tweet|твитнуть|\bpost\b|стрелк\w* вверх|галочк|\benter\b|➤|✓|безымян|без названия|неизвест", re.I)      # кнопки, которые могут отправить набранное
WRITE = re.compile(r"messag|сообщени|повідомл|mensaje|comment|коммент|reply|ответ|tweet|post", re.I)

# Эти команды только показывают информацию, их можно без вопросов. Всё остальное - с твоего «да».
READ = re.compile(r"\s*(Get-(ChildItem|Item|Process|Service|Volume|PSDrive|Date|ComputerInfo|CimInstance|StartApps|AppxPackage|NetAdapter|Disk|Partition)|Test-Path|"
                  r"Select-Object|Sort-Object|Measure-Object|Format-(Table|List)|Out-String)\b[^;&<>`$(){}\n]*", re.I)
_CMP = r"!?\$_(?:\.\w+)*(?:\s+-\w+\s+(?:'[^'|;&]*'|\$(?:true|false|null)|[\d.]+\w{0,2}))?"
WHERE = re.compile(rf"\s*(Where-Object|\?)\s*\{{\s*{_CMP}(?:\s+-(?:and|or)\s+{_CMP})*\s*\}}\s*", re.I)      # только сравнения, никаких команд внутри
def reads_only(c):
    """Команда только смотрит: каждая её часть - Get-..., Select-Object, фильтр. Знаки внутри кавычек команду не делят."""
    c = re.sub(r"'[^'\n]*'|\"[^\"$`\n]*\"", "'x'", c)
    return all(READ.fullmatch(x) or WHERE.fullmatch(x) for x in re.split(r"[|;\n]", c) if x.strip()) and bool(c.strip())
RISK = re.compile(r"remove-|\bdel\b|\brm\b|\brd\b|rmdir|erase|format-volume|clear-|uninstall|stop-|kill|disable-|set-itemproperty|\breg\b|shutdown|restart-|invoke-webrequest|\biwr\b|\birm\b|curl", re.I)

SAFE_TWICE = re.compile(r"\s*(start-process|set-volume|set-clipboard|start-sleep)\b[^;|&\n]*", re.I)      # такую команду можно повторять после одного «да»
HARMLESS = re.compile(r"поле|строк|смайл|эмодзи|емодз|emoji|\bgif\b|гиф|стикер|sticker|наклейк|скреп|влож|фото|картин", re.I)
CHATS = re.compile(r"telegram|whatsapp|discord|instagram|messenger|messages|viber|signal|slack|teams|skype|wechat|line\.exe|facebook|vk\b|вконтакте|сообщени|повідомл|чат|\bchat|direct|mail|почт|пошт", re.I)
TERMS = {"windowsterminal.exe", "cmd.exe", "powershell.exe", "pwsh.exe", "conhost.exe", "mintty.exe", "wezterm-gui.exe", "alacritty.exe"}      # Ctrl+C здесь прерывает работу
KNOWN = {"enter","space","tab","esc","backspace","up","down","left","right","pageup","pagedown","home","end","f5","f11","ctrl+a","ctrl+f","ctrl+l","ctrl+w","ctrl+t","ctrl+n","ctrl+z","ctrl+s","ctrl+e","ctrl+b","ctrl+i","ctrl+c","ctrl+v","ctrl+k","ctrl+0","ctrl+home","ctrl+end",
         "ctrl+tab","ctrl+shift+tab","shift+tab","alt+left","alt+right","j","k","win+d"}      # остальные сочетания (Alt+S, Delete) где-то отправляют или удаляют: на них нужен вопрос
def _bare(t, low=True): t = " ".join(re.sub(r"\(\d+\+?\)|[\u200e\u200f\u202a-\u202e\u2066-\u2069]|^\W+", " ", t or "").split()); return t.lower() if low else t

class Keeper:
    """Мышь и клавиатура для Claude. Клик по «Отправить» или «Удалить» и Enter с набранным сообщением сами спросят согласие, если его ещё не было."""
    def __init__(self, pc, brain): self.__dict__.update(raw=pc, brain=brain, real=isinstance(pc, touch.Touch)); pc.__dict__.update(guard=brain) if self.real else None
    def __getattr__(self, n): return getattr(self.raw, n)
    def __setattr__(self, n, v): setattr(self.raw, n, v)
    def click(self, x, y, clicks=1): act = ("click", int(x), int(y)); self.brain.gate(act); n = 1 if self.brain.taken else clicks; self.real and self.raw.allow(act, n); self.raw.click(x, y, n); self.brain.pressed(act)      # одно согласие - один клик
    def press(self, k, times=1):
        act = ("key", touch.plain_key(k)); one = act[1].split("+")[-1] in ("enter", "space") or act[1] not in KNOWN
        for _ in range(times if one else 1): n = 1 if one else times; self.brain.gate(act); self.real and self.raw.allow(act, n); self.raw.press(k, n); self.brain.pressed(act)

class Consent:
    permit = word = goal = taken = stale = loose = proof = None; addr = tabbed = sure_find = False; quiet_at = 0; gone = None
    def wire(self, confirm, on_answer, on_step):
        """Связь с ушами и окошком. Время, пока Хозяин думает над ответом, медленной работой не считается."""
        def ask(*a):
            t0 = time.time()
            try: return confirm(*a)
            finally: self.waited += time.time() - t0
        self.confirm, self.on_answer, self.on_step = ask, on_answer, on_step
    waited = 0.0
    def check(self):
        if self.stopped: raise RuntimeError("Хозяин сказал стоп")
    def app(self):
        try: return self.pc.active()[1]
        except Exception: return ""
    # --- набранное и не отправленное. Помним, пока не отправлено или не стёрто, сколько бы разговор ни шёл
    @property
    def typed(self): d = self.draft(); return d["text"] if d else ""
    @typed.setter
    def typed(self, t):
        if t: self.wrote(t, True)                               # пустая строка черновик не стирает: для этого есть forget и erased
    def place(self):
        """Где мы: окно, программа, заголовок. В заголовке Telegram - имя чата, у сайтов - название страницы."""
        try: h, t = self.pc.title() or (0, "")
        except Exception: h, t = 0, ""
        return h, self.app(), _bare(t)
    def named(self):
        """Заголовок окна с большими буквами: показать Хозяину имя чата как оно есть."""
        try: return _bare((self.pc.title() or (0, ""))[1], False)
        except Exception: return ""
    def draft(self):
        """Неотправленный текст в этом окне; если их несколько - из этого же чата."""
        h, app, t = self.place(); D = [d for d in self.__dict__.setdefault("drafts", []) if d["at"][0] == h or d["at"][1:] == (app, t)]
        return next((d for d in reversed(D) if d["at"][2] == t), D[-1] if D else self.loose if self.loose and self.loose["at"] == (h, app, t) else None)
    @staticmethod
    def near(a, b): return not a or not b or abs(a[0] - b[0]) < 300 and abs(a[1] - b[1]) < 25
    def wrote(self, text, whole=False, xy=None, who=None):
        """Записать набранное ДО набора: если печать сорвётся на середине, текст всё равно помним. whole - прежнее содержимое поля заменено."""
        p = self.place(); D = self.__dict__.setdefault("drafts", []); old = next((d for d in reversed(D) if d["at"] == p and self.near(d["xy"], xy)), None)
        if old: D.remove(old)
        D.append({"text": text if whole or not old else old["text"] + text, "at": p, "xy": tuple(xy) if xy else old and old["xy"], "who": self.who if who is None else who, "whole": whole or bool(old and old["whole"])})
        self.loose = None; self.gone = None if self.left() else self.gone; self.quiet_at = 0; self.word = None if not self.word or self.word["text"] != D[-1]["text"] else self.word
    def noticed(self, text):
        """Руки печатают, а черновик не записан и поиском это никто не назвал: запомнить самим, вдруг дальше кнопка отправки."""
        D = self.__dict__.setdefault("drafts", []); p = self.place()
        if self.addr or p[1] in S.EDITORS or any(" ".join(text.split()) in " ".join(d["text"].split()) for d in D if d["at"][0] == p[0]): return
        old = self.loose if self.loose and self.loose["at"] == p else None; self.loose = {"text": (old["text"] if old else "") + text, "at": p, "xy": None, "who": "", "whole": False}
    def looked_up(self, xy=None, sure=False):
        """Набрано в строку поиска, имя файла, число в монтаже: Enter здесь ничего не отправит. sure - так называется само поле, а не только в подписи Claude."""
        self.sure_find = sure; self.loose = None; d = self.draft(); self.quiet_at = 0 if d and d["xy"] and xy and self.near(d["xy"], xy) else self.place()[0] or -1
    def forget(self, text):
        """Маршрут набирал это в поиск, а не в сообщение."""
        D = self.__dict__.setdefault("drafts", []); d = next((d for d in reversed(D) if d["text"] == text), None)
        if d: D.remove(d); self.looked_up(sure=True)
    def left(self):
        """Нажали «отправить» в этом окне, а ушло ли - неизвестно: помним текст, пока не наберут новый."""
        return self.gone if self.gone and self.gone["at"][0] == self.place()[0] else None
    def erased(self):
        """Выделил всё и стёр: верим, только если поле и правда пустое."""
        d = self.draft()
        if d and self.near(d["xy"], getattr(self, "last", None)) and self.reads() == "": self.drafts.remove(d)
    def reads(self):
        """Что на самом деле в поле под курсором. None - прочитать нельзя."""
        if self.app() in TERMS: return None
        try: t = self.pc.grab()
        except Exception: return None
        return " ".join(t.split()) if isinstance(t, str) else None
    def ask_pc(self, what, *a):
        """Спросить у Windows, что там на самом деле. None - не узнать."""
        try: r = getattr(self.pc, what)(*a)
        except Exception: return None
        return r if isinstance(r, str) else None
    def mark(self, act):
        """Приметы места: адрес страницы (у сайтов это и есть чат) и настоящая кнопка под точкой."""
        return self.ask_pc("address"), self.ask_pc("button", *act[1:]) if act[0] == "click" else None
    # --- что нажимаем и можно ли без вопроса
    def risk(self, act):
        """(вопрос, отправит ли это набранное) или None - нажимать можно свободно."""
        return (self.risk_click(*act[1:]) if act[0] == "click" else self.risk_key(act[1])) or self.grave(act)
    def grave(self, act):
        """Опасная кнопка в окне администратора: согласие на сами окна дано при установке, а удаление и отключение спрашиваем каждый раз."""
        import pc as P
        if act[0] == "click":
            xy = tuple(act[1:]); g = self.goal if self.goal and self.goal["xy"] == xy else {}; e = min(self.h.items.values(), key=lambda e: abs(e["xy"][0] - xy[0]) + abs(e["xy"][1] - xy[1]), default=None)
            if g.get("kind") == "поле": return None
            real = self.ask_pc("button", *xy); names = [real if real and len(real) < 80 else "", g.get("name"), g.get("say"), g.get("what"), e["name"] if e and abs(e["xy"][0] - xy[0]) + abs(e["xy"][1] - xy[1]) < 40 else ""]
        elif act[1].split("+")[-1] in ("enter", "space"): xy = None; names = [e["name"] for e in self.h.items.values() if "[focused]" in e["meta"] and e["kind"] != "поле"]
        else: return None
        name = next((str(n) for n in names if n and GRAVE.search(str(n))), "")
        if not name: return None
        try: top = self.pc.active()[0]
        except Exception: return None
        try: under = xy and self.pc.under(*xy)
        except Exception: under = None
        return (f"Нажать «{name[:90]}»", False) if P.elevated(under or top) else None
    def beside(self, d, x, y):
        """Точка справа от поля с текстом, где у чатов кнопка отправки."""
        if d["xy"]: return abs(y - d["xy"][1]) < 60 and x > d["xy"][0] + 40
        try: l, t, r, b = self.pc.rect(); return y > b - 130 and x > (l + r) / 2
        except Exception: return True
    @staticmethod
    def button_risk(name, d):
        # «Удалить отправленные» нельзя превратить в вопрос «Отправить?».
        send = d and SENDS.search(name) and not ASK.search(SENDS.sub("", name))
        return f"Нажать «{name[:60]}»", bool(send)
    def risk_click(self, x, y):
        g = self.goal if self.goal and self.goal["xy"] == (x, y) else None; d = self.draft() or self.left()
        if g is None:
            e = min(self.h.items.values(), key=lambda e: abs(e["xy"][0] - x) + abs(e["xy"][1] - y), default=None)
            if e and abs(e["xy"][0] - x) + abs(e["xy"][1] - y) >= 40: e = None
            g = {"what": None, "name": e["name"] if e else "", "kind": e["kind"] if e else ""}
        what, name, kind = g["what"], g["name"], g["kind"]
        if what is None:                                        # элемент из списка. Список читает открытый код, поэтому название сверяем с настоящей кнопкой
            real = self.ask_pc("button", x, y); real = real if real and len(real) < 80 and real != name else None
            for name, kind in ((name, kind), *(((real, "кнопка"),) if real else ())):
                short = len(name.split()) < 4 and ASK.match(name.strip())
                if ASK.search(name) and (kind not in ("поле", "строка", "вкладка") or short and kind != "поле"): return self.button_risk(name, d)
                if d and kind not in ("поле", "строка", "вкладка") and (SENDS.search(name) or not name and (kind or self.beside(d, x, y))): return "Нажать " + (f"«{name[:60]}»" if name else "кнопку рядом с текстом"), True
            return None
        if kind == "поле" and not (SENDS.search(what) or ASK.search(what)) or kind == "поле" and re.search(r"поле|field|input", what, re.I): return None      # клик в поле перед набором
        real = self.ask_pc("button", x, y); real = real if real is None or len(real) < 80 else None      # подпись what придумал Claude, а это - название самой кнопки
        name = real or name; calm = HARMLESS.search(what) and real and not SENDS.search(real); say = str(g.get("say") or "")      # say - то же, что what, на языке разговора: показать Хозяину
        send = d and (SENDS.search(f"{what} {say} {name}") or len(what) < 4 or self.beside(d, x, y) and not calm)
        ask = ASK.search(say) or ASK.search(what) and not (self.app() == "capcut.exe" and UNDOABLE.search(what) and not ASK.search(re.sub(r"(удал|видал)\w*|delete|remove", "", what, flags=re.I))) or ASK.search(name)
        shown = what if not say else say if not ASK.search(what) or ASK.search(say) else f"{say} / {what}"      # перевод потерял опасное слово - показать оба
        return (f"Нажать «{(real if real and ASK.search(real) else shown)[:90]}»", bool(send)) if send or ask else None
    def risk_key(self, k):
        last = k.split("+")[-1]; focus = [e for e in self.h.items.values() if "[focused]" in e["meta"]]; live = next((e["name"] for e in focus if e["kind"] != "поле"), "")
        if last == "space": return (f"Нажать «{live[:60]}»", False) if ASK.search(live) else ("Нажать кнопку рядом с текстом", True) if self.tabbed and self.draft() else None
        if last != "enter" and k not in KNOWN: return f"Нажать «{k[:30]}»", bool(self.draft())
        if last != "enter" or self.addr: return None
        h, app, title = self.place(); d = self.draft(); field = next((e["name"] for e in focus if e["kind"] == "поле"), None); fresh = self.h.items is not self.stale
        if app == "telegram.exe" and getattr(self, "tg_ok", False) and title and " @ " not in title: return None      # чат закрыт: отправлять некуда, это выбор в поиске
        if ASK.search(live): return self.button_risk(live, d)
        if app in S.EDITORS and re.search(r"удал|видал|delete|remove", title): return f"Подтвердить в окне «{title[:60]}»", False
        if k == "enter" and self.note_page() and not WRITE.search(field or live): return None
        if self.quiet_at and self.quiet_at == (h or -1) and k == "enter" and self.calm_field(d, app, title): return None
        if d: return "Отправить", True
        if app in S.EDITORS or app == "spotify.exe": return None
        if fresh and field is not None: real = self.ask_pc("cursor"); return None if all(SEARCH.search(f) and not WRITE.search(f) for f in (field, real or field)) else ("Отправить", False)
        return None if fresh and live else ("Нажать Enter", False)      # что под курсором, неизвестно: спросить
    def calm_field(self, d, app, title):
        """Набирали в поиск. Верим, если так называется само поле; в чатах и рядом с черновиком незнакомое поле - повод спросить."""
        real = self.ask_pc("cursor")
        if self.sure_find: return not real or not WRITE.search(real) or bool(SEARCH.search(real))
        if real: return bool(SEARCH.search(real)) or not WRITE.search(real) and not d
        return not d and not CHATS.search(f"{app} {title}")
    def note_page(self):
        """Заметка или документ, и пишем не комментарий: Enter - это новая строка."""
        try: t = (self.pc.title() or (0, ""))[1]
        except Exception: return False
        return bool(re.search(S.NOTES, t, re.I)) and not re.search(r"коммент|comment|сообщен|messag|чат|chat|reply|ответ|\bai\b|\bии\b", f"{self.what} {self.who}", re.I)
    # --- спросить заранее (before_*) и сверить всё в последний миг (gate)
    def ask_first(self, act):
        self.permit = None; r = self.risk(act)
        if r: self.need(r[0], act=act, msg=r[1])
    def before_click(self, label, kind, xy): self.goal = {"xy": tuple(xy), "what": None, "name": label, "kind": kind}; self.ask_first(("click", *xy))
    def before_point(self, what, label, xy, say=""): self.goal = {"xy": tuple(xy), "what": what, "name": label, "kind": "", "say": say}; self.ask_first(("click", *xy))
    def before_type(self, xy, what=""): self.goal = {"xy": tuple(xy), "what": what, "name": "", "kind": "поле"}
    def before_key(self, k): self.ask_first(("key", k))
    def gate(self, act):
        """Стоит вплотную к нажатию. Разрешение одно и на одно действие: тот же текст, тот же чат, та же кнопка. Что-то изменилось - спросить заново."""
        for n in range(3):
            p, self.permit = self.permit, None; r = self.risk(act) or p and p["act"] == act and p["r"]; self.taken = None      # вопрос уже был - значит, сверяем, даже если повод исчез
            if not r: break
            if p and p["act"] == act and time.time() - p["t"] < 20 and p["at"] == self.place() and p["mark"] == self.mark(act) and (not p["d"] or self.reads() == p["snap"]) and (n or not self.pane_changed(p["look"])): self.taken = p; break
            if n == 2 or p and n: raise RuntimeError("Не нажато: текст, чат или окно меняются, пока спрашиваю. Посмотри screenshot и начни заново")
            self.need(r[0], act=act, msg=r[1])
        self.check()
    def pane_shot(self):
        """Само окно без нашей карточки, грубо. Нужно, только когда поле не прочитать: чат могли сменить, а заголовок остался прежним. None - не снять."""
        try: return self.pc.thumb(self.pc.picture())
        except Exception: return None
    def pane_changed(self, was):
        """Окно заметно изменилось, пока спрашивали: тогда спросить ещё раз."""
        if was is None: return False
        now = self.pane_shot(); return now is None or now.shape != was.shape or bool((abs(now - was).max(2) > 12).mean() > 0.03)
    def pressed(self, act):
        """Нажатие ушло: разрешение сгорело, отправленный черновик больше не черновик."""
        p, self.taken = self.taken, None; k = act[1] if act[0] == "key" else ""; d = p and p["d"]
        if d and (d in self.drafts or d is self.loose): self.drafts = [x for x in self.drafts if x is not d]; self.gone = d
        if k in ("enter", "esc", "ctrl+l", "ctrl+w"): self.loose = None
        self.addr = k in ("ctrl+l", "ctrl+t") and bool(self.pc.is_browser()) or self.addr and k in ("ctrl+a", "backspace", "left", "right", "home", "end")
        if act[0] == "click" or k in ("tab", "shift+tab", "ctrl+tab", "ctrl+shift+tab", "enter", "esc", "ctrl+w", "ctrl+t", "ctrl+n", "alt+left", "alt+right", "f5"): self.stale = self.h.items; self.quiet_at = 0
        self.tabbed = k in ("tab", "shift+tab") or self.tabbed and bool(k) and k != "esc"
    def in_field(self, d, act):
        """(что прочитано из поля, что показать Хозяину). Показываем то, что в поле на самом деле, а не то, что собирались напечатать."""
        real = self.reads(); want = " ".join(d["text"].split())
        if real is None or real == want: return real, want
        a, b = flat(real), flat(want)
        if real and len(real) <= 2 * len(want) + 600 and (a == b or b and b in a or a and a in b or difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() > 0.35): return real, real
        if act[0] == "click": raise RuntimeError("Не нажато: набранного текста под курсором нет, а страница могла сдвинуться. Посмотри screenshot, нажми на поле сообщения и только потом на кнопку")
        return real, None
    def need(self, q, show="", key=None, act=None, msg=False):
        """Спросить разрешение. msg - это отправит набранный текст. key - обычная безопасная команда: одно согласие действует на неё до конца разговора."""
        self.permit = None
        if key and key in self.agreed: return
        act = act or ("ask", q); g = self.left() if act[0] != "ask" and not self.draft() else None; r0 = (q, msg)
        if g and self.reads() == " ".join(g["text"].split()): self.drafts.append(g); self.gone = None; msg = True; q = "Отправить"      # в прошлый раз не ушло: текст всё ещё в поле
        d = self.draft() if msg else None; at = self.place(); mark = self.mark(act); snap = text = look = say = None      # say - что произнести, если не сам вопрос; коротко его скажет asks.py
        if d:
            snap, text = self.in_field(d, act)
            blind = snap is None and self.app() not in TERMS
            if text is None: q, show = "Нажать Enter", "Набранного текста в поле не вижу"
            else:
                name = re.split(r"[·•|,«»?]", d["who"] or "")[0].strip(); where = name or self.where((at[0], at[1], self.named())); say = "Отправить" + (f", {name}" if name and len(name) < 25 else "") + "?"
                q = f"Отправить «{text}»" + (f", {where}" if where else "")
                if snap is None and not d["whole"]: show = "Поле прочитать не могу: в нём может быть ещё и прежний текст"
                if blind:
                    look = self.pane_shot()                           # поле не прочитать: вслух называем и текст, и чат, решает только ясное «да»
                    show = show or "Поле прочитать не могу, сверить не с чем"; full = " ".join(text.replace("«", "").replace("»", "").split())
                    say = f"Отправить «{full if len(full) <= 220 else full[:200].rsplit(' ', 1)[0] + '…'}»" + (f", {where}" if where else "") + "?"
        w, self.word = self.word, None
        if w and r0[0].startswith("Нажать") and (act[0] == "key" or ASK.search(SENDS.sub("", r0[0]))): w = None      # «отправь» не разрешает второе действие на кнопке
        if d and text and not show and w and time.time() - w["t"] < 120 and w["at"] == at and w["url"] == mark[0] and flat(w["text"]) == flat(text) and " ".join(w["text"].split()) == text and w["sure"]() is True: print("    согласие уже дано словами «отправь»", flush=True)
        else:
            r = self.confirm(q + "?", show, say)
            if self.stopped: self.mem(f"Ты спросил «{q[:120]}», Хозяин прервал и не ответил. Если он теперь согласен, повтори это действие"); raise RuntimeError("Хозяин не разрешил")
            if isinstance(r, tuple):
                self.reply = r[0]
                if not d: raise RuntimeError(f"Хозяин ответил вместо да или нет: «{r[0]}». Пойми, чего он хочет, и сделай это. Тот же вопрос второй раз не задавай.")
                v = verdict(r[0], q)
                if refuses(r[0]): raise RuntimeError(f"Не отправлено, Хозяин отказал: «{r[0]}». Не отправляй. Если он просит поправить текст, поправь - программа спросит снова")
                if not isinstance(v, tuple): raise RuntimeError(f"Не отправлено, ответ непонятен: «{r[0]}». Это не согласие. Если это поправка, внеси её; если нет - скажи, что не отправил")
                if self.route: raise RuntimeError(f"Не отправлено. Хозяин ответил: «{r[0]}». Это поправка: вызови тот же инструмент ещё раз с исправленным текстом. Просит короче, теплее, официальнее - перепиши само сообщение в этом тоне, фактов не добавляй и не теряй. Новый текст программа покажет и спросит снова")
                raise RuntimeError(f"Не отправлено. Хозяин ответил: «{r[0]}». Это поправка: внеси её (просит короче, теплее, официальнее - перепиши само сообщение, фактов не добавляй и не теряй; поле очисти через clear и напечатай заново целиком) и отправь, программа покажет новый текст и спросит снова. Если это явно не про задачу, повтори последний шаг.\n" + self.h.screen())
            if r is None: self.mem(f"Ты спросил «{q}», ответа не было"); raise RuntimeError("Хозяин не ответил. Скажи одной фразой, что ждёшь его «да», и закончи. Когда он ответит, продолжи с этого места")
            if r is not True: raise RuntimeError("Хозяин не разрешил")
        if key: self.agreed.add(key)
        self.permit = {"act": act, "at": at, "mark": mark, "snap": snap, "look": look, "d": d, "r": r0, "t": time.time()}
    @staticmethod
    def where(at):
        """Чат по заголовку окна: «Instagram • Оля - Google Chrome» -> «Instagram Оля»."""
        t = re.sub(r"\s+[-–—]\s+(google chrome|microsoft.? edge|mozilla firefox|opera|brave).*$", "", at[2], flags=re.I); return " ".join(re.sub(r"[«»,\n]|[^\w\s@.()'-]", " ", t).split())[:60] or at[1].removesuffix(".exe")
    def hand(self, tool, **a):
        """Если Хозяин в этот момент сам двигает мышь, немного подождать и повторить."""
        if S.FAST_HANDS and tool in ("Click", "Shortcut", "Type"):
            if tool == "Shortcut": self.pc.press(a["shortcut"]); return
            self.pc.click(*a["loc"], a.get("clicks", 1)); time.sleep(0.06)
            if tool == "Type":
                if a.get("clear"): self.pc.press("ctrl+a"); self.pc.press("backspace")
                self.pc.write(a["text"])
            return
        act = ("key", a["shortcut"].lower().replace(" ", "")) if tool == "Shortcut" else ("click", *a["loc"]) if a.get("loc") else None
        for n in range(25):
            if act:
                self.gate(act); p = self.taken
                if p and "clicks" in a: a["clicks"] = 1
            if tool == "Type": self.noticed(str(a.get("text", "")))
            touch.ticket(self.h, tool, a)
            try: r = self.h.tool(tool, **a); act and self.pressed(act); return r
            except RuntimeError as e:
                if "USER_CONTROL" not in str(e) or n == 24 or act and p: raise      # согласие было на одно нажатие: дошло ли оно, неизвестно, второго раза нет
                time.sleep(0.4); self.check()
    def fair(self):
        """В играх с античитом не нажимаем: бесполезно и рискованно для аккаунта."""
        try: now = self.pc.active()[0]; t = next((t for w, t, _ in self.pc.windows() if w == now), "")
        except Exception: return
        if re.search(S.GAMES, t, re.I): raise RuntimeError("это игра с античитом: нажатия программ она не принимает, обходить это нельзя. Больше не пробуй и ошибку не записывай. Скажи: «Игра открыта, нажми сам» и назови кнопку")
    def guarded(self, name, a):
        """Команды Windows и перенос файлов: здесь решается, нужно ли спросить Хозяина."""
        if name == "powershell":
            c = a["command"].strip()
            if re.search(r"-e(nc|ncodedcommand|c)?\b\s+[A-Za-z0-9+/=]{16,}", c, re.I): raise RuntimeError("скрытые команды не выполняю")
            if re.search(r"SendKeys|\[char\]17[345]", c, re.I): raise RuntimeError("для громкости и клавиш есть do: volume и key")
            if re.search(r"ShowWindow|MainWindowHandle|GetForegroundWindow|WindowFromPoint", c, re.I): raise RuntimeError("для окон есть do: window")
            if re.search(r"\bexplorer(\.exe)?\b|invoke-item|^\s*ii\s", c, re.I) and not RISK.search(c): raise RuntimeError("папки и файлы открывай через do: open_url с путём или словом «загрузки»")
            if POWER.search(c): raise RuntimeError("выключить, перезагрузить или усыпить компьютер может только сам Хозяин, голосом: «выключи компьютер», можно со временем. Другими способами не пробуй, скажи ему это одной фразой")
            if "MainWindowTitle" in c: return "Открытые окна:\n" + "\n".join(f"{t} ({e})" for _, t, e in self.pc.windows())
            if len(c) + len(str(a["why"])) > 2300: raise RuntimeError("команда слишком длинная: Хозяин не увидит её целиком и не сможет разрешить. Разбей на короткие")
            print("    команда:", c.replace("\n", " ; "), flush=True)
            if not reads_only(c) and not re.fullmatch(r"\s*Start-Process\s+[\"']?(spotify:|https://|ms-settings:)[^\s;&|`$(){}\"']*[\"']?\s*(;\s*Start-Sleep\s+\d+)?\s*", c, re.I):
                self.need(("Внимание, это что-то удалит, скачает или отключит. " if RISK.search(c) else "") + "Команда Windows: " + a["why"][:1].upper() + a["why"][1:].rstrip(".?"), "Команда: " + c, key=c if SAFE_TWICE.fullmatch(c) and not RISK.search(c) else None)
            touch.ticket(self.h, "PowerShell", {"command": c, "timeout": 60}); return self.h.tool("PowerShell", command=c, timeout=60)[0][:8000]
        if name == "move_file":
            self.need(f"Перенести {Path(a['path'].replace(chr(92), '/')).name} в папку {a['folder']}"); return self.pc.move(a["path"], a["folder"])
    def send_words(self, text):
        """Хозяин сам сказал «отправляй», глядя на набранное: это разрешение на этот текст в этом чате, на один раз. Любая другая фраза его снимает.
        Слова пришли от обычного распознавания, поэтому ту же запись ещё раз слушает answer.py: не расслышал «отправляй» - будет обычный вопрос."""
        self.permit = self.word = None; m = re.search(r"Хозяин сказал: «(.*?)»\.?\s*$", text, re.S); d = self.draft()
        if d and self.proof and says_send(m[1] if m else text): self.word = {"sure": self.proof(), "text": d["text"], "at": self.place(), "url": self.ask_pc("address"), "t": time.time()}
