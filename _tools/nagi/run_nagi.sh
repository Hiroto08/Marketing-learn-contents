#!/bin/bash
# run_nagi.sh — なぎ（@nagi_lab_jp）の1本を「組み立て→検査→書き出し→検査」まで。アップロードはしない。
#
#   bash _tools/nagi/run_nagi.sh <dir>
#   VER=v2 bash _tools/nagi/run_nagi.sh <dir>    # 出力を <名前>_final_v2.mp4 にする（前の版を上書きしない）
#
# 入力：<dir>/nagi.json（チャツネの1セットを写したもの。書き方は build_nagi.py の冒頭）
#       <dir>/voice/full.wav（標準・2026-12-17〜）台本全体を一息で読んだ声。split_voice.py がビートの境目の無音で切り分ける
#       <dir>/voice/b01.wav…（旧形式。ビートごとの声）。どちらも無ければ VOICEVOX の仮の声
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

OUTRO=0.12
if [ -f "$D/voice/full.wav" ]; then
  step "0.5/4 一息の声をビートに切り分ける（voice/full.wav → .work/voice_split）"
  python3 _tools/nagi/split_voice.py "$D"
  OUTRO=0   # 間は声の中にある。ビートの間に無音を足さない
fi

step "1/4 組み立て（nagi.json → stage.html）"
python3 _tools/nagi/build_nagi.py "$D"

step "2/4 検査（ビルド前：字幕・フック・締め／読み／数字／文章）"
python3 _tools/nagi/check_nagi.py "$D"
VOICE_ARGS=()
if [ -f "$D/voice/full.wav" ]; then
  echo "── 声：チャツネの一息の声（$D/voice/full.wav）を切り分けて使う。読みの検査は参考表示だけ ──"
  python3 _tools/checks/check_readings.py "$D" || echo "  （参考：上の読みの指摘は、渡された音声では起きていないことを耳で確かめる）"
  VOICE_ARGS=(--narr-wav-dir "$D/.work/voice_split")
elif ls "$D"/voice/b*.wav >/dev/null 2>&1; then
  echo "── 声：チャツネの音声ファイル（$D/voice/）を使う。読みはチャツネ側で確定済みとして、読みの検査は参考表示だけ ──"
  python3 _tools/checks/check_readings.py "$D" || echo "  （参考：上の読みの指摘は、渡された音声では起きていないことを耳で確かめる）"
  VOICE_ARGS=(--narr-wav-dir "$D/voice")
  # nagi.json の pause_after（声のあとの無音）を、声のファイルを変えずに写しへ足す
  if python3 - "$D" <<'PY'
import json, os, shutil, subprocess, sys
d = sys.argv[1]
beats = json.load(open(f"{d}/nagi.json", encoding="utf-8"))["beats"]
if not any(b.get("pause_after") for b in beats):
    sys.exit(1)
o = f"{d}/.work/voice_pad"
os.makedirs(o, exist_ok=True)
for i, b in enumerate(beats, 1):
    src, dst = f"{d}/voice/b{i:02d}.wav", f"{o}/b{i:02d}.wav"
    p = float(b.get("pause_after", 0))
    if p > 0:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af", f"apad=pad_dur={p}", dst], check=True)
        print(f"  b{i:02d}: 声のあとに {p}秒の間")
    else:
        shutil.copyfile(src, dst)
PY
  then VOICE_ARGS=(--narr-wav-dir "$D/.work/voice_pad"); fi
else
  python3 _tools/checks/check_readings.py "$D"
  echo "── 声：音声ファイルが無いので、VOICEVOX で仮の声をビートごとに作る（本番と同じ入力口を通す） ──"
  python3 _tools/nagi/placeholder_voice.py "$D" "$D/.work/voice_tmp"
  VOICE_ARGS=(--narr-wav-dir "$D/.work/voice_tmp")
fi
python3 _tools/checks/check_facts.py "$D"

SPK="$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['voice']['speaker'])" "$D/nagi.json")"
SPD="$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['voice'].get('speed',1.15))" "$D/nagi.json")"
NAME="$(basename "$D")"
OUT="$D/${NAME}_final.mp4"
[ -n "${VER:-}" ] && [ -f "$OUT" ] && mv "$OUT" "$D/.prev_final.mp4"   # 前の版を退避（最後に戻す）
step "3/4 書き出し（1080x1920・声 ${VOICE_ARGS[1]:-VOICEVOX speaker=$SPK speed=$SPD}）"
python3 _tools/video/make_video.py "$D/stage.html" \
  --out "$D" --speaker "$SPK" --speed "$SPD" \
  --lead 0.0 --intro 0.0 --outro "$OUTRO" --final-outro 0.6 --sent-gap 0.2 \
  --width 1080 --height 1920 \
  --bgm _assets/audio/bgm_calm_loop.wav "${VOICE_ARGS[@]}"

step "4/4 検査（ビルド後：尺・字幕の時間・静止・音量）"
F="$OUT"
if [ -n "${VER:-}" ]; then
  F="$D/${NAME}_final_${VER}.mp4"; mv "$OUT" "$F"
  [ -f "$D/.prev_final.mp4" ] && mv "$D/.prev_final.mp4" "$OUT"
fi
python3 _tools/nagi/check_nagi.py "$D" --mp4 "$F"
echo "完成：$F"
echo "かかった時間：$(( ($(date +%s) - T0) / 60 ))分$(( ($(date +%s) - T0) % 60 ))秒（目標 30分以内）"
