"""Вопрос «можно?» словами: что написано на карточке и что сказано вслух, на языке разговора. Самопочинка этот файл менять не может.
Главное правило: что именно произойдёт (действие, текст, чат, файл, папка, программа, кнопка, команда), на карточке видно всегда.
Рамка вопроса переводится, суть - никогда не выбрасывается. Незнакомый вопрос показывается целиком, как есть."""
import re
import settings as S, labels
ORDER = ("ru", "uk", "en", "es", "fr", "de", "it", "pl", "pt")
class Own(str):
    """Готовый вопрос: показать и сказать как есть, больше не переводить."""
    said = True
# вид вопроса -> по каким русским словам узнать. В скобках то, что обязано остаться на карточке
KIND = (("send", r"Отправить «(.*)», ([^«»]+)\?"), ("send1", r"Отправить «(.*)»\?"), ("send2", r"Отправить, (.+)\?"), ("send3", r"Отправить\?"), ("press", r"Нажать «(.*)»\?"), ("near", r"Нажать кнопку рядом с текстом\?"), ("enter", r"Нажать Enter\?"),
        ("window", r"Подтвердить в окне «(.*)»\?"), ("move", r"Перенести (.+) в папку (.+)\?"), ("access", r"Включить доступ к окнам администратора\?"), ("risk", r"Внимание, это что-то удалит, скачает или отключит\. (?:Команда Windows: )?(.*)\?"),
        ("quit", r"Выключить помощника\?"), ("off", r"Выключить компьютер\?"), ("off_at", r"Выключить компьютер в (.+)\?"), ("boot", r"Перезагрузить компьютер\?"), ("boot_at", r"Перезагрузить компьютер в (.+)\?"), ("nap", r"Усыпить компьютер\?"), ("nap_at", r"Усыпить компьютер в (.+)\?"),
        ("command", r"Команда Windows: (.*)\?"), ("ffmpeg", r"Один раз скачать ffmpeg для видео, 40 мегабайт\?"))
_T = """send|Отправить «{0}», {1}?|Надіслати «{0}», {1}?|Send “{0}”, {1}?|¿Envío «{0}», {1}?|J'envoie « {0} », {1} ?|Soll ich „{0}“ senden, {1}?|Invio «{0}», {1}?|Wysłać „{0}”, {1}?|Envio «{0}», {1}?
send1|Отправить «{0}»?|Надіслати «{0}»?|Send “{0}”?|¿Envío «{0}»?|J'envoie « {0} » ?|Soll ich „{0}“ senden?|Invio «{0}»?|Wysłać „{0}”?|Envio «{0}»?
send2|Отправить, {0}?|Надіслати, {0}?|Send it, {0}?|¿Lo envío, {0}?|J'envoie, {0} ?|Soll ich es senden, {0}?|Lo invio, {0}?|Wysłać, {0}?|Envio, {0}?
send3|Отправить?|Надіслати?|Send it?|¿Lo envío?|J'envoie ?|Soll ich es senden?|Lo invio?|Wysłać?|Envio?
press|Нажать «{0}»?|Натиснути «{0}»?|Press “{0}”?|¿Pulso «{0}»?|J'appuie sur « {0} » ?|Soll ich „{0}“ drücken?|Premo «{0}»?|Nacisnąć „{0}”?|Aperto «{0}»?
near|Нажать кнопку рядом с текстом?|Натиснути кнопку поруч із текстом?|Press the button next to the text?|¿Pulso el botón junto al texto?|J'appuie sur le bouton à côté du texte ?|Soll ich den Knopf neben dem Text drücken?|Premo il pulsante accanto al testo?|Nacisnąć przycisk obok tekstu?|Aperto o botão ao lado do texto?
enter|Нажать Enter?|Натиснути Enter?|Press Enter?|¿Pulso Enter?|J'appuie sur Entrée (Enter) ?|Soll ich Enter drücken?|Premo Invio (Enter)?|Nacisnąć Enter?|Aperto Enter?
window|Подтвердить в окне «{0}»?|Підтвердити у вікні «{0}»?|Confirm in the window “{0}”?|¿Confirmo en la ventana «{0}»?|Je confirme dans la fenêtre « {0} » ?|Soll ich im Fenster „{0}“ bestätigen?|Confermo nella finestra «{0}»?|Potwierdzić w oknie „{0}”?|Confirmo na janela «{0}»?
move|Перенести {0} в папку {1}?|Перенести {0} у папку {1}?|Move {0} to the folder {1}?|¿Muevo {0} a la carpeta {1}?|Je déplace {0} dans le dossier {1} ?|Soll ich {0} in den Ordner {1} verschieben?|Sposto {0} nella cartella {1}?|Przenieść {0} do folderu {1}?|Movo {0} para a pasta {1}?
access|Включить доступ к окнам администратора?|Увімкнути доступ до вікон адміністратора?|Turn on access to administrator windows?|¿Activo el acceso a las ventanas de administrador?|J'active l'accès aux fenêtres administrateur ?|Soll ich den Zugriff auf Administratorfenster einschalten?|Attivo l'accesso alle finestre di amministratore?|Włączyć dostęp do okien administratora?|Ativo o acesso às janelas de administrador?
risk|Внимание, это что-то удалит, скачает или отключит. {0}?|Увага, це щось видалить, завантажить або вимкне. {0}?|Careful, this will delete, download or turn something off. {0}?|Cuidado, esto borrará, descargará o apagará algo. ¿{0}?|Attention, cela va supprimer, télécharger ou désactiver quelque chose. {0} ?|Achtung, das löscht, lädt herunter oder schaltet etwas ab. {0}?|Attenzione, questo cancellerà, scaricherà o disattiverà qualcosa. {0}?|Uwaga, to coś usunie, pobierze lub wyłączy. {0}?|Cuidado, isto vai apagar, descarregar ou desligar algo. {0}?
command|Выполнить команду Windows: {0}?|Виконати команду Windows: {0}?|Run a Windows command: {0}?|¿Ejecuto un comando de Windows: {0}?|J'exécute une commande Windows : {0} ?|Soll ich einen Windows-Befehl ausführen: {0}?|Eseguo un comando di Windows: {0}?|Wykonać polecenie Windows: {0}?|Executo um comando do Windows: {0}?
ffmpeg|Один раз скачать ffmpeg для видео, 40 мегабайт?|Один раз завантажити ffmpeg для відео, 40 мегабайтів?|Download ffmpeg for video once, 40 megabytes?|¿Descargo ffmpeg para vídeo, solo una vez, 40 megas?|Je télécharge ffmpeg pour la vidéo, une seule fois, 40 mégaoctets ?|Soll ich einmalig ffmpeg für Videos laden, 40 Megabyte?|Scarico ffmpeg per i video, una volta sola, 40 megabyte?|Pobrać raz ffmpeg do wideo, 40 megabajtów?|Baixo o ffmpeg para vídeo, só uma vez, 40 megabytes?
quit|Выключить помощника? Включить его снова можно будет только ярлыком|Вимкнути помічника? Увімкнути його знову можна буде лише ярликом|Turn the assistant off? You will only be able to start it again from the shortcut|¿Apago el asistente? Solo podrás volver a abrirlo con el acceso directo|J'éteins l'assistant ? Tu ne pourras le relancer qu'avec le raccourci|Soll ich den Assistenten ausschalten? Neu starten lässt er sich nur über die Verknüpfung|Spengo l'assistente? Potrai riavviarlo solo dal collegamento|Wyłączyć asystenta? Uruchomisz go ponownie tylko skrótem|Desligo o assistente? Só poderás voltar a abri-lo pelo atalho
off|Выключить компьютер?|Вимкнути комп'ютер?|Shut down the computer?|¿Apago el ordenador?|J'éteins l'ordinateur ?|Soll ich den Computer herunterfahren?|Spengo il computer?|Wyłączyć komputer?|Desligo o computador?
off_at|Выключить компьютер в {0}?|Вимкнути комп'ютер о {0}?|Shut down the computer at {0}?|¿Apago el ordenador a las {0}?|J'éteins l'ordinateur à {0} ?|Soll ich den Computer um {0} herunterfahren?|Spengo il computer alle {0}?|Wyłączyć komputer o {0}?|Desligo o computador às {0}?
boot|Перезагрузить компьютер?|Перезавантажити комп'ютер?|Restart the computer?|¿Reinicio el ordenador?|Je redémarre l'ordinateur ?|Soll ich den Computer neu starten?|Riavvio il computer?|Uruchomić komputer ponownie?|Reinicio o computador?
boot_at|Перезагрузить компьютер в {0}?|Перезавантажити комп'ютер о {0}?|Restart the computer at {0}?|¿Reinicio el ordenador a las {0}?|Je redémarre l'ordinateur à {0} ?|Soll ich den Computer um {0} neu starten?|Riavvio il computer alle {0}?|Uruchomić komputer ponownie o {0}?|Reinicio o computador às {0}?
nap|Усыпить компьютер?|Приспати комп'ютер?|Put the computer to sleep?|¿Suspendo el ordenador?|Je mets l'ordinateur en veille ?|Soll ich den Computer in den Ruhezustand versetzen?|Metto il computer in sospensione?|Uśpić komputer?|Suspendo o computador?
nap_at|Усыпить компьютер в {0}?|Приспати комп'ютер о {0}?|Put the computer to sleep at {0}?|¿Suspendo el ordenador a las {0}?|Je mets l'ordinateur en veille à {0} ?|Soll ich den Computer um {0} in den Ruhezustand versetzen?|Metto il computer in sospensione alle {0}?|Uśpić komputer o {0}?|Suspendo o computador às {0}?
other|{0}|Дозволяєш? {0}|Do you allow this? {0}|¿Lo permites? {0}|Tu autorises ? {0}|Erlaubst du das? {0}|Lo permetti? {0}|Pozwalasz? {0}|Permites? {0}
say_move|Перенести файл {0}?|Перенести файл {0}?|Move the file {0}?|¿Muevo el archivo {0}?|Je déplace le fichier {0} ?|Soll ich die Datei {0} verschieben?|Sposto il file {0}?|Przenieść plik {0}?|Movo o arquivo {0}?
say_risk|Внимание, это может что-то удалить или выключить. Разрешаешь?|Увага, це може щось видалити або вимкнути. Дозволяєш?|Careful, this may delete or turn something off. Go ahead?|Cuidado, esto puede borrar o apagar algo. ¿Sigo?|Attention, cela peut supprimer ou désactiver quelque chose. Je continue ?|Achtung, das kann etwas löschen oder ausschalten. Weitermachen?|Attenzione, può cancellare o disattivare qualcosa. Procedo?|Uwaga, to może coś usunąć lub wyłączyć. Robić?|Cuidado, isto pode apagar ou desligar algo. Continuo?
say_command|Выполнить команду Windows?|Виконати команду Windows?|Run a Windows command?|¿Ejecuto un comando de Windows?|J'exécute une commande Windows ?|Soll ich einen Windows-Befehl ausführen?|Eseguo un comando di Windows?|Wykonać polecenie Windows?|Executo um comando do Windows?
say_other|Разрешаешь то, что написано на карточке?|Дозволяєш те, що написано на картці?|Do you allow what the card shows?|¿Permites lo que pone en la tarjeta?|Tu autorises ce qu'indique la carte ?|Erlaubst du, was auf der Karte steht?|Permetti quello che c'è sulla scheda?|Pozwalasz na to, co jest na karcie?|Permites o que está no cartão?
again|Подтверди, пожалуйста.|Підтверди, будь ласка.|Please confirm.|Confírmalo, por favor.|Confirme, s'il te plaît.|Bitte bestätige das.|Conferma, per favore.|Potwierdź, proszę.|Confirma, por favor.
fuller|Рядом звучит видео, могу спутать голоса. Назови и само дело: «да, отправляй», «да, выключай».|Поруч звучить відео, можу сплутати голоси. Назви й саму дію: «так, надсилай», «так, вимикай».|A video is playing nearby and I might mix up the voices. Name the action too: “yes, send it”, “yes, turn it off”.|Suena un vídeo cerca y podría confundir las voces. Di también la acción: «sí, envíalo», «sí, apágalo».|Une vidéo joue à côté, je peux confondre les voix. Dis aussi l'action : « oui, envoie », « oui, éteins ».|Nebenan läuft ein Video, ich könnte die Stimmen verwechseln. Nenn auch die Aktion: „ja, schick es“, „ja, schalt ihn aus“.|C'è un video in riproduzione, potrei confondere le voci. Di' anche l'azione: «sì, invia», «sì, spegni».|Obok gra film, mogę pomylić głosy. Powiedz też, co zrobić: „tak, wyślij”, „tak, wyłącz”.|Está a tocar um vídeo por perto e posso confundir as vozes. Diz também a ação: «sim, envia», «sim, desliga».
no_text|Набранного текста в поле не вижу|Набраного тексту в полі не бачу|I can't see the typed text in the field|No veo el texto escrito en el campo|Je ne vois pas le texte saisi dans le champ|Ich sehe den getippten Text nicht im Feld|Non vedo il testo digitato nel campo|Nie widzę wpisanego tekstu w polu|Não vejo o texto escrito no campo
old_text|Поле прочитать не могу: в нём может быть ещё и прежний текст|Поле прочитати не можу: у ньому може бути ще й попередній текст|I can't read the field: it may still contain earlier text|No puedo leer el campo: puede quedar texto anterior|Je ne peux pas lire le champ : il contient peut-être encore l'ancien texte|Ich kann das Feld nicht lesen: Es kann noch früherer Text darin stehen|Non riesco a leggere il campo: potrebbe contenere ancora il testo precedente|Nie mogę odczytać pola: może w nim być jeszcze wcześniejszy tekst|Não consigo ler o campo: pode ainda ter texto anterior
no_check|Поле прочитать не могу, сверить не с чем|Поле прочитати не можу, звірити немає з чим|I can't read the field, so there is nothing to check against|No puedo leer el campo, no tengo con qué comparar|Je ne peux pas lire le champ, impossible de vérifier|Ich kann das Feld nicht lesen und nichts vergleichen|Non riesco a leggere il campo, non posso verificare|Nie mogę odczytać pola, nie mam z czym porównać|Não consigo ler o campo, não há com que comparar
cmd|Команда: {0}|Команда: {0}|Command: {0}|Comando: {0}|Commande : {0}|Befehl: {0}|Comando: {0}|Polecenie: {0}|Comando: {0}
cut|Весь текст показать не могу: в нём {0} знаков. Здесь только начало и конец|Весь текст показати не можу: у ньому {0} знаків. Тут лише початок і кінець|I can't show the whole text: it has {0} characters. Here are only the beginning and the end|No puedo mostrar todo el texto: tiene {0} caracteres. Aquí solo están el principio y el final|Je ne peux pas afficher tout le texte : il compte {0} caractères. Voici seulement le début et la fin|Ich kann nicht den ganzen Text zeigen: Er hat {0} Zeichen. Hier stehen nur Anfang und Ende|Non posso mostrare tutto il testo: ha {0} caratteri. Qui ci sono solo l'inizio e la fine|Nie mogę pokazać całego tekstu: ma {0} znaków. Tu są tylko początek i koniec|Não consigo mostrar o texto todo: tem {0} caracteres. Aqui estão só o início e o fim
say_cut|Текст длинный, на карточке не весь.|Текст довгий, на картці не весь.|The text is long, the card doesn't show all of it.|El texto es largo, la tarjeta no lo muestra entero.|Le texte est long, la carte n'affiche pas tout.|Der Text ist lang, die Karte zeigt nicht alles.|Il testo è lungo, la scheda non lo mostra tutto.|Tekst jest długi, karta nie pokazuje całości.|O texto é longo, o cartão não mostra tudo."""
T = {r[0]: dict(zip(ORDER, r[1:], strict=True)) for r in (l.split("|") for l in _T.splitlines())}
T["replace"] = labels.WORDS["Заменить текст в поле сообщения?"]
MOST = 2600                                                 # больше знаков за время вопроса не прочитать, даже с прокруткой
def lang_of(l): return l if l in ORDER else S.HOME if S.HOME in ORDER else "uk"
def fill(k, l, *a): return re.sub(r"\{(\d)\}", lambda m: a[int(m[1])], T[k][l])      # не format: в самом тексте бывают фигурные скобки
def parse(q):
    """(вид вопроса, суть по частям). Не узнал - вся фраза и есть суть."""
    if q == T["replace"]["ru"]: return "replace", ()
    for k, rx in KIND:
        if m := re.fullmatch(rx, q.strip(), re.S): return k, m.groups()
    return "other", (q.strip(),)
def note(t, l):
    """Предупреждение под вопросом. Незнакомое - как есть."""
    if t.startswith("Команда: "): return fill("cmd", l, t[9:])
    return next((T[k][l] for k in ("no_text", "old_text", "no_check") if T[k]["ru"] == t), t)
def long(q, show=""): return len(q) + len(show) > MOST
def squeeze(t, n): return t if len(t) <= n else t[:n * 2 // 3].rstrip() + " […] " + t[-(n // 3):].lstrip()
def card(q, show="", lang=None):
    """Всё, что должно быть на карточке: вопрос с сутью и предупреждения, каждое с новой строки."""
    l = lang_of(lang); k, parts = parse(q); size = len(q) + len(show); rows = [show] if show else []; top = ""
    if long(q, show):
        room = MOST // max(1, len(parts) + len(rows)); parts = [squeeze(p, room) for p in parts]; rows = [squeeze(r, room) for r in rows]; top = fill("cut", l, str(size)) + "\n"
    return Own(top + fill(k, l, *parts) + "".join("\n" + note(r, l) for r in rows))
def short(t):
    """Для голоса: без путей и расширений, не длиннее трёх слов."""
    t = re.split(r"[\\/]", t.strip(" \\/"))[-1]; t = re.sub(r"\.\w{2,4}$", "", t); w = re.findall(r"[^\W_][\w'’-]*", t)
    return " ".join(w if len(t) <= 28 else w[:3]) if not re.search(r"\d{3,}", t) else ""
def voice(q, lang=None, show=""):
    """Что сказать вслух: коротко, целиком всё видно на карточке. Русского в чужой разговор не вносим."""
    l = lang_of(lang); k, a = parse(q)
    if k in ("press", "window"): s = fill(k, l, short(a[0]) or a[0][:28])
    elif k == "move": s = " ".join(fill("say_move", l, short(a[0])).split()).replace(" ?", "?" if l != "fr" else " ?")
    elif k in ("risk", "command"): s = T["say_" + k][l]
    elif k == "other": s = q if l == "ru" and len(q) < 120 else T["say_other"][l]
    else: s = fill(k, l, *a)
    return Own(s + (" " + T["say_cut"][l] if long(q, show) else ""))
def again(lang=None): return Own(T["again"][lang_of(lang)])
def time_for(text):
    """Сколько секунд ждать ответа: длинный текст ещё нужно успеть прочитать."""
    return 30 + len(text) / 14
