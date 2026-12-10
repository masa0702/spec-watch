# Spec Watch：通知の再試験レポート

実施日：2026年12月11日（日本時間）  
対象：`masa0702/spec-watch` の既存 `dev`。架空の検索アプリのテスト結果と計測値のみ。  
結果：**変更時のチャット通知は1件。まったく同じ結果の再確認は0件。試験用変更は復元済み、通常の定期通知は停止したまま。**

## 検証結果を先に見る

| 採取点 | コミット / CI | 仕様完了率 | 設計判断 | 確認資料 |
| --- | --- | ---: | --- | --- |
| 変更前 | `fa105c9` / #11 | 100% | 計測不足 | [判定JSON](retest-evidence/01-baseline.json) |
| 変更後 | `39d8a5b` / #12 | 100% | 見直し候補 | [判定JSON](retest-evidence/02-retest.json) |
| 復元後 | `e81f253` / #13 | 100% | 計測不足 | [判定JSON](retest-evidence/03-restored.json) |

テスト通知：**初回1件／同じ結果の再読み取り0件**。3枚の実行概要はすべて成功表示になるため、差は上の設計判断欄と各回のJSONで確認できます。成果物欄のスクショは3枚とも該当箇所だけを切り出した実画面です。

## 0. 対象と事前設定

- リポジトリ：`masa0702/spec-watch`、対象ブランチ：`dev` のみ。既定ブランチ、実サービス、個人データは対象外。
- GitHub Actions：[`.github/workflows/spec-watch.yml`](../.github/workflows/spec-watch.yml)、push時に `dev` の対象SHAで Python テストとレポートを実行。権限は `contents: read`。結果ZIPの名前は `spec-watch-evidence`。
- 通常のDotタスク：「Spec Watchの検証結果を確認」。毎時の定期チェックという設定は保持し、試験前後とも停止。本番ではなく公開デモのリポジトリだけを読む。
- 試験用Dotタスク：今回限り。約1分後に同じ `dev` と成功済みの特定実行を読ませる。対象SHA、成功ジョブ、証拠を照合して、変更時だけ依頼者のチャットへ1件。状態が不明なら古い完了率を流用しない。[設定と停止手順](dot-actions-setup.md)



## 1. ベースラインを採取

1. `dev` の先頭が `fa105c9`、通常の1時間ごとの通知タスクが停止中であることを確認。
2. [GitHub Actions #11](https://github.com/masa0702/spec-watch/actions/runs/48581677316) が `dev` のpushで成功し、成果物 `spec-watch-evidence` を生成したことを確認。
3. 成果物ZIPをダウンロードしてGitHubのSHA-256と照合。中の `current/report.json` の対象SHAと、仕様完了率100%、設計判断「計測不足」を記録。

![変更前：GitHub Actions #11 の成功画面](retest-screenshots/01-baseline.jpg)

![変更前：Actions #11 の成果物欄とチェックサム](retest-screenshots/full-02-baseline-artifact.jpg)

## 2. 架空データだけ変更して再試験

1. `dev` の [`39d8a5b`](https://github.com/masa0702/spec-watch/commit/39d8a5b12bb0bf9612b07315ed858841d5c5bbb9) で、現コミット評価に使う架空の値だけ一時変更。p95を410ms、標本数を各125件とし、同一条件で3日分を入力。仕様、設計基準、ワークフローは変更していない。
2. [GitHub Actions #12](https://github.com/masa0702/spec-watch/actions/runs/48582868769) が成功し、対象SHAと一致するジョブ・成果物があることを確認。
3. 成果物ZIPのSHA-256を照合。レポートの仕様完了率は **100%のまま**、設計判断は **計測不足 → 見直し候補** に変化。ジョブログの検証済みJSONにも同じ結果が出たことを確認。


### 変更したコード

変更は `spec_watch.py` の起動部分だけです。通常は計測値がなければ空リストを渡します。試験時だけ、既存の環境変数で計測ファイルを指定していない場合に、3日分の架空データを渡しました。設定済みの計測ファイル優先、テストと仕様の評価方法、設計判断の閾値には手を加えていません。

- [GitHubの試験差分](https://github.com/masa0702/spec-watch/commit/39d8a5b12bb0bf9612b07315ed858841d5c5bbb9) ／ [リポジトリに保存した原差分](retest-evidence/02-retest.patch)
- [GitHubの復元差分](https://github.com/masa0702/spec-watch/commit/e81f253ddd4fae1b8d89e018522bc33c11146a5b) ／ [リポジトリに保存した原差分](retest-evidence/03-restored.patch)

```diff
@@ -232,7 +232,16 @@ def generate_current(branch, out, metrics, previous=None, as_of=None):
         out = ROOT / "build" / "current"
         prior = out / "report.json"
         metrics = os.environ.get("SPEC_WATCH_METRICS")
-        generate_current(branch, out, json.loads(Path(metrics).read_text()) if metrics else [],
+        # Temporary notification test: fictional measurements, not production telemetry.
+        from datetime import datetime
+        from zoneinfo import ZoneInfo
+        fixture_date = datetime.now(ZoneInfo("Asia/Tokyo")).date()
+        fictional = [
+            {"date": (fixture_date - timedelta(days=offset)).isoformat(),
+             "p95_ms": 410, "samples": 125, "cohort": read("decision.json")["cohort"]}
+            for offset in (2, 1, 0)
+        ]
+        generate_current(branch, out, json.loads(Path(metrics).read_text()) if metrics else fictional,
                          json.loads(prior.read_text()) if prior.exists() else None)
     else:
         generate(branch, ROOT / "build")
```

![試験用の変更：GitHub Actions #12 の成功画面](retest-screenshots/02-retest.jpg)

![試験時：Actions #12 の成果物欄とチェックサム](retest-screenshots/full-04-trial-artifact.jpg)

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

![復元後：Actions #13 の成果物欄とチェックサム](retest-screenshots/full-06-restored-artifact.jpg)

復元後の成果物もZIPのチェックサムと対象SHAを照合しました。設計判断は「計測不足」に戻り、完了率は100%です。[復元後の判定JSON](retest-evidence/03-restored.json)。

## 範囲

画像6枚は、各Actionsの実行概要と成果物欄をChromeで撮影した実際の画面です。コミット差分の画面は撮影に失敗したため根拠リンクと原差分を保存しました。ChatGPTの設定画面と通知画面の実スクショは採取できていません。画面の代わりに、確認済みの設定項目・チャットへの送信件数と再確認結果を記録しました。生成画像・再現画像ではありません。今回作ったのはPythonの検証処理と静的HTMLレポートで、Webアプリケーションや公開ホスティングは含みません。本番データ、定期実行の遅延上限、障害時の再送は未検証です。

[接続・停止手順](dot-actions-setup.md) · [記事の仮原稿](advent-draft.md)
