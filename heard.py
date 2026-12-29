"""Последние фразы Хозяина: звук и что из него расслышано. Лежат только в папке heard на этом компьютере, в Git и к автору не попадают.
Включается в me.json: "keep_phrases": true. По умолчанию выключено. Самопочинка этот файл менять не может."""
import os, re, threading, time, wave
import settings as S
DIR, MAX = os.path.join(S.HERE, "heard"), 50
_mu = threading.Lock()
def on(): return S.ME.get("keep_phrases") is True
def keep(audio, text):
    """Сохранить фразу в стороне, не задерживая ответ."""
    if on() and len(audio): threading.Thread(target=_save, args=(audio.copy(), str(text or "")), daemon=True).start()
def _save(audio, text):
    try:
        with _mu:
            os.makedirs(DIR, exist_ok=True); t = time.time(); name = time.strftime("%Y%m%d-%H%M%S", time.localtime(t)) + f"-{int(t * 1000) % 1000:03d}"
            with wave.open(os.path.join(DIR, name + ".wav"), "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes((audio.clip(-1, 1) * 32767).astype("int16").tobytes())
            with open(os.path.join(DIR, name + ".txt"), "w", encoding="utf-8") as f: f.write(text + "\n")
            old = sorted({f[:-4] for f in os.listdir(DIR) if re.fullmatch(r"\d{8}-\d{6}-\d{3}\.(wav|txt)", f)})[:-MAX]      # чужие файлы в папке не трогаем
            for n in old:
                for e in (".wav", ".txt"):
                    
                        try: os.remove(os.path.join(DIR, n + e))
                        except OSError: pass          # занят - уберётся в следующий раз
    except OSError as e: print("фразы: не сохранил,", str(e)[:120], flush=True)
