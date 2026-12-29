"""Скачать модели в папку программы. Прервалось - запусти ещё раз, продолжит с того же места.
    python fetch.py        то, что нужно языкам человека: 1,1 ГБ, а если среди них есть не только русский и английский - ещё 1,2 ГБ
    python fetch.py all    все девять языков"""
import os, sys, time, urllib.request
import answer, settings as S, tongues
from labels import L
T = lambda k, *a: L(k, S.HOME, *a)
HF = "https://huggingface.co/"
PARAKEET, PIPER = "14bad591109f9512ad41f964d38c55b3c5d4a67e", "b35e8d70c72a6e090b48d2886a80bce91d8a9593"      # какие именно версии моделей: в том же адресе завтра могут лежать другие файлы
def get(url, to):
    """Файл с докачкой."""
    if os.path.exists(to): return
    os.makedirs(os.path.dirname(to), exist_ok=True); part = to + ".part"
    for n in range(8):
        have = os.path.getsize(part) if os.path.exists(part) else 0
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={"Range": f"bytes={have}-"} if have else {}), timeout=60)
            if have and r.status != 206: have = 0
            full = have + int(r.headers.get("Content-Length") or 0)
            with open(part, "ab" if have else "wb") as f:
                while b := r.read(1 << 20): f.write(b)
            if os.path.getsize(part) >= full: os.replace(part, to); print("  ", T("{0}: {1} МБ", os.path.basename(to), f"{os.path.getsize(to)/1e6:.0f}"), flush=True); return
        except OSError as e:
            if getattr(e, "code", 0) == 416: os.remove(part)
            print("  ", T("сервер занят или связь прервалась, пробую ещё") + ":", getattr(e, "code", type(e).__name__), flush=True); time.sleep(min(60, 4 * 2 ** n))
    raise SystemExit(T("Не скачалось: {0}. Проверь интернет и запусти ещё раз", url))
def voice(lang):
    if lang not in tongues.VOICES: return
    n = tongues.VOICES[lang]; loc, name, q = n.split("-", 2)
    for e in (".onnx.json", ".onnx"): get(f"{HF}rhasspy/piper-voices/resolve/{PIPER}/{loc[:2]}/{loc}/{name}/{q}/{n}{e}", tongues.voice_file(lang)[:-5] + e)
def wanted(every):
    """(нужна ли вторая модель, чьи голоса скачать). Язык не русский и не английский - вторая модель обязательна: без неё помощник человека не поймёт."""
    mine = [x for x in tongues.VOICES if every or x == S.HOME or S.ME.get("langs") and x in S.LANGS]
    return every or any(x not in ("ru", "en") for x in mine), list(dict.fromkeys([*mine, "en"]))      # английские названия посреди речи читает английский голос
def main(every):
    more, voices = wanted(every); print(T("Модели речи"), flush=True)
    try: import onnx_asr
    except ImportError as e: print("  ", str(e)[:300], flush=True); sys.exit(3)      # скачивать нечем: это не интернет, а библиотека, которую не пустили или не доставили
    from huggingface_hub import hf_hub_download
    for m in (answer.FIRST, answer.SHORT): onnx_asr.load_model(m, quantization="int8"); print("  ", m, flush=True)
    hf_hub_download("onnx-community/silero-vad", "onnx/model.onnx")
    if more:
        print(T("Другие языки"), flush=True)
        for f in ("config.json", "vocab.txt", "decoder_joint-model.int8.onnx", "encoder-model.int8.onnx"): get(f"{HF}istupakov/parakeet-tdt-0.6b-v3-onnx/resolve/{PARAKEET}/{f}", os.path.join(answer.DIR, f))
    for l in voices: voice(l)
    print(T("Модели на месте"), flush=True)
if __name__ == "__main__": sys.stdout.reconfigure(encoding="utf-8"); main("all" in sys.argv[1:])
