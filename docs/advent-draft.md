# 仕様と実装のズレを、ChatGPTのDotで追ってみた

手順書どおりに操作したのに、画面が説明と違う。詳しい人に聞いてみると、機能は先月変わったけれど、手順書はまだ直していなかった。逆に、仕様書のほうが正しくて、実装がまだ追いついていないこともあります。どちらの場合も、最初に目に入るのは「書いてあることと、起きていることが違う」という事実だけです。

開発の進み具合を聞いたときにも、似たことがあります。「40%です」と言われても、コードを書き終えた範囲なのか、仕様どおりに動くと確かめた範囲なのかで、次にやることは違います。割合とは別に、どの項目を確認できて、どこに手を入れる必要がありそうかが知りたくなります。

そこで、テストで確かめられる仕様をいくつか登録し、期待した動きと実際の動きを比べる小さな仕組みを作りました。名前は Spec Watch です。テストの結果を毎回見に行く代わりに、新しいズレがあったときだけ ChatGPT の Dot から知らせてもらうことにしました。

## 判定はテストに、見回りはDotに

Dot は、ChatGPT 内でアプリを接続し、継続的な作業も頼めるアシスタントです。設定やタスクの管理方法は [OpenAI Help Center「dot スタートガイド」](https://help.openai.com/ja-jp/articles/20001530-getting-started-with-your-dot) にまとまっています。私の Dot には Jack と名前を付けています。今回頼んだのは、GitHub の決まったブランチを定期的に見て、新しい不一致があれば、いつものチャットに知らせることです。

仕様に合っているかは、あくまでテストで判定します。たとえば出力が期待値と違ったとき、実装が間違っているのか、仕様を見直すべきなのかは、その経緯を知っている人にしか決められません。通知には見直す項目と判断材料を載せるところまでにしました。

```mermaid
graph LR
    Spec["仕様：こう動くはず"] --> Test["自動テストで照合"]
    Actual["実装：実際にこう動いた"] --> Test
    Test --> Result["判定：一致・不一致・未検証"]
    Result --> New["前回と比べて新しい不一致だけ通知"]
    New --> Human["人が仕様か実装かを見直す"]
```

試作で使った構成は次のとおりです。GitHub Actions が判定を記録し、Jack が GitHub を読みに行きます。ChatGPT のチャットは通知の受け取り先です。公開 Web アプリや常設サーバーは作っていません。すでに CI の通知で必要な情報が届くなら、そのままで十分です。今回は、テストを変えずに通知条件を設定できて、普段のチャットで受け取れることから Dot を使いました。

```mermaid
graph LR
    subgraph Repo["GitHub：spec-watch / dev"]
        Spec["仕様JSON：仕様IDと期待値"]
        Code["実装：架空の検索機能"]
    end
    subgraph CI["GitHub Actions"]
        Test["同じコミットの仕様と実装を照合"]
        Evidence["判定JSON・ジョブログ"]
    end
    subgraph Dot["Dot（Jack）の定期タスク"]
        Check["最新コミットの結果を取得し、前回と比較"]
    end
    Chat["ChatGPTのチャット：通知の受け取り先"]
    Spec --> Test
    Code --> Test
    Test --> Evidence
    Evidence -. "Jackが1時間ごとに確認" .-> Check
    Check -->|"新しい不一致だけ"| Chat
```

## GitHub Actionsで、同じコミットの仕様と実装を比べる

検証には、架空のタイトルをキーワードで検索する処理を使いました。検索結果の並び順や、結果が0件だったときの案内など、違いが目に見えやすかったからです。六つの項目に仕様 ID を付け、人が読む説明とは別に、テストで照合できる期待値を仕様 JSON に置きました。0件時の案内なら、「案内あり／なし」を比較できます。文章の意味を AI が解釈して実装と照合しているわけではありません。

GitHub Actions は `dev` へのプッシュで起動します。プッシュされたコミットの SHA（変更の版を識別する値）を指定して、その版の仕様と実装を同じ実行環境に取り出します。Ubuntu ランナー上で Python のテストを動かし、判定 JSON を `spec-watch-evidence` という成果物に保存します。Dot が読む判定はジョブログにも出し、リポジトリへの書き込みは不要なので、実行環境側の権限は `contents: read` にしました。トリガーや権限の書き方は [GitHub Docs「Workflow syntax for GitHub Actions」](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) を参照してください。

判定は **一致・不一致・未検証** の三つです。テストがなく観測できない項目は、実装が期待と違うと確認できた不一致とは分けます。説明文だけが変わり、登録済みの説明文のハッシュと合わなくなった項目も未検証にします。確認済み仕様率は「一致した件数 ÷ 登録した全件数」で、未検証も分母に含めます。工数の消化率やシステム全体の完成度を表す数字ではありません。Actions の緑のチェックも、ここでは判定処理が実行できた印であって、不一致ゼロを意味しません。

## Dotのタスクに書いたこと

「Spec Watchの検証結果を確認」というタスクを、1時間ごとに設定しました。対象は試作リポジトリの `dev` だけ。次の条件を設定し、GitHub への書き込みはさせません。

1. **最新コミットに一致する証拠だけを使う。** 指定したワークフローの成功実行を探し、成果物とログが同じコミットを指していることを確認する。
2. **新しい不一致だけを知らせる。** 仕様 ID、期待値、観測値の組み合わせを前回までの記録と比べる。初回は比較の基準を作るだけ。同じズレは繰り返さず、一致まで確認して解消したズレが再発したら通知する。
3. **証拠がなければ判定しない。** 最新コミットの成果物がまだない、または7日間の保存期限が切れた場合は、その回の確認を見送る。有効な実行の中で「特定の一項目だけ未検証」なのとは違う。どちらも無通知になり得るので、通知がないだけでは問題なしとは言えない。

試験では定期タスクを停止した状態から有効にし、各ケースの Actions が終わったあとに「今すぐ実行」で確認しました。定期実行でどれくらい早く通知が届くかを測った試験ではありません。

![設定前：対象タスクの停止中表示](https://raw.githubusercontent.com/masa0702/spec-watch/3e15d32904f6fe4defd69460c276ee618317905e/docs/four-case-evidence/four-task-paused.jpg)

*図1：試験前。対象のタスクは停止中。*

![有効化後：対象タスクの監視中表示](https://raw.githubusercontent.com/masa0702/spec-watch/3e15d32904f6fe4defd69460c276ee618317905e/docs/four-case-evidence/four-task-enabled.jpg)

*図2：同じタスクを有効にしてから試験を開始。*

![設定画面の見出しと対象タスク名](https://raw.githubusercontent.com/masa0702/spec-watch/3e15d32904f6fe4defd69460c276ee618317905e/docs/four-case-evidence/four-task-title.jpg)

*図3：検証に使ったタスクの名前。*

![同じ設定画面の詳細：日本標準時、毎回同じチャット](https://raw.githubusercontent.com/masa0702/spec-watch/3e15d32904f6fe4defd69460c276ee618317905e/docs/four-case-evidence/four-task-schedule.jpg)

*図4：タスク設定の詳細。日本標準時で管理し、同じチャットで受け取る。*

## 四つの変更を試す

**コードだけを変える。** 最初は、タイトルを昇順で返す仕様のまま、コードだけを降順にしました。六つのうち五つは一致しましたが、並び順は不一致です。Jack から、先頭に来るはずの `Amber atlas` と、実際に先頭に来た `Zebra atlas` が届きました。

![ケース1：実際のGitHub Actions画面](https://raw.githubusercontent.com/masa0702/spec-watch/3e15d32904f6fe4defd69460c276ee618317905e/docs/four-case-evidence/four-01-ci.jpg)

*図5：コードだけを変えたときの Actions 実行。*

![ケース1：JackからChatGPTに実際に届いた通知](https://raw.githubusercontent.com/masa0702/spec-watch/3e15d32904f6fe4defd69460c276ee618317905e/docs/four-case-evidence/four-01-notice.jpg)

*図6：並び順の不一致を知らせる実際の通知。*

**テストが参照する期待値だけを変える。** 次はコードには触れず、並び順の期待値を降順に合わせました。その一方で、0件時の案内の期待値を「なし」に変えました。並び順のズレは解消し、代わりに案内が不一致になりました。どちらの回も一致は6件中5件で、率は83.3%のままです。それでも次に見る箇所は違い、別の通知が届きました。

![ケース2：実際のGitHub Actions画面](https://raw.githubusercontent.com/masa0702/spec-watch/3e15d32904f6fe4defd69460c276ee618317905e/docs/four-case-evidence/four-02-ci.jpg)

*図7：判定用の期待値だけを変えたときの Actions 実行。*

![ケース2：JackからChatGPTに実際に届いた通知](https://raw.githubusercontent.com/masa0702/spec-watch/3e15d32904f6fe4defd69460c276ee618317905e/docs/four-case-evidence/four-02-notice.jpg)

*図8：0件時の案内の不一致を知らせる実際の通知。*

**コードと期待値を揃えて変える。** 並び順と案内を一致する状態に戻すと、6件すべてが一致しました。ファイルは変わりましたが、新しい不一致がないので通知は0件でした。

![ケース3：実際のGitHub Actions画面](https://raw.githubusercontent.com/masa0702/spec-watch/3e15d32904f6fe4defd69460c276ee618317905e/docs/four-case-evidence/four-03-ci.jpg)

*図9：コードと期待値を揃えたケース。検証結果は6件一致、通知はなし。*

**一部しか確認できない状態にする。** 案内を再び不一致にし、別の一項目はテストとの紐づけを外しました。4件一致、1件不一致、1件未検証で、率は66.7%。通知が来たのは不一致についてだけです。未検証の項目は、実装を直す前にまずテストで確かめられるようにする必要があります。

![ケース4：実際のGitHub Actions画面](https://raw.githubusercontent.com/masa0702/spec-watch/3e15d32904f6fe4defd69460c276ee618317905e/docs/four-case-evidence/four-04-ci.jpg)

*図10：4件一致、1件不一致、1件未検証のケース。*

![ケース4：JackからChatGPTに実際に届いた通知](https://raw.githubusercontent.com/masa0702/spec-watch/3e15d32904f6fe4defd69460c276ee618317905e/docs/four-case-evidence/four-04-notice.jpg)

*図11：率の低下や未検証ではなく、案内の不一致を知らせる実際の通知。*

![試験後：復元コミットのGitHub Actions成功画面](https://raw.githubusercontent.com/masa0702/spec-watch/3e15d32904f6fe4defd69460c276ee618317905e/docs/four-case-evidence/four-05-restored-ci.jpg)

*図12：試験用の変更を元に戻し、再び6件の一致を確認。*

## 自分のリポジトリで試すなら

最初は、壊れると困る動作を一つ選び、仕様に期待値を置き、テストで実際の値を観測できるようにします。新しいズレなら通知が来るか。同じ結果を見直したときは黙るか。まずはこの二つを試すだけでも、通知に何を載せるべきかが見えてきます。公開した設定はリポジトリ名と `dev` を固定しているので、流用する場合はワークフローの実行条件とブランチ指定、Dot の監視先を置き換えます。

1時間ごとの確認で見るのは、その時点の最新コミットです。その間の全変更を追う用途や、壊れた変更のマージを止める用途には、既存の CI を使います。今回、通知から次に見る箇所へ直接たどれたのは、判定と通知を分けて、期待値と観測値を両方残したからでした。何でも通知するより、どんなときに知らせてほしいかを先に決めておくほうが、普段の開発に持ち込みやすそうです。

[Spec Watchのリポジトリ（GitHub）](https://github.com/masa0702/spec-watch)
