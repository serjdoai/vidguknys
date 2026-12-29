"""Выбор при установке: язык, автозапуск, доступ к окнам администратора, помощь автору. Имени, города и другого личного не спрашивает. Можно запустить и потом, чтобы поменять.
    python setup_me.py --lang uk --langs uk,ru,en --no-autostart
--langs - на каких языках говорит человек: остальные рассматриваться не будут. --share on - раз в день, во сне, отправлять автору слова об улучшениях. Доступ к окнам администратора сначала выключен, --admin on - включить.
--keep-phrases on - хранить последние 50 фраз (звук и текст) на этом компьютере. --auto-update - обновляться самому, во сне: по умолчанию приходит только уведомление"""
import argparse, json, os, sys
F = os.path.join(os.path.dirname(os.path.abspath(__file__)), "me.json"); ALL = ("ru", "uk", "en", "es", "fr", "de", "it", "pl", "pt")
def main(argv=None):
    p = argparse.ArgumentParser(); [p.add_argument("--" + x) for x in ("lang", "voice", "langs")]; [p.add_argument("--" + x, choices=("on", "off")) for x in ("keep-phrases", "share", "admin")]
    [p.add_argument("--" + x, action="store_true") for x in ("autostart", "no-autostart", "auto-update", "no-auto-update")]; a = p.parse_args(argv)
    try: me = json.load(open(F, encoding="utf-8"))
    except (OSError, ValueError): me = {}
    if a.lang: me["lang"] = a.lang.strip().lower()
    if a.voice: me["voice"] = a.voice.strip()
    if me.get("lang") not in ALL: me["lang"] = "uk"             # язык неизвестен - украинский
    if a.langs is not None:
        L = [x for x in dict.fromkeys([me["lang"], *a.langs.replace(",", " ").lower().split()]) if x in ALL]
        if len(L) > 1 or a.langs.strip().lower() == me["lang"]: me["langs"] = L
        else: me.pop("langs", None)                              # ни одного знакомого: рассматриваем все девять
    for k in ("keep_phrases", "share", "admin"):
        if v := getattr(a, k): me[k] = v == "on"
    me.setdefault("admin", False)                                 # включает только сам человек: чужая программа на компьютере могла бы этим доступом воспользоваться
    if a.autostart or a.no_autostart:
        me["autostart"] = not a.no_autostart
        if os.path.exists(M := os.path.join(os.path.dirname(F), "autostart.txt")): os.remove(M)      # выбрали заново: первый запуск применит
    if a.auto_update or a.no_auto_update: me["auto_update"] = a.auto_update
    with open(F, "w", encoding="utf-8") as f: json.dump(me, f, ensure_ascii=False, indent=1)
    import labels; print(labels.L("Выбор сохранён", me["lang"]))
if __name__ == "__main__": sys.stdout.reconfigure(encoding="utf-8"); main()
