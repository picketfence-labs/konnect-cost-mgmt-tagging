# 検証記録

開発版0.1.0の確認範囲を記録します。元の83件の定義は初期状態のまま保持し、実測結果は非公開の`test-results/`へ保存します。設定・要求の契約試験、隔離Gateway、実clientの要求構築、Local AI Gatewayの保存イベントを区別します。

## 公開配布の検証強化

2026-12-05の品質点検で、両登録JSONのschemaを同じ別内容へ変え、checksum一覧を空にした配布物を従来の検証が受理することを確認しました。検証を修正し、成果物・manifest・checksumの完全な一覧、登録schemaと同梱source、両方式のPolicy・LICENSE・版の一致を検査します。生成先の余分なファイルとsymlinkは拒否し、ソース収録はGit追跡済みの対象だけに限定しました。

`scripts/test_release.py`の17試験で、正常配布、改変・欠落・重複・混入の拒否、ignored/untracked入力の除外、同一状態からの再現性を確認しました。独立レビューで見つかった生成元の親ディレクトリsymlinkも、先行するhandler/schema読取とnestedな収録パスの両方で拒否するよう修正し、実symlink回帰を追加しています。契約167件＋EXT-01、両方式各71件の配備前検査、隔離2.3.2でのsrc.rock直接導入も再確認しています。handler/schemaは変更しておらず、以下の実Gateway・実client・稼働配信の先行証拠とsource hashが同じです。この点検では稼働配備・新しい推論・Cost保存試験を行っていません。

CIへ17試験と`--require-clean`を追加しました。CIの成功は独立したコードレビューや利用者の採用判断を代替しません。checksumの整合検査だけで配布元の真正性を保証するものでもありません。

## main・通常repo・Bot拡張の検証

`repository_project`／`bot_project`とfeature別`project_rules`を追加しました。新しい2機能は既定false、生成する既定Policyは従来のWorktree機能のみです。既存Project優先、共通rewrite、要求間cacheなしを維持します。

| 検証 | 結果 | 条件 |
|---|---|---|
| 実装前の追加65ケース | 要求44件が旧schemaで拒否されることを確認 | 不正設定21件は旧版でも拒否。旧96件は合格。`layout-before.json` |
| 最終契約 | 167件＋EXT-01合格 | 元96件＋追加71件。schemaとhandler、要求PDKは模擬。`contract.json` |
| 配備前入口 | Streaming/installed各71件合格 | 実際のvalidatorに接続。不正21件は拒否、実行時も本文未読・無変更。`preflight.json` |
| 実Kong/PDK/strict | 両方式各142ケース群合格 | 追加50要求、旧92群、32MiB・本文byte列・SSEを含む。capture adapter使用。`layout-gateway.json` |
| 実client要求の再投入 | 15/15要求でProject一致 | 先行調査のCodex0.174.0/Claude2.1.335、main/repo/Botのlocalhost固定応答要求を製品handlerへ再投入。`layout-native.json` |

追加71件は要求50件と不正設定21件です。初期65件を実装前に定義し、null規則・feature省略・128規則・256 Unicode文字・本文cwd一致/競合の6件を追加しました。元の期待値は変更していません。ルールのcross-field条件をschema callbackにせず、handlerの純粋な検査関数と配備前入口で共有します。CPへのapplyもこの検査を書込前に実行します。

実client要求の再投入は実HOME/資格情報・外向き通信を隔離した模擬API試験です。その後、この拡張を別名Streaming typeでCP/DPへ配信し、既存6配置のランチャーProject送信解除、実Orcaのmain・通常repo・Botの保存、旧版と元ランチャーへの復旧を確認しました。旧type/instanceは復旧用に保持しています。[schema移行・復旧手順](schema-migration.md)を参照してください。schemaそのものを参照中typeへ上書きせず、別名へ段階移行しています。

## 別名schemaの稼働移行

| 確認 | 結果と範囲 |
|---|---|
| 別名配信の隔離移行 | 2.3.2/strict、旧のみ・両有効・新のみ・復旧・再適用の70要求。本文・Project一致 |
| CP/DP配信 | 共通handlerとnameだけ変更したschemaを新aliasへ登録。旧type/instanceを保持してCP内容・DP同期を確認 |
| 実Orca | 主Vault/通常repoのClaude/Codex、既存Botの専用Codex Chat。新しい版だけのDP同期後、5sessionすべてでProject保存を照合 |
| 入口Projectなし | Codex3processの実argv、専用Claudeのnative再開時local構築2回のbooleanで確認。秘密値・header原文は保存なし |
| 旧経路の実復旧 | 旧有効→元ランチャー復旧→新無効の各保存・DP同期。新規固定返答Chatで明示Project引数とCost保存も復旧 |
| 最終再適用 | 新有効→ランチャー候補→旧無効。CP/DP同期と同じ5sessionの保存を確認。旧type/instanceは無効の復旧先として保持 |

今回のランチャー解除は、既存6配置だけです。その他の自動導出配置へ無条件に広げず、既存起動中sessionを停止していません。native再開は専用検証Chatだけで行いました。Botは手動の専用Chatで、定期scheduler全体の試験ではありません。受領メッセージ数をそのまま推論要求数やCost件数へ換算しません。今回、切替過渡期に完了したCodex1turnはnative session照会と10秒間のtag非限定照会でも保存未照合です。原因は未確定で、DP同期後の5sessionと最終再適用後の5sessionの全件照合とは分けて残します。検証専用processは終了を確認しましたが、GUIのウィンドウ取得エラーにより検証タブの閉鎖は未確認です。


## 実行結果

| 検証 | 結果と証拠 | 確認した範囲 |
|---|---|---|
| 元の設定・要求契約 | 63件合格、`contract.json` | 2.3.2の実スキーマと製品handler。要求PDKは模擬。元の期待Project、config、case IDは変更なし。 |
| Codex本文補完の回帰 | 追加15件合格、同ファイル | 通常／compactionのcwd、既存Project優先、本文未読、曖昧入力・引用・tool出力の除外。 |
| 将来featureの独立性 | EXT-01合格 | harness内だけでdoubleを注入。製品タグは追加していない。 |
| 不具合の検出 | 3変異を検出、`mutations.json` | 既存Project優先、nested Worktree、機能無効を故意に壊して検出。 |
| 基本Gateway回帰（system対応版） | 両形式各92ケース群合格、`system-gateway.json` | 実Kong 2.3.2／PDK／strict。元のケースと追加33回帰を現行handlerで実行。先行Attribution連携の旧hash証拠とは区別。 |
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

## 実Orcaの追加検証

最初の実地試験ではClaudeのcompact後にProjectが欠測しました。cwdの未送信と判断せずnative記録を追加確認したところ、環境情報はsystem由来で、compact後に大きなsystemテキストの途中へ統合されていました。旧parserはmessages先頭だけを対象としていました。

system文字列・text block配列とsystem roleのmessageに対し、rootのEnvironment節を認識する修正を追加しました。節の定型導入文・cwdラベル・次のroot節までという境界を確認し、コードフェンス・blockquote・任意user本文・tool結果を探索しません。64KiB上限は抽出した環境節へ適用します。

| 検証 | 結果 | 条件と証拠 |
|---|---|---|
| 修正前の追加18回帰 | 7件の失敗を確認 | system配置の見落としと候補矛盾を検出してから修正。`system-before.json`。 |
| 元63＋Codex15＋Claude system18契約 | 96件合格、EXT-01合格 | 元の期待値は保持。`contract.json`に各定義hashも記録。 |
| 両配布方式の実Kong回帰 | 各92ケース群合格 | 2.3.2/PDK/strict、追加systemケース、本文byte列・32MiB・SSEを含む。`system-gateway.json`。 |
| 保存済みnative system構造の再投入 | 2件ともProject一致 | 約53KiB／57KiBのsystem記録だけをメモリ上でnetwork noneのhandlerへ再投入。原文は保存・外部送信しない。 |
| 同一compact済み実Orca会話の新旧比較 | 旧版はProjectなし、修正版は正しいProjectを保存 | 対象sessionだけ元Projectを一時除去。本文・認証・経路・ランチャーは不変。 |
| 修正版で再度native compact | compact後mainでもProjectを保存 | 2回のnative compact境界、同じsessionとConsumer、保存イベントで照合。 |
| 検証終了後 | 一時Pre-Function撤去、元global2件・DP同期・修正版有効 | 既存Project入力は維持し、専用Chatの試験を終了。 |

実地は既存購読経路のClaude Code 2.1.335を使用しました。修正前に見つかったcompact後の不合格は、system認識追加後の同一会話と再compactで解消しています。任意の会話本文からcwdを拾う変更、セッションキャッシュ、clientへの追加送信設定は導入していません。

### 先行試験の範囲

初回の実Orca試験ではCodexの観測103保存すべてでProjectを導出しました。Claudeの通常継続・Read往復・model変更main・compact要求を確認し、compact後とresume後のProject欠測を発見しました。専用processの同native sessionでのresume操作自体は成功しています。native Agentの実行・子logも確認しましたが、子の個別Costイベント・親子タグは未同定で、連携合格とはしていません。

先行Claude27保存のうち21件の欠測には、原因を調べる固定返答の反復を含みます。一般的な欠測率として使わず、旧版の履歴として保持します。今回のsystem認識追加で解消したcompact後の条件と区別してください。

元のCodex未到着1件は、タグを絞らない時刻窓の全件照合でも不在です。当時proxy access logは無効で単件の送信履歴がなく、履歴上の原因は未確定です。送信関数の通信なしfault injectionで確認した保存保証の限界を、元1件の原因証明と読み替えません。

## 残る確認と公開状態

compact後Project欠測は修正・実地確認済みです。続く別名schemaの移行では、上記の既存6配置のランチャー設定移行も確認しました。native子agentの個別Cost照合、すべての将来client版、稼働DPの負荷・複数DP・Konnect上の方式切替全体は別の未確認範囲です。

正式Releaseは未公開、PRは未mergeです。元83定義のすべての前提・環境が受入完了したとは報告しません。性能SLOの保証も追加しません。

生の要求本文、個人path、資格情報、実環境ID、製品内部コードは公開repoへ追加しません。通常利用の既存Project優先を維持し、最終観測では配置規則対応の別名Streaming版が有効、旧版は無効の復旧先として保持しています。この記録は新しいlive readbackを意味しません。
