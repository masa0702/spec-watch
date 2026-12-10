# Spec Watch：仕様・実装の差分通知 4ケースの実地試験

実施日：2026年12月11日（日本時間）  
対象：公開デモ用 `masa0702/spec-watch` の既存 `dev`。検索アプリと仕様データはすべて架空。  
方法：各ケースを別々のコミットとして `dev` に反映し、実際のGitHub Actionsと既存のDot監視タスクで順番に確認。試験後、変更を戻しています。

## 結果

| ケース | GitHub Actions | 一致 | 不一致 | 未検証 | 確認済み仕様率 | チャット通知 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1. コードだけ変更 | [#18](https://github.com/masa0702/spec-watch/actions/runs/48591295714) | 5 | 1 | 0 | 83.3% | 1 |
| 2. 仕様だけ変更 | [#19](https://github.com/masa0702/spec-watch/actions/runs/48591683165) | 5 | 1 | 0 | 83.3% | 1 |
| 3. コードと仕様を両方変更 | [#20](https://github.com/masa0702/spec-watch/actions/runs/48592108545) | 6 | 0 | 0 | 100.0% | 0 |
| 4. 部分進捗（4/6） | [#21](https://github.com/masa0702/spec-watch/actions/runs/48592434006) | 4 | 1 | 1 | 66.7% | 1 |

通知は合計3件。率だけではなく、**仕様ID・期待値・観測値の組み合わせに新しい不一致があるか**を見ます。テストできなかった項目は「未検証」で、不一致とは区別します。

## 0. 通知設定を確認してから有効化

1. 試験前の `dev` が [`9edf2f2`](https://github.com/masa0702/spec-watch/commit/9edf2f20aefb1b24ad0cf417bd10f37910eca4f9) で、基準結果が6件一致・不一致0件であることを確認。
2. ChatGPTのスケジュール済みタスク「Spec Watchの検証結果を確認」が停止中であることを画面で確認。タスクは既存のものを再利用し、設定の頻度は変更していません。
3. 対象をこのリポジトリの `dev` に絞り、GitHub Actionsの対象SHA、成功ジョブ、成果物と仕様の版を照合。前回から新しい不一致があるときだけ同じチャットに通知する設定です。通常は1時間ごとの条件付き確認、日本時間で管理しています。
4. タスクをオンにし、設定値と画面の稼働表示を確認。試験中は1時間待たず、各Actions成功後に既存タスクを「今すぐ実行」しました。通常スケジュールは変更していません。

![設定前：対象タスクの停止中表示](four-case-evidence/four-task-paused.jpg)

![有効化後：対象タスクの監視中表示](four-case-evidence/four-task-enabled.jpg)

![設定画面の見出しと対象タスク名](four-case-evidence/four-task-title.jpg)

![同じ設定画面の詳細：日本標準時、毎回同じチャット](four-case-evidence/four-task-schedule.jpg)

## 1–4. ケース別の実行と通知

### 1. コードだけ変更

1. 検索結果の並びを昇順から降順に変更。仕様は昇順のまま。 [変更コミット](https://github.com/masa0702/spec-watch/commit/819ebec50a4350e2e62348a9ab11283249344787) · [原差分](four-case-evidence/case-01.patch)
2. [Actions #18](https://github.com/masa0702/spec-watch/actions/runs/48591295714) が対象コミットで成功。SEARCH-06：期待は Amber atlas / Comet atlas、観測は Zebra atlas / Comet atlas。 [判定JSON](four-case-evidence/case-01.json)
3. 同じ監視タスクを即時実行。着信1件。実際の通知に83.3%と期待値・観測値が表示された。 通知時刻：01:20:47（日本時間）。

![ケース1：実際のGitHub Actions画面](four-case-evidence/four-01-ci.jpg)

![ケース1：JackからChatGPTに実際に届いた通知](four-case-evidence/four-01-notice.jpg)

### 2. 仕様だけ変更

1. コードは触らず仕様だけ変更。SEARCH-06の期待値を降順に揃え、SEARCH-02の期待値を「0件時の案内なし」に変更。 [変更コミット](https://github.com/masa0702/spec-watch/commit/6d5969189b15e5b059dcace58f065b648f109917) · [原差分](four-case-evidence/case-02.patch)
2. [Actions #19](https://github.com/masa0702/spec-watch/actions/runs/48591683165) が対象コミットで成功。SEARCH-06の不一致は解消。SEARCH-02は期待「なし」に対し観測「あり」で、新しい不一致になった。 [判定JSON](four-case-evidence/case-02.json)
3. 同じ監視タスクを即時実行。着信1件。前と同じ83.3%でも、不一致の仕様IDが変わるので通知された。 通知時刻：01:22:38（日本時間）。

![ケース2：実際のGitHub Actions画面](four-case-evidence/four-02-ci.jpg)

![ケース2：JackからChatGPTに実際に届いた通知](four-case-evidence/four-02-notice.jpg)

### 3. コードと仕様を両方変更

1. 並び順の実装を昇順に戻し、仕様の期待値も昇順へ。0件時の仕様も実装と同じ「案内あり」に戻した。 [変更コミット](https://github.com/masa0702/spec-watch/commit/fc5d825312753384316bf3386bc115aa34417442) · [原差分](four-case-evidence/case-03.patch)
2. [Actions #20](https://github.com/masa0702/spec-watch/actions/runs/48592108545) が対象コミットで成功。6件すべて一致。コード・仕様のファイル変更自体を通知対象にはしていない。 [判定JSON](four-case-evidence/case-03.json)
3. 同じ監視タスクを即時実行。着信0件。即時実行後の照合結果で新規不一致がなく、この実行番号を含むチャットメッセージも見つからなかった。通知画像は存在しない。

![ケース3：実際のGitHub Actions画面](four-case-evidence/four-03-ci.jpg)



### 4. 部分進捗（4/6）

1. SEARCH-02の期待値を「案内なし」に変え、SEARCH-05のテスト割り当てを外した。 [変更コミット](https://github.com/masa0702/spec-watch/commit/307a79a5ba2a056b7153a20d7e004b4ac99cddee) · [原差分](four-case-evidence/case-04.patch)
2. [Actions #21](https://github.com/masa0702/spec-watch/actions/runs/48592434006) が対象コミットで成功。6件中4件一致、1件不一致（SEARCH-02）、1件未検証（SEARCH-05）。4÷6＝66.7%。 [判定JSON](four-case-evidence/case-04.json)
3. 同じ監視タスクを即時実行。着信1件。原因は新しい不一致。66.7%や未検証そのものは通知条件ではない。 通知時刻：01:26:05（日本時間）。

![ケース4：実際のGitHub Actions画面](four-case-evidence/four-04-ci.jpg)

![ケース4：JackからChatGPTに実際に届いた通知](four-case-evidence/four-04-notice.jpg)


## 5. 試験用の変更を戻す

1. [`90b14b0`](https://github.com/masa0702/spec-watch/commit/90b14b0ff291ffed384e5f8035395d78f397b39a) で試験用のコード・仕様を復元。Gitのツリーが試験前と完全に同じことを確認。
2. [Actions #22](https://github.com/masa0702/spec-watch/actions/runs/48592782534) が成功し、**6件一致、不一致0件、未検証0件**に戻ったことを確認。[復元後の判定JSON](four-case-evidence/restored.json)
3. 依頼どおり、既存の1時間ごとの定期監視は**オンのまま**。試験専用の別タスクは作成していません。 `main` とWordPressは未変更。

![試験後：復元コミットのGitHub Actions成功画面](four-case-evidence/four-05-restored-ci.jpg)

## 再現・確認時の注意

- Actionsが成功したのは「検証処理が終了した」ことを示し、「仕様がすべて一致した」という意味ではありません。CIと通知の両方を見てください。
- 実行ログから取り出した判定JSONと原差分を保存しています。URLの掲載期間に依存せず、各試験の入力と出力を追えます。
- 画像は実際の画面から撮影し、公開用に対象タスク・試験通知だけを切り出しました。ほかの会話・タスク・アカウント設定は掲載していません。
- 今回の実地試験は即時実行で検証しました。通常の1時間ごとの実行について、通知までの時間を保証する試験ではありません。

[現行仕様と実装の照合ルール](spec-drift.md)
