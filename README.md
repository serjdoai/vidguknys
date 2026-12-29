# Vidguknys

### [Українська](README.uk.md) | [English](README.md)

**Beta.** A voice assistant for Windows. You say what you want in plain words, and it opens, clicks, types, scrolls, plays music and writes messages for you. It hears you right on your computer; the thinking is done by Claude on your own subscription. The name is Ukrainian for "answer me".

## Install

You need Windows 10 or 11 (64-bit), 8 GB of free disk space, a microphone and your own paid Claude subscription. 16 GB of memory is better; 8 works, but slower; with 4 it understands only Russian and English.

### Through Claude, the easiest way

1. Open the Claude app on your computer and click Code.
2. Copy this and send it:

   ```
   Install this assistant for me: LINK TO THIS PAGE
   ```

3. Claude tells you what it will install, asks about your languages and a few settings, and does the rest. If a sign-in page opens at the end, sign in once more: the assistant needs its own sign-in.

It has to be Code: in the ordinary chat Claude can't install programs. There are separate [instructions](INSTALL.md) for Claude itself.

### Without a chat, in a window

1. Download the archive: the Code button, then Download ZIP.
2. Unpack it: right-click, "Extract all". It won't run from inside the archive.
3. In the new folder, double-click `1-install.bat`. A window opens: pick your languages, check the settings and press "Install".
4. Wait 5-30 minutes, depending on your internet. If it gets cut off, press "Try again" and it picks up where it stopped.
5. At the end the window asks you to sign in to Claude and offers to start the assistant.

Windows may warn you that the program came from the internet and the publisher is unknown. That's true: it isn't signed yet.

## Use

Call it: "Claude, hello". Then say what you need. You can interrupt at any moment: "stop", "no, not that".

- **Without Claude, using none of your limit:** music, volume, windows, tabs, scrolling, weather, time.
- **Everything else goes to Claude:** it sees the active window and works in any program and on any website.
- **Languages:** Ukrainian, Russian, English, Spanish, French, German, Italian, Polish, Portuguese. It answers in the one you speak.
- **Not sure what to say?** "Help" or "what can you do". Missed something? "Say that again".

It falls asleep after 70 seconds of silence or when you say "sleep". To quit completely, say "quit yourself", or right-click the icon by the clock. You can drag the orb with the mouse.

What the orb shows: eyelid down, asleep; a wavy line around it, listening; three dots, thinking; a running arc, working; waves, speaking; a white card with a crimson outline and a question mark, waiting for your "yes" or "no"; a broken ring, an error.

## What it won't do without permission

Before sending, deleting, buying, shutting the computer down or running dangerous commands, it asks out loud and waits for a "yes". If a video is playing nearby, a bare "yes" isn't enough: name the action too, for example "yes, send it". It can't change these rules itself.

## What it knows and where that goes

- The microphone is always on. Sound is recognised on your computer and sent nowhere. It is saved to disk only if you turn that on in the settings.
- Claude gets the text of your request and a picture of the active window, plus the conversation log during self-repair. While it sleeps, nothing is sent.
- Everything it has learned and the conversation log stay in the program folder. You can look at it and delete it.
- For the weather it takes your location from Windows if you allow it, otherwise it guesses the city from your internet address.
- Helping the author is off until you agree. Then, at night, it sends only words about what went wrong and what helped.
- It can't tell voices apart: it answers anyone who calls it.

Protected programs (antivirus, installers) are opened by a small separate helper with administrator rights. It is off at first. You can turn it on during setup or by voice: "turn on administrator access". It never touches command lines or the registry.

## It learns from you

Say "that's a mistake" or "don't do that again". It writes this down and after the conversation repairs its own code: on a copy, with a check. If things get worse, the previous version comes back. Don't want it to change itself? Ask your Claude in Code to turn self-repair off.

## Honestly about the beta

Checked on a clean Windows 11: installing, losing the internet halfway, low disk space, a folder with a Ukrainian name, updating from an older version, complete removal.

Hearing was checked on synthetic voices and on real recordings of one person.

Not checked yet:

- real voices of many people, especially children and people with speech difficulties;
- the other six languages with a real voice;
- Windows 10 and ARM computers;
- working on top of full-screen games;
- a TV in the room: if the sound doesn't come from this computer, the program can't tell it from you.

Before anything important goes out, read the card: it always shows exactly what will be sent and to whom.

## Something wrong?

Open [Issues](../../issues), press New issue and write three things:

1. What you said.
2. What you expected.
3. What happened.

You can add the last lines of `log.txt` from the program folder. Remove names and private messages first.

## Uninstall

Run `3-uninstall.bat`: it removes autostart, the shortcut and the administrator helper. Then delete the folder.
