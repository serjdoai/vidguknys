"""Руки: управляет экраном через Windows MCP (github.com/CursorTouch/Windows-MCP, версия закреплена).
Экран, мышь, клавиатура и системные команды PowerShell. Команды, которые что-то меняют, спрашивает brain.py."""
import re, time
from touch import Wire            # связь с Windows MCP: клики, печать и команды идут через неё только по билету согласия
KINDS = {"button":"кнопка","edit":"поле","hyperlink":"ссылка","link":"ссылка","list item":"строка","tab item":"вкладка",
         "document":"страница","menu item":"меню","check box":"галочка","combo box":"список","tree item":"строка","data item":"строка"}
EL = re.compile(r'\[#(\d+)\] \((-?\d+),(-?\d+)\) ([\w ]+?) "(.*)"  \[action: \w+\](.*)$')

class Hands(Wire):
    def __init__(self, cmd=None): super().__init__(cmd); self.items = {}; self.title = ""; self.texts = []; self.stat = ""; self.cost = 0.0
    def look(self):
        """Только активное окно, коротким списком: номер, что это, название."""
        t0 = time.time(); text, _ = self.tool("Snapshot"); self.cost = time.time() - t0
        m = re.search(r"Focused Window:\s*\n(.*?)\n\s*\n?Opened Windows:", text, re.S)
        rows = [l for l in (m[1] if m else "").splitlines() if l.strip() and not re.match(r"\s*(Name\b|-+)", l)]
        self.title = re.split(r"\s{2,}", rows[0].strip())[0] if rows and "No active window" not in rows[0] else ""
        wins, cur = [], None                                # окна в порядке Windows MCP: активное первым
        for l in text.splitlines():
            w = re.search(r'── window "(.*)"$', l)
            if w: cur = {"name": w[1], "els": [], "texts": []}; wins.append(cur); continue
            if not cur: continue
            e = EL.search(l); t = re.search(r'── text "(.+)"$', l)
            if e and e[4] in ("word", "group", "navigation", "pane", "image"): continue           # мусор: отдельные слова и рамки
            if e: cur["els"].append((int(e[1]), {"xy":(int(e[2]),int(e[3])),"kind":KINDS.get(e[4], e[4]),"name":e[5],"meta":e[6].strip()}))
            elif t: cur["texts"].append(t[1])
        flat = lambda x: re.sub(r"[\W_]+", "", x.lower())
        apps = [w for w in wins if w["els"] and w["name"] not in ("Taskbar", "Desktop")]
        win = next((w for w in apps if self.title and flat(w["name"]) == flat(self.title)), None) \
            or next((w for w in apps if len(flat(self.title)) > 3 and (flat(self.title) in flat(w["name"]) or len(flat(w["name"])) > 3 and flat(w["name"]) in flat(self.title))), None) \
            or (apps[0] if apps else {"name": self.title, "els": [], "texts": []})
        self.title = win["name"] or self.title; self.items = dict(win["els"]); self.texts = win["texts"]
        self.stat = f"окон {len(wins)}, элементов всего {sum(len(w['els']) for w in wins)}, в активном {len(win['els'])}, текстов {len(win['texts'])}"
        return [i for i, _ in win["els"]]
    def screen(self, limit=130):
        order = self.look(); L = [f"Окно: {self.title or 'нет'}"]
        for i in order[:limit]:
            e = self.items[i]; meta = " ".join(re.findall(r'\[(focused|selected|password|value:"[^"]{0,60})', e["meta"]))
            L.append(f"{i} {e['kind']}: {e['name'][:90] or '(без названия)'}" + (f" [{meta}]" if meta else ""))
        if len(order) > limit: L.append(f"... ещё {len(order)-limit}, прокрути или уточни")
        if self.texts: L.append("Текст на экране: " + " | ".join(x[:120] for x in self.texts[-60:])[:3000])
        return "\n".join(L)
    def settled(self):
        """Экран после действия. Второй взгляд только если страница ещё не успела измениться."""
        time.sleep(0.15); before = getattr(self, "last", None); a = self.screen()
        if (a == before or len(self.items) < 20) and self.cost < 3: time.sleep(0.4); a = self.screen()
        self.last = a; return a
