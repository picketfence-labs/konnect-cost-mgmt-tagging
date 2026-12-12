# 変更履歴

[English](CHANGELOG.md) | [日本語](CHANGELOG.ja.md) · [概要](README.ja.md)

ポリシーと配布物の変更を記録します。候補版は`0.1.0`で、公開済みReleaseはありません。

## Unreleased

### 追加

- Luaを直接参照するPlugin Streaming型・DP設置型の宣言manifest、カスタムDP用Dockerfile、限定したbuild contextを追加。
- Claude Code/Codexの既知の文脈から、標準Orca Worktreeを含む`ai-cost-project`を導出。
- feature別のrepository・bot・固定Project規則と最長root一致。
- 共通handler/schemaからのDP設置型・Plugin Streaming型の生成、manifest/checksum/MITの同梱。
- 契約・変異・配備前・Gateway・client要求・配布・復旧の検査と、それぞれの確認範囲。

### 変更

- Projectを導出・設定し、利用量と費用を作業単位へ集約する目的を中心に文書を再構成。native Attribution、client移行、任意の拡張は役割分担と補足として整理。
- 参照環境のCodex移行完了を記録。独自Costタグ生成を除去し、固定値を標準設定へ移して、認証選択と公開CA設定だけを残した。4推論の保存照合と未試験範囲を、Policy自体の試験と分けて説明。
- 最小構成でランチャー独自のCostタグを不要とし、native帰属を維持、OAuth経路の動的adapterは認証だけへ絞る目標を明記。
- Project集計の選択肢をOrca/repository/Bot/固定別名の設定例で説明し、タグの担当・任意項目を省く理由・機能別の試験範囲を追加。
- 特定のランチャー構成を前提にせず、Cost Managementのタグ設定ニーズとOrcaでの検証範囲を説明。
- mainのsourceと標準kongctl plan/applyを使い、Plugin Streamingを中心とする配備手順へ変更。
- 人向け文書を、英語正本のREADME・INSTRUCTION・POLICY・CHANGELOGと、対応する日本語版へ刷新。
- source配布物へ日英の主文書を含め、旧文書pathからの案内を維持。
- schema既定値、生成するOrca専用既定Policy、個別レビューするinstance payloadの違いを説明。

### 修正

- Codexのworkspace欠落要求を、条件を絞ったnative環境fallbackで処理。
- compact後のsystemへ結合されたClaude Codeの環境節を認識。
- manifest/checksum/登録/source archiveの欠落・改変に対する配布検証を強化。
- 生成先の想定外ファイルとsymlink、生成元の親directory symlinkを拒否し、directory配下のsource収録からuntrackedな補助入力を除外。

### 互換性と既知の制限

- 検証対象はKong AI Gateway 2.3.2。他のGateway版と将来client版は追加検証が必要。
- 既存Projectを優先し、文脈不足・曖昧入力は欠測。要求間Project cacheは使わない。
- 過去のCost未照合は未解決。Policy試験の成功はイベント配送保証ではない。

保存した結果と限界は[検証記録](POLICY.ja.md#検証記録)を参照してください。実際にtagと成果物を公開した時に、Releaseの項目と日付を追加します。
