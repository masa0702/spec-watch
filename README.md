# Spec Watch

**仕様を満たしているかと、設計を見直すべきかを別々に確認する試作です。** 架空の検索機能を題材に、承認済みの仕様とテスト結果を照合し、完了率とその根拠を表示します。完了率が100%でも、応答時間が設計時の想定を外れれば見直し候補になります。

## 最新仕様との差分チェック

`dev` の更新時に、コードだけ・仕様だけ・両方の変更を分類し、最新の仕様と実測を照合します。Actionsの成果物 `drift.json` が最新の判定です。応答時間の履歴は使いません。下の4ケースは過去の静的デモです。詳しくは[差分チェックの設計](docs/spec-drift.md)を参照してください。

## デモを見る（CLI不要）

1. [GitHub Actionsの `dev` 実行履歴](https://github.com/masa0702/spec-watch/actions?query=branch%3Adev)から、成功した **Spec Watch evidence** を開きます。
2. **Artifacts** の `spec-watch-evidence` をダウンロードして展開します。成果物の保存期間は7日です。
3. 展開したフォルダの `index.html` をブラウザで開きます。各画面の「証拠」から判定に使ったデータを確認できます。

| デモ | 見えること |
| --- | --- |
| **66.7%（4/6）** | 必須仕様6件のうち、合格した4件だけを完了に数える |
| **100%＋設計見直し** | 仕様は全件合格でも、応答時間が基準を超え続けたら設計を見直す |
| **計測不足** | データが足りない場合は正常と判定しない |
| **旧コミットの結果** | 過去の合格を最新の完了率に流用しない |

## 構成図

```mermaid
graph LR
    subgraph Repo["GitHub リポジトリ（dev）"]
        Spec["仕様・設計判断（ADR）"]
        Code["架空アプリ・テスト・評価コード"]
    end

    subgraph Local["ローカル"]
        LocalRun["Pythonで評価・レポート生成"]
        Build["build/：HTML・判定JSON・証拠JSON"]
        LocalRun --- Build
    end

    subgraph CI["GitHub Actions"]
        CIRun["devのpushで検証・対象SHAを照合"]
        Artifact["spec-watch-evidence：HTML・判定JSON・証拠JSON"]
        CIRun --- Artifact
    end

    Browser["閲覧者：仕様完了率と設計見直しをブラウザで確認"]
    Dot["Dot / Jack：最新仕様の不一致を定期通知"]

    Spec --- LocalRun
    Code --- LocalRun
    Spec --- CIRun
    Code --- CIRun
    Build --- Browser
    Artifact ---|ダウンロードして閲覧| Browser
    Artifact -.- Dot

    classDef pending fill:#f1f5f9,stroke:#64748b,color:#1e293b,stroke-dasharray:5 4;
    class Dot pending;
```

実線は成果物やデータの接続、破線はDotによる定期確認です。

## 判定のしくみ

- **仕様完了率**：現在のコミットと承認済みの仕様版に一致する証拠で合格した必須項目数 ÷ 必須項目数。未実行・不合格は分子に入れず、一致する証拠がなければ最新の完了率は未確認です。工数の消化率ではありません。
- **設計判断**：架空の計測値を使い、1日100件以上の観測がある日で p95 応答時間が300msを3日連続で超えたら、見直し候補にします。
- **自動化の範囲**：`dev` への push で GitHub Actions がテストとレポート生成を行います。Jackによる定期確認と差分通知を試作し、即時実行で通知1件・再確認0件を検証しました。定期確認は有効です。実サービスや本番データは扱いません。

## ディレクトリ構成

```text
.
├── .github/workflows/
│   └── spec-watch.yml          # dev の push で検証し、結果を保存
├── docs/
│   ├── advent-draft.md         # アドベントカレンダーの記事原稿
│   ├── spec-drift.md           # 仕様と実装を照合するルール
│   ├── drift-four-cases.md     # 4ケースの実地試験レポート
│   ├── four-case-evidence/      # 実地試験の画像・判定JSON・差分
│   ├── drift-screenshots/      # 照合の導入時に記録した画像・判定JSON
│   ├── retest-evidence/        # 旧試験の判定JSON・差分
│   └── retest-screenshots/     # 旧試験の画面記録
├── specification.json         # 検証する仕様と期待値
├── demo_app.py                 # 検証対象の架空の検索機能
├── spec_drift.py               # 仕様と観測結果の照合
├── spec_watch.py               # 静的デモの生成
└── test_spec*.py               # 単体テスト
```

記事の図と設定画面の画像は `docs/` 直下にあります。`build/` は実行時に生成される出力先で、Gitには含めていません。

## ローカルで再現する

Python 3.10以上。追加パッケージは不要です。変更のない `dev` のチェックアウトで実行します。

```sh
git clone --single-branch --branch dev https://github.com/masa0702/spec-watch.git
cd spec-watch
python3 -m unittest -v
SPEC_WATCH_BRANCH=dev python3 spec_watch.py
```

生成された `build/index.html` をブラウザで開きます。

[設計書](DESIGN.md) · [GitHub ActionsとDotの設定](docs/dot-actions-setup.md) · [試験レポート](docs/notification-test.md) · [4ケースの実地試験](docs/drift-four-cases.md) · [作業記録](WORKLOG.md)
