#!/usr/bin/env python3
"""台本全体を一息で読んだ声（voice/full.wav）を、ビートごとに切り分ける（2026-12-17 から標準の渡し方）。

    python3 _tools/nagi/split_voice.py <dir>     # <dir>/voice/full.wav → <dir>/.work/voice_split/bNN.wav と <dir>/voice_cuts.json

- 切れ目は「ビートの境目の無音の真ん中」。読点の短い無音ではなく、ビートの数−1 か所を選ぶ：
  無音が長いほど・台本の文字数から見込んだ位置に近いほど選ばれる（全組み合わせから最良の1つ）。
- 切り分けた声をつなぐと元のファイルと1サンプルも違わない（間・感情の流れはそのまま。ビートの間に無音を足さない）。
- 自動で選んだ切れ目が違うときは、nagi.json に "voice_cuts": [秒, …]（ビートの数−1 個）を書くとそれを使う。
- 選んだ切れ目と各ビートの長さは voice_cuts.json に残す（コミットする）。
"""
import hashlib
import itertools
import json
import os
import re
import subprocess
import sys
import wave

NORM = re.compile(r"[\s、。，,．.！？!?「」『』（）()・:：…｜]")
DB, MIN_SIL = -35, 0.15   # 無音とみなす音量・長さ（息つぎ程度のノイズは無音に含める）


def silences(path):
    err = subprocess.run(["ffmpeg", "-i", path, "-af", f"silencedetect=n={DB}dB:d={MIN_SIL}", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", err)]
    en = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", err)]
    return list(zip(st, en))


def pick(sils, total, beats):
    """ビートの境目になる無音を選ぶ。score＝無音の長さ − 0.3×（見込み位置からのずれ秒）"""
    n = [len(NORM.sub("", b["narration"])) for b in beats]
    cum, exp = 0, []
    for c in n[:-1]:
        cum += c
        exp.append(total * cum / sum(n))
    inner = [(s, e) for s, e in sils if s > 0.05 and e < total - 0.05]   # 頭と末尾の無音は境目にしない
    k = len(beats) - 1
    assert len(inner) >= k, f"境目の無音が足りない（{len(inner)}か所／必要 {k}）。nagi.json の voice_cuts で指定する"
    best = max(itertools.combinations(inner, k),
               key=lambda c: sum(e - s for s, e in c) - 0.3 * sum(abs((s + e) / 2 - x) for (s, e), x in zip(c, exp)))
    return [round((s + e) / 2, 3) for s, e in best], exp


def main(d):
    d = d.rstrip("/")
    src = f"{d}/voice/full.wav"
    spec = json.load(open(f"{d}/nagi.json", encoding="utf-8"))
    beats = spec["beats"]
    with wave.open(src) as w:
        sr, ch, sw, nf = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
        frames = w.readframes(nf)
    total = nf / sr
    sils = silences(src)
    if spec.get("voice_cuts"):
        cuts, how = [float(x) for x in spec["voice_cuts"]], "nagi.json の voice_cuts（手で指定）"
        assert len(cuts) == len(beats) - 1, "voice_cuts はビートの数−1 個"
    else:
        cuts, _ = pick(sils, total, beats)
        how = "自動（境目の無音の真ん中）"
    edges = [0] + [round(c * sr) for c in cuts] + [nf]
    assert all(a < b for a, b in zip(edges, edges[1:])), f"切れ目の順がおかしい {cuts}"
    out = f"{d}/.work/voice_split"
    os.makedirs(out, exist_ok=True)
    rec = []
    bpf = ch * sw
    for i, (a, b) in enumerate(zip(edges, edges[1:]), 1):
        with wave.open(f"{out}/b{i:02d}.wav", "wb") as w:
            w.setnchannels(ch); w.setsampwidth(sw); w.setframerate(sr)
            w.writeframes(frames[a * bpf:b * bpf])
        rec.append({"beat": f"b{i:02d}", "start": round(a / sr, 3), "end": round(b / sr, 3),
                    "sec": round((b - a) / sr, 3), "narration": beats[i - 1]["narration"]})
        print(f"  b{i:02d} {a / sr:6.2f}〜{b / sr:6.2f}秒（{(b - a) / sr:.2f}秒）{beats[i - 1]['narration']}")
    json.dump({"source": "voice/full.wav", "md5": hashlib.md5(frames).hexdigest(), "seconds": round(total, 3),
               "how": how, "silences": [[round(s, 2), round(e, 2)] for s, e in sils], "cuts": cuts, "beats": rec},
              open(f"{d}/voice_cuts.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"切れ目 {how}：{cuts}（全体 {total:.2f}秒）→ {out}/")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
