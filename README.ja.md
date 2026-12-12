# Konnect Cost Management tagging

[English](README.md) | [日本語](README.ja.md)

`cost-mgmt-tagging`は、**clientの作業情報からCost Managementの`project`タグを設定する**Kong AI Gateway向けカスタムポリシーです。同じ作業単位の要求に一貫したProjectを付け、会話・モデル・対応clientを跨いだAI利用量と費用を集計します。

## 背景

Cost Managementは、モデルの利用量、費用、帰属情報を記録します。会話IDでは一つの会話、モデル名ではそのモデルの利用をまとめられます。Projectは、その両方を跨ぐ作業単位を表します。例えば、同じ案件に取り組むClaude CodeとCodexの複数会話を、一つのProjectへ集約できます。

対応するclientの要求には、workspaceや作業ディレクトリの情報が含まれます。本ポリシーはその情報をGatewayでProject名へ変換します。標準Orca Worktreeの`.../orca/workspaces/sample/atlas/src`なら、Projectは`atlas`です。同じWorktreeで別の会話やモデルを使っても、同じ名前で集計できます。

Projectの命名規則はGatewayへまとめます。Orca標準配置、設定したrepository root、固定別名から、作業に合う集計方法を選べます。呼出元がProjectを明示している場合は、その値を優先します。

## Goals

- 対応するClaude CodeとCodexの要求情報から、一貫したProjectを設定する。
- 会話・モデルを跨ぐ利用量を、意図した作業単位へ集約する。
- Projectの命名規則をGatewayで管理し、呼出元の明示値を維持する。
- 標準Orca Worktree、設定したrepository/Bot root、固定Project別名に対応する。
- 対象clientとProject導出規則を選択できるようにする。
- Plugin StreamingとDP設置型で、同じProject resolverを動かす。

## 範囲と役割分担

本ポリシーの出力は`ai-cost-project`で、Gatewayの捕捉処理がイベントの`project`タグへ記録します。トラッキング構成では、次の処理と組み合わせます。

| 構成要素 | 担当する処理 |
|---|---|
| 本カスタムポリシー | 対応する作業情報を読み、Project名を解決して、必要な要求へ`ai-cost-project`を設定する。 |
| native Attribution | 対応するclientのsession・agent・要求情報を帰属項目へ変換する。 |
| Gatewayの認証・利用量捕捉 | 認証主体を識別し、モデル・token利用量・費用を記録する。 |
| clientの標準設定・認証adapter | Gatewayへ接続し、必要な資格情報とTLS設定を管理する。 |

Project判定をGatewayへ置くことで、参照client構成はランチャー独自のProject検索を使わず、nativeの要求情報を利用できます。[client移行記録](POLICY.ja.md#参照環境のクライアント移行2026-12-08)に、その導入結果を示します。client簡素化はProject機能による運用上の効果であり、本リポジトリの中心目的はProjectの設定です。

## No-Goals

- clientのログイン、資格情報、モデル選択、ランチャーを管理する。
- 帰属処理全体を構築したり、Cost Managementの全タグを追加したりする。
- clientのファイルシステム、Git状態、Issue trackerを探索する。
- Projectタグを本人認証・認可に使ったり、全利用イベントの配送を保証したりする。

## 対応範囲とclient拡張

本プロジェクトは個人利用から派生し、**Kong AI Gateway 2.3.2**とOrca上のClaude Code・Codexで検証した参照実装です。候補版は`0.1.0`です。OrcaのWorktreeやBot配置に特化した規則を含み、個人利用の要件に応じてOrca固有の機能を追加する場合もあります。

repository rootや固定別名を設定すれば、Orca以外の対応するClaude Code/Codex要求にも使えます。parserが要求形式を認識し、規則に必要な作業情報が要求へ含まれることが前提です。異なるGateway版やclient版では、この条件を検証してください。

別clientへ対応するときは、作業情報を読むparserとclient選択の設定を追加し、そのclientの会話継続と保存Projectを確認します。新しいparserでも既存のパスresolverを再利用できます。SCM補完と論理agent名は別の機能選択で、[client情報の評価](POLICY.ja.md#scm情報とagent名)に扱いを説明しています。

[検証記録](POLICY.ja.md#検証記録)では、parser/Gateway試験、実clientの一部観測、残る確認を分けています。作業情報の不足によるProject欠測と、イベント配送の確認は別の条件として扱います。

## 文書の読み方

| 文書 | 目的 |
|---|---|
| [INSTRUCTION](INSTRUCTION.ja.md) | Plugin Streamingで宣言的に配備する。DP設置型が必要な場合はカスタムイメージを使い、確認・更新・復旧する。 |
| [POLICY](POLICY.ja.md) | 処理、設定、制限、テスト内容を理解する。 |
| [CHANGELOG](CHANGELOG.ja.md) | ポリシーと配布物の変更を確認する。 |

英語版を主文書とし、各文書から対応する日本語版へ移動できます。コマンド、既定値、制限の意味は両言語で揃えます。

## ディレクトリ構成

4つの主文書と対応する`.ja.md`版はリポジトリrootに置きます。実装、配備用の入力、テスト用の資材は次のように分けています。

| パス | 内容 |
|---|---|
| [`kong/plugins/cost-mgmt-tagging/`](kong/plugins/cost-mgmt-tagging/) | 共通の`handler.lua`と`schema.lua`。 |
| [`deploy/`](deploy/) | `kongctl`で使うPlugin Streaming型・DP設置型の宣言例。 |
| [`docker/Dockerfile`](docker/Dockerfile) | ポリシーのLua moduleを設置するカスタムDPイメージ。 |
| [`examples/`](examples/) | パス解決の合成設定例。 |
| [`tests/`](tests/) | ケース定義、fixture、試験補助。 |
| [`scripts/`](scripts/) | 生成・検証ツール。宣言的な配備手順には専用scriptを必要としない。 |
| [`docs/`](docs/) | 詳細ケース一覧、旧文書pathからの案内。 |
| `dist/` | 生成する配布物。Git管理外。 |
| `test-results/` | ローカルの試験証拠。Git管理外。 |

## 備考

設定例は架空のパスを使います。資格情報、実要求の記録、個人pathは公開リポジトリへ含めません。文脈は呼出元が変更できるため、タグは分析用の情報として使い、本人認証の根拠にはしません。情報の足りない要求は欠測になります。

本プロジェクトは[MITライセンス](LICENSE)で配布します。実行に使うKong AI Gatewayや各ツールには、それぞれの利用権限とライセンス条件があります。
