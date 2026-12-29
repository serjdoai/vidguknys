// Маленький помощник для окон, запущенных от администратора. Обычным программам Windows не даёт нажимать в таких окнах.
// Умеет только: подвинуть мышь, кликнуть, прокрутить, нажать клавишу, напечатать текст, закрыть, свернуть или показать окно.
// Ещё умеет запустить программу, которой нужны эти права, чтобы Windows не просила нажимать «Да» рукой каждый раз. Правила запуска проверяет сам, см. Fit:
// только .exe из Program Files, с действительной подписью издателя, из папки, куда обычные программы писать не могут, без параметров и только из списка apps.txt рядом с ним.
// Файлы не трогает, команды не запускает, в интернет не выходит. Командные строки, реестр и системные консоли не обслуживает и не запускает.
// Собирается на самом компьютере при включении (install.ps1), лежит в Program Files, куда обычные программы писать не могут.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Security.AccessControl;
using System.Security.Principal;
using System.Text;
using System.Threading;
using Microsoft.Win32.SafeHandles;

static class Helper {
    const string PIPE = @"\\.\pipe\otzovis-admin";
    const string VERSION = "2";
    const int IDLE = 15 * 60 * 1000;                        // столько без дела - и выключается сам
    static readonly HashSet<string> NEVER = new HashSet<string>(StringComparer.OrdinalIgnoreCase) {
        "cmd", "powershell", "powershell_ise", "pwsh", "windowsterminal", "openconsole", "conhost", "wt", "regedit", "mmc", "consent", "secpol", "gpedit", "bash", "wsl", "python", "pythonw" };
    // Не запускать никогда: то, что само умеет выполнять команды, сценарии или чужие библиотеки
    static readonly HashSet<string> SHELLS = new HashSet<string>(StringComparer.OrdinalIgnoreCase) {
        "msiexec", "mshta", "wscript", "cscript", "rundll32", "regsvr32", "regsvcs", "regasm", "installutil", "msbuild", "csc", "vbc", "jsc", "csi", "dotnet", "forfiles", "pcalua", "schtasks", "at", "sc", "net", "net1", "reg", "bcdedit", "wmic", "certutil", "bitsadmin", "hh", "control",
        "explorer", "taskmgr", "eventvwr", "perfmon", "msconfig", "node", "java", "javaw", "javaws", "perl", "wperl", "ruby", "rubyw", "php", "lua", "tclsh", "wish", "sh", "zsh", "dash", "busybox", "git", "git-bash", "git-cmd", "mintty", "ssh", "py", "pyw", "autohotkey", "autoit3",
        "conemu", "conemu64", "cmder", "far", "vim", "gvim", "code", "devenv", "sqlcmd", "ssms", "psexec", "psexec64", "procexp", "procexp64", "otzovisadmin" };

    [StructLayout(LayoutKind.Sequential)] struct SA { public int len; public IntPtr sd; public int inherit; }
    [StructLayout(LayoutKind.Sequential)] struct PT { public int x, y; }
    [StructLayout(LayoutKind.Sequential)] struct KEY { public ushort vk, scan; public uint flags, time; public UIntPtr extra; }
    [StructLayout(LayoutKind.Sequential)] struct MOUSE { public int dx, dy; public uint data, flags, time; public UIntPtr extra; }
    [StructLayout(LayoutKind.Explicit)] struct UN { [FieldOffset(0)] public MOUSE m; [FieldOffset(0)] public KEY k; }
    [StructLayout(LayoutKind.Sequential)] struct INPUT { public uint type; public UN u; }
    [DllImport("kernel32", SetLastError = true, CharSet = CharSet.Unicode)] static extern SafeFileHandle CreateNamedPipeW(string n, uint open, uint mode, uint max, uint o, uint i, uint t, ref SA sa);
    [DllImport("kernel32", SetLastError = true)] static extern bool ConnectNamedPipe(SafeFileHandle h, IntPtr o);
    [DllImport("kernel32", SetLastError = true)] static extern bool DisconnectNamedPipe(SafeFileHandle h);
    [DllImport("kernel32", SetLastError = true)] static extern bool GetNamedPipeClientProcessId(SafeFileHandle h, out uint pid);
    [DllImport("kernel32", SetLastError = true)] static extern IntPtr OpenProcess(uint a, bool i, uint pid);
    [DllImport("kernel32", SetLastError = true, CharSet = CharSet.Unicode)] static extern bool QueryFullProcessImageNameW(IntPtr p, uint f, StringBuilder s, ref uint n);
    [DllImport("kernel32")] static extern bool CloseHandle(IntPtr h);
    [DllImport("advapi32", SetLastError = true, CharSet = CharSet.Unicode)] static extern bool ConvertStringSecurityDescriptorToSecurityDescriptorW(string s, uint rev, out IntPtr sd, IntPtr n);
    [DllImport("advapi32", SetLastError = true)] static extern bool OpenProcessToken(IntPtr p, uint a, out IntPtr t);
    [DllImport("advapi32", SetLastError = true)] static extern bool GetTokenInformation(IntPtr t, int c, out int v, int n, out int got);
    [DllImport("kernel32", SetLastError = true, CharSet = CharSet.Unicode)] static extern uint GetFinalPathNameByHandleW(SafeFileHandle h, StringBuilder s, uint n, uint f);
    [DllImport("wintrust", CharSet = CharSet.Unicode)] static extern int WinVerifyTrust(IntPtr h, ref Guid action, ref WTD d);
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)] struct WFILE { public int size; public string path; public IntPtr file, subject; }
    [StructLayout(LayoutKind.Sequential)] struct WTD { public int size; public IntPtr policy, sip; public int ui, revoke, union; public IntPtr info; public int state; public IntPtr data, url; public int flags, context; public IntPtr sig; }
    [DllImport("user32")] static extern bool SetProcessDpiAwarenessContext(IntPtr v);
    [DllImport("user32")] static extern bool SetProcessDPIAware();
    [DllImport("user32")] static extern bool SetCursorPos(int x, int y);
    [DllImport("user32")] static extern IntPtr WindowFromPoint(PT p);
    [DllImport("user32")] static extern IntPtr GetAncestor(IntPtr h, uint f);
    [DllImport("user32")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32")] static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32")] static extern bool ShowWindow(IntPtr h, int c);
    [DllImport("user32")] static extern bool IsIconic(IntPtr h);
    [DllImport("user32")] static extern bool IsWindow(IntPtr h);
    [DllImport("user32")] static extern bool PostMessageW(IntPtr h, uint m, IntPtr w, IntPtr l);
    [DllImport("user32")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32")] static extern uint MapVirtualKeyW(uint c, uint t);
    [DllImport("user32", SetLastError = true)] static extern uint SendInput(uint n, INPUT[] i, int size);

    static string PathOf(uint pid) {
        IntPtr p = OpenProcess(0x1000, false, pid); if (p == IntPtr.Zero) return "";
        try { StringBuilder s = new StringBuilder(1024); uint n = 1024; return QueryFullProcessImageNameW(p, 0, s, ref n) ? s.ToString() : ""; } finally { CloseHandle(p); }
    }
    static bool Elevated(uint pid) {
        IntPtr p = OpenProcess(0x1000, false, pid), t; if (p == IntPtr.Zero) return false;
        try { if (!OpenProcessToken(p, 8, out t)) return false; int v, n; bool ok = GetTokenInformation(t, 20, out v, 4, out n); CloseHandle(t); return ok && v != 0; } finally { CloseHandle(p); }
    }
    // Можно ли действовать в этом окне: только окно с правами администратора и не командная строка
    static void Check(IntPtr h, bool closing) {
        IntPtr root = GetAncestor(h, 2); if (root == IntPtr.Zero) root = h;
        if (root == IntPtr.Zero || !IsWindow(root)) throw new Exception("no window");
        uint pid; GetWindowThreadProcessId(root, out pid);
        if (!Elevated(pid)) throw new Exception("not elevated");
        if (!closing && NEVER.Contains(Path.GetFileNameWithoutExtension(PathOf(pid)))) throw new Exception("forbidden");
    }
    static void Send(params INPUT[] i) { if (SendInput((uint)i.Length, i, Marshal.SizeOf(typeof(INPUT))) != i.Length) throw new Exception("not sent"); }
    static INPUT M(uint flags, int data) { INPUT i = new INPUT(); i.type = 0; i.u.m.flags = flags; i.u.m.data = unchecked((uint)data); return i; }
    static INPUT K(ushort vk, ushort scan, uint flags) { INPUT i = new INPUT(); i.type = 1; i.u.k.vk = vk; i.u.k.scan = scan; i.u.k.flags = flags; return i; }
    static void Move(int x, int y) { if (!SetCursorPos(x, y)) throw new Exception("mouse"); Thread.Sleep(20); }
    static IntPtr Under(int x, int y) { PT p; p.x = x; p.y = y; return WindowFromPoint(p); }

    // ---- запуск программ
    static readonly string BOX = AppDomain.CurrentDomain.BaseDirectory;      // Program Files: писать сюда может только администратор, то есть сам помощник
    static string AppsFile { get { return Path.Combine(BOX, "apps.txt"); } }
    static List<string> Apps() { List<string> l = new List<string>(); if (File.Exists(AppsFile)) foreach (string s in File.ReadAllLines(AppsFile, Encoding.UTF8)) if (s.Trim().Length > 0) l.Add(s.Trim()); return l; }
    static bool Has(List<string> l, string p) { return l.Exists(delegate(string x) { return string.Equals(x, p, StringComparison.OrdinalIgnoreCase); }); }
    static string Path64(string s) { string p = Encoding.UTF8.GetString(Convert.FromBase64String(s)); if (p.Length < 8 || p.Length > 400 || p[1] != ':' || p[2] != '\\' || p.IndexOf(':', 2) >= 0 || p.IndexOfAny(Path.GetInvalidPathChars()) >= 0) throw new Exception("path"); return p; }
    static bool Signed(string path, SafeFileHandle h) {
        WFILE f = new WFILE(); f.size = Marshal.SizeOf(typeof(WFILE)); f.path = path; f.file = h.DangerousGetHandle();
        IntPtr m = Marshal.AllocHGlobal(f.size); Marshal.StructureToPtr(f, m, false);
        try {
            Guid g = new Guid("00AAC56B-CD44-11d0-8CC2-00C04FC295EE"); WTD d = new WTD(); d.size = Marshal.SizeOf(typeof(WTD)); d.ui = 2; d.union = 1; d.info = m; d.state = 1;
            d.flags = 0x10 | 0x1000 | 0x2000;                    // без сети: в интернет помощник не ходит; MD2 и MD4 не годятся
            int r = WinVerifyTrust(new IntPtr(-1), ref g, ref d); d.state = 2; WinVerifyTrust(new IntPtr(-1), ref g, ref d); return r == 0;
        } finally { Marshal.DestroyStructure(m, typeof(WFILE)); Marshal.FreeHGlobal(m); }
    }
    // Файл или папку может изменить кто-то кроме администратора и самой Windows: туда подложат свою библиотеку, и она получит права программы
    static bool Loose(FileSystemSecurity a) {
        HashSet<string> own = new HashSet<string> { "S-1-5-18", "S-1-5-32-544", "S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464" };
        if (!own.Contains(a.GetOwner(typeof(SecurityIdentifier)).Value)) return true;
        const int WRITE = 0x2 | 0x4 | 0x40 | 0x10000 | 0x40000 | 0x80000 | 0x40000000 | 0x10000000;
        foreach (FileSystemAccessRule r in a.GetAccessRules(true, true, typeof(SecurityIdentifier)))
            if (r.AccessControlType == AccessControlType.Allow && (r.PropagationFlags & PropagationFlags.InheritOnly) == 0 && ((int)r.FileSystemRights & WRITE) != 0 && !own.Contains(r.IdentityReference.Value)) return true;
        return false;
    }
    // Годится ли программа. Возвращает настоящий путь, без ссылок; f держит файл открытым, и пока идёт проверка и запуск, подменить его нельзя
    static string Fit(string asked, FileStream f) {
        StringBuilder b = new StringBuilder(1024); uint n = GetFinalPathNameByHandleW(f.SafeFileHandle, b, 1024, 0); string p = b.ToString();
        if (n == 0 || n >= 1024 || !p.StartsWith(@"\\?\") || p.StartsWith(@"\\?\UNC\", StringComparison.OrdinalIgnoreCase)) throw new Exception("place");
        p = p.Substring(4); string root = null;
        foreach (Environment.SpecialFolder k in new[] { Environment.SpecialFolder.ProgramFiles, Environment.SpecialFolder.ProgramFilesX86 }) {
            string r = Environment.GetFolderPath(k).TrimEnd('\\') + "\\"; if (r.Length > 3 && p.StartsWith(r, StringComparison.OrdinalIgnoreCase)) root = r;
        }
        if (root == null || !p.EndsWith(".exe", StringComparison.OrdinalIgnoreCase) || p.StartsWith(BOX, StringComparison.OrdinalIgnoreCase)) throw new Exception("place");
        string was = FileVersionInfo.GetVersionInfo(p).OriginalFilename ?? "";      // переименованная командная строка остаётся командной строкой
        foreach (string s in new[] { Path.GetFileNameWithoutExtension(p), was.Split('.')[0].Trim() }) if (NEVER.Contains(s) || SHELLS.Contains(s)) throw new Exception("forbidden");
        if (Loose(File.GetAccessControl(p))) throw new Exception("open");
        for (string d = Path.GetDirectoryName(p); d != null && d.Length >= root.Length - 1; d = Path.GetDirectoryName(d)) if (Loose(Directory.GetAccessControl(d))) throw new Exception("open");
        if (!Signed(p, f.SafeFileHandle)) throw new Exception("unsigned");
        return p;
    }
    static FileStream Hold(string p) { try { return new FileStream(p, FileMode.Open, FileAccess.Read, FileShare.Read); } catch (Exception) { throw new Exception("no file"); } }
    static string Launch(string p) {
        using (FileStream f = Hold(p)) {
            string real = Fit(p, f); if (!Has(Apps(), real)) throw new Exception("not allowed");
            ProcessStartInfo s = new ProcessStartInfo(real); s.UseShellExecute = false; s.WorkingDirectory = Path.GetDirectoryName(real);
            // переменные среды человека может менять любая его программа, а через них подсовывают библиотеки: берём системные и несколько безобидных
            string win = Environment.GetFolderPath(Environment.SpecialFolder.Windows); s.EnvironmentVariables.Clear();
            foreach (System.Collections.DictionaryEntry e in Environment.GetEnvironmentVariables(EnvironmentVariableTarget.Machine)) s.EnvironmentVariables[(string)e.Key] = Environment.ExpandEnvironmentVariables((string)e.Value);
            s.EnvironmentVariables["SystemRoot"] = win; s.EnvironmentVariables["windir"] = win; s.EnvironmentVariables["SystemDrive"] = win.Substring(0, 2); s.EnvironmentVariables["ComSpec"] = Path.Combine(win, @"System32\cmd.exe");
            s.EnvironmentVariables["ProgramFiles"] = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles); s.EnvironmentVariables["ProgramFiles(x86)"] = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86);
            s.EnvironmentVariables["ProgramData"] = s.EnvironmentVariables["ALLUSERSPROFILE"] = Environment.GetFolderPath(Environment.SpecialFolder.CommonApplicationData);
            s.EnvironmentVariables["CommonProgramFiles"] = Environment.GetFolderPath(Environment.SpecialFolder.CommonProgramFiles); s.EnvironmentVariables["USERNAME"] = Environment.UserName; s.EnvironmentVariables["USERDOMAIN"] = Environment.UserDomainName; s.EnvironmentVariables["COMPUTERNAME"] = Environment.MachineName;
            string me = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            s.EnvironmentVariables["USERPROFILE"] = me; s.EnvironmentVariables["APPDATA"] = Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData); s.EnvironmentVariables["LOCALAPPDATA"] = local; s.EnvironmentVariables["TEMP"] = s.EnvironmentVariables["TMP"] = Path.Combine(local, "Temp");
            using (Process q = Process.Start(s)) return "ok " + q.Id;
        }
    }

    static string Do(string line) {
        string[] a = line.Split(' '); int n;
        switch (a[0]) {
            case "ping": return "ok " + VERSION;
            case "quit": Environment.Exit(0); return "";
            case "fit": using (FileStream f = Hold(Path64(a[1]))) return "ok " + Fit(Path64(a[1]), f);
            case "allow":
                using (FileStream f = Hold(Path64(a[1]))) {
                    string real = Fit(Path64(a[1]), f); List<string> l = Apps(); if (!Has(l, real)) { if (l.Count >= 100) throw new Exception("many"); l.Add(real); File.WriteAllLines(AppsFile, l.ToArray(), new UTF8Encoding(false)); }
                    return "ok " + real;
                }
            case "forget": { string p = Path64(a[1]); List<string> l = Apps(); l.RemoveAll(delegate(string z) { return string.Equals(z, p, StringComparison.OrdinalIgnoreCase); }); File.WriteAllLines(AppsFile, l.ToArray(), new UTF8Encoding(false)); return "ok"; }
            case "run": return Launch(Path64(a[1]));
            case "move": Check(GetForegroundWindow(), true); Move(int.Parse(a[1]), int.Parse(a[2])); return "ok";
            case "click":
                int x = int.Parse(a[1]), y = int.Parse(a[2]); n = Math.Max(1, Math.Min(2, int.Parse(a[3])));
                Check(Under(x, y), false); Move(x, y);
                for (; n > 0; n--) { Send(M(2, 0)); Thread.Sleep(10); Send(M(4, 0)); Thread.Sleep(30); }
                return "ok";
            case "wheel":
                x = int.Parse(a[1]); y = int.Parse(a[2]); Check(Under(x, y), false); Move(x, y);
                n = int.Parse(a[3]); if (Math.Abs(n) > 12000) throw new Exception("wheel"); Send(M(0x0800, n)); return "ok";
            case "keys":                                         // keys 17:0,65:0 1 - коды клавиш и сколько раз
                Check(GetForegroundWindow(), false); List<INPUT> down = new List<INPUT>(), up = new List<INPUT>();
                foreach (string s in a[1].Split(',')) {
                    ushort vk = ushort.Parse(s.Split(':')[0]); uint ext = s.EndsWith(":1") ? 1u : 0u;
                    if (vk == 0x5B || vk == 0x5C) throw new Exception("forbidden");      // клавиша Windows
                    down.Add(K(vk, (ushort)MapVirtualKeyW(vk, 0), ext)); up.Insert(0, K(vk, (ushort)MapVirtualKeyW(vk, 0), ext | 2));
                }
                for (n = Math.Max(1, Math.Min(60, int.Parse(a[2]))); n > 0; n--) { Send(down.ToArray()); Send(up.ToArray()); Thread.Sleep(15); }
                return "ok";
            case "text":
                string t = Encoding.UTF8.GetString(Convert.FromBase64String(a[1])); if (t.Length > 4000) throw new Exception("long");
                foreach (char c in t) { if (c < ' ') continue; Check(GetForegroundWindow(), false); if (c == ' ') Send(K(0x20, 57, 0), K(0x20, 57, 2)); else Send(K(0, c, 4), K(0, c, 6)); Thread.Sleep(6); }
                return "ok";
            case "win":
                IntPtr h = new IntPtr(long.Parse(a[2])); Check(h, a[1] == "close" || a[1] == "min");
                if (a[1] == "close") { if (!PostMessageW(h, 0x0010, IntPtr.Zero, IntPtr.Zero)) throw new Exception("close"); }
                else if (a[1] == "min") ShowWindow(h, 6);
                else if (a[1] == "max") ShowWindow(h, 3);
                else if (a[1] == "restore") ShowWindow(h, 9);
                else if (a[1] == "focus") { if (IsIconic(h)) ShowWindow(h, 9); Send(K(0x12, 0, 0), K(0xE8, 0, 0), K(0xE8, 0, 2)); SetForegroundWindow(h); Send(K(0xE8, 0, 0), K(0xE8, 0, 2), K(0x12, 0, 2)); }
                else throw new Exception("what");
                return "ok";
        }
        throw new Exception("unknown");
    }
    static void Main() {
        bool first; Mutex one = new Mutex(true, @"Local\OtzovisAdminHelper", out first); if (!first) return;
        try { if (!SetProcessDpiAwarenessContext(new IntPtr(-4))) SetProcessDPIAware(); } catch (EntryPointNotFoundException) { SetProcessDPIAware(); }
        string home = File.ReadAllText(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "home.txt")).Trim().TrimEnd('\\') + "\\";      // папка программы: отвечаем только ей
        SA sa = new SA(); sa.len = Marshal.SizeOf(typeof(SA));
        // доступ только этому пользователю; метка ME - иначе программа с обычными правами не сможет сюда написать
        string sddl = "D:P(A;;GA;;;SY)(A;;GRGW;;;" + WindowsIdentity.GetCurrent().User.Value + ")S:(ML;;NW;;;ME)";
        if (!ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl, 1, out sa.sd, IntPtr.Zero)) return;
        SafeFileHandle pipe = CreateNamedPipeW(PIPE, 3 | 0x00080000, 0 | 8, 1, 65536, 65536, 0, ref sa); if (pipe.IsInvalid) return;
        Timer idle = new Timer(delegate { Environment.Exit(0); }, null, IDLE, Timeout.Infinite);
        while (true) {
            if (!ConnectNamedPipe(pipe, IntPtr.Zero) && Marshal.GetLastWin32Error() != 535) { Thread.Sleep(50); DisconnectNamedPipe(pipe); continue; }
            idle.Change(IDLE, Timeout.Infinite);
            try {
                uint pid; bool ours = GetNamedPipeClientProcessId(pipe, out pid) && PathOf(pid).StartsWith(home, StringComparison.OrdinalIgnoreCase);
                FileStream f = new FileStream(new SafeFileHandle(pipe.DangerousGetHandle(), false), FileAccess.ReadWrite, 1, false);
                StringBuilder s = new StringBuilder(); int b;
                while ((b = f.ReadByte()) > 0 && b != '\n' && s.Length < 20000) s.Append((char)b);
                string r; try { r = ours ? Do(s.ToString().Trim()) : "no stranger"; } catch (Exception e) { r = "no " + e.Message; }
                byte[] o = Encoding.UTF8.GetBytes(r + "\n"); f.Write(o, 0, o.Length); f.Flush(); f.ReadByte();      // ждём, пока та сторона прочитает и закроет
            } catch (IOException) { }
            DisconnectNamedPipe(pipe);
        }
    }
}
