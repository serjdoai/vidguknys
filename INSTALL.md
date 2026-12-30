# Setup guided by Claude

### [Українська](INSTALL.uk.md) | [English](INSTALL.md)

These instructions are for a Claude Code that a person asked to install the assistant from a link. Everything goes into one folder. Administrator rights are needed for one thing only, access to protected programs: Windows asks for permission once. The person can say no.

## 0. Can you install it at all

You need to be Claude Code on the person's own Windows computer: a terminal, or the Code tab of the Claude app with a Local session. If you are the ordinary chat, Cowork or a cloud session, you can't put programs on their computer. Don't pretend to. Tell the person to open the Claude app, go to the Code tab and send "Install this assistant for me" with the link to this repository.

Speak plainly. The person doesn't need words like "terminal", "registry" or "command", and don't send them off to type anything: whatever you can do yourself, do it. All they do is answer questions, press "Yes" in the Windows prompt and sign in to their account.

## 1. First tell the person, and get their consent

List this briefly; it matters:

- the program listens to the microphone all the time. Sound is recognised on the computer, sent nowhere, and not saved unless the person turns that on;
- when a request is more than a built-in command, Claude receives the text of the request and a picture of the active window, on the person's subscription;
- it moves the mouse and types. Before sending, deleting or buying anything it asks out loud;
- it repairs its own code through Claude when someone complains to it. It can't change the "ask permission" rules. To turn this off, set `SELF_REPAIR = False` in `settings.py`;
- it takes the city for the weather from Windows if location is allowed, otherwise from the internet address; it saves the city only if the person corrects it;
- complex requests, self-repair and creative tasks use the subscription limit. Sleep, speech recognition and simple commands don't.

This is a beta and it isn't signed by a publisher yet, so Windows may warn about it.

## 2. Ask

Exactly four questions, the same ones as in the setup window. Ask in the person's language.

1. Which language they prefer to speak and read: `uk en pt es fr de it pl ru`. And which others they speak: the program ignores the rest, so it won't mix them up. Any language other than Russian and English adds 1.2 GB. No answer means Ukrainian.
2. Whether to start with Windows. Usually yes.
3. Whether to allow protected programs (antivirus, installers). The person chooses: don't recommend an answer, don't mark one as recommended, and don't merge this question with the next. First say what it gives: the assistant opens such programs on request, presses buttons in them and closes them, and Windows doesn't ask for permission each time. Then the risk, honestly: a virus already on the computer could make use of this access. Without it the assistant does everything else, and Windows itself asks each time. No answer means no. Explain simply: one consent covers all such programs; it still asks before deleting, sending, buying and other dangerous actions; it never touches command lines or the registry. Windows asks for permission once, and only a hand can press "Yes" there, so warn the person. The rights go to a small separate helper (`admin/helper.cs`), not to the program itself. It can be turned off and on by voice: "turn off administrator access".
4. Whether to help make the assistant better for everyone. The person chooses here too, with no recommendation; no answer means no. If yes, while asleep the assistant sends the author only words: what went wrong and what helped. No names, messages, code, sound or pictures. It can be turned off by voice: "don't share with the author".

Don't ask about updates: the person only gets a notification and decides. Don't ask for a name, city or anything personal: the program doesn't need it.

## 3. Install

Needed: Windows 10 or 11 (64-bit), 6 GB of disk for Russian and English, 8 GB for the other languages, preferably 16 GB of memory. If the `claude` command isn't on the computer, setup installs Claude Code itself; if it's there, setup leaves it alone.

Put the folder where the person won't delete it by accident, for example `%USERPROFILE%\Vidguknys`. Clone the repository or unpack its whole archive, then run this from that folder:

```
powershell -NoProfile -ExecutionPolicy Bypass -File install.ps1 -Lang en -Langs "en,uk"
```

Add only what the person chose: `-NoAutostart` - don't start with Windows, `-Admin` - access to protected programs (Windows asks a question at the end), `-Share` - help the author. `-Langs` lists all of the person's languages, separated by commas. `-Languages` downloads everything for all nine.

This works both from a terminal and from the Claude app (the Code tab): setup notices the app and gets out of its private copy of the registry by itself. The download takes 5-30 minutes, so run it in the background. The command asks nothing. If it's cut off, run it again and it continues from the same place.

Everything it prints is in the chosen language. Success: exit code 0 and a line starting with "INSTALLED" ("ВСТАНОВЛЕНО", "УСТАНОВЛЕНО"...). Exit code 1: it stopped; the reason is in the last line and the details are in `check.txt`. Common cases:

- complete silence from the microphone: Windows is blocking it. Settings, Privacy, Microphone, allow desktop apps;
- "INSTALLED. One step left": the `claude` command isn't signed in. It has its own sign-in, separate from the Claude app, even when the person is talking to you in that app. Run `claude auth login` (or `& "$env:USERPROFILE\.local\bin\claude.exe" auth login`), a browser opens and the person signs in. Don't ask for the password or type it;
- Windows' permission question doesn't show: it may be waiting as a shield icon on the taskbar. Ask the person to click it and press "Yes".

## 4. Start

```
explorer.exe "full\path\to\2-start.bat"
```

Use `explorer.exe` and a full path: started any other way from the Claude app, the assistant would close together with it. The same goes for `3-uninstall.bat`.

In 10-20 seconds an orb appears at the bottom centre. Ask the person to say "Claude, hello", then "what's the weather". The end of `log.txt` shows whether it works.

## Update, help the author, uninstall

Update: the Windows notification about a new version (click it), "update yourself" by voice, or "Update" in the menu of the icon by the clock. What the assistant learned here is kept. You can also unpack a new version over the old one and run `1-install.bat` again.

Helping the author: only if the person agreed; after that it happens by itself, during sleep. To turn it off: "don't share with the author".

Uninstall: run `3-uninstall.bat`, then delete the folder.
