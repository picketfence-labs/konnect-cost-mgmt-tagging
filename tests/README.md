# テストケースと合成入力

実装前に準備したケース定義と、開発実装へ接続したharnessです。ケース定義の初期状態と、実測結果を区別して管理します。

- [日本語のケース一覧](../docs/test-cases.md): 要件、入力条件、期待結果、実地検証で保存する証拠。
- [cases.json](cases.json): 63件の設定・要求契約と20件の統合・配布・実地検証。定義の初期状態は`not_run`で保持し、実測結果は`test-results/`へ保存する。
- [codex-body-cases.json](codex-body-cases.json): 実Codex 0.174.0で見つかったWorkspace欠落に対する追加15契約。元の63件の期待値は変えず、別の回帰ケースとして実行する。
- [claude-system-cases.json](claude-system-cases.json): system欄へ統合されたnative環境に対する追加18契約。コード引用・user本文・tool結果を採らないことと、矛盾・上限・既存値優先を確認する。
- [fixtures](fixtures/): 自作のClaude Code／Codex合成要求。実資格情報や会話は含まない。
- [results.template.json](results.template.json): 実装後に結果・証拠・未完了を記録する雛形。

## ケース定義だけを検査する

リポジトリのルートで、Python 3.10以降を使って実行します。追加パッケージやネットワークは不要です。

```sh
python3 -I -B tests/validate_cases.py
```

このコマンドは、ID、要件への対応、入力参照、期待値の形式、文書との整合を確認します。Policyをロードせず、タグ付け・配布・実地検証の合否は判定しません。

## Policyを実行して検証する

Dockerと事前取得済みの2.3.2 imageを使う実行方法は[導入・検証手順](../docs/installation.md)を参照してください。

```sh
python3 -I -B scripts/test_contract.py
```

```sh
python3 -I -B scripts/test_gateway.py
```

契約試験は実スキーマと模擬PDK、Gateway試験は実Kong・PDK・strictを使います。後者に本物AI Proxyの全経路やCP配信を含めたと誤認しないでください。原文を参照できる既存Attributionを指定した場合だけ、その連携を確認済みと報告します。

追加の境界・配布・実client検証は、`scripts/test_extended.py`、`scripts/test_package.py`、`scripts/test_clients.py`を使います。前提、コマンド、非公開captureの扱いは[導入・検証手順](../docs/installation.md)を参照してください。

## 要求データと期待値を読む

`headers`は`[名前, 値]`の配列で、大小文字や重複を試験できる形です。`body`は送信時にUTF-8へ変換する文字列で、不正JSONの試験も含みます。要求は直接収録するか、`fixture`でファイルを参照します。連続要求は配列順に同じharnessで処理し、要求を跨ぐ値の漏れを確認します。

`project_action`の意味は次のとおりです。

| 値 | 期待結果 |
|---|---|
| `set` | `project_value`を一度だけ出力する。 |
| `preserve` | 重複・空値を含め、`project_values`の既存値を変更しない。書込・本文読取・Worktree解析はしない。 |
| `none` | Projectを新たに追加しない。 |

`body_read: forbidden`は、Project機能が本文を読むAPIを呼ばないことを示します。`allowed`は読取を許すだけで、特定の読取回数や内部APIを強制しません。`faults`はharnessが本文読取・ヘッダー読取・出力の境界へ入れる例外で、特定の内部関数名を実装へ要求しません。カウンターの接続方法は実装時に用意し、試験のための公開設定や診断ヘッダーは追加しません。

`project_write_calls`は変更を完了した回数です。書込前の例外では0となり、試行回数は別の`project_write_attempts`に記録します。Worktree解析の観測はharnessのdebug hookで行い、製品の公開APIは増やしません。将来featureのdoubleもharness内だけで注入します。

既定値や未知設定の拒否など、設計案の細部も期待値として明記しています。レビューで仕様を変える場合は、実装に合わせて期待値を自動生成せず、要件・ケースの両方をレビューします。

大きな本文は実設定の上限から生成する手順を統合ケースに記載し、巨大な固定ファイルを保存しません。試験専用の将来featureは独立性確認用のdoubleで、製品タグの追加要件ではありません。

SSEは論理イベントの順序・内容と逐次到着を比較し、TCPの分割位置まで同一になることは要求しません。実測結果はテンプレートから`test-results/`へ保存し、認証情報などを含む実測原本を公開repoへ追加しません。

## main・通常repo・Botの回帰

`layout-project-cases.json`に追加71ケース（要求50・不正設定21）を定義しています。初期65ケースを実装前に追加し、旧版で要求44件の拒否を確認しました。残る6件は上限・省略値・本文cwd競合の追加境界です。元の96件を変更せず、共通の契約/Gateway runnerへ追加します。

`python3 -I -B scripts/test_preflight.py`は両方式の配備前入口へ全71設定を通し、不正21件は実行時にも本文未読・無変更で欠測になることを確認します。`validate_cases.py`は元83定義とlayout追加の定義整合を検査し、実動作は実行しません。
