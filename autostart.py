"""Запуск вместе с Windows и защита от двух копий сразу. Запись одна, в автозагрузке текущего пользователя; отключить можно в Диспетчере задач, вкладка «Автозагрузка»."""
import ctypes, os, sys
import settings as S
KEY, NAME, MARK = r"Software\Microsoft\Windows\CurrentVersion\Run", "Otzovis", os.path.join(S.HERE, "autostart.txt")
def command(): return f'"{os.path.join(S.HERE, "venv", "Scripts", "pythonw.exe")}" -X utf8 "{os.path.join(S.HERE, "guard.py")}" --auto'
def value():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as k: return str(winreg.QueryValueEx(k, NAME)[0])
    except OSError: return ""
def state(): return bool(value())
def other():
    """Запись есть, но это другая, живая копия программы: её не трогаем."""
    v = value(); p = v.split('"')[-2] if v.count('"') > 3 else ""; return bool(p) and os.path.normcase(p) != os.path.normcase(os.path.join(S.HERE, "guard.py")) and os.path.exists(p)
def put(on):
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY) as k:
        if on: winreg.SetValueEx(k, NAME, 0, winreg.REG_SZ, command())
        elif state() and not other(): winreg.DeleteValue(k, NAME)
    with open(MARK, "w", encoding="utf-8") as f: f.write("включён" if on else "выключен")
    print("автозапуск:", "включён" if on else "выключен", flush=True)
NAMES = ("Відгукнись", "Vidguknys", "Otzovis")                # как ярлык мог называться раньше или при другом языке
def _desk(): b = ctypes.create_unicode_buffer(260); ctypes.windll.shell32.SHGetFolderPathW(None, 16, None, 0, b); return b.value      # 16 - рабочий стол
def _link():
    """Ярлык через IShellLinkW: WScript.Shell не понимает букв, которых нет в кодировке Windows, и на папке с украинским именем в английской Windows ярлык не создавался."""
    from comtypes import CoInitialize; CoInitialize()
    from comtypes.client import CreateObject; from comtypes.persist import IPersistFile; from comtypes.shelllink import IShellLinkW, ShellLink
    l = CreateObject(ShellLink, interface=IShellLinkW); return l, l.QueryInterface(IPersistFile)
def ours(path):
    """Ведёт ли этот ярлык в эту папку. Чужую копию программы не трогаем."""
    l, f = _link(); f.Load(path, 0); return os.path.normcase(l.GetWorkingDirectory().rstrip("\\")) == os.path.normcase(S.HERE)
def shortcut(desk=None):
    """Ярлык на рабочем столе, один: свои прежние под другим названием убираются."""
    desk = desk or _desk(); l, f = _link()
    l.SetPath(os.path.join(S.HERE, "2-start.bat")); l.SetWorkingDirectory(S.HERE); l.ShowCmd = 7; l.SetIconLocation(os.path.join(S.HERE, "ui", "orb.ico"), 0); f.Save(os.path.join(desk, S.TITLE + ".lnk"), True)
    for n in NAMES:
        p = os.path.join(desk, n + ".lnk")
        if n != S.TITLE and os.path.exists(p) and ours(p): os.remove(p)
def relabel(desk=None):
    """Свой ярлык под прежним названием или на другом языке: переименовать, второго не заводить."""
    try:
        desk = desk or _desk(); new = os.path.join(desk, S.TITLE + ".lnk")
        for n in NAMES:
            p = os.path.join(desk, n + ".lnk")
            if n != S.TITLE and os.path.exists(p) and ours(p): os.remove(p) if os.path.exists(new) else os.rename(p, new)
    except Exception as e: print("ярлык: не переименовался,", e, flush=True)
def first():
    """При первом запуске включить, если при установке не отказались. Выключенное в файле autostart.txt не трогаем."""
    relabel()
    try:
        import winreg
        try:                                                  # прежнее название программы: убрать, чтобы не запускалась дважды
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY, 0, winreg.KEY_ALL_ACCESS) as k: winreg.DeleteValue(k, "Golosovoy Claude")
            put(True)
        except OSError: pass
        if not os.path.exists(MARK): put(S.ME.get("autostart", True))
        elif state() and not other(): put(True)             # папку могли перенести: обновить путь
    except Exception as e: print("автозапуск: не вышло,", e, flush=True)
def alone():
    """True, если другой копии нет."""
    global _m
    k = ctypes.WinDLL("kernel32", use_last_error=True); _m = k.CreateMutexW(None, False, "Local\\GolosovoyClaude"); return ctypes.get_last_error() != 183
if __name__ == "__main__" and "--shortcut" in sys.argv: shortcut()
