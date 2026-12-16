#!/bin/bash
# run_nagi.sh — なぎ（@nagi_lab_jp）の1本を「組み立て→検査→書き出し→検査」まで。アップロードはしない。
#
#   bash _tools/nagi/run_nagi.sh <dir>
#
# 入力：<dir>/nagi.json（チャツネの1セットを写したもの。書き方は build_nagi.py の冒頭）
#       <dir>/script.md の「## 数字の確認」（数字の2ソース。check_facts.py）
# 出力：<dir>/<名前>_final.mp4・<dir>/nagi_record.json・かかった時間
# 計画：docs/nagi/production-plan.md
set -euo pipefail
cd "$(dirname "$0")/../.."
D="${1:?usage: run_nagi.sh <dir>}"; D="${D%/}"
T0=$(date +%s)
step() { echo; echo "━━ $* ━━"; }

step "0/4 VOICEVOX 起動確認"
if ! curl -s -m3 http://127.0.0.1:50021/version >/dev/null; then
  bash _tools/setup_env.sh
  for i in $(seq 1 30); do curl -s -m3 http://127.0.0.1:50021/version >/dev/null && break; sleep 5; done
fi
curl -s -m3 http://127.0.0.1:50021/version >/dev/null || { echo "FAIL: VOICEVOXが起動しない"; exit 1; }

step "1/4 組み立て（nagi.json → stage.html）"
python3 _tools/nagi/build_nagi.py "$D"

step "2/4 検査（ビルド前：字幕・フック・締め／読み／数字／文章）"
python3 _tools/nagi/check_nagi.py "$D"
python3 _tools/checks/check_readings.py "$D"
python3 _tools/checks/check_facts.py "$D"

SPK="$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['voice']['speaker'])" "$D/nagi.json")"
SPD="$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['voice'].get('speed',1.15))" "$D/nagi.json")"
step "3/4 書き出し（1080x1920・声 speaker=$SPK speed=$SPD）"
python3 _tools/video/make_video.py "$D/stage.html" \
  --out "$D" --speaker "$SPK" --speed "$SPD" \
  --lead 0.0 --intro 0.0 --outro 0.12 --final-outro 0.6 --sent-gap 0.2 \
  --width 1080 --height 1920 \
  --bgm _assets/audio/bgm_calm_loop.wav

step "4/4 検査（ビルド後：尺・字幕の時間・静止・音量）"
F="$(ls "$D"/*_final.mp4 | head -1)"
python3 _tools/nagi/check_nagi.py "$D" --mp4 "$F"
echo "完成：$F"
echo "かかった時間：$(( ($(date +%s) - T0) / 60 ))分$(( ($(date +%s) - T0) % 60 ))秒（目標 30分以内）"
