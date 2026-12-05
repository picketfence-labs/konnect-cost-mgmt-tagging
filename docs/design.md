# Konnect Cost Management向けの設定可能なリクエストタグ付け

状態: 確認済み方針に基づく開発実装あり。導入手順は[installation.md](installation.md)、実行済みと未確認の区別は[verification.md](verification.md)を参照してください。

## 目的と利用者

AIクライアントのリクエストからCost Management用のタグを自動設定する、再利用可能なポリシーを提供します。Gateway運用者が、対象クライアントと必要なタグ付け機能を選択します。Project導出には、OrcaのWorktree、配置規則で指定した通常repo・main checkout、Botを個別に選択できます。

## 要件

| 要件 | 初期の動作 |
|---|---|
| 対象クライアントの選択 | Claude Code、Codex、対応する全クライアントから設定する。 |
| 既存Projectの優先 | 既にProjectタグがある要求は、その値を維持してProject導出をスキップする。 |
| OrcaのProjectタグ付け | 要求中のパスからOrcaのWorktree名を取り出し、Project値に使う。Worktreeごとの対応表は必須にしない。 |
| repo・main・Bot | 要求のWorkspace/cwdとGateway側の配置規則から導出する。固定別名も設定できる。 |
| 機能の切替 | タグ付け機能ごとに独立したboolean設定を持つ。 |
| クライアントの追加 | 共通のタグ付け処理を維持したまま、アダプターを追加する。 |
| タグの追加 | 名前を持つタグ付け機能として追加し、個別に有効・無効を切り替える。 |
| 配布 | 共通実装の同じリリースから、DP設置型とStreaming型の成果物を公開する。 |
| 実地検証 | Local AI Gateway 2.3.2へStreaming配信・適用し、実地検証と復旧確認まで行う。 |
| ライセンス | MITライセンスを採用する。 |

同じWorktreeの複数セッション・複数モデルの要求は、同じProjectへ集計します。クライアント種別やモデル名をProjectの識別子には使いません。

将来のタグ付け機能は拡張点として扱います。初期リリースへ追加するタグをこの時点で決めたり、未確定の将来機能のためにクライアントへ新しい情報の送信を要求したりしません。

## 設定

以下は実装済みの設定です。生成する既定Policyは従来どおり`orca_project: true`だけを有効にし、新しい2機能は既定falseです。完全な合成例は[layout-policy.json](../examples/layout-policy.json)を参照してください。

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
    - feature: bot_project
      root: /home/example/.orca/bots/bot-2
      mode: fixed
      project: orca-bot-vault
```

| 設定 | 値と動作 |
|---|---|
| `client` | `claude-code`、`codex`、`all`。既定`all`は対応する全クライアント。 |
| `features.orca_project` | 既定false。標準Orca Worktree名を使う。 |
| `features.repository_project` | 既定false。所属するrepo規則と固定別名を使う。 |
| `features.bot_project` | 既定false。所属するBot規則と固定別名を使う。 |
| `project_rules` | 既定は空配列。最大128規則。`feature`、`root`、`mode`、必要時`project`を指定する。 |

`repository`は集合rootの次の1階層を取り`<repo>-main`、`bot`は同じく`orca-bot-<slug>`にします。配下の`src`をProjectにしません。`fixed`はroot以下へ指定したProjectを使い、任意配置のrepoや既存別名も維持できます。`repository`は`repository_project`、`bot`は`bot_project`に所属させます。`fixed`はどちらにも所属できます。所属featureがfalseなら固定規則も無効です。

既存Project→有効な明示規則の最長root一致→有効な標準Worktree導出→欠測の順です。rootはPOSIX絶対パスで、`/`だけ、末尾slash、重複slash、dot/dotdot、制御文字、不正UTF-8を認めません。パス一致はディレクトリ境界を含みます。同じrootの重複はfeatureの現在のON/OFFにかかわらず拒否し、後日の切替でも競合を作りません。集合root自身にはrepo/Bot名がなく欠測です。

`fixed`には空でない256 Unicode文字以内のProjectが必要です。他modeへ`project`を指定しません。長すぎる値は切り詰めません。rootの上限は4,096 byteです。schemaで型と値域を検査し、交差条件はhandlerの`validate_config`を配備前validatorと実行時で共有します。不正設定が実行時へ届いても、Projectを付けず本文未読で返し、入力原文をログへ出しません。

規則はGateway側の配置宣言です。Git rootの実在、branch名、symlinkの実体、Bot表示名を端末へ照会しません。`-main`は通常checkoutの集計名で、branch判定ではありません。同じ場所でbranchを変更しても同じProjectです。cwdなしの補助要求を補うcacheや新しいclientタグは追加しません。

既存Project優先は固定の動作とし、上書きを許可する設定は設けません。初期仕様では`ai-cost-project`が要求に存在する場合、値を変更せず、この機能のWorktree解析・本文解析をスキップします。空値や重複値もこのポリシーで修復・上書きせず、既設Attributionの入力検証に委ねます。ほかのタグ付け機能を将来追加しても、既存Projectだけを理由に無関係な機能まで停止させません。

タグ付け機能を追加する場合は、`features`配下へboolean設定を追加し、既定では無効にします。機能を無効にすると、その機能による抽出と出力を停止します。有効な機能が要求本文を必要としなければ、本文をデコードしません。

未知の機能名を有効扱いにしません。設定の誤りは配備前に検証します。不正な要求入力とは区別し、任意のタグ付け処理を完了できないことだけを理由に、通常なら成立するAIリクエストを失敗させません。

## 処理構成

共通実装の中で、次の三つの責務を分けます。

1. クライアントアダプターが要求中のネイティブメタデータを認識し、有効なタグ付け機能に必要な文脈だけを返す。
2. タグ付け機能が、その文脈と運用者の設定からタグ候補を生成する。各機能は必要な文脈を明示する。
3. 出力アダプターが、Cost Managementの文書化された入力仕様を使って対象タグを反映する。既存の帰属情報と呼び出し元の識別を維持する。

処理の入口で、機能の有効・無効と既存Projectを先に確認します。3つのProject機能は共通のアダプターを1回だけ呼び、本文を重複デコードしません。既存Projectがある場合はProject機能のアダプターを呼ばず、Claudeの大きな本文も読みません。

初期実装は`handler.lua`と`schema.lua`で自己完結させ、両配布方式で同じファイルを使います。責務は関数と入出力仕様で分離し、モジュール管理の仕組みは導入しません。ソースのモジュール分割が有益になった場合だけ、単一ファイルへまとめるビルド工程を追加します。

### クライアントアダプター

| クライアント | 利用候補のネイティブ情報 | 確認版と制約 |
|---|---|---|
| Codex | `x-codex-turn-metadata`内のWorkspaceルート。限定条件では本文のネイティブ`environment_context`内のcwd | 0.174.0の初回、resume、tool後続、compaction、model変更を実測。0.173.0の先行調査も参照。 |
| Claude Code | 要求メッセージのネイティブ環境ブロックに含まれる主作業ディレクトリ | 先行調査の対象はClaude Code 2.1.335。生成された文章であり、安定した型付きのパス項目ではない。 |

Codexは単一のWorkspaceルートがあれば本文を読みません。0.174.0ではresume・tool後続・compaction・model変更で`workspaces`が空になる要求を観測しました。`request_kind`が`turn`又は`compaction`で、空でない`session_id`があり、`workspaces`が空又は欠落する場合だけ本文を読みます。Responsesの`input`内のuser messageから、先頭が`<environment_context>`とcwdで始まる既知の環境ブロックを抽出します。XMLの基本文字参照を1回だけ戻します。引用文中の断片・tool出力は探索しません。本文からも特定できなければ欠測です。

複数Workspace、不正なメタデータ、未知の要求種別を本文で救済しません。複数の本文cwdが異なるProjectを示す場合も欠測にします。本文fallbackも同じresolverを使い、同じrepo/Bot規則やWorktreeの配下cwdへの変化は同じProjectです。環境ブロックは利用者も偽装できるため、認証や課金主体の保証には使いません。

特定クライアントを選択した場合は、他のクライアントを処理しません。`all`の場合はネイティブ情報からアダプターを特定します。User-Agentやモデル名からProjectを推測しません。クライアントやWorktree情報が曖昧な場合は、Projectを生成しません。

ネイティブ入力も未検証のメタデータとして扱います。タグをアクセス許可に使ったり、認証済みの課金主体を置き換えたりしません。任意の会話本文からProject名を探したり、要求本文を診断ログへ複写したりしません。

Claudeでは既存のmessages先頭にある環境ブロックに加え、top-levelの`system`（文字列又はtext block配列）と`system` roleのmessageを処理します。compactでsystemテキストが結合されても、行頭の`# Environment`と定型の導入文、同じroot節の`Primary working directory`から抽出します。次のroot節へ探索を伸ばさず、コードフェンスとblockquote内の例は対象にしません。任意user本文の途中やtool結果は探索しません。

結合済みsystem全体には本文上限32MiBを適用し、抽出するEnvironment節には64KiBの上限を適用します。前置きが64KiBを超えていても、環境節そのものが有効なら処理できます。systemとmessagesで環境候補が矛盾すれば欠測です。認証や課金主体の根拠には使いません。

実Orca 2.1.335で発見したcompact後の欠測を、このsystem対応で修正しました。同じcompact済み会話で旧版の欠測→修正版の導出を比較し、修正版で再度compactした後の保存も確認しました。既存Project優先・ランチャー入力は維持し、構成移行の採否とは分けます。詳細は[実地検証](verification.md#実orcaの追加検証)を参照してください。

### リクエストからOrcaのWorktree名を特定する

Worktree名という専用項目を両クライアントが送る前提にはしません。CodexのWorkspaceルート、またはClaudeのネイティブ環境に含まれるcwdから、認識できるOrcaのパス構造を使ってWorktree名を取り出します。

初期対象として確認した構造は`.../orca/workspaces/<repository>/<worktree>/...`です。例えば、合成パス`/home/example/orca/workspaces/example-repo/project-a/src`は、`src`ではなく`project-a`をProjectにします。単純なパス末尾の採用は、Worktree配下から起動したClaudeを誤集計するため使いません。

Worktree名をProject値にする限り、Worktreeごとの対応表は不要です。旧案の対応表は、ディレクトリ名と異なるProject識別子も維持するためのものでしたが、その別名変換を初期仕様の必須要件にしません。既存の明示Projectは前述の優先規則で維持します。

確認できないパス構造、複数候補の矛盾、不正なパス、Cost Managementの入力制約を満たさない名前ではProjectを生成しません。クライアントのファイルシステムやOrca APIを参照せず、新たなランチャーヘッダーも必須にしません。任意の場所へ移動したWorktreeの境界まで、要求のcwdだけで常に特定できるとはしません。

異なるリポジトリでもWorktree名が同じなら、同じProject値になります。個別のProject名が必要な要求は、既存Projectタグを明示する方法で区別できます。Orcaの別パス配置への対応は実例を確認して扱いを決め、対応表の維持を初期導入の条件にはしません。

### 実行フェーズと帰属情報

両クライアントの抽出とProject出力を、global Policyの同じ`rewrite`へ統一する設計です。Codexだけを早いフェーズにする必須理由はありません。2.3.2のPDKではClaude本文も`rewrite`で読めます。既設Attributionが要求を読む前にProjectを渡し、後段の情報取得による補完だけに依存しない構成にします。

handlerの優先度は`900`で、同じ`rewrite`内のAttribution 1.1の`700`より先に実行します。隔離試験の順序と実地要求の保存タグで確認しています。globalの`rewrite`は認証前に動くため、既存Projectの確認を先に行い、入力サイズ・解析条件を制限します。Modelへ紐付けるだけではglobalの`rewrite`と同じ動作にはならない点も配備時に確認します。

ネイティブのセッション・エージェント情報には既存のAttribution経路を使います。初期機能が出力するのはProject入力だけで、現在の対象は`ai-cost-project`です。セッション、Principal、トークン、費用の収集を再実装しません。

handlerの優先度は、実際の認証・Attribution・情報取得の順序を確認して決めます。部分的な試験で使った優先度を、そのまま本番値にしません。情報が欠落した際に、他の要求やセッションのProjectを再利用してはいけません。要求を跨ぐセッションキャッシュは初期設計の対象外です。

## 共通実装のパッケージ化と配布

標準的なソース配置を使います。

```text
kong/plugins/cost-mgmt-tagging/
  handler.lua
  schema.lua
```

`cost-mgmt-tagging`が実行時のプラグイン名です。リポジトリ名は`picketfence-labs/konnect-cost-mgmt-tagging`です。

各リリースで、次の成果物を提供します。

| 成果物 | 用途 |
|---|---|
| LuaRocksパッケージとソースアーカイブ | 各DPへ設置する。 |
| 共通のschemaとhandler | KonnectへStreaming型Custom Policyを登録する。 |
| DP設置型・Streaming型の設定例 | 選択したtypeを登録し、ポリシーのインスタンスを設定する。 |
| チェックサムと互換情報 | 選択したリリースと実行環境を確認する。 |

DP設置型では、運用者が全DPへ実装を設置し、プラグインを有効にして、schemaをKonnectへ`installed`のCustom Policyとして登録します。Streaming型では両ファイルを登録し、DPのPlugin Streamingを有効にします。

同じDPでは、同じプラグイン名に対して一方の方式を選択します。同名の設置済みプラグインとStreaming版は衝突します。Custom Policyの登録名と配布typeは変更できないため、方式の切替には移行・復旧手順が必要です。

schemaはKonnectの制約に合わせ、Luaの`custom_validator`や`custom_entity_check`コールバックを含めません。独自schemaがあっても、Konnectが全ポリシーインスタンスの設定適合性を検証するわけではありません。反映前に対象DPで検証します。

共通実装はStreamingの実行制約に収めます。この機能のために独自のファイルシステム依存、worker初期化、タイマー、外部通信を導入しません。対応環境では`strict`のsandbox設定を維持します。

公開対象は合成例と自作のポリシーコードです。実環境の個別設定、資格情報、Kong実行用のライセンス、要求の会話記録、ローカル調査で参照したKong製品内部コードは公開しません。このリポジトリのソフトウェアは[MITライセンス](../LICENSE)で提供します。標準条文はLICENSEに原文で置き、説明文は日本語で記載します。

### パッケージ生成とリリース検証

1. 同じcommitからLuaRocksパッケージ、ソースアーカイブ、Streaming用schema／handlerを生成する。
2. リリースタグ、handlerのVERSION、パッケージ版を対応付け、各成果物のSHA-256を記録する。
3. 設置版とStreaming版のschema／handlerが同じ内容であることを検証する。
4. 両方式へ同じ合成要求を送り、機能の切替、既存Projectの優先、抽出、本文不変、SSEを確認する。
5. 配布先に個人設定や秘密値が入らないこと、MITの著作権・許諾表示が含まれることを確認する。

ビルド・検証コマンドは実装とともに追加し、実行結果をリリースへ紐付けます。これらの手順は作業範囲に含みますが、現時点で実行済みとはしません。

### Streaming適用・更新・復旧

Local AI Gateway 2.3.2へのStreaming配信・適用と実地検証を、初期成果の受入条件に含めます。

1. 対象Gateway、既存Policy、scope、版、設定を読み取り、今回の最小差分と復旧元を確定する。
2. 配布するschema／handler／設定を2.3.2で検証し、globalの`rewrite`を維持した試験条件で影響範囲を絞る。
3. Konnectへ登録・配信し、CPの保存値と対象DPへの反映を照合する。APIの成功応答だけで配備完了にはしない。
4. 既存Projectがある要求のスキップ、タグなし要求からの導出、両クライアント、本文・SSE・認証・Costイベントを照合する。
5. 更新時は旧版と旧設定を保持し、失敗時は新Policyの適用解除または旧版・旧設定への復元を行い、DP反映と既存経路の復旧を確認する。
6. 一時的な試験資源を撤去し、常駐試験や自動更新を残さない。登録typeの削除は参照解除後に行う。

DP設置型にも、旧パッケージへ戻して必要なreloadを行う更新・復旧手順を用意します。Streamingとの方式切替は、同名コードを同時ロードしない移行手順として別に検証します。実地検証は合成要求と無課金の上流を先行し、新たな課金推論や資格情報の取得・登録が必要な部分は、具体的な対象と条件を整理して扱います。

## 対象環境と検証の根拠

初期対象はKong AI Gateway 2.3.2です。AI Custom Policyの文書には機能の最小版として2.2が記載されていますが、すべての2.2版で試験済みという意味ではありません。互換情報はAI Gateway 2.xとKong Gateway 3.xを分けて管理します。

先行する隔離試験では、2.3.2の`strict`設定、模擬SSE、情報取得用アダプターを使い、Claude本文の抽出を確認しました。AI Proxy全体の処理、Konnectからの配布、リリース済み設置パッケージ、本番のCost Managementイベントは検証していません。これらの結果は設計の材料であり、このリポジトリのリリース受入証拠ではありません。

追加の隔離試験では、同じClaude本文処理を`access`から`rewrite`へ移し、小本文・情報欠落・32MiB本文・模擬SSEの各比較、計8ケースが合格しました。本文の一致とProjectの到着を確認しました。両クライアントを統一する設計の材料ですが、公開Policy全体や本番AI経路の検証を代替するものではありません。

## 受入検証の計画

実装前の具体的な入力・期待値は[テストケース一覧](test-cases.md)と[ケース定義](../tests/README.md)へ記載しています。以下は要件ごとの要約です。ケースを準備した状態と、Policy動作を実行して合格した状態を区別します。

| 要件 | 検証方法と期待結果 |
|---|---|
| 対象クライアントの選択 | 単独指定では他方を処理せず、`all`では両方の対応形式を処理する。 |
| 機能の無効化 | Orcaタグ付けが無効なら、Projectを書き換えず、この機能のための本文デコードもしない。 |
| Worktree単位の集計 | 同じWorktreeの複数セッション・複数モデルが、そのWorktree名のProjectへ紐付く。 |
| Worktree境界 | 配下のcwdでもWorktree名を選び、未知の配置・矛盾・不正入力では誤ったProjectを生成しない。 |
| 既存Project | 明示されたProjectを常に維持し、Worktree解析と本文解析を呼ばないことを確認する。 |
| 共通フェーズ | 両クライアントのProject出力が同じglobal `rewrite`でAttributionより先に到着する。 |
| ネイティブの帰属情報 | セッション、エージェント、認証済み主体、通常の費用収集を維持する。 |
| 要求の完全性 | 設定済みの最大要求サイズを含め、本文内容、本文の扱い、SSE動作を維持する。 |
| DP設置型の配布 | リリースパッケージを設置し、共通の機能試験を通す。 |
| Streaming型の配布 | 固定版をKonnectへ登録・配布し、同じ機能試験を通す。 |
| パッケージとリリース | 同じ版から両方式の成果物を生成し、内容一致・版・チェックサム・ライセンスを検証する。 |
| 復旧 | 配布方式や設定を混在させず、旧handlerと旧設定へ戻し、Local AI Gatewayの経路を確認する。 |

最初は合成要求とローカルの模擬上流を使い、その後にLocal AI Gatewayへの適用・実地検証を行います。稼働環境での具体的な差分・試験条件・終了／復旧を準備してから実行します。この範囲に、新しい有料推論や任意の資格情報取得・登録を自動で含めません。

## 実装・受入で継続する確認

- 現行以外のOrcaのパス配置をどこまで初期対応に含めるか、要求の実例で確認する。
- 両クライアントのglobal `rewrite`と既設Attributionの順序を、実AI経路で検証する。
- パッケージ生成・両方式の検証・Local AI Gateway適用の具体差分と復旧元を整える。
- 未実装の試験・導入コマンドを実行可能として記載しない。

設定名称とmain/repo/Bot規則、既存Project優先、AI Gateway 2.3.2、Local AI GatewayでのStreaming実地検証、パッケージ生成・リリース検証・更新／復旧、MITライセンスは、確認済みの方針として扱います。

## 次の成果物

schema、アダプター、初期タグ付け機能、パッケージビルド、配備用補助ツールを実装しています。実行コードの変更は作業用ブランチとプルリクエストで提出し、保守担当者がレビュー・mergeします。残る受入検証は検証記録に従って進めます。

ドキュメントの本文・見出し・説明は日本語で記載します。設定キー、コマンド、ファイル名、固有名詞は原表記を維持します。

## 参考資料

- [AI Custom Policyの仕様](https://developer.konghq.com/ai-gateway/entities/ai-custom-policy/)
- [AI Policyの適用範囲と優先度](https://developer.konghq.com/ai-gateway/entities/ai-policy/)
- [AI GatewayのLua sandbox](https://developer.konghq.com/ai-gateway/sandboxing/)
- [独自プラグインの設置と配布](https://developer.konghq.com/custom-plugins/installation-and-distribution/)
