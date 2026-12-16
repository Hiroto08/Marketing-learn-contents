#!/usr/bin/env python3
"""なぎ（@nagi_lab_jp）の縦型 stage.html を nagi.json から作る。

    python3 _tools/nagi/build_nagi.py <dir>          # <dir>/nagi.json → <dir>/stage.html

nagi.json（チャツネが渡す「台本＋素材＋演出指定」の1セットを、この形に写す）:
{
  "title": "動画のタイトル",
  "hook": "常駐フック（13字以内）",
  "voice": {"speaker": 8, "speed": 1.15},          # 声の案A（確定するまで仮の値）
  "beats": [                                       # 1ビート＝ナレーション1かたまり（話す順）
    {"narration": "読み上げる文（声）",
     "caption": "同期字幕（声の要約。1行10〜13字・最大2行。改行は <br>）",
     "role": "evidence | diagram | scene | break", # 画像の役割：証拠／図解／場面／中断
     "image": "assets/xxx.png",                    # 省略可。無ければ役割の仮カードを出す
     "focus": "50% 30%",                           # 省略可。写真のどこを見せるか（object-position）
     "label": "仮カードの説明（画像が届くまでの目印）"}
  ]
}
エンジン（keyframes・rv-*・.se・#__heartbeat）は shorts_template と同じものを使う。見た目は nagi_template.html の STAGE 部分だけ。
"""
import base64
import html
import json
import mimetypes
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "nagi_template.html")
ROLES = {"evidence": "証拠", "diagram": "図解", "scene": "場面", "break": "中断"}


def hook_px(text, width=864, pad_em=0.9, top=96, low=72):
    """常駐フックを1行に収める文字サイズ（全角1・半角0.62で幅を見積もる）。収まらなければ low で2行"""
    units = sum(0.62 if ord(ch) < 0x2E80 else 1.0 for ch in text)
    # 太字の実測に合わせて 5% と枠の余白ぶん控えめに見積もる（N10 がブラウザで1行かを確かめる）
    return max(low, min(top, int((width - 8) / (units * 1.05 + pad_em + 0.2))))


def data_uri(path):
    mt = mimetypes.guess_type(path)[0] or "image/png"
    return f"data:{mt};base64," + base64.b64encode(open(path, "rb").read()).decode()


def main(d):
    d = d.rstrip("/")
    spec = json.load(open(f"{d}/nagi.json", encoding="utf-8"))
    tpl = open(TEMPLATE, encoding="utf-8").read().replace("SHORTS_TITLE", html.escape(spec["title"]))
    hook = html.escape(spec["hook"])
    hpx = hook_px(spec["hook"])
    out, steps, meta, narr = [], [], [], []
    for i, b in enumerate(spec["beats"], 1):
        role = b["role"]
        assert role in ROLES, f"beat {i}: role は {list(ROLES)} のどれか（{role}）"
        if b.get("image"):
            pos = b.get("focus", "50% 30%")   # 写真のどこを見せるか（object-position。人物は顔が上寄りなので既定 50% 30%）
            vis = f'<img src="{data_uri(os.path.join(d, b["image"]))}" style="object-position:{pos}" alt="">'
        else:
            vis = (f'<div class="ph"><div class="role">{ROLES[role]}（仮）</div>'
                   f'<div class="lab">{html.escape(b.get("label", ""))}</div></div>')
        out.append(f'<section class="slide" id="s{i}" data-role="{role}">\n'
                   f'  <div class="hook" style="font-size:{hpx}px">{hook}</div>\n'
                   f'  <div class="se visual" id="s{i}-v">{vis}</div>\n'
                   f'  <div class="capzone"><div class="se cap" id="s{i}-c">{b["caption"]}</div></div>\n'
                   f'</section>\n')
        steps.append(f"  {{si:{i-1}, t:{i-1}.0, ids:['s{i}-v'], anim:'rv-scale'}},")
        steps.append(f"  {{si:{i-1}, t:{i-1}.1, ids:['s{i}-c'], anim:'rv-fade'}},")
        meta.append(f"  {{id:'s{i}', start:{i-1}.0, end:{i}.0}},")
        narr.append(f"  `{b['narration']}`,")
    a, rest = tpl.split("<!-- ══ NAGI_STAGE_START ══ -->")
    _, c = rest.split("<!-- ══ NAGI_STAGE_END ══ -->")
    tpl = a + "<!-- ══ NAGI_STAGE_START ══ --><!-- nagi -->\n" + "".join(out) + "<!-- ══ NAGI_STAGE_END ══ -->" + c
    tpl = tpl.replace("const SLIDES_META = [\n  // {id:'s1', start:0.0, end:4.0},\n];", "const SLIDES_META = [\n" + "\n".join(meta) + "\n];")
    tpl = tpl.replace("const STEPS = [\n  // {si:0, t:0.0, ids:['s1-cap'], anim:'rv-fade'},\n];", "const STEPS = [\n" + "\n".join(steps) + "\n];")
    tpl = tpl.replace("const NARRATIONS = [\n  // `フックの一文。`,\n];", "const NARRATIONS = [\n" + "\n".join(narr) + "\n];")
    tpl = tpl.replace("const TOTAL_SECS = 0;", f"const TOTAL_SECS = {len(spec['beats'])};")
    assert "// {id:'s1'" not in tpl and "`フックの一文。`" not in tpl, "テンプレートの差し込みに失敗"
    open(f"{d}/stage.html", "w", encoding="utf-8").write(tpl)
    print(f"wrote {d}/stage.html  beats={len(spec['beats'])}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
