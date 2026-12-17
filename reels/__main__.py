"""Kullanım:
  python -m reels make examples/ornek.json -o output/ornek.mp4
  python -m reels make examples/ornek.json --dry-run      # API anahtarsız test
  python -m reels tts "Merhaba!" -o merhaba.wav --voice Puck
  python -m reels voices
"""
import argparse
import sys
from pathlib import Path

from . import render, tts

VOICES = ("Zephyr Puck Charon Kore Fenrir Leda Orus Aoede Callirrhoe Autonoe Enceladus "
          "Iapetus Umbriel Algieba Despina Erinome Algenib Rasalgethi Laomedeia Achernar "
          "Alnilam Schedar Gacrux Pulcherrima Achird Zubenelgenubi Vindemiatrix Sadachbia "
          "Sadaltager Sulafat").split()


def main() -> int:
    ap = argparse.ArgumentParser(prog="reels", description="Gemini TTS ile Instagram Reels üretici")
    sub = ap.add_subparsers(dest="cmd", required=True)

    m = sub.add_parser("make", help="JSON senaryodan Reels videosu üret")
    m.add_argument("script")
    m.add_argument("-o", "--output")
    m.add_argument("--dry-run", action="store_true", help="Gemini yerine sessiz ses kullan")
    m.add_argument("--keep-work", action="store_true", help="Ara dosyaları silme")

    t = sub.add_parser("tts", help="Tek bir metni seslendir")
    t.add_argument("text")
    t.add_argument("-o", "--output", default="tts.wav")
    t.add_argument("--voice", default="Kore")
    t.add_argument("--style")
    t.add_argument("--model", default=tts.DEFAULT_MODEL)

    sub.add_parser("voices", help="Gemini TTS seslerini listele")
    a = ap.parse_args()

    try:
        if a.cmd == "make":
            out = a.output or f"output/{Path(a.script).stem}.mp4"
            Path(out).parent.mkdir(parents=True, exist_ok=True)
            render.make(a.script, out, dry_run=a.dry_run, keep_work=a.keep_work)
        elif a.cmd == "tts":
            tts.synthesize(a.text, a.output, voice=a.voice, style=a.style, model=a.model)
            print(f"Kaydedildi: {a.output} ({tts.wav_duration(a.output):.1f}s)")
        else:
            print("\n".join(VOICES))
    except Exception as e:  # noqa: BLE001
        print(f"Hata: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
