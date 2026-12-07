# Konnect Cost Management tagging

[English](README.md) | [日本語](README.ja.md)

`cost-mgmt-tagging`は、Claude CodeとCodexの要求からCost Managementの`project`タグを導く、Kong AI Gateway向けのカスタムポリシーです。作業場所を集計単位にすることで、ランチャーが要求ごとに案件名を渡さなくても、複数の会話・モデルを同じProjectへまとめられます。

## 現在の状態

本リポジトリは、**Kong AI Gateway 2.3.2**を対象とする開発実装です。候補版は`0.1.0`で、GitHub Releaseとリリースタグは未公開です。実装は`feat/request-tagging`ブランチにあり、[PR #2](https://github.com/picketfence-labs/konnect-cost-mgmt-tagging/pull/2)でレビューしています。既定ブランチへの統合はまだ行っていません。開発版の取得と配備は[INSTRUCTION](INSTRUCTION.ja.md)を参照してください。

ローカル環境ではPlugin Streamingで適用し、実クライアントによるProject付与、設定配信、旧版への復旧を確認しています。[検証記録](POLICY.ja.md#検証記録)では、これらの観測と隔離試験、残る未確認を分けています。タグ付与の成功だけで、全Costイベントの保存を確認したことにはなりません。

## 背景

エージェントクライアントは、session情報に加え、対応する要求ではworkspaceや作業ディレクトリの情報を送ります。ランチャーでこれらを案件名へ変換する方法もありますが、同じ処理をクライアントごとに持つと設定と保守が増えます。

本ポリシーは、その変換をGatewayで行います。出力headerを処理する既存のAttributionとCost Management連携が必要で、本ポリシー自体はCostイベントを保存しません。既知のクライアント情報を読み、運用者が設定したパス規則を適用し、既存Attributionが要求を処理する前に`ai-cost-project`を用意します。既存のProject指定を優先し、情報が足りない要求には別の要求の案件名を引き継ぎません。

## Goals

- Claude CodeとCodexの要求を、Orca Worktree、通常checkout、Botの場所で集計する。
- 案件の命名規則をGatewayへまとめ、呼出元の明示Projectを維持する。
- 対象クライアントとProject導出機能を個別に選択できるようにする。
- データプレーン（DP）設置型とPlugin Streaming型で共通のLua実装を使う。
- 各確認が何を証明するかを明らかにした、導入・検証・更新・復旧手順を提供する。

## Non-goals

クライアントのログイン、Gatewayや上流の資格情報、モデル選択、ランチャーは管理しません。利用者の端末へ接続して、ファイルシステム、Git repository、branch、Issueを発見する機能もありません。

任意の会話本文からの推測、sessionとProjectの状態保持、イベント配送の完全性保証も対象外です。Projectタグは呼出元が変更できる集計情報で、本人認証や認可の根拠には使いません。nativeのsession・agent帰属は既存Attributionが担当します。

## 文書の読み方

| 文書 | 分かること |
|---|---|
| [INSTRUCTION](INSTRUCTION.ja.md) | 配布物の生成、方式の選択、配備、確認、旧設定への復旧。 |
| [POLICY](POLICY.ja.md) | 要求処理、設定、制限、テスト方針と結果。 |
| [CHANGELOG](CHANGELOG.ja.md) | リリースへ向けて準備している変更。 |

主文書は英語版です。各文書の先頭から対応する日本語版へ移動できます。コマンド、設定キー、既定値、制限の意味は両言語で揃えます。

## ディレクトリ構成

```text
README.md / README.ja.md            概要・背景・スコープ
INSTRUCTION.md / INSTRUCTION.ja.md  配備・運用
POLICY.md / POLICY.ja.md            処理・設定・テスト
CHANGELOG.md / CHANGELOG.ja.md      変更履歴
kong/plugins/cost-mgmt-tagging/    共通handler.luaとschema.lua
examples/                        合成の設定例
scripts/                         生成・検証・配備・試験ツール
tests/                           ケース定義・fixture・試験補助
docs/                            ケース一覧・旧文書からの案内
dist/                            生成する配布物。Git管理外
test-results/                    ローカルの実測証拠。Git管理外
```

## 備考

Orcaの標準パス配置は、対応する入力の一つです。実行時にOrcaへ接続する必要はありません。通常repoやBotの規則で、ほかのPOSIX配置も扱えます。異なるrepoでWorktree名が同じ場合は、区別する規則や明示Projectがなければ同じ案件値になります。

設定例は架空のパスを使います。資格情報、実要求の本文、個人path、製品内部コードは公開repoへ含めません。タグをエージェント活動全体の集計に使う前に、[制限と信頼境界](POLICY.ja.md#制限と信頼境界)を確認してください。

本プロジェクトは[MITライセンス](LICENSE)で配布します。実行・試験に使うKong AI Gateway等には、それぞれのライセンス条件があります。
