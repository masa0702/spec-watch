# Spec Watch：通知の再試験レポート

実施日：2026年12月11日（日本時間）  
対象：`masa0702/spec-watch` の既存 `dev`。架空の検索アプリのテスト結果と計測値のみ。  
結果：**変更時のチャット通知は1件。まったく同じ結果の再確認は0件。試験用変更は復元済み、通常の定期通知は停止したまま。**

## 1. ベースラインを採取

1. `dev` の先頭が `fa105c9`、通常の1時間ごとの通知タスクが停止中であることを確認。
2. [GitHub Actions #11](https://github.com/masa0702/spec-watch/actions/runs/48581677316) が `dev` のpushで成功し、成果物 `spec-watch-evidence` を生成したことを確認。
3. 成果物ZIPをダウンロードしてGitHubのSHA-256と照合。中の `current/report.json` の対象SHAと、仕様完了率100%、設計判断「計測不足」を記録。

![変更前：GitHub Actions #11 の成功画面](retest-screenshots/01-baseline.jpg)

## 2. 架空データだけ変更して再試験

1. `dev` の [`39d8a5b`](https://github.com/masa0702/spec-watch/commit/39d8a5b12bb0bf9612b07315ed858841d5c5bbb9) で、現コミット評価に使う架空の値だけ一時変更。p95を410ms、標本数を各125件とし、同一条件で3日分を入力。仕様、設計基準、ワークフローは変更していない。
2. [GitHub Actions #12](https://github.com/masa0702/spec-watch/actions/runs/48582868769) が成功し、対象SHAと一致するジョブ・成果物があることを確認。
3. 成果物ZIPのSHA-256を照合。レポートの仕様完了率は **100%のまま**、設計判断は **計測不足 → 見直し候補** に変化。ジョブログの検証済みJSONにも同じ結果が出たことを確認。

![試験用の変更：GitHub Actions #12 の成功画面](retest-screenshots/02-retest.jpg)

## 3. Dotからの通知と重複防止

1. 通常の定期通知はオフのまま、今回限りのタスクを作り、約1分後に確認を開始するよう設定。
2. 起動後、最新 `dev` のSHA、pushイベント、ジョブの成功、対象成果物と検証済みJSONを照合。前回値との差分を検出し、00:40:00（日本時間）にチャットへの試験通知 **1件** が受け付けられたことを確認。
3. 同じ実行のジョブログをもう一度取得し、SHA、完了率、設計判断が同一であることを確認。**追加通知は0件**。今回は同じタスク内での再読み取りで、別の定期実行をまたいだ再送試験ではない。
4. 公開リポジトリには私的なチャット画面・通知先・内部IDを載せず、通知の結果だけを記録。スクショは公開GitHub Actionsの画面に限定しており、各画像はCIの成功の証拠。チャットへの到達は送信結果で確認した。

## 4. 変更を復元

1. [`e81f253`](https://github.com/masa0702/spec-watch/commit/e81f253ddd4fae1b8d89e018522bc33c11146a5b) で、試験前と同じ `spec_watch.py` の内容に復元。
2. 復元後の [GitHub Actions #13](https://github.com/masa0702/spec-watch/actions/runs/48583253194) が成功したことを確認。
3. 通常の定期通知が停止中のままであることを再確認。`main` とWordPressは変更していない。

![復元後：GitHub Actions #13 の成功画面](retest-screenshots/03-restored.jpg)

## 範囲

画像3枚は、変更前・再試験・復元後にChromeで直接撮影した実際の画面です。生成画像・再現画像ではありません。今回作ったのはPythonの検証処理と静的HTMLレポートで、Webアプリケーションや公開ホスティングは含みません。本番データ、定期実行の遅延上限、障害時の再送は未検証です。

[接続・停止手順](dot-actions-setup.md) · [記事の仮原稿](advent-draft.md)
