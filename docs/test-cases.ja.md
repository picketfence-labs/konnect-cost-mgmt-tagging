# テストケース一覧

[English](test-cases.md) | [日本語](test-cases.ja.md) · [処理と検証](../POLICY.ja.md)

本書は入力と期待値の詳細一覧です。現在の実行済み範囲と未達は[POLICY](../POLICY.ja.md#検証記録)を参照してください。

本書は実行結果のログではありません。定義の初期状態は`not_run`のまま保持し、実行結果は`test-results/`又は承認済み証拠保管先へ別に保存します。以下の全件が合格したという意味ではありません。

正確なheader、本文、設定、期待する回数は[tests/cases.json](../tests/cases.json)と[配置規則の定義](../tests/layout-project-cases.json)を参照してください。連続要求の期待値は、同じfixture内の要求順序を示します。[Codex本文](../tests/codex-body-cases.json)と[Claude system](../tests/claude-system-cases.json)の回帰定義は、この一覧を補う別ファイルです。

## 共通の合格条件

- 既存の`ai-cost-project`があれば、空値・重複も含めて維持し、Project機能の本文読取とWorktree解析を呼ばない。
- 機能無効時と、ヘッダーだけで処理できるCodexでは、Project機能のために本文を読まない。
- 追加出力は`ai-cost-project`だけ。元の本文byte列、他ヘッダー、認証・native帰属、SSEを維持する。
- 不正な要求で欠測になっても、Policy自身が応答を終了したり追加の500を作ったりしない。Gatewayや上流が本来返す400/401/413等を成功へ変更する意味ではない。
- Worktree名の推測・短縮・他sessionからの補完はしない。未知配置と矛盾は欠測とし、診断で本文やpath原文を漏らさない。
- 無効設定の拒否と不正要求の欠測は区別する。不正設定の試験は配備前又は隔離環境で行う。

## 要件と追跡

| 要件ID | 検証する内容 |
|---|---|
| `R-CLIENT` | 対象クライアントを単独又はallで選択する |
| `R-SWITCH` | 機能をbooleanで切り替え、無効な機能は処理しない |
| `R-EXISTING` | 既存Projectを優先し、Project解析・本文読取をスキップする |
| `R-NATIVE` | Claude/Codexのネイティブ情報だけからpathを取り出す |
| `R-WORKTREE` | OrcaのWorktree境界から名前を導出し、対応表を必須にしない |
| `R-ISOLATION` | 複数セッション・モデルを正しく集計し、要求間で値を引き継がない |
| `R-FAILOPEN` | 解析不能・PDK例外でも任意タグ付けのために要求を失敗させない |
| `R-PHASE` | 両clientをglobal rewriteでAttributionより前に処理する |
| `R-INTEGRITY` | 本文・SSE・認証・ネイティブ帰属情報を維持する |
| `R-DISTRIBUTION` | 共通実装をDP設置型とStreaming型で配布・検証する |
| `R-LIVE` | Local AI Gateway 2.3.2へのStreaming適用とCostイベントを確認する |
| `R-RECOVERY` | 更新・方式切替・復旧・一時資源の撤去を検証する |
| `R-RELEASE` | パッケージ・版・checksum・MIT・公開内容を検証する |
| `R-EXTENSION` | 追加client/featureの拡張が既存の選択と独立性を壊さない |

## 設定・要求の契約ケース

入力の完全なheaders/body/configはJSONに収録しています。下表の連続した期待値は同じharness内の要求順です。

| ID | 入力・条件 | 期待結果 |
|---|---|---|
| `SEL-01` | Claude単独指定でClaudeを処理 | Project=project-a |
| `SEL-02` | Claude単独指定でCodexをスキップ | Projectを追加しない・本文未読 |
| `SEL-03` | Codex単独指定でCodexを処理 | Project=project-a・本文未読 |
| `SEL-04` | Codex単独指定でClaudeをスキップ | Projectを追加しない・本文未読 |
| `SEL-05` | allでClaudeを処理 | Project=project-a |
| `SEL-06` | allでCodexを処理 | Project=project-a・本文未読 |
| `SEL-07` | 未知clientの任意cwdをネイティブ情報と誤認しない | Projectを追加しない |
| `SEL-08` | 両clientの矛盾するnative情報を持つ要求は欠測 | Projectを追加しない |
| `SW-01` | Orca機能無効でClaudeを解析しない | Projectを追加しない・本文未読 |
| `SW-02` | Orca機能無効でCodexを解析しない | Projectを追加しない・本文未読 |
| `SW-03` | 機能設定省略は既定の無効として扱う | Projectを追加しない・本文未読 |
| `SW-04` | client省略時は既定のallで処理 | Project=project-a・本文未読 |
| `CFG-01` | 未知clientを配備前に拒否 | 配備前に拒否し、要求は送信しない |
| `CFG-02` | booleanの代わりの文字列を拒否 | 配備前に拒否し、要求は送信しない |
| `CFG-03` | 未知featureを暗黙に有効化しない | 配備前に拒否し、要求は送信しない |
| `CFG-04` | 上書き用の廃止設定を拒否 | 配備前に拒否し、要求は送信しない |
| `CFG-05` | 個別対応表の旧設定を拒否 | 配備前に拒否し、要求は送信しない |
| `EX-01` | Claudeで明示Projectを優先 | 既存値をそのまま維持・本文未読 |
| `EX-02` | Codexで明示Projectを優先 | 既存値をそのまま維持・本文未読 |
| `EX-03` | 空の既存Projectも変更しない | 既存値をそのまま維持・本文未読 |
| `EX-04` | Projectヘッダー名の大文字小文字を区別しない | 既存値をそのまま維持・本文未読 |
| `EX-05` | 重複した既存Projectを修復・上書きしない | 既存値をそのまま維持・本文未読 |
| `EX-06` | 空白だけの既存Projectも変更しない | 既存値をそのまま維持・本文未読 |
| `EX-07` | 既存Projectがあれば不正JSON本文でも解析しない | 既存値をそのまま維持・本文未読 |
| `EX-08` | 既存Projectがあれば壊れたCodexメタデータも解析しない | 既存値をそのまま維持・本文未読 |
| `CDX-01` | Codexの単一Workspaceから配下を除いてWorktreeを選ぶ | Project=project-a・本文未読 |
| `CDX-02` | 異なる複数Workspaceは欠測 | Projectを追加しない・本文未読 |
| `CDX-03` | workspaces欠落の補助要求は欠測 | Projectを追加しない・本文未読 |
| `CDX-04` | 空workspacesは欠測 | Projectを追加しない・本文未読 |
| `CDX-05` | 不正JSONヘッダーは欠測 | Projectを追加しない・本文未読 |
| `CDX-06` | nullメタデータは欠測 | Projectを追加しない・本文未読 |
| `CDX-07` | Workspace値の型違いは欠測 | Projectを追加しない・本文未読 |
| `CDX-08` | 重複メタデータヘッダーは欠測 | Projectを追加しない・本文未読 |
| `CLA-01` | 文字列contentから抽出 | Project=project-a |
| `CLA-02` | 配下cwdでもWorktree名を選ぶ | Project=project-a |
| `CLA-03` | 後続メッセージへ移動した環境を抽出 | Project=project-a |
| `CLA-04` | 同じ環境の重複は同じProject | Project=project-a |
| `CLA-05` | 矛盾する環境候補は欠測 | Projectを追加しない |
| `CLA-06` | 引用文中の環境例を採らない | Projectを追加しない |
| `CLA-07` | 会話履歴ファイルのパスから推測しない | Projectを追加しない |
| `CLA-08` | tool_result内の環境文字列を採らない | Projectを追加しない |
| `CLA-09` | 不正JSON本文でタグ付けだけを失敗扱いにする | Projectを追加しない |
| `CLA-10` | cwd行がない環境は欠測 | Projectを追加しない |
| `CLA-11` | native sessionだけの補助要求は欠測 | Projectを追加しない |
| `PATH-01` | Orca外のパスは欠測 | Projectを追加しない・本文未読 |
| `PATH-02` | orcaに似たディレクトリ名を誤認しない | Projectを追加しない・本文未読 |
| `PATH-03` | 相対パスは欠測 | Projectを追加しない・本文未読 |
| `PATH-04` | Worktree名がないパスは欠測 | Projectを追加しない・本文未読 |
| `PATH-05` | 親参照を含むパスは欠測 | Projectを追加しない・本文未読 |
| `PATH-06` | ドット区間を含むパスは欠測 | Projectを追加しない・本文未読 |
| `PATH-07` | 重複区切りは欠測 | Projectを追加しない・本文未読 |
| `PATH-08` | 制御文字を含むパスは欠測 | Projectを追加しない・本文未読 |
| `PATH-09` | 複数のOrca境界候補は推測しない | Projectを追加しない・本文未読 |
| `PATH-10` | 日本語を含む有効なWorktree名を維持 | Project=案件-a・本文未読 |
| `PATH-11` | 別repoでも同じWorktree名は同じProject | Project=project-a・本文未読 |
| `PATH-12` | パス中の見た目がエンコードされた文字を勝手に復号しない | Project=project%2Fa・本文未読 |
| `PATH-13` | 過大なWorktree名を短縮して別Projectにしない | Projectを追加しない・本文未読 |
| `SEQ-01` | 同じWorktreeの別session・別modelは同じProject | Project=project-a・本文未読 → Project=project-a・本文未読 → Project=project-a |
| `SEQ-02` | 同じsessionの後続要求に環境がなくても前値を再利用しない | Project=project-a → Projectを追加しない → Project=project-b |
| `SEQ-03` | 異なるWorktreeの要求を交互に処理しても混同しない | Project=project-a・本文未読 → Project=project-b・本文未読 → Project=project-a・本文未読 |
| `ERR-01` | 本文PDKの例外で追加の応答エラーを返さない | Projectを追加しない |
| `ERR-02` | ヘッダーPDKの例外で追加の応答エラーを返さない | Projectを追加しない・本文未読 |
| `ERR-03` | Project出力PDKの変更前例外で要求を失敗させない | Projectを追加しない・本文未読 |

## 配布・Gateway・実地検証のケース

JSONに前提環境、操作、期待結果、証拠、終了処理を収録しています。稼働環境へ適用する前に具体的な差分・対象・復旧元を確認します。Local AI Gatewayでの当PolicyのStreaming適用は合意範囲ですが、新しい課金推論や任意の資格情報取得・登録はここから自動許可しません。

| ID | ケース | 環境 | 保存する証拠 |
|---|---|---|---|
| `GW-01` | 両配布形式を2.3.2のstrictでロード | 隔離AI Gateway 2.3.2 | image digest、handler/schema hash、有効設定の非秘密値、ケース別結果 |
| `GW-02` | 両clientのglobal rewriteとAttributionの順序 | 隔離AI Gateway 2.3.2の本物AI経路 | phase順序の記録、request ID、最終タグ、配布したコードhash |
| `GW-03` | 既存Projectとネイティブ帰属・認証を維持 | 隔離DP、後にLocal AI Gateway | 基準応答と比較応答、サニタイズしたタグ差分、EX群の本文未読カウンター結果 |
| `GW-04` | 大きな本文とGateway上限境界 | 隔離AI Gateway 2.3.2 | Bの設定値、生成bodyのbyte長/hash、応答、契約試験結果 |
| `GW-05` | SSEとツール往復の内容・順序を維持 | 隔離DPの模擬SSE上流 | 合成SSE列、受信列のhash/順序、初回chunk時刻 |
| `GW-06` | 継続・compact・resume・model変更の実要求 | ローカル模擬上流と対象版の実client | client版、要求種別とrequest ID、入力形状の要約、結果と欠測理由 |
| `GW-07` | 複数sessionとWorktreeの同時要求 | 隔離DP、後にLocal AI Gateway | 合成request IDと期待値の一覧、実際のタグ |
| `GW-08` | 診断ログとCostタグに原文を漏らさない | 隔離AI Gateway 2.3.2 | サニタイズした追加ログ、タグのキーと合成値 |
| `GW-09` | 本文解析負荷を実測して報告 | 隔離AI Gateway 2.3.2 | 各標本、worker/buffer条件、CPU/時間/RSSの取得可否 |
| `PKG-01` | 同一releaseから両配布物を生成 | ローカル又はCI | 成果物一覧、SHA-256、VERSION/rockspec/tag、scan結果 |
| `PKG-02` | 生成パッケージを各DPへ設置して試験 | 隔離DP | package hash、ロード版、ケース結果 |
| `STR-01` | CP登録からDP到着までのStreaming配布 | 隔離CP/DP、後にLocal AI Gateway | 登録IDとscope、hashと同期状態、request IDと結果 |
| `STR-02` | 不正成果物・不正設定を配備前に検出 | 隔離環境のみ | 期待した拒否箇所、検証結果、稼働未送信の記録 |
| `LIVE-01` | Local AI Gateway適用前の基準と復旧元 | Local AI Gateway 2.3.2 | 非秘密の基準情報、準備した差分、復旧元の参照 |
| `LIVE-02` | Local AI Gatewayで両clientとCostイベントを照合 | Local AI Gateway 2.3.2 | 配布hash/同期状態、request ID、イベントID/時刻/タグ、未確認理由 |
| `UPD-01` | Streaming更新と旧版復旧 | 隔離環境、後にLocal AI Gateway | 更新前後/復旧後のhashと応答、同期状態 |
| `UPD-02` | 設置型の旧パッケージ復旧 | 隔離DP | package hash、ロード版、基準要求 |
| `MODE-01` | 同名の設置型とStreamingを併用しない方式切替 | 隔離環境のみ | 移行/復旧の実操作と結果 |
| `CLEAN-01` | 試験後の参照解除と一時資源の撤去 | Local AI Gatewayと試験環境 | 所有資源一覧、撤去readback、基準経路の結果 |
| `EXT-01` | 追加featureとProject機能の独立性 | 実装後の単体harness内のみ | ON/OFF組合せと呼出回数 |

## 実行段階と結果の扱い

1. 実装前: ケース定義、要件への対応、合成入力、期待値をレビューする。`tests/validate_cases.py`は定義の整合性だけを検査する。
2. 実装後: 契約harnessを接続し、本文読取・Project書込・例外を観測する。設定・要求ケースを実行し、故意の変更で既存Projectや境界の不具合を検出できることも確認する。
3. 隔離DP: 同一成果物で本物のrewrite/Attribution/AI経路と両配布方式を検証する。capture adapterだけで完了にしない。
4. Local AI Gateway: 配信、DP反映、要求、保存Costイベント、更新・復旧、撤去をrequest IDと成果物hashで照合する。

本文未読は単に速かったことから推定せず、契約harnessで読取APIと抽出処理の呼出回数を観測します。大きな入力は上限Bから生成し、巨大なJSONや実会話をrepoへ保存しません。性能値は条件と標本を報告し、未合意のSLOを合格条件として作りません。

[結果テンプレート](../tests/results.template.json)へ、case ID、対象commit、配布物hash、実環境版、実測結果、証拠、未完了の次操作を記録します。結果は`pass`、`fail`、`blocked`、`not_run`を区別します。実行できない環境や未到着イベントは成功扱いにしません。

## 初期範囲と残る確認

入力はすべて自作の合成例です。Claudeの既知の環境説明とCodexのWorkspace構造だけを模し、実会話、資格情報、個人path、製品内部コードを含めません。両clientの先行確認版は設計の対象版に従います。

現行以外のOrca配置、補助要求のnative情報、実AI経路の最終priority等は、実装・実地検証で証拠を補います。同名Worktreeが別repoでも同じProject値になる動作は、現行設計どおりに試験します。その他の識別が必要な要求は、既存Projectタグで区別します。

将来featureの独立性は試験用doubleで確認する計画であり、新しい製品タグを初期スコープへ追加するものではありません。

## 実要求で追加したCodex回帰ケース

元の63契約と20統合定義は保持します。Codex 0.174.0の実要求で空のWorkspaceを観測したため、[追加15ケース](../tests/codex-body-cases.json)を別に用意しました。元の欠測ケースは補助要求やnative sessionなしの入力であり、その期待値を変更していません。

FB-01〜03は通常・nested・compactionの本文cwd、FB-04〜05は既存Projectと有効ヘッダーによる本文未読、FB-06〜09は曖昧／不正なメタデータ・prewarm・session欠落の非救済、FB-10〜13は引用・矛盾・tool出力・別clientの除外、FB-14はXML基本文字参照、FB-15は同Worktree内のcwd変化を検証します。

## Claudeのsystem環境に対する追加回帰

[claude-system-cases.json](../tests/claude-system-cases.json)の18件は、実Claude Code 2.1.335でnative環境がsystem由来の統合テキストへ移る条件から作成した合成ケースです。実要求・個人path・client内部コードは含めません。既存63契約とCodex15回帰の期待値は保持します。

SYS-01〜03はsystem文字列・text block・大きなpreamble後の環境節、SYS-04〜08は次節への漏出・コード引用・blockquote・user引用・tool_resultの除外、SYS-09〜10は矛盾、SYS-11〜13は既存Project／feature／client選択による解析スキップ、SYS-14〜18は型・CRLF・環境節上限・system role・後続節の分離を検証します。修正前の見落としを検出してから実装へ接続します。

## main・通常repo・Bot向け追加ケース

実装前に`tests/layout-project-cases.json`へ追加しました。既存の期待値は維持します。配備前の交差条件はhandlerと共通の設定検査で判定します。

| ID | 確認内容 |
|---|---|
| `LAY-01` | codex: 通常repo配下 |
| `LAY-02` | codex: main別名 |
| `LAY-03` | codex: Bot規則 |
| `LAY-04` | codex: Bot別名 |
| `LAY-05` | codex: 標準Worktree |
| `LAY-06` | codex: root境界外 |
| `LAY-07` | codex: repo集合root |
| `LAY-08` | codex: Bot集合root |
| `LAY-09` | codex: 未知配置 |
| `LAY-10` | codex: dotdot |
| `LAY-11` | codex: Unicode |
| `LAY-12` | codex: repository_project無効の固定規則 |
| `LAY-13` | codex: bot_project無効の固定規則 |
| `LAY-14` | codex: 既存Project優先 ['caller-project'] |
| `LAY-15` | codex: 既存Project優先 [''] |
| `LAY-16` | codex: 既存Project優先 ['a', 'b'] |
| `LAY-17` | codex: 対象外client |
| `LAY-18` | codex: 全feature既定無効 |
| `LAY-19` | codex: Orca無効でもrepo導出 |
| `LAY-20` | codex: sessionを跨いだmainとBot |
| `LAY-21` | claude: 通常repo配下 |
| `LAY-22` | claude: main別名 |
| `LAY-23` | claude: Bot規則 |
| `LAY-24` | claude: Bot別名 |
| `LAY-25` | claude: 標準Worktree |
| `LAY-26` | claude: root境界外 |
| `LAY-27` | claude: repo集合root |
| `LAY-28` | claude: Bot集合root |
| `LAY-29` | claude: 未知配置 |
| `LAY-30` | claude: dotdot |
| `LAY-31` | claude: Unicode |
| `LAY-32` | claude: repository_project無効の固定規則 |
| `LAY-33` | claude: bot_project無効の固定規則 |
| `LAY-34` | claude: 既存Project優先 ['caller-project'] |
| `LAY-35` | claude: 既存Project優先 [''] |
| `LAY-36` | claude: 既存Project優先 ['a', 'b'] |
| `LAY-37` | claude: 対象外client |
| `LAY-38` | claude: 全feature既定無効 |
| `LAY-39` | claude: Orca無効でもrepo導出 |
| `LAY-40` | claude: sessionを跨いだmainとBot |
| `LAY-41` | Codex本文fallback main |
| `LAY-42` | Codex本文fallback orca-bot-vault |
| `LAY-43` | 最長root優先 |
| `LAY-44` | 明示規則を標準導出より優先 |
| `LAY-45` | 設定拒否: 相対root |
| `LAY-46` | 設定拒否: rootが単独の/ |
| `LAY-47` | 設定拒否: root末尾の/ |
| `LAY-48` | 設定拒否: dot節を含むroot |
| `LAY-49` | 設定拒否: dotdot節を含むroot |
| `LAY-50` | 設定拒否: 重複する/ |
| `LAY-51` | 設定拒否: 未知のmode |
| `LAY-52` | 設定拒否: 未知のfeature |
| `LAY-53` | 設定拒否: modeとfeatureの不一致 |
| `LAY-54` | 設定拒否: 固定Projectなし |
| `LAY-55` | 設定拒否: 不要Project |
| `LAY-56` | 設定拒否: 空Project |
| `LAY-57` | 設定拒否: 長すぎるProject |
| `LAY-58` | 設定拒否: 制御文字Project |
| `LAY-59` | 設定拒否: 制御文字を含むroot |
| `LAY-60` | 設定拒否: root長超過 |
| `LAY-61` | 設定拒否: 同root競合 |
| `LAY-62` | 設定拒否: 同root重複 |
| `LAY-63` | 設定拒否: 規則129件 |
| `LAY-64` | 設定拒否: booleanを文字列で指定 |
| `LAY-65` | 設定拒否: 未知の規則field |
| `LAY-66` | 明示null規則は空規則として旧Worktreeを維持 |
| `LAY-67` | repoだけ有効・他feature省略 |
| `LAY-68` | 規則数の上限128を受理 |
| `LAY-69` | 固定ProjectのUnicode256文字を受理 |
| `LAY-70` | 本文fallbackの複数cwd 同Project |
| `LAY-71` | 本文fallbackの複数cwd 競合 |
