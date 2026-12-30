"""Языки. Русский и английский слышит первая модель, остальные - вторая (Parakeet v3, 25 языков Европы), обе на ноутбуке.
Рассматриваются только языки самого человека: settings.LANGS. Здесь решается, на каком языке сказано, и частые команды переводятся на русский, чтобы выполнялись сразу. Остальное понимает Claude."""
import collections, difflib, os, re, unicodedata
import labels, settings as S
NAMES = {"uk":"по-украински","es":"по-испански","fr":"по-французски","de":"по-немецки","it":"по-итальянски","pl":"по-польски","pt":"по-португальски","other":"не по-русски"}

flat = lambda w: re.sub("[іїы]", "и", w.lower().replace("є", "е").replace("ґ", "г").replace("ё", "е")).replace("'", "").replace("’", "")
def pairs(t): return {flat(a): b for p in t.split(";") if "=" in p for a_, b in [p.strip().split("=")] for a in a_.split("|")}
# украинские слова -> русские: из них складываются обычные быстрые команды
UK = pairs("""відкрий|відкри|відчини|адкрій=открой;закрий|закри|зачини=закрой; згорни=сверни; розгорни=разверни; увімкни|ввімкни=включи; вимкни=выключи; наступний=следующий; наступна=следующая; наступну=следующую;
попередній=предыдущий; попередня=предыдущая; попередню=предыдущую; пісня=песня; пісню=песню; голосніше|гучніше=громче; тихіше=тише; гучність=громкость; зроби=сделай; музика=музыка; музику=музыку; постав=поставь; продовж=продолжи; зупини|призупини|призупиніть=останови; відчиніть|тчини=открой; оновись=обновись; онови=обнови; себе=себя;
вікно=окно; вікна=окна; вкладка=вкладка; усі|всі=все; гортай|гортой=листай; далі|дали=дальше; нижче=ниже; вище=выше; вниз|униз=вниз; вгору|угору=вверх; яка=какая; який=какой; погода=погода; завтра=завтра; сьогодні=сегодня; година=час; котра=который; скільки=сколько; часу=времени;
привіт=привет; прокинься|прокидайся|прокидайсь=проснись; вставай=вставай; спати=спать; спи=спи; йди|іди=иди; бувай=пока; досить|годі=хватит; стривай|чекай=подожди; туди=туда; сюди=сюда; можу=могу; користуватись=пользоваться; допоможи=помоги; допомога=помощь; підкажи=подскажи; сказати=сказать; говорити=говорить; попросити=попросить; користуватися=пользоваться; керувати=управлять; тобою=тобой; розчув|розчула=расслышал; стій=стой; скасуй=отмена; почекай|зачекай=подожди; мені=мне; повідомлення=сообщения; браузер=браузер;
засни|засинай=усни; вимкнись|вимикайся|виключайся=выключайся; назад=назад; пошук=поиск; що=что; ще=еще; і|й|та=и; у=в; це=это; цю=эту; цей=этот; усе=все; сьогодня=сегодня; спотіфай=спотифай; телеграм=телеграм; телеграма=телеграм; ютуб=ютуб; інстаграм=инстаграм; завантаження=загрузки; документи=документы; відсотків=процентов; відсотки=процентов; десять=десять; двадцять=двадцать; тридцять=тридцать; сорок=сорок; п'ятдесят=пятьдесят; шістдесят=шестьдесят; сімдесят=семьдесят; вісімдесят=восемьдесят; дев'яносто=девяносто; донизу=вниз; догори=вверх; повернися=вернись; повернись=вернись; сторінку=страницу; нова=новая; нову=новую; зніми=сними; паузи=паузы; паузу=паузу; відео=видео; продовжуй=продолжи; відтворення=воспроизведение; буде=будет; дощ=дождь; сніг=снег; число=число; зараз=сейчас""")
# частые просьбы, которые модель слышит с неверными пробелами: «зробити хіше»
UKJ = {k.replace(" ", ""): v for k, v in pairs("зроби тихіше|тихіше=сделай тише; зроби гучніше|зроби голосніше|гучніше|голосніше=сделай громче; наступна пісня|наступну пісню|наступний трек=следующий трек; попередня пісня|попередню пісню=предыдущий трек; закрий це вікно|закрий вікно=закрой окно; вимкни музику=выключи музыку; увімкни музику|ввімкни музику=включи музыку; йди спати|засни|засинай=спать; що ти вмієш|що вмієш|що ти вмієш робити|що ти можеш|що ти можеш робити|що ти умієш=что ты умеешь").items()}
# «да» и «нет» - отдельно: от них зависит отправка, поэтому только целые слова и только когда язык уже ясен
YESNO = {"uk": pairs("так|ток=да; ні|ни=нет; надсилай|надішли|відправляй|відправ=отправляй; треба=надо; звичайно=конечно; добре=хорошо"),
         "es": pairs("sí|si|си=да; no=нет; envíalo|envielo|envialo|envía|envia|mándalo|mandalo=отправляй; claro=конечно"), "fr": pairs("oui|уй=да; non=нет; et=; envoie|envoyer=отправляй"),
         "de": pairs("ja|я=да; nein|найн=нет; abschicken|senden|schick|absenden=отправляй; es=; ab="), "it": pairs("sì|si|си=да; no=нет; invia|invialo|manda|mandalo=отправляй; certo=конечно"),
         "pl": pairs("tak|так=да; nie|не=нет; wyślij|wyszli|wyslij=отправляй; jasne=конечно"), "pt": pairs("sim=да; não|nao=нет; envia|envie|manda=отправляй; claro=конечно")}
# готовые фразы других языков -> русская команда. Сравниваются без знаков над буквами, мелкие ослышки прощаются
def plain(t): return " ".join(re.sub(r"[^\w ]", " ", "".join(c for c in unicodedata.normalize("NFD", t.lower().replace("ł", "l").replace("ß", "ss")) if not unicodedata.combining(c))).split())
DOES = ("следующий трек", "предыдущий трек", "сделай громче", "сделай тише", "пауза", "стоп", "включи музыку", "выключи музыку", "закрой окно", "сверни окно", "сверни все окна", "листай вниз", "листай вверх", "привет", "клод пока", "спать", "проснись", "что ты умеешь")
_S = {"es": """siguiente canción|la siguiente|siguiente|pasa la canción|cambia la canción; canción anterior|la anterior|anterior; sube el volumen|más alto|más fuerte|sube la música|súbelo; baja el volumen|más bajo|baja la música|bájalo; pausa|pon pausa|páusalo; para|basta|alto|detente|cancela;
pon música|pon la música|pon algo de música; para la música|quita la música|apaga la música; cierra la ventana|cierra esta ventana|cierra esto|cierra; minimiza la ventana|minimiza|minimiza esto; minimiza todo|minimiza todas las ventanas; baja|baja un poco|más abajo; sube|sube un poco|más arriba; hola|buenas|oye|hey; adiós|hasta luego;
a dormir|duérmete|duerme|ve a dormir|vete a dormir|buenas noches|apágate; despierta|despiértate|levántate; qué sabes hacer|qué puedes hacer|qué sabes""",
"fr": """chanson suivante|la suivante|suivante|suivant|musique suivante|change de chanson; chanson précédente|précédente|précédent|la précédente; monte le son|plus fort|augmente le son|augmente le volume|monte le volume; baisse le son|baisse le sang|moins fort|baisse le volume|diminue le volume; pause|mets en pause; arrête|stop|ça suffit|annule;
mets de la musique|lance la musique|mets la musique; arrête la musique|coupe la musique|éteins la musique; ferme la fenêtre|ferme cette fenêtre|ferme ça|ferme; réduis la fenêtre|réduis|minimise; réduis tout|réduis toutes les fenêtres; descends|plus bas|défile vers le bas; remonte|plus haut|défile vers le haut; bonjour|salut|hey|coucou|bonsoir; au revoir|à bientôt;
bonne nuit|dors|endors toi|va dormir|va te coucher|éteins toi; réveille toi|réveil toi|debout|lève toi; que sais tu faire|qu est ce que tu sais faire|que peux tu faire|qu est ce que tu peux faire""",
"de": """nächster titel|nächstes lied|nächster song|weiter|nächstes; voriger titel|voriges lied|letztes lied|vorheriges lied|vorheriger titel|vorheriger song; lauter|laute|mach lauter|mach es lauter|mach die musik lauter; leiser|mach leiser|mach es leiser|mach die musik leiser; pause|mach pause; halt|stopp|stop|hör auf|abbrechen;
mach musik an|spiel musik|musik an; stopp die musik|mach die musik aus|musik aus; schließ das fenster|schließ dieses fenster|schließe das fenster|mach das fenster zu|schließ das; minimiere das fenster|minimiere|minimieren; minimiere alles|minimiere alle fenster; runter|nach unten|scroll runter|weiter runter; hoch|nach oben|scroll hoch|weiter hoch; hallo|hey|guten tag|guten morgen|guten abend; tschüss|auf wiedersehen;
schlaf|schlaf ein|schlafen|geh schlafen|die schlafen|gute nacht|schalt dich aus|schalte dich aus; wach auf|aufwachen|aufstehen; was kannst du|was kannst du alles|was kannst du machen|was kannst du tun""",
"it": """prossima canzone|la prossima|prossima|canzone successiva|cambia canzone; canzone precedente|la precedente|precedente; alza il volume|più forte|più alto|alza la musica|alza; abbassa il volume|più piano|più basso|abbassa la musica|abbassa; pausa|metti in pausa; basta|fermati|stop|annulla;
metti musica|metti la musica|metti un po di musica; ferma la musica|spegni la musica|togli la musica; chiudi la finestra|chiudi questa finestra|chiudi questo|chiudi; riduci la finestra|riduci a icona|minimizza; riduci tutto|minimizza tutto; scorri giù|vai giù|più giù|giù; scorri su|vai su|più su|torna su; ciao|ehi|salve|buongiorno|buonasera; arrivederci;
buonanotte|dormi|vai a dormire|a dormire|spegniti; svegliati|sveglia|alzati; cosa sai fare|che cosa sai fare|cosa puoi fare""",
"pl": """następny utwór|następna piosenka|następny|następna|kolejna piosenka; poprzedni utwór|poprzednia piosenka|poprzednia|poprzedni; głośniej|zrób głośniej|podgłośnij; ciszej|zrób ciszej|ścisz|przycisz; pauza|zrób pauzę|wstrzymaj; przestań|stój|stop|dość|anuluj;
włącz muzykę|puść muzykę; zatrzymaj muzykę|wyłącz muzykę; zamknij okno|zamknij to okno|zamknij to|zamknij; zminimalizuj okno|zminimalizuj|zwiń okno; zminimalizuj wszystko|zwiń wszystkie okna; w dół|niżej|przewiń w dół; w górę|wyżej|przewiń w górę; cześć|hej|dzień dobry|witaj|siema; do widzenia|na razie;
śpij|dobranoc|idź spać|spać|wyłącz się; obudź się|wstawaj|pobudka; co potrafisz|co umiesz|co umiesz robić|co potrafisz zrobić""",
"pt": """próxima música|próxima|a próxima|muda a música|passa a música; música anterior|anterior|a anterior; aumenta o volume|aumente o volume|mais alto|aumenta o som; abaixa o volume|abaixe o volume|baixa o volume|mais baixo|abaixa o som; pausa|pause; para|chega|pare|cancela;
toca música|coloca música|põe música; para a música|pare a música|desliga a música; fecha a janela|fecha esta janela|feche esta janela|feche a janela|fecha isso|fecha; minimiza a janela|minimiza|minimize a janela; minimiza tudo|minimiza todas as janelas; desce|mais para baixo|rola para baixo; sobe|mais para cima|rola para cima; olá|oi|ei|bom dia|boa tarde; tchau|até logo;
dorme|dormir|vai dormir|boa noite|desliga te; acorda|acorde|levanta; o que sabes fazer|o que podes fazer|o que você sabe fazer|o que você pode fazer""",
"en": """next song|next track|next|skip|skip this song; previous song|previous track|previous|go back a song; volume up|louder|turn it up|turn up the volume; volume down|quieter|turn it down|turn down the volume; pause|pause it|pause the music; stop|cancel|enough;
play music|play some music; stop the music|turn off the music; close the window|close this window|close this|close it; minimize the window|minimize this window|minimize this|minimize; minimize everything|minimize all windows; scroll down|go down|down; scroll up|go up|up; hi|hello|hey; bye|goodbye;
sleep|go to sleep|sleep now|good night|turn yourself off|shut yourself down; wake up|get up; what can you do|what are you able to do|what do you know how to do"""}
SAY = {l: {plain(a): r for r, v in zip(DOES, t.replace("\n", " ").split(";"), strict=True) for a in v.split("|")} for l, t in _S.items()}
APPS = {"spotify": "спотифай", "telegram": "телеграм", "youtube": "ютуб", "instagram": "инстаграм", "chrome": "хром", "whatsapp": "вотсап", "twitter": "твиттер"}
OPEN = r"(?:abre|abreme|abrir|ouvre|ouvre moi|offne|mach|apri|aprimi|otworz|wlacz|abra|open|launch|start|starte|lance|avvia|uruchom|inicia)(?: (?:o|a|la|el|le|il|die|das|den|the|mi|mir))? (.+?)(?: (?:auf|an))?"
def said(lang, t):
    """Готовая фраза -> русская команда. Не она - пусто. Одну-две неверные буквы в длинной фразе прощаем."""
    d = SAY.get(lang, {}); f = re.sub(r"^(?:claude|клод) | (?:claude|клод)$| (?:por favor|s il te plait|bitte|per favore|prosze|please)$|^(?:por favor|bitte|prosze|per favore|please) ", "", plain(t))
    if f in d: return d[f]
    if m := re.fullmatch(OPEN, f):
        app = m[1].replace(" ", ""); app = next((k for k, r in APPS.items() if plain(r) == app), app); k = max(APPS, key=lambda x: difflib.SequenceMatcher(None, x, app).ratio())
        if difflib.SequenceMatcher(None, k, app).ratio() > 0.75: return "открой " + APPS[k]
    tight = f.replace(" ", ""); one = next((r for k, r in d.items() if k.replace(" ", "") == tight), "")
    if one or len(f) < 8: return one
    k = max(d, key=lambda x: difflib.SequenceMatcher(None, x, f).ratio(), default="")
    return d[k] if len(k) > 7 and d[k] != "привет" and len(k.split()) == len(f.split()) and difflib.SequenceMatcher(None, k, f).ratio() > (0.92 if "окн" in d[k] else 0.84) else ""
STRONG = {flat(w) for w in """відкрий відкри открий закрий закри згорни розгорни увімкни ввімкни вимкни наступний наступна наступну попередній попередня попередню голосніше гучніше тихіше зроби гучність пісня пісню повідомлення прокинься гортай яка який яке чому що щоб немає дякую
вимкнись вимикайся приспи перезавантаж скасуй зачекай почекай відчини відчиніть зачини прочитай_ вікно вікна вкладку_ потрібно помилка помилку надсилай надішли відправ котра скільки сьогодні мені тебе_ його їх вона вони було_ хвилин наразі зараз знайди""".split() if not w.endswith("_")}
# украинские слова без букв «і, ї, є», которых в русском нет
SOFT = set("""треба робити роблю робиш зайти засни засинай знову зараз дуже якщо щось хтось чомусь цього цьому цей вже вимова вимову вимови вимовою розмова розмову розмови розмовляти розмовляй розмовляєш
мова мову мовою кажу кажеш можеш бачиш хочеш немае трохи також навищо тобто буде натисни записав виправив виправляю виправлення слухаю дякую
пошта пошту пошти поштою призупини зупини постав додай перейди згорни розгорни відповідь музику що ти лагоджу лагодити зроблю зроблено чую бачу працюю шукаю знайшов закриваю готую гаразд добре""".split())
def soft(t): return any(x in SOFT for x in re.findall(r"[^\W\d_]+", t.lower()))
# русские слова, которых в украинском нет: по ним видно, что посреди украинского разговора перешли на русский
RUS = set("""что чтобы как это этот эта эту эти этого если или когда где сейчас теперь ещё еще меня тебя себя мне нет надо нужно можно открой закрой открыть закрыть включи выключи сделай сделать громче тише
следующий следующую следующая предыдущий спасибо хорошо почему потому только очень больше меньше отправь отправляй отправить почту снизу сверху говорю говорил говоришь говорить сказал слышишь слышу усни спать засыпай проснись
просыпайся удали найди сверни сегодня вчера окно его её их ты мы вы был было были быть привет пожалуйста нажать нажми всё вот тот здесь там? язык языке русском украинском ошибка записал исправил исправь поменяй отмени тебе? другой хватит поставь последнее последний последнюю сообщение сообщения видео песня песню какая какой какую какое страницу страница ничего сколько дальше ниже выше вторую""".replace("?", "_").split())
def rus(t, strict=False): return sum(x in RUS or not strict and bool(re.search("[ыэъё]", x)) and x not in SOFT for x in re.findall(r"[^\W\d_]+", t.lower()))
# один оклик по имени («привет, Клод») язык не выдаёт: программа сама так учит звать, а украинское «привіт» русская модель пишет так же
def hail(t): return bool(re.fullmatch(r"(?:(?:привет\w*|эй|хей|кл(?:од|ауд|оуд|от|одт|ад|ат)[аеу]?)\b[\s,.!?…]*)+", t.lower().strip()))
def ukr(t): return sum(bool(re.search("[іїєґ]", x)) or x in SOFT or flat(x) in STRONG and x not in RUS for x in re.findall(r"[^\W\d_]+", t.lower()))
SPELL = (("szcz","щ"),("sz","ш"),("cz","ч"),("ch","х"),("rz","ж"),("ja","я"),("je","є"),("ju","ю"),("ji","ї"),("ie","є"),*zip("abcdefghijklłmnoópqrsśtuvwxyzźżćńąę", "а б ц д е ф г г і й к л л м н о у п к р с с т у в в кс и з з ж ц н о е".split()))
def cyrillic(t):
    """Украинская речь, которую модель записала латиницей («znowu w tebe problemy»), - кириллицей. None - это не она."""
    w = re.findall(r"[^\W\d_]+", t.lower())
    if len(w) < 2 or re.search("[іїєґ]", t.lower()) or sum(bool(re.search("[а-яіїєґ]", x)) for x in w) * 2 >= len(w): return None      # с «і, ї, є» латиницей остались только названия
    def spell(s):
        if s.strip(".,!?…") in APPS: return s                  # названия программ остаются латиницей
        for a, b in SPELL: s = s.replace(a, b)
        return s
    s = " ".join(spell(x) for x in t.lower().split())
    hits = sum(x in SOFT or flat(x) in STRONG for x in re.findall(r"[^\W\d_]+", s))
    return s[:1].upper() + s[1:] if hits > len(set(w) & ENGLISH) else None
# частые слова: по ним видно язык. Слово, общее для нескольких языков, весит меньше
_M = {"es": "el la los las una un que por para con está esta este esto mañana hoy abre abrir cierra cerrar escribe siguiente anterior canción música hola busca buscar pon sube baja sí tarde todas quiero puedes puede hacer qué cómo dónde cuál quién mi me te se lo del al y en de no es más muy ya ahora gracias favor ventana página mensaje correo despierta duérmete dormir volumen sabes dime envía manda tiempo hora oye eres tengo hay español hablas habla",
"fr": "le la les un une des du de est je tu il elle nous vous ce cette ces qui que quoi sera ouvre ouvrir ferme fermer écris chanson bonjour salut oui non cherche mets monte baisse pour avec dans sur pas plus moi toi mon ma mes ton ta et ou où comment quel quelle peux veux fais faire sais réveille dors dormir va fenêtre message merci demain aujourd hui heure temps suivante précédente arrête musique plaît français parles parle qu son",
"de": "der die das den dem ein eine einen und ich du er sie es wir ist nicht bin bist hast habe öffne schließ schließe schreib nächster nächstes nächste voriges lied hallo ja nein leiser lauter wird suche spiel was wie wo wer wann warum kannst kann mach mir mich dir bitte danke schlaf schlafen geh wach auf zu mit für von heute morgen uhr fenster nachricht musik stopp dieses diese jetzt noch auch sprichst deutsch",
"it": "il lo la gli le un una che è e di da in con per non sono sei ho hai ha apri aprire chiudi chiudere scrivi prossima canzone precedente ciao cerca metti alza abbassa sì no domani oggi ferma musica questa questo finestra cosa come dove quando chi puoi sai fare dormi dormire vai svegliati grazie favore messaggio adesso mi ti ci anche più volume parli italiano",
"pl": "jest nie się tak i w z na do to ten ta co jak gdzie kiedy kto czy otwórz zamknij napisz następny następna następne poprzednia poprzedni piosenka cześć hej jutro dzisiaj głośniej ciszej wyślij pauza zrób zatrzymaj muzykę muzyka okno idź spać śpij obudź potrafisz możesz mi mnie ty ja proszę dzięki dziękuję teraz pogoda wiadomość mówisz polsku",
"pt": "o os a as um uma que não para com está esta este isso isto abre abra abrir fecha feche fechar escreve escreva próxima próximo música anterior olá oi sim aumenta aumente abaixa abaixe amanhã hoje você tu eu do da no na em e é meu minha janela volume dorme dormir vai acorda sabe fazer pode obrigado obrigada favor mensagem agora tempo hora como onde quando fala português",
"en": "the a to is are and of in on it i you my me next open close play stop yes no turn up down send what how please go back hey hello hi volume louder pause show find do can could would will write tell say message weather time today tomorrow this that with for from new was be who why when where window song music sleep wake quieter i'm don't it's not an at as by or if have has get let put minimize window search look english speak previous skip"}
SIGN = {"es": r"[ñ¿¡]", "fr": r"[œçêâîûë]|\b(qu|l|d|j|c|s|m|t|n)['’]\w", "de": r"[äöüß]", "it": r"[ìò]", "pl": r"[ąęłśżźćń]", "pt": r"[ãõ]"}
_n = collections.Counter(w for v in _M.values() for w in set(v.split())); MARK = {l: {w: 1 / _n[w] for w in v.split()} for l, v in _M.items()}
ENGLISH = set(_M["en"].split())
def latin(t):
    """Насколько латинская запись похожа на каждый язык."""
    w = set(re.findall(r"[^\W\d_]+(?:['’]t|['’]s|['’]m)?", t.lower())); return {l: sum(m.get(x, 0) for x in w) + 2 * bool(l in SIGN and re.search(SIGN[l], t.lower())) for l, m in MARK.items()}

def unbelarus(t): return t.translate(str.maketrans("ўЎыЫэЭ", "вВиИеЕ"))      # белорусского он не называл: это украинская речь, записанная чужими буквами
OURS = pairs('''закрой|закрый|закры=закрий; закрыть=закрити; открой|открый|откры|открий|видкрый|видкрий|виткрий|адкрый=відкрий; открыть=відкрити; зачины|зачинык=зачини; засны=засни; включи|увимкны|увимкни|увімкны=увімкни; выключи|вымкны|вимкны=вимкни; сверни=згорни; разверни=розгорни; сказал=сказав; администратора=адміністратора; администратору=адміністратору''')      # так обе модели пишут украинские просьбы
def sounds(a, b):
    """«хитмэн про» и «hitman pro» звучат одинаково."""
    import admin; a, b = admin.bones(a), admin.bones(b); return bool(a) and difflib.SequenceMatcher(None, a, b).ratio() > 0.7
def ukrainian(t):
    """Украинская речь, записанная русскими буквами: «Закрый хитмэн» -> «Закрий хитмен». Букв «ы, э, ё, ъ» в украинском нет, это ослышка модели, а не слова человека."""
    def one(m):
        w = m[0]; r = OURS.get(flat(w)) or unbelarus(w).replace("ё", "йо").replace("Ё", "Йо").replace("ъ", "’"); return r[:1].upper() + r[1:] if w[:1].isupper() else r
    return re.sub(r"[а-яёіїєґўА-ЯЁІЇЄҐЎ]+", one, t)
def more(): return [l for l in S.LANGS if l not in ("ru", "en")]       # языки человека, которые слышит только вторая модель
def language(t, hint=None):
    """Язык записи второй модели: uk, es, ... или None, если это русский, английский или язык, на котором человек не говорит."""
    w = re.findall(r"[^\W\d_]+", t.lower())
    if not w: return None
    cyr = sum(bool(re.search("[а-яіїєґ]", x)) for x in w)
    if cyr * 2 >= len(w) or cyr and re.search("[іїєґ]", t.lower()):      # «Відкрий Google Browser»: латинское название не делает фразу чужой
        return "uk" if "uk" in S.LANGS and (re.search("[іїєґ]", t.lower()) or any(flat(x) in STRONG or x in SOFT for x in w)) else None
    if cyr: return None
    mine = [l for l in more() if l in SAY]
    if not mine: return None
    best = latin(t); k = max(mine, key=best.get); f = plain(t)
    if hint in mine and (said(hint, t) or best[hint] > 0.2 and best[hint] >= 0.6 * max(best.values())): return hint      # разговор уже на этом языке, и фраза на него похожа
    if best[k] > best["en"] and best[k] > 0.6: return k
    only = [l for l in (*mine, "en") if f in SAY[l]]                      # короткая команда: слов мало, но такая есть только в одном языке
    return only[0] if len(only) == 1 and only[0] != "en" and best["en"] <= best[only[0]] + 0.5 else None
def greeted(t):
    """На каком языке поздоровались: «hola» - испанский, «hallo» - немецкий. Общее для многих «hey» ничего не говорит."""
    if re.search("[а-яіїєґ]", t.lower()): return "uk" if "uk" in S.LANGS and ukr(t) and not re.search("привет", t.lower()) else "ru" if rus(t) else None
    f = plain(t); has = [l for l in SAY if l in S.LANGS and any(re.search(rf"\b{a}\b", f) for a, r in SAY[l].items() if r in ("привет", "проснись"))]
    return has[0] if len(has) == 1 else None
def same(a, b):
    """Обе модели услышали одно и то же."""
    k = lambda t: " ".join(re.findall(r"\w+", t.lower().replace("ё", "е"))); a, b = k(a), k(b); return bool(a) and difflib.SequenceMatcher(None, a, b).ratio() > 0.85
def which(t, x, spoke=None, now=None):
    """На каком языке сказано. t - запись первой модели, x - второй. Решает вторая: она пишет каждый язык его буквами, а первая украинскую речь - бессмыслицей на русский лад. None - не ясно."""
    w = re.findall(r"[^\W\d_]+", x.lower())
    if not w: return None
    if sum(bool(re.search("[а-яёіїєґ]", y)) for y in w) * 2 < len(w): return language(x, spoke)
    if "uk" not in S.LANGS: return "ru" if rus(x) else None
    u, r = ukr(x), rus(x)
    if u > r: return "uk"
    if u:                                                       # украинское и русское вперемешку: спросить и первую запись, поровну - основной язык человека
        if all(re.search("[іїєґ]", y.lower()) for y in (t, x)): return "uk"      # украинские буквы услышали обе модели
        u += ukr(t); r += rus(t); return ("uk" if u > r else "ru") if u != r else S.HOME if S.HOME in ("uk", "ru") else spoke or now
    if r: return "ru"
    if same(t, x): return None                                   # слова общие для двух языков
    odd = any(re.search(r"[ыэў]|[а-я][a-z]|[a-z][а-я]", y) for y in re.findall(r"[^\W\d_]+", t.lower())) or not re.search("[а-я]", t.lower())
    return "uk" if spoke == "uk" or "uk" in (now, S.HOME) and len(w) > 1 and odd else None
def russian(t, lang):
    """Фраза на языке lang -> русская команда, насколько получится. Для сверки с быстрыми командами, Claude получает фразу как есть."""
    t = re.sub(r"\b(claudi\w*|klaud\w*|clodi\w*|claude?)\b", "клод", t.lower()); f = flat(t); yn = YESNO.get(lang, {})
    if lang == "uk":
        f = re.sub(r"\b(п|дев|м|об|комп|здоров|пам|ім|зв) (?=[яюєїе])", r"\1", f)      # «п'ятдесят»: апостроф по дороге стал пробелом
        if f.replace(" ", "") in UKJ: return UKJ[f.replace(" ", "")]
        f = re.sub(r"\b(клоуд|клот)$|^(клоуд|клот)\b", "клод", f)
        return " ".join(yn.get(w) or UK.get(w, w) if len(f.split()) <= 4 else UK.get(w, w) for w in f.split())
    p = plain(t); hi = "|".join(a for a, r in SAY.get(lang, {}).items() if r == "привет") or "-"; up = "|".join(a for a, r in SAY.get(lang, {}).items() if r == "проснись") or "-"
    name = r"(?:клод|cla[uwv]\w{0,3}|clod\w{0,2}|kl[ao][uwv]?d\w{0,2}|plaud\w{0,2}|clo[uw]d\w?)"
    if m := re.fullmatch(rf"(?:{hi}|{up}) {name}(?: (.+))?|{name} (?:{hi}|{up})(?: (.+))?", p): r = m[1] or m[2]; return "клод привет" + (" " + russian(r, lang) if r else "")
    if r := said(lang, t): return r
    body = re.sub(r"^клод ", "", f)
    if body and all(w in yn for w in body.split()): return " ".join(x for w in body.split() if (x := yn[w]))
    return f

def mend(t):
    """Короткая украинская команда, где модель ошиблась на букву: «згорли всі вікна», «зніме з поузи», «на pauzu» -> русская команда. Хоть одно слово ни на что не похоже - пусто."""
    w = [x for x in (y.strip(".,!?…:;\"«»") for y in flat(t).split()) if x]; out = []; own = set(UK.values())
    if not 2 <= len(w) <= 5: return ""
    for x in w:
        if re.fullmatch(r"[a-ząćęłńóśźż]{4,}", x) and x not in APPS and x not in ENGLISH:      # одно слово посреди украинской фразы модель записала латиницей: «на pauzu»
            for a, b in SPELL: x = x.replace(a, b)
        y = UK.get(x) or (x if x in own or len(x) < 3 else None)
        if y is None: hit = difflib.get_close_matches(x, [k for k in UK if len(k) > 4 and abs(len(k) - len(x)) < 2], 1, 0.78) if len(x) > 4 else []; y = UK[hit[0]] if hit else None
        if y is None: return ""
        out.append(y)
    return " ".join(out)
def deaf(why):
    """Говорить ли, что второй модели нет. Файлы для других языков не ставили, и человек их не называл - ему она и не нужна."""
    return bool(more()) and (why != "файлы" or bool(S.ME.get("langs")) or S.HOME not in ("ru", "en"))
DEAF = {"память": "Слышу только русский и английский: не хватает памяти. Закрой лишние программы, и я попробую снова", "файлы": "Слышу только русский и английский: нет файлов для других языков. Запусти установку ещё раз, она их докачает", "сбой": "Слышу только русский и английский: вторая модель речи не включилась. Попробую ещё раз, когда проснусь"}      # почему нет второй модели

# ---------- ответ на языке собеседника
LANGS = ("uk", "en", "es", "fr", "de", "it", "pl", "pt")
REPLY = {"ru":"по-русски", "en":"по-английски", **{k: v for k, v in NAMES.items() if k != "other"}}
VOICES = {"ru":f"ru_RU-{S.VOICE}-medium", "uk":"uk_UA-mykyta-high", "en":"en_US-ryan-medium", "es":"es_ES-davefx-medium", "fr":"fr_FR-tom-medium", "de":"de_DE-thorsten-medium", "it":"it_IT-paola-medium", "pl":"pl_PL-darkman-medium", "pt":"pt_BR-faber-medium"}
def voice_file(lang):
    """Файл голоса. Русский у старых установок лежит в общей папке моделей."""
    if lang not in VOICES: return ""
    f = os.path.join(S.HERE, "models", "voices", VOICES[lang] + ".onnx")
    if lang == "ru" and not os.path.exists(f):
        import glob
        return next(iter(glob.glob(os.path.join(S.HERE, "models", "hf", "hub", "models--rhasspy--piper-voices", "snapshots", "*", "ru", "ru_RU", S.VOICE, "medium", VOICES["ru"] + ".onnx"))), f)
    return f
from labels import WORDS as TABLE      # надписи программы - в labels.txt
WORDS = {k: {l: v for l, v in r.items() if l != "ru"} for k, r in TABLE.items()}
class Said(str):
    """Слова самого Хозяина или уже переведённый вопрос: показать и сказать как есть."""
    said = True
class Heard(Said):
    """Распознанная речь: пишется в журнал, а на карточку не идёт никогда, даже верная. Слух ошибается, и человека это злит, хотя просьба выполнена."""
    heard = True
def tr(t, lang):
    """Готовая фраза программы на языке собеседника. То, что сказал сам Claude, уже на нём и не меняется."""
    if getattr(t, "key", "") or getattr(t, "parts", ()): return Said(labels.to(t, lang if lang in labels.ORDER else S.HOME))       # надпись с подстановками
    if not t or lang not in LANGS or hasattr(t, "said"): return t
    core = t.strip(); end = core[-1] if core[-1] in ".!?" else ""; body = core.rstrip(" .!?")
    if body in WORDS: return WORDS[body][lang] + end
    if not re.search("[а-яё]", body.lower()) or lang == "uk" and re.search("[іїєґ]", body.lower()): return t
    return t                                                 # вопросы о разрешении переводит asks.py: там суть не теряется
class Part(str):
    """Кусок фразы для озвучки. whole - язык всей фразы: по самому куску («праворуч») его не узнать."""
    whole = None
def spoken(t, lang):
    """Русский это текст или украинский - по нему самому. lang - если по буквам и словам не видно."""
    uk, ru = len(re.findall("[іїєґ]", t.lower())), len(re.findall("[ыэъё]", t.lower()))
    return "uk" if uk > ru else "ru" if ru > uk else "uk" if not uk and soft(t) else lang
def voice_for(t, lang):
    """Каким голосом читать: русский текст всегда русским, украинский украинским, что бы ни решила программа. Русский голос читает только русское: язык неизвестен - домашний голос, а не русский."""
    lang = getattr(t, "whole", None) or lang; lang = lang if lang in VOICES else S.HOME if S.HOME in VOICES else "uk"
    if lang in ("ru", "uk") and re.search("[a-z]", t.lower()) and not re.search("[а-яёіїєґ]", t.lower()): return "en"      # английское название посреди русской или украинской речи
    if lang in ("ru", "uk"): return spoken(t, lang)
    if re.search("[ыэъё]", t.lower()): return "ru"
    cyr = len(re.findall("[а-яіїєґ]", t.lower())); lat = len(re.findall("[a-zà-ÿąćęłńśźż]", t.lower()))
    return spoken(t, "ru" if "ru" in S.LANGS and "uk" not in S.LANGS else "uk") if cyr > lat else lang
LATIN = r"(?<![^\W\d_])[A-Za-z][A-Za-z0-9'’.+_-]*(?: +(?:& +)?[A-Za-z][A-Za-z0-9'’.+_-]*)*(?![^\W\d_])(?<!\.)"      # английские слова подряд, без точки в конце предложения
def pieces(t, lang):
    """Фраза по кускам для озвучки: кириллицу и латиницу читают разные голоса, иначе английские надписи не разобрать."""
    if lang not in ("ru", "uk", "en") or not re.search("[а-яёіїєґ]", t, re.I): return [t]
    out = [Part(p.strip()) for p in re.split(f"({LATIN})", t) if re.search(r"[^\W_]", p)] or [Part(t)]
    for p in out: p.whole = spoken(t, lang if lang in ("ru", "uk") else "ru" if "ru" in S.LANGS and "uk" not in S.LANGS else "uk")
    return out
def english(t):
    """Похоже на английскую фразу, а не на название посреди русской речи."""
    w = re.findall(r"[^\W\d_]+", t.lower()); return len(w) > 1 and not re.search("[а-яіїєґ]", t.lower()) and bool(set(w) & ENGLISH)
CYR = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюяіїєґ", "a b v g d e e zh z i y k l m n o p r s t u f kh ts ch sh shch  y  e yu ya i yi ye g".split(" ")))
def readable(t, lang):
    """Имена и слова кириллицей латинский голос прочитать не может: записать их латиницей."""
    t = re.sub(r"\s*[«»„“”\"‹›]\s*", lambda m: " ", t).replace(" ,", ",").replace(" .", ".").replace(" ?", "?").strip()      # кавычки украинский голос читал вслух: «відкриті лапки»
    return t if lang in ("ru", "uk") else re.sub("[а-яёіїєґ]", lambda m: CYR[m[0].lower()].capitalize() if m[0].isupper() else CYR[m[0]], t, flags=re.I)
