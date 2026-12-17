#!/usr/bin/env python3
"""なぎの検査（動画生成ロジック確定版 2026-12-16 の機械で測れる項目）。

    python3 _tools/nagi/check_nagi.py <dir>            # ビルド前（台本・字幕）
    python3 _tools/nagi/check_nagi.py <dir> --mp4 X    # ビルド後（尺・字幕の時間・静止・音量）も

N1 尺 15〜18秒（ビルド後）
N2 常駐フック 13字以内（「｜」で2行に分けた回は各行13字以内。全体が13字を超えるのは nagi.json の hook_approved に承認の理由があるときだけ＝WARN）
N3 同期字幕：1行13字以内・最大2行（1行10字未満は警告のみ）
N4 同期字幕の語が声に含まれる（字幕＝声の要約。各行が、そのビートのナレーションの一部）
N5 字幕の表示 0.8秒以上・1秒4字以内（ビルド後。ビートの実測の長さで測る）
N6 画像の役割が決まっている（証拠／図解／場面／中断）・同じ役割が3つ続かない（警告）
N7 締め：最後のビートは問い（？で終わる）・予告の語が無い。承認済みの型で問いで終えない回は nagi.json に "closing_question": false と理由（WARN）
N8 静止 3秒以上が無い（ビルド後。check_expr と同じ測り方）
N9 ラウドネス −14±1 LUFS（ビルド後）
N11 画像の切り替え：使う画像は3枚まで・切り替えは3回まで（社長フィードバック 2026-12-16「切り替えが多すぎる」。同じ画像が続く区間は1枚）
N10 レイアウト（ブラウザで測る）：フック・画像・字幕が重ならない／フックは2行まで・字幕は2行まで／画面の外にはみ出さない／
    字幕・フックが勝手に折り返さない（行数＝書いた改行の数＋1。1字だけ次の行に落ちる事故を止める 2026-12-17）
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "expression"))

NORM = re.compile(r"[\s、。，,．.！？!?「」『』（）()・:：…]")


def norm(t):
    t = re.sub(r"<[^>]+>", "", t)
    return NORM.sub("", t.translate(str.maketrans("０１２３４５６７８９", "0123456789")))


def lines(cap):
    return [re.sub(r"<[^>]+>", "", x) for x in re.split(r"<br\s*/?>", cap)]


def beat_durations(d, n):
    fs = sorted(glob.glob(f"{d}/.work/slides/slide_*.mp4"))
    out = []
    for f in fs[:n]:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f],
                           capture_output=True, text=True).stdout.strip()
        out.append(float(r) if r else 0.0)
    return out


def layout(d):
    """stage.html を開き、スライドごとに要素の位置を測る"""
    from playwright.sync_api import sync_playwright
    out = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1080, "height": 1920})
        pg.goto("file://" + os.path.abspath(f"{d}/stage.html"))
        pg.wait_for_timeout(600)
        n = pg.evaluate("document.querySelectorAll('section.slide').length")
        for i in range(1, n + 1):
            r = pg.evaluate("""(i) => {
              document.querySelectorAll('section.slide').forEach(s => s.classList.remove('active'));
              const s = document.getElementById('s' + i); s.classList.add('active');
              s.querySelectorAll('.se').forEach(e => { e.style.opacity = 1; });
              const R = q => { const e = s.querySelector(q).getBoundingClientRect(); return [e.top, e.bottom, e.left, e.right]; };
              const lh = q => parseFloat(getComputedStyle(s.querySelector(q)).lineHeight);
              const h = s.querySelector('.hook'), c = s.querySelector('.cap');
              return {hook: R('.hook'), vis: R('.visual'), cap: R('.cap'), zone: R('.capzone'),
                      hookLines: Math.round((h.clientHeight - parseFloat(getComputedStyle(h).paddingTop) * 2) / lh('.hook')),
                      capLines: Math.round(c.clientHeight / lh('.cap')),
                      capBr: c.querySelectorAll('br').length, hookBr: h.querySelectorAll('br').length};
            }""", i)
            ok = (r["hook"][1] <= r["vis"][0] + 0.5 and r["vis"][1] <= r["cap"][0] + 0.5
                  and r["cap"][1] <= 1920 - 400 + 0.5 and r["hook"][0] >= 191.5)
            out.append((f"s{i} 重なり・はみ出し無し（フック {r['hook'][0]:.0f}〜{r['hook'][1]:.0f}・画像 {r['vis'][0]:.0f}〜{r['vis'][1]:.0f}・字幕 {r['cap'][0]:.0f}〜{r['cap'][1]:.0f}）", ok))
            out.append((f"s{i} フック {r['hookLines']}行・字幕 {r['capLines']}行（どちらも2行まで）", r["hookLines"] <= 2 and r["capLines"] <= 2))
            out.append((f"s{i} 字幕が書いた改行どおり（{r['capBr'] + 1}行のはず→{r['capLines']}行）", r["capLines"] == r["capBr"] + 1))
            out.append((f"s{i} フックが書いた改行どおり（{r['hookBr'] + 1}行のはず→{r['hookLines']}行）", r["hookLines"] == r["hookBr"] + 1))
        b.close()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--mp4", default="")
    a = ap.parse_args()
    d = a.dir.rstrip("/")
    spec = json.load(open(f"{d}/nagi.json", encoding="utf-8"))
    beats = spec["beats"]
    res = []

    def put(ok, code, msg, warn=False):
        res.append(("PASS" if ok else ("WARN" if warn else "FAIL"), code, msg))

    hk = spec["hook"]
    hls = [x for x in hk.split("｜")]
    put(len(hls) <= 2, "N2", f"常駐フック {len(hls)}行（2行まで）")
    for x in hls:
        put(len(norm(x)) <= 13, "N2", f"常駐フックの行「{x}」{len(norm(x))}字（13字以内）")
    total = sum(len(norm(x)) for x in hls)
    if total > 13:
        if spec.get("hook_approved"):
            put(False, "N2", f"常駐フック全体 {total}字（13字超。承認：{spec['hook_approved']}）", warn=True)
        else:
            put(False, "N2", f"常駐フック全体 {total}字（13字以内。超えるなら hook_approved に承認の理由）")
    for i, b in enumerate(beats, 1):
        ls = lines(b["caption"])
        put(len(ls) <= 2, "N3", f"s{i} 字幕 {len(ls)}行（最大2行）")
        for ln in ls:
            n = len(norm(ln))
            put(n <= 13, "N3", f"s{i} 字幕の行「{ln}」{n}字（13字以内）")
            if n < 10 and len(ls) == 2:
                put(False, "N3", f"s{i} 2行目以降が短い「{ln}」{n}字（目安10〜13字）", warn=True)
        nn = norm(b["narration"])
        for ln in ls:
            put(norm(ln) in nn, "N4", f"s{i} 字幕「{ln}」が声に含まれる")
        put(b.get("role") in ("evidence", "diagram", "scene", "break"), "N6", f"s{i} 画像の役割 {b.get('role')}")
        same = lambda a, b: a.get("image") and a.get("image") == b.get("image")
        if (i >= 3 and beats[i - 1]["role"] == beats[i - 2]["role"] == beats[i - 3]["role"]
                and not (same(beats[i - 1], beats[i - 2]) or same(beats[i - 2], beats[i - 3]))):
            put(False, "N6", f"s{i - 2}〜s{i} 同じ役割が3つ続く（{b['role']}）", warn=True)
    imgs = [b.get("image") or f"(仮{j})" for j, b in enumerate(beats)]
    switches = sum(1 for a, b in zip(imgs, imgs[1:]) if a != b)
    put(len(set(imgs)) <= 3, "N11", f"使う画像 {len(set(imgs))}枚（3枚まで）")
    put(switches <= 3, "N11", f"画像の切り替え {switches}回（3回まで）")
    last = beats[-1]["narration"].strip()
    if spec.get("closing_question", True):
        put(last.endswith("？") or last.endswith("?"), "N7", f"締めが問い：「{last[-16:]}」")
    else:
        put(False, "N7", f"締めが問いでない（nagi.json の closing_question=false：{spec.get('closing_note', '理由なし')}）", warn=True)
    put(not re.search(r"次回|続きは|お楽しみに", "".join(b["narration"] for b in beats)), "N7", "予告の語が無い")

    for msg, ok in layout(d):
        put(ok, "N10", msg)

    if a.mp4:
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", a.mp4],
                                   capture_output=True, text=True).stdout.strip())
        put(15.0 <= dur <= 18.0, "N1", f"尺 {dur:.1f}秒（15〜18秒）")
        bd = beat_durations(d, len(beats))
        if len(bd) == len(beats):
            for i, (b, t) in enumerate(zip(beats, bd), 1):
                n = len(norm(b["caption"]))
                put(t >= 0.8, "N5", f"s{i} 字幕の表示 {t:.2f}秒（0.8秒以上）")
                put(n / t <= 4.0, "N5", f"s{i} 字幕の速さ {n}字/{t:.2f}秒＝{n / t:.1f}字/秒（4字以内）")
        else:
            put(False, "N5", f"ビートの実測が取れない（{len(bd)}/{len(beats)}）")
        import numpy as np
        import check_expr as CE
        f = CE._frames(a.mp4, 180, 320)
        m = (np.abs(np.diff(f, axis=0)) > 12).mean((1, 2)) >= 0.0015
        run = mx = 0
        for mv in m:
            run = 0 if mv else run + 1
            mx = max(mx, run)
        put(mx / 4 < 3.0, "N8", f"静止の最長 {mx / 4:.2f}秒（3秒未満）")
        r = subprocess.run(["ffmpeg", "-nostats", "-i", a.mp4, "-af", "ebur128", "-f", "null", "-"],
                           capture_output=True, text=True).stderr
        lufs = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1])
        put(abs(lufs + 14.0) <= 1.0, "N9", f"ラウドネス {lufs:.1f} LUFS（−14±1）")

    fails = 0
    for st, code, msg in res:
        if st != "PASS" or code in ("N1", "N8", "N9"):
            print(f"  {st} {code} {msg}")
        fails += st == "FAIL"
    print(f"== なぎの検査 {d}：{sum(1 for r in res if r[0] == 'PASS')} 件 PASS・{fails} 件 FAIL")
    rec = {"checks": [{"status": s, "code": c, "msg": m} for s, c, m in res], "fail": fails}
    if a.mp4:
        json.dump(rec, open(f"{d}/nagi_record.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("結果：" + ("PASS" if not fails else "FAIL"))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
