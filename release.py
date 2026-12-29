"""Выпуск версии для других. Берёт из рабочей папки только файлы программы, ищет в них личное и собирает чистую папку и архив.
    python release.py 2.4 --repo имя/репозиторий --out куда
Нашлось личное или не прошла проверка - выпуска нет."""
import argparse, json, os, re, shutil, sys, zipfile
import repair, settings as S
FILES = ["1-install.bat", "2-start.bat", "3-uninstall.bat", "env.bat", "install.ps1", "uninstall.ps1", "requirements.txt", "windows-mcp.toml", ".gitignore", "README.md", "README.en.md", "INSTALL.md", "INSTALL.en.md", "skills.md", "labels.txt", "wizard.ps1", "uk-stress.bin", "de-stress.bin", "admin/helper.cs", "admin/install.ps1", "ui/orb.png", "ui/orb.ico", "ui/FixelDisplay-Bold.ttf", "ui/FixelDisplay-SemiBold.ttf", "ui/FixelText-Medium.ttf", "ui/FixelText-SemiBold.ttf", "ui/Fixel-OFL.txt",
         *sorted(f for f in ("admin answer asks autostart brain check commands consent craft direct ears feed fetch guard hands heard hello labels lessons live main match pc phrases proofs release repair routes selftest settings setup_me share sounds stand stress tongues touch ui_window update".split()))]
FILES = [f if "." in f else f + ".py" for f in FILES]
SECRET = {"почта": r"[\w.+-]+@(?!gmail\.com\b)[\w-]+\.\w{2,}|\b[\w.+-]{3,}@gmail\.com", "телефон": r"(?<![\d.])\+\d[\d ()-]{8,}\d", "ключ": r"\b(sk-[A-Za-z0-9_-]{16,}|(ghp_|github_pat_|hf_)[A-Za-z0-9]{24,}|AKIA[A-Z0-9]{14,}|xox[bp]-[\w-]{12,})", "папка человека": r"[Cc]:\\+Users\\+(?!Public|%)\w+"}
FINE = {"me@gmail.com"}
COMMON = set(re.findall(r"[^\W\d_]{4,}", "Telegram аккаунт аккаунты главный основной рабочий несколько Exchange Tower Chat Group Channel Premium Claude Code Spotify Google Chrome Instagram Discord Notion Twitch YouTube CapCut Новости канал группа чат первый списке него него программы любимые мама папа брат сестра жена муж друг подруга контакт это работа Хозяин Хозяина Хозяину Хозяином живёт".lower()))
_mine = []
def mine():
    """Слова, по которым видно хозяина этой копии: из personal.md, его город, аккаунты и собеседники из журнала."""
    if _mine: return _mine[0]
    import lessons; t = [*lessons.facts(), *(S.CITY or ())[:1], *S.NAMES]
    try: t += list(json.load(open(repair.P("places.json"), encoding="utf-8")).get("accounts", {}))
    except (OSError, ValueError): pass
    for l in repair.read(repair.P("log.txt")).splitlines():        # с кем переписывался: заголовок «Чат @ Аккаунт»
        if m := re.search(r"окно «\W*([^»@]+?) @ \W*([^»(]+)", l): t += [m[1], m[2]]
    _mine.append({x for s in t if isinstance(s, str) for x in re.findall(r"[^\W\d_]{4,}", s) if x[0].isupper() and x.lower() not in COMMON and not re.match(r'(аккаунт|телеграм|инстаграм|контакт|основн|рабоч|главн|папк|программ|мам|пап|брат|сестр|жен|муж|друз|друг|живет|живёт)', x.lower())}); return _mine[0]
def personal(l):
    """Что личного в строке; пустой список - ничего."""
    rx = "|".join(map(re.escape, sorted(mine(), key=len, reverse=True)))
    return [f"{k}: {m.group(0)}" for k, r in SECRET.items() for m in re.finditer(r, l) if m.group(0) not in FINE] + ([f"личное слово: {m.group(0)}" for m in re.finditer(rf"(?<!\w)({rx})(?!\w)", l)] if rx else [])
def grow():
    """Общие правила, которым научилась эта копия, становятся умениями для всех. С личным - остаются здесь."""
    import lessons; own, know = lessons.load(), lessons.load(lessons.SKILLS); new, stay = [], []
    for k in (lessons.RULES, lessons.WAYS):
        left = []
        for x in own[k]:
            y = x.replace("(Хозяин) ", "")
            if personal(y): left.append(x); stay.append(y); continue
            if not lessons.same(y, know[k]): know[k].append(y); new.append(y)
        own[k] = left
    if new or any(own.values()) or stay:
        head = repair.read(lessons.SKILLS).split("\n## ")[0].rstrip()
        repair.write(lessons.SKILLS, head + "\n" + "".join(f"\n## {k}\n" + "".join(f"- {x}\n" for x in know[k]) for k in (lessons.RULES, lessons.WAYS)))
        shutil.copy(lessons.FILE, repair.P("backup", "lessons-before-release.md")) if os.path.exists(lessons.FILE) else None; lessons.save(own)
    return new, stay
def scan(files, root): return [f"{f}:{n} {x}" for f in files if not f.endswith((".png", ".ico", ".bin", ".ttf", "OFL.txt")) for n, l in enumerate(repair.read(os.path.join(root, *f.split("/"))).splitlines(), 1) for x in personal(l)]
def main():
    p = argparse.ArgumentParser(); p.add_argument("version"); p.add_argument("--repo", default=""); p.add_argument("--share-to", default=""); p.add_argument("--out", default=repair.P("backup", "release")); p.add_argument("--news", default=""); p.add_argument("--ok", default="", help="слова через запятую, которые проверил сам и которые личными не являются"); a = p.parse_args()
    lost = [f for f in FILES if not os.path.exists(repair.P(*f.split("/")))]
    if lost: sys.exit("Нет файлов: " + ", ".join(lost))
    new, stay = grow(); [print("+ новое умение для всех:", y) for y in new]; [print("  осталось личным:", y) for y in stay]
    fine = {x.strip() for x in a.ok.split(",") if x.strip()}; found = [x for x in scan(FILES, S.HERE) if x.rsplit(": ", 1)[-1] not in fine]
    if found: sys.exit("ВЫПУСКА НЕТ, в файлах личное:\n" + "\n".join(found[:40]))
    shutil.rmtree(a.out, ignore_errors=True); root = os.path.join(a.out, "vidguknys"); os.makedirs(root)
    for f in FILES: q = os.path.join(root, *f.split("/")); os.makedirs(os.path.dirname(q), exist_ok=True); shutil.copy(repair.P(*f.split("/")), q)
    old = {}
    try: old = json.load(open(repair.P("release.json"), encoding="utf-8"))
    except (OSError, ValueError): pass
    d = {"version": a.version, "repo": a.repo or old.get("repo", ""), "share_to": a.share_to or old.get("share_to", ""), "news": a.news, "files": FILES}
    json.dump(d, open(os.path.join(root, "release.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    why = repair.selftest(root)
    shutil.rmtree(os.path.join(root, "__pycache__"), ignore_errors=True)
    if why: sys.exit("ВЫПУСКА НЕТ, проверка не прошла: " + why)
    extra = [os.path.relpath(os.path.join(r, f), root).replace(os.sep, "/") for r, _, fs in os.walk(root) for f in fs]; extra = [f for f in extra if f not in FILES and f != "release.json"]
    if extra: sys.exit("ВЫПУСКА НЕТ, лишние файлы: " + ", ".join(extra))
    if os.path.isdir(repair.P("receiver")): shutil.copytree(root, os.path.join(a.out, "repo")); shutil.copytree(repair.P("receiver"), os.path.join(a.out, "repo", "receiver")); shutil.copytree(repair.P(".github"), os.path.join(a.out, "repo", ".github")); repair.write(os.path.join(a.out, "repo", ".gitattributes"), "* -text\n")      # то, что ложится в репозиторий (.gitattributes: скачанное через git совпадает с архивом байт в байт, иначе обновление примет все файлы за изменённые): программа и приёмник улучшений
    z = os.path.join(a.out, f"vidguknys-{a.version}.zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as h:
        for f in FILES + ["release.json"]: h.write(os.path.join(root, *f.split("/")), "vidguknys/" + f)
    shutil.copy(os.path.join(root, "release.json"), repair.P("release.json")); print(f"Готова версия {a.version}: {root}\n{z}, {os.path.getsize(z)/1e6:.1f} МБ, файлов {len(FILES) + 1}, личного не нашёл")
if __name__ == "__main__": sys.stdout.reconfigure(encoding="utf-8"); main()
