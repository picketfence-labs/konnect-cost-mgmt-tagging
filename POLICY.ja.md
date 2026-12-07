# ポリシーの処理と検証

[English](POLICY.md) | [日本語](POLICY.ja.md) · [概要](README.ja.md) · [配備](INSTRUCTION.ja.md)

`cost-mgmt-tagging`は、Claude Code又はCodexの既知の文脈から、欠けている`ai-cost-project`を補います。出力は既存Attributionの入力になります。本書は開発実装`0.1.0`の動作・設定と、テストで確認できる範囲を説明します。

## 要求処理

**globalの`rewrite` Policy**として実行します。優先度は`900`で、記録したAttribution 1.1.0の`700`より先です。Model scopeへ付けるだけでは、同じglobal rewrite動作になりません。GatewayやAttributionの版を変える時には、phaseと優先度の関係を再確認してください。

各要求は次の順序で処理します。

1. Project機能の有効状態を確認し、全て無効ならclient文脈を解析せず戻る。
2. `ai-cost-project`があれば、空値・空白だけ・重複を含めて維持し、Project抽出を省く。既存入力の妥当性はAttributionへ委ねる。
3. 配置規則を検査し、native headerで対象clientを識別する。曖昧なclient信号やheaderの不完全取得では導出しない。
4. 後述のclient別条件でworkspace/cwdを抽出する。
5. 設定規則で解決し、有効な値が得られれば`ai-cost-project`を1回設定する。

機能実行は`pcall`で保護します。解析やPDKの例外で任意のタグ付けを省き、AI要求を意図的に終了しません。ログには限定した機能名・設定警告だけを出し、path・本文・例外原文は出しません。Gatewayやproviderが返すエラーを成功に変える動作ではありません。

### Codexの文脈

`x-codex-turn-metadata`を読みます。有効なworkspace rootが一つなら、その値を使い本文を読みません。

`workspaces`が空又は省略され、要求種別が`turn`又は`compaction`で、空でないnative `session_id`がある場合だけ本文へfallbackします。user message先頭の既知の`<environment_context>`と`<cwd>`を読み、XMLの文字参照を1回だけ戻して、同じresolverへ渡します。

不正metadataと複数workspaceは拒否します。未知の要求種別では本文fallbackを使えませんが、有効なworkspace rootが一つならその値は使えます。Project候補が矛盾する場合は導出しません。任意の会話本文やtool出力から、それらしいディレクトリを探す機能ではありません。

### Claude Codeの文脈

空でない`x-claude-code-session-id`で識別します。messageの既知の環境ブロックと、`system`文字列・text block配列・system role message内のroot `# Environment`節を読みます。

system節の対応は、compact後にnative環境がほかのsystem文と結合される実測条件を扱うものです。既知の導入文と作業ディレクトリのラベルを必要とし、次のroot見出しで範囲を区切り、コードフェンス・blockquote内の例は採りません。情報がない場合と矛盾する場合は欠測で、session IDだけから案件を補いません。

## 導出順序

既存Projectはパス解析より前に優先します。Projectが必要な要求は、次の順序で解決します。

1. 有効な明示規則のうち、rootが最長一致するもの。
2. 明示規則が一致せず`orca_project`が有効なら、標準Orca Worktree配置。
3. どちらでも有効な値が得られなければ導出しない。

一致はディレクトリ境界を含み、`/home/example/repos`は`/home/example/repos-other`と一致しません。一致した明示規則から子名や有効Projectが得られない時は、無関係な規則へfallbackせず欠測になります。

例えば`/home/example/orca/workspaces/sample/project-a/src`は、`src`ではなく`project-a`になります。異なるrepoでもWorktree名が同じなら同じ案件値です。区別が必要な場合は固定規則又は明示Projectを使います。

## 設定

| 項目 | 値 | 既定値 |
|---|---|---|
| `client` | `all`、`claude-code`、`codex` | `all` |
| `features.orca_project` | boolean | `false` |
| `features.repository_project` | boolean | `false` |
| `features.bot_project` | boolean | `false` |
| `project_rules` | 最大128規則 | 空配列 |

**schemaの既定値は全Project機能が無効**です。配布用に生成する既定Policyは、意図して`orca_project`を有効にしています。異なる階層の既定値を区別してください。

```yaml
config:
  client: all
  features:
    orca_project: true
    repository_project: true
    bot_project: true
  project_rules:
    - feature: repository_project
      root: /home/example/repos
      mode: repository
    - feature: repository_project
      root: /home/example/repos/vault
      mode: fixed
      project: main
    - feature: bot_project
      root: /home/example/.orca/bots
      mode: bot
```

rootは架空の例です。[instanceの完全例](examples/layout-policy.json)と[独自設定の配備](INSTRUCTION.ja.md#4-独自のproject規則を配備する)を参照してください。

各規則には`feature`、`root`、`mode`が必要です。`fixed`には`project`も指定します。

| mode | feature | root配下の結果 |
|---|---|---|
| `repository` | `repository_project` | 直下の子名＋`-main`。例：`example-main`。 |
| `bot` | `bot_project` | `orca-bot-`＋直下の子名。例：`orca-bot-helper`。 |
| `fixed` | どちらでも可 | rootと配下に指定Projectを使う。 |

規則は所属featureが有効な時だけ使います。同じrootの重複は、現在featureが無効でも認めません。rootは正規化したPOSIX絶対パスとし、`/`だけ、末尾区切り、重複区切り、dot/dot-dot、制御文字、不正UTF-8は拒否します。`repository`と`bot`に固定`project`を持たせず、modeとfeatureを一致させます。

型と対応fieldはschemaが検査し、項目間の条件は共通`validate_config`を配備前と実行時で使います。配備前検査を先に行ってください。実行時に一つでも不正な規則があれば、その要求のProject導出全体を省き、本文も読みません。不正な設定から有効な規則だけを選んで適用する動作ではありません。

## 制限と信頼境界

| 入力 | 上限・動作 |
|---|---|
| path | 4,096 byte。POSIX絶対パスのみ。 |
| Codex metadata | 64 KiB。 |
| 抽出する環境ブロック | 64 KiB。 |
| parserが扱う要求本文 | 32 MiB。Gateway自身の上限は別途適用。 |
| 導出・固定Project | 256 Unicode文字。切り詰めない。 |
| Project規則 | 最大128件。 |
| native header取得 | 最大100 header。不完全取得では導出しない。 |

入力は要求と運用者の設定です。client端末のファイルシステム・symlink・Git・branchへ照会しません。`-main`は通常checkoutの集計名で、branch名の証明ではありません。path内のURL風escapeは復号せず、Codexで明示したXML fallbackだけを別に扱います。

要求間のProject cacheはありません。一部background等でcwdがなければ、mainにProjectがあっても欠測です。文脈は呼出元が偽装できるため、認証・認可の根拠にはしません。本人帰属にはCostイベントのsubjectを別に確認します。

Project導出はイベント保存の保証ではありません。過去には保存を照合できない要求があり、履歴上の原因は確定していません。0使用量へ置き換えたり、後続の成功から全件保存を主張したりしません。API単価換算額も、購読の実請求や残枠を示すものではありません。

大きな本文の解析には負荷があります。先行の32 MiB・2 workerの標本は少数で、条件を揃えた性能比較ではありません。性能SLOや配布方式の速度優劣は判定していません。

## ランチャーから移したもの

移したのはProject名の抽出と配置別名です。明示Project入力の解除は検証済みの起動場所だけを対象にしました。ランチャー、resolver、mapのファイルは保持しており、送信を止めたことと実装の削除を区別します。

接続URL、provider選択、Gateway認証、TLS、モデル、任意のIssue/Run情報はclient又は起動環境に残ります。nativeのsession/要求種別はAttributionを使います。本repoがランチャーを削除したり、workflow RoleやIssue関係を再構築したりすることはありません。

## テスト内容

合格数を一つの配備保証にまとめず、各試験が確認できる主張で分けます。

| 層 | 確認する内容 | その試験だけでは確認しないこと |
|---|---|---|
| 定義検査 | case ID、要件、入力形式、期待値、ケース文書。 | Policy実動作。 |
| 契約・変異 | handler/schemaと模擬要求PDK。既存値、feature、抽出、配置規則、例外、意図した不具合の検出。 | provider全通信やCP配信。 |
| Gateway | 実Kong 2.3.2のPDK/strict、両方式、本文、SSE、境界、並行、更新/復旧fixture。 | 本番AI Proxy/Analytics全経路。capture adapterを明示。 |
| client要求 | 実Codex/Claudeとlocalhost fixture。通常資格情報・外部通信を隔離。 | 実providerの応答品質、通常の購読登録。 |
| 配布物 | 共通Lua、登録、LICENSE、checksum、source archive、再現、改変/混入/symlink拒否。 | 配布元の署名、全配備環境。 |
| 保存した実地確認 | CP内容、DP同期、一部実clientのProject/利用量イベント、新旧Policy復旧。 | 全イベント、background、将来版、scheduler、複数DP負荷。 |

[ケース一覧](docs/test-cases.ja.md)でIDと目的を確認できます。元定義の`not_run`は入力・期待値の状態で、実行結果へ上書きするログではありません。Codex本文とClaude systemの回帰は別case fileです。実行記録はignoredの`test-results/`又は承認済み証拠保管先へ置き、合成fixtureへ実データを混ぜません。

## テストの実行

repo rootで実行します。定義・配布検査はPython標準ライブラリを使います。契約/runtime試験には[INSTRUCTION](INSTRUCTION.ja.md#開始前に用意するもの)のDocker imageが必要です。

```sh
python3 -I -B tests/validate_cases.py
```

```sh
python3 -I -B scripts/test_release.py
```

```sh
python3 -I -B scripts/test_contract.py
```

```sh
python3 -I -B scripts/test_mutations.py
```

```sh
python3 -I -B scripts/test_preflight.py
```

```sh
python3 -I -B scripts/test_gateway.py
```

既存Attributionの原文を正規に参照できる場合だけ、`test_gateway.py`へ`--attribution-handler HANDLER_FILE --attribution-schema SCHEMA_FILE`を渡せます。省略時はAttribution連携を試験したと報告せず、製品sourceは本repoへ複写しません。

```sh
python3 -I -B scripts/test_extended.py
```

```sh
python3 -I -B scripts/test_clients.py --codex-binary CODEX_BINARY --claude-binary CLAUDE_BINARY
```

client試験にはmacOSの`sandbox-exec`と設置済み実行ファイルが必要です。接続先は固定応答のlocalhostで、実model providerへは送りません。

```sh
python3 -I -B scripts/test_package.py --image PACKAGE_TEST_IMAGE
```

package試験には`unzip`を加えた準備済み2.3.2 imageを使います。[tests/Dockerfile.package-test](tests/Dockerfile.package-test)が試験imageの定義です。scriptは自動取得・公開しません。結果はignoredの`test-results/`へ置き、コマンド、commit、dirty状態、image識別、結果、制限を一緒に記録します。

### CIの範囲

現在のworkflowは、ケース定義、Python構文、配布生成、clean配布検証、配布回帰を確認します。Dockerの契約/Gateway、実client、live Konnect検証は実行しません。CI成功はこの範囲を添えて説明します。

## 検証記録

今回の文書改訂前の開発baselineには、次の結果を保存しています。

- 元63件、Codex本文、Claude system、配置規則を含む167契約と、機能拡張の独立性確認。
- 両方式それぞれ71件の配備前検査と142 Gatewayケース群。fixture/captureの範囲は前述のとおり。
- compact/resumeを含む実client要求の取得・再投入、local Streaming配信と復旧。
- 既知の標準外6配置のProject送信解除と、DP同期後の案件保存照合。
- 配布の整合検査強化と、生成元の親symlink拒否修正の独立レビュー。GitHub承認やRelease公開とは別の確認。

これらは保存した開発結果で、文書を更新するたびに全試験を再実行した意味ではありません。初期83定義は前提の異なる統合ケースを含み、83件すべての受入合格とはしません。異なる層の件数を合算して合格率にしないでください。

子agentの個別イベント照合、文脈のないbackground、稼働負荷/複数DP、将来client版、過去の保存未照合は未確認として残ります。正式Releaseも未公開です。
