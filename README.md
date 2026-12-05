# konnect-cost-mgmt-tagging

AIクライアントのリクエストからKonnect Cost Management用のタグを自動設定する、設定可能なKong AI Gatewayポリシーです。

## 現在の状態

`0.1.0`の開発実装があります。GitHub Releaseは未公開です。[設計](docs/design.md)、[導入・生成・復旧手順](docs/installation.md)、[検証記録](docs/verification.md)を参照してください。

[実装前に準備したテストケース](docs/test-cases.md)と[合成入力・実行方法](tests/README.md)を用意しています。元の契約63件とCodex補完15件・Claude system18件・配置規則71件の計167契約、両配布形式の実Kong試験、実clientの要求構築、Local AI Gatewayへの配信・保存イベント・二版復旧を確認済みです。83件全体の合格を意味せず、未確認範囲も検証記録へ記載しています。

Claudeのcompact後にsystem欄へ統合されたnative環境を認識する修正を追加しました。[実Orcaの新旧比較と確認範囲](docs/verification.md#実orcaの追加検証)を参照してください。既存Project優先は維持し、ランチャー設定の移行は別に判断します。

## 初期スコープ

- 対象をClaude Code、Codex、対応する全クライアントから選択する。
- Orca Worktree、配置規則で指定したmain・通常repo・BotのProject導出を個別に選択できる。
- タグ付け機能ごとに有効・無効を設定する。
- ポリシーを別実装に分岐せず、対象クライアントやタグ付け機能を追加できる。
- 共通のLua実装で、DPへの設置とPlugin Streamingによる配布に対応する。

初期機能では、要求中のパスからOrcaのWorktree名を取り出してProject値に使います。Worktreeごとの対応表は必須にしません。既存Projectタグがある場合はその値を優先し、Project導出をスキップします。公開する設定例には架空のパスとProject名を使います。

main・通常repo・Botは[設定例](examples/layout-policy.json)のパス規則と固定別名で導出します。新しい`repository_project`／`bot_project`は既定falseです。機械固有の設定をGateway側へ置き、既存Projectを優先します。branchや任意Git rootを発見する機能ではなく、cwdのない補助要求は欠測です。

## 配布方式の案

| 方式 | コードの配布 |
|---|---|
| DP設置型（`installed`） | 各DPへプラグインパッケージを設置し、schemaをKonnectへ登録する。 |
| Streaming型（`streaming`） | schemaとhandlerをKonnectへ登録し、KonnectからDPへhandlerを配布する。 |

両方式で、同じ版のhandler、schema、設定仕様を使います。GitHub Releaseを公開するだけでは、利用者のKonnect組織へポリシーが自動導入・更新されることはありません。

## 設計への参加

変更は作業用ブランチとプルリクエストを使って提出してください。設定名と既定値は設計に記載しています。追加機能やnative要求形式への対応は、期待値を明示したケースとともにレビューします。

ドキュメントの本文・見出し・説明は日本語で記載します。設定キー、コマンド、ファイル名、固有名詞は原表記を維持します。

## ライセンス

本ソフトウェアは[MITライセンス](LICENSE)で提供します。著作権表示と許諾表示の保持などの条件は、LICENSEの標準条文を参照してください。標準条文は原文で置き、説明文は日本語で記載します。
