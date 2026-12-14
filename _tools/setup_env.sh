#!/bin/bash
# ──────────────────────────────────────────────────────────────────────────────
# setup_env.sh — re-provision the video-generation toolchain.
#
# The web container wipes everything outside the git tree on restart
# (ffmpeg, fonts, the VOICEVOX engine, the playwright pip package & browser).
# This script restores all of it. It is idempotent: safe to run repeatedly,
# and skips anything already present. Invoked by the SessionStart hook so the
# state gets cached into the container snapshot after the first run.
#
# Manual use:  bash _tools/setup_env.sh
# ──────────────────────────────────────────────────────────────────────────────
set -uo pipefail

PWB="/opt/pw-browsers"
VV_DIR="/opt/voicevox_engine"
VV_RUN="$VV_DIR/linux-cpu-x64/run"
VV_VER="0.25.2"
VV_URL="https://github.com/VOICEVOX/voicevox_engine/releases/download/${VV_VER}/voicevox_engine-linux-cpu-x64-${VV_VER}.7z.001"

log() { echo "[setup_env] $*"; }

# ── 1. apt packages: ffmpeg (TTS/mux), p7zip (VOICEVOX extract), Noto CJK font ──
need=()
command -v ffmpeg  >/dev/null 2>&1 || need+=(ffmpeg)
command -v ffprobe >/dev/null 2>&1 || need+=(ffmpeg)
command -v 7z      >/dev/null 2>&1 || need+=(p7zip-full)
fc-list 2>/dev/null | grep -qi "Noto Sans CJK JP" || need+=(fonts-noto-cjk)
# design v2.1: 見出し・キーワードのBlack(900)ウェイトに必須
fc-list 2>/dev/null | grep -qi "Noto Sans CJK JP:style=Black" || need+=(fonts-noto-cjk-extra)
if [ ${#need[@]} -gt 0 ]; then
  uniq_need=$(printf '%s\n' "${need[@]}" | sort -u | tr '\n' ' ')
  log "apt install: $uniq_need"
  apt-get update -qq >/dev/null 2>&1 || true
  DEBIAN_FRONTEND=noninteractive apt-get install -y $uniq_need >/dev/null 2>&1 \
    || apt-get install -y $uniq_need
  fc-cache -f >/dev/null 2>&1 || true
else
  log "apt deps already present"
fi

# ── 2. playwright (pip) + chromium browser ──
python3 -c "import playwright" >/dev/null 2>&1 || {
  log "pip install playwright"
  python3 -m pip install --quiet "playwright==1.56.0"   # 同梱 chromium-1194 と合う版に固定。pip3 は別の python を指すことがある（2026-11）
}
# コンテナに入っている Node の playwright（同梱ブラウザと合う版）と、pip の版をそろえる。
# 2026-12-14：pip は 1.66・ブラウザは 1.63 用で、録画（webm）が黙って作られず「No webm for slide 0」で止まった
nodepw=$(node -e "console.log(require('playwright/package.json').version)" 2>/dev/null || true)
pypw=$(python3 -c "import importlib.metadata as m;print(m.version('playwright'))" 2>/dev/null || true)
if [ -n "$nodepw" ] && [ "$nodepw" != "$pypw" ]; then
  log "pip install playwright==$nodepw (pip had $pypw; match the container's browser)"
  python3 -m pip install --quiet "playwright==$nodepw" || true
fi
# 読み検査（check_readings.py）の形態素解析。辞書同梱・純 Python
python3 -c "import janome" >/dev/null 2>&1 || { log "pip install janome"; python3 -m pip install --quiet janome; }
python3 -c "import numpy" >/dev/null 2>&1 || { log "pip install numpy"; python3 -m pip install --quiet numpy; }
# 表現コード v1 の音素材（自作の合成音。wav はコミットしていないので、無ければ作る。毎回同じものができる）
[ -f _assets/audio/v1/bgm_a_calm.wav ] || { log "synth expression v1 audio"; python3 _tools/expression/synth_v1.py >/dev/null; }
export PLAYWRIGHT_BROWSERS_PATH="$PWB"
# The base image ships a cached chromium build (e.g. chromium-1194) but the
# installed playwright may expect a different revision number, and the official
# browser download CDN is blocked here. Bridge the gap by symlinking the cached
# build to whatever revision the current playwright asks for.
if ! python3 - <<'PY' >/dev/null 2>&1
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); b.close()
PY
then
  want=$(python3 - <<'PY' 2>&1
from playwright.sync_api import sync_playwright
try:
    with sync_playwright() as p:
        p.chromium.launch()
except Exception as e:
    print(e)
PY
)
  cbase=$(ls -d "$PWB"/chromium-[0-9]* 2>/dev/null | grep -E 'chromium-[0-9]+$' | head -1)
  hbase=$(ls -d "$PWB"/chromium_headless_shell-[0-9]* 2>/dev/null | head -1)
  wver=$(echo "$want" | grep -oE 'chromium(_headless_shell)?-[0-9]+' | grep -oE '[0-9]+' | head -1)
  if [ -n "$wver" ] && [ -n "$cbase" ]; then
    log "symlink chromium $cbase -> rev $wver"
    ln -sf "$cbase" "$PWB/chromium-$wver"
    # 録画（make_video）は playwright 同梱の ffmpeg も要る。期待リビジョンが無ければ手元の版へつなぐ
    fwant=$(python3 -c "import json,glob,os,playwright;d=os.path.dirname(playwright.__file__);print(next((b['revision'] for b in json.load(open(glob.glob(d+'/driver/package/browsers.json')[0]))['browsers'] if b['name']=='ffmpeg'),''))" 2>/dev/null)
    fbase=$(ls -d "$PWB"/ffmpeg-[0-9]* 2>/dev/null | head -1)
    if [ -n "$fwant" ] && [ -n "$fbase" ] && [ ! -e "$PWB/ffmpeg-$fwant" ]; then
      log "symlink ffmpeg $fbase -> rev $fwant"; ln -sfn "$fbase" "$PWB/ffmpeg-$fwant"
    fi
    if [ -n "$hbase" ]; then
      mkdir -p "$PWB/chromium_headless_shell-$wver/chrome-headless-shell-linux64"
      # 手元の版の置き場所は2通り（旧：chrome-linux/headless_shell／新：chrome-headless-shell-linux64/chrome-headless-shell）
      hbin="$hbase/chrome-headless-shell-linux64/chrome-headless-shell"
      [ -x "$hbin" ] || hbin="$hbase/chrome-linux/headless_shell"
      if [ "$hbase" != "$PWB/chromium_headless_shell-$wver" ]; then
        ln -sf "$hbin" "$PWB/chromium_headless_shell-$wver/chrome-headless-shell-linux64/chrome-headless-shell"
      fi
    fi
  else
    log "WARN: could not resolve chromium revision; trying 'playwright install'"
    python3 -m playwright install chromium >/dev/null 2>&1 || true
  fi
else
  log "playwright chromium OK"
fi

# ── 3. VOICEVOX engine ──
# Fallback: GitHub releases are blocked in repo-scoped web sessions (proxy 403
# "not enabled for this session"). Docker Hub is reachable, so pull the engine
# layer of the official image voicevox/voicevox_engine:cpu-$VV_VER via the
# registry HTTP API (no dockerd needed) and extract opt/voicevox_engine.
# Battle-tested 2026-07-12.
vv_fetch_dockerhub() {
  log "GitHub blocked; falling back to Docker Hub layer pull (cpu-$VV_VER)"
  local tok digest
  tok=$(curl -fsSL "https://auth.docker.io/token?service=registry.docker.io&scope=repository:voicevox/voicevox_engine:pull" \
        | python3 -c "import json,sys;print(json.load(sys.stdin)['token'])") || return 1
  digest=$(curl -fsSL -H "Authorization: Bearer $tok" \
      -H "Accept: application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json" \
      "https://registry-1.docker.io/v2/voicevox/voicevox_engine/manifests/cpu-$VV_VER" \
    | python3 -c "import json,sys; m=json.load(sys.stdin); print(next(x['digest'] for x in m['manifests'] if x['platform']['architecture']=='amd64'))") || return 1
  digest=$(curl -fsSL -H "Authorization: Bearer $tok" \
      -H "Accept: application/vnd.oci.image.manifest.v1+json" \
      "https://registry-1.docker.io/v2/voicevox/voicevox_engine/manifests/$digest" \
    | python3 -c "import json,sys; m=json.load(sys.stdin); print(max(m['layers'], key=lambda l: l['size'])['digest'])") || return 1
  log "downloading engine layer (~1.9GB)"
  curl -fsSL --retry 3 -H "Authorization: Bearer $tok" -o /tmp/vv_layer.tgz \
      "https://registry-1.docker.io/v2/voicevox/voicevox_engine/blobs/$digest" || return 1
  (cd / && tar xzf /tmp/vv_layer.tgz opt/voicevox_engine) || { rm -f /tmp/vv_layer.tgz; return 1; }
  rm -f /tmp/vv_layer.tgz
  # docker image layout puts the binary at $VV_DIR/run; create the path the
  # rest of the tooling expects ($VV_RUN = linux-cpu-x64/run)
  mkdir -p "$VV_DIR/linux-cpu-x64"
  ln -sf "$VV_DIR/run" "$VV_RUN"
  chmod +x "$VV_DIR/run"
}

if [ ! -x "$VV_RUN" ] && [ -x "$VV_DIR/run" ]; then
  # docker-layout install from a previous fallback run; just re-link
  mkdir -p "$VV_DIR/linux-cpu-x64" && ln -sf "$VV_DIR/run" "$VV_RUN"
fi
if [ ! -x "$VV_RUN" ]; then
  log "downloading VOICEVOX $VV_VER (~1.7GB, one-time)"
  if curl -fsSL -o /tmp/vv.7z.001 "$VV_URL"; then
    7z x -y -o"$VV_DIR" /tmp/vv.7z.001 >/dev/null 2>&1 && log "VOICEVOX extracted"
    rm -f /tmp/vv.7z.001
  elif vv_fetch_dockerhub; then
    log "VOICEVOX extracted from Docker Hub image layer"
  else
    log "WARN: VOICEVOX download failed (GitHub AND Docker Hub); audio synth unavailable"
  fi
else
  log "VOICEVOX already installed"
fi

# Start the engine if installed and not already serving.
if [ -x "$VV_RUN" ] && ! curl -s -m2 http://127.0.0.1:50021/version >/dev/null 2>&1; then
  log "starting VOICEVOX engine on :50021"
  nohup "$VV_RUN" --host 127.0.0.1 --port 50021 >/tmp/voicevox.log 2>&1 &
fi

# ── 4. persist env for the session ──
if [ -n "${CLAUDE_ENV_FILE:-}" ]; then
  echo "export PLAYWRIGHT_BROWSERS_PATH=$PWB" >> "$CLAUDE_ENV_FILE"
fi

log "done"
