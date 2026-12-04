# 検証記録

開発版0.1.0の確認範囲を記録します。元の83件の定義は初期状態のまま保持し、実測結果は非公開の`test-results/`へ保存します。設定・要求の契約試験、隔離Gateway、実clientの要求構築、Local AI Gatewayの保存イベントを区別します。

## 実行結果

| 検証 | 結果と証拠 | 確認した範囲 |
|---|---|---|
| 元の設定・要求契約 | 63件合格、`contract.json` | 2.3.2の実スキーマと製品handler。要求PDKは模擬。元の期待Project、config、case IDは変更なし。 |
| Codex本文補完の回帰 | 追加15件合格、同ファイル | 通常／compactionのcwd、既存Project優先、本文未読、曖昧入力・引用・tool出力の除外。 |
| 将来featureの独立性 | EXT-01合格 | harness内だけでdoubleを注入。製品タグは追加していない。 |
| 不具合の検出 | 3変異を検出、`mutations.json` | 既存Project優先、nested Worktree、機能無効を故意に壊して検出。 |
| 基本Gateway試験 | 両形式各59ケース群合格、`gateway.json` | 実Kong 2.3.2／PDK／strict。現在のhandlerで再実行。先行のAttribution連携は別の旧hashの証拠として保持。 |
| 追加Gateway試験 | 両形式各8ケース群合格、`extended.json` | 上限境界、SSE、並行要求、ログ、性能標本、不正配備、更新復旧、方式切替。capture adapterを使用。 |
| 実Codexの要求構築 | 0.174.0の7要求合格、`clients.json` | 初回、resume、tool往復、compaction要求と後続、model変更。生成要求を製品handlerへ再投入。 |
| 実Claude Codeの要求構築 | 2.1.335の9要求合格、同ファイル | 初回・継続、tool往復、model変更、compact・後続、resume。compact境界も観測。 |
| パッケージ | `.src.rock`直接導入・ソース一致・ロード合格、`package.json` | 2.3.2にunzipだけを追加した隔離image。ソースアーカイブからのLuaRocks設置とGateway動作も別試験で確認。 |
| 配備前検査 | name／schema／type／global／config／handlerの検査合格 | `scripts/validate_policy.py`をnetwork noneで実行。 |
| Local AI Gateway配信 | CP保存内容・有効状態・新config versionへのDP同期が一致 | 共通handlerをStreaming配信。既設Attribution、認証、既存Modelを変更しない。 |
| 両clientの保存イベント | 先行8要求と8保存のProject・記録費用0が一致 | 本物AI経路、Docker内部の模擬上流。外部Providerへの推論なし。 |
| Codex追加診断 | 4要求と4保存が一致、`codex-event-diagnostic.json` | 元のsession形式、UUID、analytics設定、native SSEを比較。Projectとnative sessionをrequest IDで照合。 |
| 稼働環境の二版復旧 | 3要求と3保存が一致、`live-fallback-update.json` | 本文補完版→旧版→補完版。hash・config version・DP同期・Projectの有無が期待どおり。 |
| 最終状態・撤去 | `final-status.json` | 現行hash一致・Policy有効・DP同期。試験用Model、Provider、ログPolicy、模擬上流コンテナは撤去済み。 |

元のCodex合成入力の`session_id`ヘッダーは、既存Attributionが受ける`session-id`又はメタデータ内`session_id`と異なっていました。独立した既存仕様を確認して表記を補正しました。Projectの期待値は変更しておらず、元入力のsession欠測も保存しています。

## Codexの欠測と補完

実0.174.0では初回と一部tool後続にWorkspaceルートがある一方、resume・compaction・model変更等で空の`workspaces`を観測しました。ヘッダーだけの旧実装では、これらの要求からProjectを導出できません。

通常又はcompaction要求でnative sessionがあり、Workspaceが空又は欠落する場合だけ、本文の既知の`environment_context`内のcwdを補完元にします。有効な単一Workspace、既存Project、機能無効時は本文を読みません。曖昧・不正なメタデータは救済せず、要求を跨ぐキャッシュも使いません。[設計](design.md)と[追加回帰ケース](../tests/codex-body-cases.json)を参照してください。

## 元の未照合イベント

前回のCodex補足2要求のうち、Project導出側1件は時刻・固有environment・request IDで再照会しても保存を確認できませんでした。上流への200応答・本文一致・Project出力は当時の証拠で確認できますが、保存欠落の理由は未確定です。

その後の診断4要求と更新復旧3要求は全件到着しました。元の未到着を再試験の成功で置き換えず、`live-codex-identity.json`に未照合1件を残します。4件の比較結果から、sessionの文字列形式やoneshot応答だけを原因とは断定できません。Policyによる保存欠落やCost基盤の障害という因果関係も未証明です。

## 境界・SSE・並行・更新の条件

- GW-04: B=32MiB。B−1とBを実送信し本文MD5を比較。B＋1はContent-Lengthだけで413となることを基準／有効／無効／既存Projectで比較し、送信本文0 byteと記録。巨大なchunked要求全体の試験ではない。
- GW-05: 合成tool_use／tool_result、後続SSE、切断後の要求、上流503を基準と比較。論理イベント列・順序・逐次到着を維持。TCP分割位置の一致は要求しない。
- GW-07: 隔離DPで32並行要求のProject、欠測、既存Projectを比較。補足試験では異なるsessionとmodelを明示し、両形式で実際に2 workerの処理を観測した。証拠は`concurrent.json`。稼働DPに並行負荷を与える試験は未実施。
- GW-08: 合成の本文・path sentinelがerror logへ出ないことを確認。PDK例外原文の非出力は契約ERR群でも確認。
- STR-02: 不正config、handler Lua、schemaを隔離DPが400で拒否し、元の正常要求を維持。Konnectへ不正物を送って試す検証は行わない。
- UPD-01／02: 隔離環境の効果が異なる候補版と旧版を、hash・応答・実再起動で比較。Local環境では本文補完の有無が異なる二版を配信・復旧・再適用。
- MODE-01: 隔離DPを停止し、同名コードを片方だけロードする設定で両方式を往復。同名衝突の拒否も確認。稼働Konnect typeの切替やname/typeの不変制約のAPI再試験は行わない。

## 性能の観測値

2.3.2、strict、2 worker設定、本文32MiB、基準／有効／無効／既存Project各3標本を両形式で採りました。観測点はpriority 1000のfixtureから750のfixtureまでで、製品Policy以外の固定処理も含みます。

| 指標 | Streaming | DP設置型 |
|---|---|---|
| 有効時の観測区間CPU時間 | 約121〜163ms | 約84〜105ms |
| 有効時の観測区間経過時間 | 約161〜251ms | 約92〜109ms |
| workerのHWM | 約636MiB | 約635〜664MiB |

HWMはworker全体の累積最大常駐量で、Policy単体の追加メモリではありません。総応答時間は有効時約234〜3440ms、既存Project時にも約693〜7635msと大きく揺れ、冷温・実行順・worker割当を揃えた比較ではありません。両形式の速度優劣や性能SLOの合否は判定しません。TTFTは合成SSEの初回data到着を観測した値で、実モデルのTTFTとは異なります。全標本は`extended.json`に保存します。

## 残る確認と公開状態

実client試験は資格情報を隔離したlocalhost模擬上流での要求構築です。実Orca購読初期化、native subagent、実プロバイダー推論、すべての将来client版・任意Orca配置、複数DPへの並行配信を保証しません。稼働DPの並行負荷とKonnect上の方式切替全体も未確認です。

正式Releaseは未公開、PRは未mergeです。83件すべての前提・環境を満たす受入完了とは報告しません。確認済みの手順と残る範囲をレビューして公開版を決めます。生の要求本文、個人path、資格情報、実環境のresource IDは公開repoへ追加しません。ランチャーは変更しておらず、Policyは有効な開発版として残しています。
