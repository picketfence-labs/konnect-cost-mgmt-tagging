# 変更履歴

[English](CHANGELOG.md) | [日本語](CHANGELOG.ja.md) · [概要](README.ja.md)

ポリシーと配布物の変更を記録します。候補版は`0.1.0`で、公開済みReleaseはありません。

## Unreleased

### 追加

- Claude Code/Codexの既知の文脈から、標準Orca Worktreeを含む`ai-cost-project`を導出。
- feature別のrepository・bot・固定Project規則と最長root一致。
- 共通handler/schemaからのDP設置型・Plugin Streaming型の生成、manifest/checksum/MITの同梱。
- 契約・変異・配備前・Gateway・client要求・配布・復旧の検査と、それぞれの確認範囲。

### 変更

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
