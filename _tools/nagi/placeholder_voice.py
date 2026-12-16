#!/usr/bin/env python3
"""なぎ：チャツネの音声ファイルが届くまでの「仮の声」を、ビートごとの wav で作る。

    python3 _tools/nagi/placeholder_voice.py <dir> <out_dir>    # → <out_dir>/b01.wav, b02.wav …

本番と同じ入力口（make_video.py --narr-wav-dir）を通すため、仮の声もファイルにして渡す。
声の作り方（読みの辞書・文の間）は make_video.py の gen_narration_audio をそのまま使う。
ビートに "min_sec"（例：感情の1行 1.5）があれば、その長さまで後ろに無音を足す。
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "video"))
import make_video as MV  # noqa: E402

URL = "http://127.0.0.1:50021"


def main(d, out):
    spec = json.load(open(os.path.join(d, "nagi.json"), encoding="utf-8"))
    v = spec["voice"]
    os.makedirs(out, exist_ok=True)
    cache = os.path.join(out, "tts")
    os.makedirs(cache, exist_ok=True)
    MV.seed_user_dict(URL)
    for i, b in enumerate(spec["beats"], 1):
        raw = os.path.join(out, f"raw{i:02d}.wav")
        MV.gen_narration_audio(narration_text=b["narration"], out_wav=raw, cache_dir=cache,
                               speaker=v["speaker"], speed=v.get("speed", 1.2), voicevox_url=URL,
                               sent_gap=0.2, para_gap=0.45, first_slide=(i == 1))
        dur = MV.get_duration(raw)
        pad = max(0.0, float(b.get("min_sec", 0)) - dur)
        dst = os.path.join(out, f"b{i:02d}.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-af", f"apad=pad_dur={pad:.3f}", dst], check=True)
        print(f"  b{i:02d}.wav  {dur:.2f}s" + (f" ＋間 {pad:.2f}s" if pad else ""))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
