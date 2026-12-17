#!/usr/bin/env python3
"""なぎ（@nagi_lab_jp）の縦型 stage.html を nagi.json から作る。

    python3 _tools/nagi/build_nagi.py <dir>          # <dir>/nagi.json → <dir>/stage.html

nagi.json（チャツネが渡す「台本＋素材＋演出指定」の1セットを、この形に写す）:
{
  "title": "動画のタイトル",
  "hook": "常駐フック（13字以内）",                 # 「｜」で区切ると2行で出す（各行13字以内。社長承認時は hook_approved に理由）
  "voice": {"speaker": 8, "speed": 1.15},          # 声の案A（確定するまで仮の値）
  "beats": [                                       # 1ビート＝ナレーション1かたまり（話す順）
    {"narration": "読み上げる文（声）",
     "caption": "同期字幕（声の要約。1行10〜13字・最大2行。改行は <br>）",
     "role": "evidence | diagram | scene | break", # 画像の役割：証拠／図解／場面／中断
     "image": "assets/xxx.png",                    # 省略可。無ければ役割の仮カードを出す
     "focus": "50% 30%",                           # 省略可。写真のどこを見せるか（object-position）。ズームの中心にもなる
     "pause_after": 0.4,                           # 省略可。声のあとに足す無音（秒）。声のファイル自体は変えない
     "zoom": 1.12,                                 # 省略可。同じ画像が続く区間の最後の拡大率（区間の最初のビートに書く）
     "label": "仮カードの説明（画像が届くまでの目印）"}
  ]
}
同じ画像が続くビートは1枚の画像として扱う（社長フィードバック 2026-12-16「切り替えが多すぎる」）：
区間の最初だけ画像が出てきて、続くビートでは出し直さず、区間全体で1回のゆっくりズームが途切れずに続く
（各ビートの長さは voice/bNN.wav の実測＋run_nagi.sh の余白で見積もる。無ければ 2秒と仮定）。
エンジン（keyframes・rv-*・.se・#__heartbeat）は shorts_template と同じものを使う。見た目は nagi_template.html の STAGE 部分だけ。
"""
import base64
import html
import json
import mimetypes
import os
import sys
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "nagi_template.html")
ROLES = {"evidence": "証拠", "diagram": "図解", "scene": "場面", "break": "中断"}


def hook_px(text, width=864, pad_em=0.9, top=96, low=72):
    """常駐フックを1行に収める文字サイズ（全角1・半角0.62で幅を見積もる）。収まらなければ low で2行"""
    units = sum(0.62 if ord(ch) < 0x2E80 else 1.0 for ch in text)
    # 太字の実測に合わせて 5% と枠の余白ぶん控えめに見積もる（N10 がブラウザで1行かを確かめる）
    return max(low, min(top, int((width - 8) / (units * 1.05 + pad_em + 0.2))))


GAP, LAST_GAP = 0.12, 0.6   # run_nagi.sh の --outro / --final-outro と同じ値


def beat_secs(d, n, pauses=None):
    """ビートごとの画面の長さ（声の実測＋余白）。一息の声（voice/full.wav）なら split_voice.py の切れ目どおり・余白なし"""
    if os.path.exists(f"{d}/voice/full.wav") and os.path.exists(f"{d}/voice_cuts.json"):
        secs = [b["sec"] for b in json.load(open(f"{d}/voice_cuts.json", encoding="utf-8"))["beats"]]
        assert len(secs) == n, "voice_cuts.json のビート数が nagi.json と違う（split_voice.py を先に）"
        return secs[:-1] + [secs[-1] + LAST_GAP]
    out, pauses = [], pauses or [0] * n
    for i in range(1, n + 1):
        w = f"{d}/voice/b{i:02d}.wav"
        if os.path.exists(w):
            with wave.open(w) as f:
                sec = f.getnframes() / f.getframerate()
        else:
            sec = 2.0
        out.append(sec + float(pauses[i - 1]) + (LAST_GAP if i == n else GAP))
    return out


def data_uri(path):
    mt = mimetypes.guess_type(path)[0] or "image/png"
    return f"data:{mt};base64," + base64.b64encode(open(path, "rb").read()).decode()


def main(d):
    d = d.rstrip("/")
    spec = json.load(open(f"{d}/nagi.json", encoding="utf-8"))
    tpl = open(TEMPLATE, encoding="utf-8").read().replace("SHORTS_TITLE", html.escape(spec["title"]))
    hook_lines = [x.strip() for x in spec["hook"].split("｜")]   # 「｜」は2行に分ける区切り
    hook = "<br>".join(html.escape(x) for x in hook_lines)
    hpx = min(hook_px(x) for x in hook_lines)
    out, steps, meta, narr, kf = [], [], [], [], []
    beats = spec["beats"]
    secs = beat_secs(d, len(beats), [b.get("pause_after", 0) for b in beats])
    # 同じ画像が続く区間（run）：[(最初のビート番号, 最後のビート番号)]
    run_of, k = {}, 0
    for i, b in enumerate(beats, 1):
        if not (i > 1 and b.get("image") and b.get("image") == beats[i - 2].get("image")):
            k += 1
        run_of[i] = k
    uris = {}
    for i, b in enumerate(beats, 1):
        role = b["role"]
        assert role in ROLES, f"beat {i}: role は {list(ROLES)} のどれか（{role}）"
        if b.get("image"):
            r = run_of[i]
            first = min(j for j in run_of if run_of[j] == r)
            fb = beats[first - 1]
            pos = fb.get("focus", "50% 30%")   # 写真のどこを見せるか（object-position。人物は顔が上寄りなので既定 50% 30%）
            z = float(fb.get("zoom", 1.12))
            total = sum(secs[j - 1] for j in run_of if run_of[j] == r)
            off = sum(secs[j - 1] for j in range(first, i))
            if i == first:
                kf.append(f"@keyframes nagiZoom{r}{{from{{transform:scale(1)}}to{{transform:scale({z})}}}}")
            if b["image"] not in uris:
                uris[b["image"]] = data_uri(os.path.join(d, b["image"]))
            vis = (f'<img src="{uris[b["image"]]}" style="object-position:{pos};transform-origin:{pos};'
                   f'animation:nagiZoom{r} {total:.2f}s linear {-off:.2f}s both" alt="">')
        else:
            vis = (f'<div class="ph"><div class="role">{ROLES[role]}（仮）</div>'
                   f'<div class="lab">{html.escape(b.get("label", ""))}</div></div>')
        cont = i > 1 and run_of[i] == run_of[i - 1]   # 前と同じ画像：出し直さない（ズームが続く）
        out.append(f'<section class="slide" id="s{i}" data-role="{role}">\n'
                   f'  <div class="hook" style="font-size:{hpx}px">{hook}</div>\n'
                   f'  <div class="{"" if cont else "se "}visual" id="s{i}-v">{vis}</div>\n'
                   f'  <div class="capzone"><div class="se cap" id="s{i}-c">{b["caption"]}</div></div>\n'
                   f'</section>\n')
        if not cont:
            steps.append(f"  {{si:{i-1}, t:{i-1}.0, ids:['s{i}-v'], anim:'rv-scale'}},")
        steps.append(f"  {{si:{i-1}, t:{i-1}.1, ids:['s{i}-c'], anim:'rv-fade'}},")
        meta.append(f"  {{id:'s{i}', start:{i-1}.0, end:{i}.0}},")
        narr.append(f"  `{b['narration']}`,")
    a, rest = tpl.split("<!-- ══ NAGI_STAGE_START ══ -->")
    _, c = rest.split("<!-- ══ NAGI_STAGE_END ══ -->")
    tpl = a + "<!-- ══ NAGI_STAGE_START ══ --><!-- nagi -->\n<style>" + "".join(kf) + "</style>\n" + "".join(out) + "<!-- ══ NAGI_STAGE_END ══ -->" + c
    tpl = tpl.replace("const SLIDES_META = [\n  // {id:'s1', start:0.0, end:4.0},\n];", "const SLIDES_META = [\n" + "\n".join(meta) + "\n];")
    tpl = tpl.replace("const STEPS = [\n  // {si:0, t:0.0, ids:['s1-cap'], anim:'rv-fade'},\n];", "const STEPS = [\n" + "\n".join(steps) + "\n];")
    tpl = tpl.replace("const NARRATIONS = [\n  // `フックの一文。`,\n];", "const NARRATIONS = [\n" + "\n".join(narr) + "\n];")
    tpl = tpl.replace("const TOTAL_SECS = 0;", f"const TOTAL_SECS = {len(spec['beats'])};")
    assert "// {id:'s1'" not in tpl and "`フックの一文。`" not in tpl, "テンプレートの差し込みに失敗"
    open(f"{d}/stage.html", "w", encoding="utf-8").write(tpl)
    print(f"wrote {d}/stage.html  beats={len(beats)}  画像の区間={k}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
