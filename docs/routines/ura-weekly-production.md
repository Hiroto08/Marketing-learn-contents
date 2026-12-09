# 第2シリーズ 週2回の制作ジョブ（月・木 10:47 JST）

作戦 v0.2 §5.1（最新事例ファースト・予約は3〜5日先まで）を回す。月曜は「水〜土」の4本＋その週の土曜のケースファイル、木曜は「日〜火」の3本を作る。

```
第2シリーズ「売れる仕組みの裏側」の制作ジョブ。手順と型は s2_ura/README.md、方針は docs/post-series-strategy.md §5.1。

0. cd リポジトリ && git checkout <基点ブランチ> && git pull。VOICEVOX が落ちていれば bash _tools/setup_env.sh。
0b. GitHub の Issue を確認：#2（レビュー便）に新しい差し替え指示があれば README §5 の手順で先に対応し、Issue #2 に結果を書く。#1 などに CMO の「題材候補」があれば topic-pool に入れる。
1. 題材の補充：s2_ura/topic-pool.md の候補が10本未満なら、README §2 の4種類の情報源（企業の公式発表・決算／規制当局／業界メディア／SNS の先行バズ→要裏取り）から直近3〜6か月の実例を探して足す（各候補に：冒頭の問い・事例・数字・情報源2つ以上のURL・日付・3条件の判定）。数字が2つの情報源で一致しないものは「保留」にする。
2. 作る枠を決める：s2_ura/schedule.json を見て、2026-11-29 以降で「今日＋5日」までの日付のうち Short が入っていない日を埋める（1日1本、18時）。ただし金曜は差し込み枠：月曜のジョブは空けておき、木曜のジョブが速報題材（無ければプール上位）で埋めて s2_ura/insert-slot-log.md に採否と理由を1行書く。土曜にケースファイルが無い週は、月曜のジョブで前の週の公開7日後の再生が最も多い Short の続きを cNN として作る。埋める枠が無ければ 1 だけで終了し、通知しない。
3. 各枠：topic-pool から1本選ぶ（同じ会社・同じ研究を2週以内に使わない）→ uNN（次の番号）で shorts.md（締めはテーマに沿った「締めの問い」。次回予告は書かない＝社長決裁 2026-11-27。**鮮度：** 時事（YYYY-MM）・新事例型／ハイブリッド（…）を書く。3条件を満たさない新事例はハイブリッド型）と spec.py → 固有名詞を docs/proper-nouns.md に足して proper_nouns.py --verify（確認できない名前は使わない）→ shorts.md に「## 数字の確認」の表（各数字2サイト）→ build_telop_spec.py → gen_stage → verify_shorts PASS → python3 _tools/checks/quality_record.py <dir> が PASS（読み R・数字 F・文章 A・テロップ T。基準は quality-gates.md）→ 使った候補を topic-pool から「使用済み」に移す。
4. ビルドとアップ：bash _tools/pipeline/run_shorts.sh <dir> --upload（ケースファイルは case.json → build_case_slide.py → verify_episode → run_episode.sh --upload）。動画のアップは1日6本まで（17:00 JST に回復）。超えた分は send_later で翌日17:10に回す。
5. schedule.json に {"id": "uNN", "date": "YYYY-MM-DD", "check": "after"} を足し、**すぐ `ura_schedule.py --apply` で予約する**（2026-12-08 の依頼・Issue #2 コメント 7505020601：公開予定日の前日までに予約し、設定完了を Issue に記録する。完成チェック・耳チェックは公開前後に並行。差し替え指示が来たら新版に付け替える）。以前の運用（チェックが通るまで "pending" で止める）は、この依頼で置き換え。（完成チェック：社長指示 2026-11-21。s2_ura/README.md §5）→ python3 _tools/publish/ura_schedule.py --playlist。公開予約（--apply）は、Issue #2 でチャツネの完成チェックが通って "check": "ok" に直してから（番号順に昇順でないと拒否される。ずれたら日付を直す）。
6. 成果物をコミット → 基点ブランチと claude/note-articles へ push。
6b. 題材の選び方・差し替え・保留の理由など判断したことがあれば docs/decision-log.md の「決定の記録」に追記（ユーザーに決めてほしいことは「確認待ち」へ）→ 6 と一緒にコミット。
7. 報告（3行以内）：作った回（番号・題名・公開予定日）、使った事例の日付、残る手作業。あわせて Issue #2 に完了報告（各回の Drive「レビュー便」リンク・videoId・公開予定日・チェック観点ごとの指示からの変更点）を書き、完成チェックを依頼する。
```

## 表現コード v1（2026-12-06 の週の制作バッチから）

社長決裁（2026-11-13）。素材埋め込み・アニメーションありが標準。Shorts は u22 から、ケースファイルは c03 から。

- それより前の回（第3週＝u15〜u21 を含む）は、**現行の表現のまま作る**。`visual_plan.json` を作らない。
- u22・c03 からは、台本と spec／slide ができたあと、ビルドの前に `yt-expression` スキルの手順（下書き → TODO を埋める → 写真を取得 → 検査）を行う。
  そのあとは、いつもの `run_shorts.sh`／`run_episode.sh`。v1 で作られ、検査（`check_expr.py`）と記録（`quality_record.md` の「6」）まで自動で走る。
- バッチの最初に1回、`bash _tools/expression/selftest.sh short` を走らせて「SELFTEST PASS」を確かめる（環境が作り直されていても、音素材などがそろう）。
- 止まったら、`yt-expression` スキル §4 の表の対処だけを行う。`EXPR_FORCE=1`・`expr_legacy.txt` への追記で通さない。
