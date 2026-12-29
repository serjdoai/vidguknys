"""Сторож. Запускает main.py и следит за ним: упал - поднимает снова; новая починка не ожила - возвращает старую версию.
Коды выхода main.py: 0 - выключили сами, 7 - перезапуск после починки, остальное - падение."""
import json, os, re, subprocess, sys, time
import repair
def log(*a):
    with open(repair.P("log.txt"), "a", encoding="utf-8") as f: print(time.strftime("%H:%M:%S"), *a, file=f)
def last_step():
    L = [l for l in repair.read(repair.P("log.txt")).splitlines() if " | " in l and l[:2].isdigit()]; return L[-1][9:80] if L else ""
def where():
    """Последние строки кода перед падением: ears.py:120 <- main.py:89"""
    t = repair.read(repair.P("crash.txt")).split("Current thread")[-1]
    return " <- ".join(f"{os.path.basename(a.replace(chr(92), '/'))}:{b}" for a, b in re.findall(r'File "([^"]+)", line (\d+)', t)[:4]) or "неизвестно"
def run(args, wait=150):
    falls = []
    while True:
        d = json.loads(repair.read(repair.NEW) or "{}")
        if d.get("half"): repair.back("обновление оборвалось посередине"); log("сторож: обновление оборвалось, вернул прежнюю версию"); d = {}
        trial = d.get("trial")
        if os.path.exists(repair.ALIVE): os.remove(repair.ALIVE)
        p = subprocess.Popen([sys.executable, "-X", "utf8", repair.P("main.py"), *args], cwd=repair.S.HERE); end = time.time() + wait; args = []
        if trial:
            while time.time() < end and p.poll() is None and not os.path.exists(repair.ALIVE): time.sleep(0.5)
            if not os.path.exists(repair.ALIVE):
                if p.poll() is None: p.kill(); p.wait()
                repair.back("новая версия не запустилась"); log("сторож: вернул прежнюю версию"); continue
            d["trial"] = False; repair.write(repair.NEW, json.dumps(d))
        code = p.wait()
        if code == 0: return "выключен"
        if code == 7: continue
        falls = [t for t in falls if time.time() - t < 600] + [time.time()]
        what, fall = last_step(), where(); log(f"сторож: программа упала, код {code & 0xFFFFFFFF:#x}, последнее: {what}")
        with open(repair.FIX, "a", encoding="utf-8") as f: f.write(f"- {repair.now()} Программа упала сама, код {code & 0xFFFFFFFF:#x}, последнее действие: {what}. Место падения: {fall}.\n")
        if len(falls) >= 4: log("сторож: падает слишком часто, больше не поднимаю"); return "сдался"
        time.sleep(2)
if __name__ == "__main__": run(sys.argv[1:])
