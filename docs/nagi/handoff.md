# なぎ：受け渡しの形式（制作側の提案・2026-12-16）

チャツネ → 制作側：1本につき1フォルダ。制作側 → チャツネ：完成ファイル＋検査結果。

## 置き場所

```
nagi/<種類><番号>_<短い名前>/      例：nagi/k01_196yen/（看板）・nagi/l01_nesage/（学び）・nagi/i01_xxx/（改善）
  nagi.json        台本（ビートごとの声の文・同期字幕・画像の役割・画像ファイル名）＋常駐フック
  script.md        「## 数字の確認」の表（数字・何の数字か・ソース1・ソース2）
  assets/          画像（PNG/JPG・縦長の枠に合わせて 4:3〜1:1 が目安）・利用条件のメモ SOURCES.md
  voice/           （声をチャツネ側で仕上げる場合）ビートごとの音声 b01.wav, b02.wav …
```

GitHub のこのリポジトリ（ブランチ `claude/build-upload-bqpddd`）に push するか、Issue #2 に添付・Drive のリンクで渡す。どちらでも制作側が上の形に置く。

## nagi.json の書き方

```json
{
 "title": "動画タイトル",
 "hook": "常駐フック（13字以内）",
 "voice": {"speaker": 8, "speed": 1.2},
 "beats": [
  {"narration": "声の文", "caption": "同期字幕（声の要約・8〜10字）", "role": "evidence", "image": "assets/b01.png"},
  {"narration": "…", "caption": "…", "role": "diagram", "image": "assets/b02.png"}
 ]
}
```

- role：evidence（証拠）／diagram（図解）／scene（場面）／break（中断）
- 声の文：決め台詞は「つぎ、いこ。」とひらがなで（「次いこ」は VOICEVOX が「じいこ」と読む）。ため息は文に書かない（制作側で短い間にする）
- 目安：1本 80〜90字・6ビート前後・字幕は1ビート8〜10字（1秒4字以内のため）

## 制作側が返すもの

- 完成ファイル（1080x1920 mp4。YouTube Shorts と IG リールで同じもの）を Drive のレビュー便へ
- 検査結果 `nagi_record.json`（N1〜N9）と、読み・数字の検査の結果
- 制作にかかった時間
