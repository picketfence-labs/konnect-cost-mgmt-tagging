# Projectの解決処理と検証

[English](POLICY.md) | [日本語](POLICY.ja.md) · [概要](README.ja.md) · [配備](INSTRUCTION.ja.md)

`cost-mgmt-tagging`は、対応する作業情報に基づいて、AI利用へ一貫したProjectを設定します。Claude Code又はCodexの要求からworkspace/作業ディレクトリを読み、設定した命名規則を適用して`ai-cost-project`へ出力します。Gatewayの捕捉処理が、その値を利用イベントの`project`タグへ記録します。本書は開発実装`0.1.0`の処理と、その確認範囲を説明します。

## 作業情報からProjectを設定する

まず、利用量と費用を合計したい作業単位を決めます。複数の会話・モデル・作業場所を、同じProjectへまとめられます。規則はclientの作業情報を、その共通名へ変換します。

| 段階 | 入力又は結果 |
|---|---|
| 作業情報を読む | Codexのworkspace/cwd、又はClaude Codeの既知の環境節。 |
| Projectを解決する | 有効なroot規則、又は標準Orca Worktreeの配置からProject名を得る。 |
| 値を設定する | 解決した値を`ai-cost-project`へ入れ、Gatewayのタグ捕捉処理へ渡す。 |
| 結果を使う | Cost Managementで`project`別に集計し、session・client・model・利用量を内訳として見る。 |

例えば`.../orca/workspaces/sample/atlas/`配下で動くClaude CodeとCodexの複数会話は、`atlas`へ集約します。別の配置にも固定別名で同じProjectを割り当てられます。既存の明示Projectは優先します。規則の選び方は[Projectの集計単位](#projectの集計単位を選ぶ)を参照してください。

## 要求処理

**globalの`rewrite` Policy**として実行します。優先度は`900`で、記録したAttribution 1.1.0の`700`より先です。Model scopeへ付けるだけでは、同じglobal rewrite動作になりません。GatewayやAttributionの版を変える時には、phaseと優先度の関係を再確認してください。

各要求は次の順序で処理します。

1. Project機能の有効状態を確認し、全て無効ならclient文脈を解析せず戻る。
2. `ai-cost-project`があれば、空値・空白だけ・重複を含めて維持し、Project抽出を省く。既存入力の妥当性はGatewayの帰属処理へ委ねる。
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

## Projectの集計単位を選ぶ

ここでのProjectは、利用イベントをまとめる`project`タグの値です。Git repository、Orca Worktree、会話、Issueのどれかに固定する必要はありません。何を同じ費用集計に含めたいかを決め、その要求に同じ値を付ける方法を選びます。本ポリシーが外部のProject台帳を探索・同期することはありません。

`orca_project`、`repository_project`、`bot_project`は、**この一つの値を解決する実装済みのスイッチ**です。3つのタグや3種類のCost Management Projectを作る機能ではありません。`repository_project`と`bot_project`は設定した規則を有効にするもので、対応する規則なしで有効にしてもrepositoryやBotを発見しません。

| 選択肢 | 設定 | 結果の例 | 適した用途 |
|---|---|---|---|
| 呼出元の明示値 | `ai-cost-project`を送る。導出featureは不要。 | `ai-cost-project: atlas`を`atlas`のまま維持する。 | 業務案件が呼出元で分かる場合や、パスでは決められない場合。 |
| 標準Orca Worktree名 | `orca_project`を有効にする。 | `.../orca/workspaces/repo/fix-login/src`から`fix-login`。 | Worktreeごとを作業単位とする場合。 |
| Repository直下の名前 | `repository_project`と`repository`規則を使う。 | 設定rootの直下が`atlas`なら`atlas-main`。 | 複数checkoutを一つの親ディレクトリに置く場合。 |
| Bot直下の名前 | `bot_project`と`bot`規則を使う。 | 設定rootの直下が`reviewer`なら`orca-bot-reviewer`。 | Botの作業ディレクトリごとに集計する場合。 |
| 固定別名 | どちらかの規則featureと`mode: fixed`、`project`を指定する。 | 一つ又は複数のrootから`atlas`。 | 業務案件名、単一checkout、複数配置の合算に使う場合。 |
| 自動導出なし | 全featureを無効にする。 | 導出しない。既存headerは維持する。 | 明示タグだけを使う場合や、パスで分類しない場合。 |

これらは併用できます。明示headerが常に優先し、有効な規則を標準Orca配置より先に評価します。rootが重なる場合の動作は[導出順序](#導出順序)を参照してください。

### Orca Worktree名

```yaml
config:
  features:
    orca_project: true
```

標準の`/orca/workspaces/REPOSITORY/WORKTREE/...`配置には`project_rules`は不要です。Worktree部分を案件値にするため、その配下から起動しても同じProjectになります。要求に含まれるパス文字列を使い、Orca APIへ問い合わせません。

異なるrepositoryに同じ`fix-login`というWorktreeがあると、両方とも`fix-login`へ集計されます。分ける場合は明示Project又は優先する固定規則を使ってください。Orca内で動いているだけで、別のパス配置まで認識するものではありません。

### Repositoryのroot

```yaml
config:
  features:
    repository_project: true
  project_rules:
    - feature: repository_project
      root: /home/example/repos
      mode: repository
```

`/home/example/repos/atlas/src`と`/home/example/repos/atlas/tests`は`atlas-main`になり、`/home/example/repos/payments`は`payments-main`になります。root自体には直下の子名がないため、Projectを導出しません。

このmodeの`root`には、単一checkoutではなく**checkoutを格納する親**を指定します。`/home/example/repos/atlas`を指定すると、その`src`配下からの要求は`src-main`になります。単一checkoutには後述の固定規則を使ってください。`-main`は文字列として付ける命名規則であり、Git branchを確認しないため、feature branchでも同じsuffixです。

### Botのroot

```yaml
config:
  features:
    bot_project: true
  project_rules:
    - feature: bot_project
      root: /home/example/.orca/bots
      mode: bot
```

`/home/example/.orca/bots/reviewer/run`は`orca-bot-reviewer`になります。rootの下に子名が必要で、root自体では導出しません。対応するPOSIXパスであれば、rootは`.orca/bots`以外でも指定できます。

Botの識別情報、schedulerの状態、processの親子関係は読みません。要求が渡すパスで集計します。`orca-bot-`はこのmodeが固定で付けるprefixで、変更用の設定はありません。別名にする場合は固定規則を使ってください。`orca_project`だけを有効にしてもBot規則は有効になりません。

### 固定別名と複数配置の合算

```yaml
config:
  features:
    repository_project: true
    bot_project: true
  project_rules:
    - feature: repository_project
      root: /home/example/repos/atlas
      mode: fixed
      project: atlas
    - feature: repository_project
      root: /home/example/worktrees/atlas-review
      mode: fixed
      project: atlas
    - feature: bot_project
      root: /home/example/.orca/bots/atlas-helper
      mode: fixed
      project: atlas
```

各root自体と配下を`atlas`にするため、repository作業、レビュー用checkout、Botを同じ費用集計へまとめられます。逆に、別々のProjectを指定すれば分けられます。固定規則も所属する`feature`で有効にします。`fixed`はmodeであり、別のfeatureスイッチではありません。

パスは全て架空の例です。対応する要求情報にクライアントが実際に含めるパスへ置き換えてください。一致は大文字・小文字を区別し、端末のsymlinkは解決しません。表示名、repository名、Projectタグが同じと仮定せず、得られる集計単位を確認します。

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

**schemaの既定値は全Project機能が無効**です。任意のpackage builderが生成するJSON instanceは`orca_project`を有効にします。一方、推奨する`deploy/`の宣言例は架空rootのrepository規則を有効にし、Orca固有の機能を無効にしています。一つの設定を選んで確認し、異なる階層の既定値を区別してください。

必要な[Project集計単位](#projectの集計単位を選ぶ)に合わせて設定を選びます。[instanceの完全例](examples/layout-policy.json)は規則を組み合わせた例で、[配備手順](INSTRUCTION.ja.md#2-streamingの宣言ファイルを準備する)で独自instanceの使い方を説明しています。パスは全て架空の例です。

各規則には`feature`、`root`、`mode`が必要です。`fixed`には`project`も指定します。

| mode | feature | root配下の結果 |
|---|---|---|
| `repository` | `repository_project` | 直下の子名＋`-main`。例：`example-main`。 |
| `bot` | `bot_project` | `orca-bot-`＋直下の子名。例：`orca-bot-helper`。 |
| `fixed` | どちらでも可 | rootと配下に指定Projectを使う。 |

規則は所属featureが有効な時だけ使います。同じrootの重複は、現在featureが無効でも認めません。rootは正規化したPOSIX絶対パスとし、`/`だけ、末尾区切り、重複区切り、dot/dot-dot、制御文字、不正UTF-8は拒否します。`repository`と`bot`に固定`project`を持たせず、modeとfeatureを一致させます。

型と対応fieldはschemaが検査し、項目間の条件は共通`validate_config`を配備前と実行時で使います。配備前にこれらの項目間条件を確認してください。隔離した配備前試験でも同じ検査を行います。実行時に一つでも不正な規則があれば、その要求のProject導出全体を省き、本文も読みません。不正な設定から有効な規則だけを選んで適用する動作ではありません。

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

## タグ一覧と担当範囲

### Project出力とnative帰属

**Projectの導出とnative帰属は、Gateway内で役割を分担しています。** このカスタムポリシーが`ai-cost-project`を設定し、Gatewayのタグ捕捉処理がイベントの`project`へ保存します。有効にしたnative Attribution連携はclient自身の情報を読み、sessionやagentのタグを帰属情報へ設定します。

| イベントタグ | 設定する処理 | 入力と集計上の意味 |
|---|---|---|
| `project` | 本カスタムポリシーとGatewayのタグ捕捉処理 | 対応するworkspace/cwdと配置規則からProject名を導く。呼出元の明示Projectを優先する。 |
| `agent-session` | native Attribution | clientのsession情報から会話を識別する。 |
| `agent-id` | native Attribution | clientが送ったagent/thread IDから、そのnative文脈内のagentを識別する。 |
| `agent-parent` | native Attribution | 子agent要求に含まれる親IDから、親agentとの関係を記録する。 |
| `agent-request-kind` | native Attribution | clientの要求情報から、main turn・compaction・background等の処理を分類する。 |
| `agent-type` | native Attribution | clientが送ったagent/subagent種別を記録する。CoordinatorやReviewer等のworkflow上の役割は別の規約で扱う。 |
| `agent-version` | 既存の利用イベント処理 | User-Agent等の対応する版情報から、clientの版を記録する。 |

agentタグは各要求に含まれる情報に応じて設定します。例えば、子要求が自身のagent IDと親IDを送れば、二つのタグへ記録できます。main要求では自身のIDを使い、親IDは親情報を伴う子要求で扱います。このclient自身が示す親子関係がnative帰属の対象です。Orcaの独立した会話間の関係は、別の集計モデルとして扱います。

`ai-cost-`は呼出元が値を明示するheaderの接頭辞です。例えば`ai-cost-agent-id`を送ると`agent-id`タグの入力になります。native Attributionはclientのnative情報からイベントタグへ直接設定するため、現client構成ではこの経路を使います。今回の移行はagentタグを維持し、その供給元をランチャーの独自headerからclient自身の情報へ切り替えたものです。

client分類の`context.client`、認証主体、model/provider、token利用量、費用は、イベントのcontextや基本データです。Gatewayの認証・利用量捕捉処理が、これらの値をタグと併せて記録します。

### 最小クライアント構成から除外したタグ

以下の項目は、Project単位の集計には不要なため最小構成から除外しています。これらの生成だけを目的にランチャーを残しません。既存環境に送信コードが残っている場合は移行の残作業であり、本ポリシーの依存条件ではありません。明示headerは別用途のために記載しているもので、最小構成を変更しません。

| タグキー | 明示header | 扱いと理由 |
|---|---|---|
| `workflow-agent-id`、`workflow-agent-parent` | `ai-cost-workflow-agent-id`、`ai-cost-workflow-agent-parent` | 生成しない。会話を跨ぐランチャー/processの関係を表せる独自キーだが、Project集計にはその追加graphが不要。nativeの`agent-id`、`agent-parent`とは別物。 |
| `workflow-agent-role` | `ai-cost-workflow-agent-role` | 生成せず、既定Roleも補わない。役割別の費用分析には明示的なworkflow規約が必要で、nativeの`agent-type`では代用しない。 |
| `workflow-run`、`workflow-name` | `ai-cost-workflow-run`、`ai-cost-workflow-name` | Project内の実行を区別する任意の呼出元情報。sessionや作業パスだけでは、複数clientを跨ぐ一連の実行を特定できない。 |
| `scm-provider`、`scm-repository`、`scm-commit`、`scm-branch` | `ai-cost-scm-provider`、`ai-cost-scm-repository`、`ai-cost-scm-commit`、`ai-cost-scm-branch` | 本ポリシーでは導出しない。一部は対応するnative入力、他は明示値から扱える。Gitへ問い合わせないため、パスや`-main`からrepositoryの同一性、commit、branchを証明できない。Project集計には追加のランチャー注入を必須としない。 |
| `scm-issue`、`scm-pull-request` | `ai-cost-scm-issue`、`ai-cost-scm-pull-request` | 任意の明示Task情報。Worktree名からIssue/PRを決めない。Task別集計が必要なら、repositoryと識別子を組にする等の規約を決める。 |
| `agent-surface` | `ai-cost-agent-surface` | 任意の起動面情報。認識できたClaude Code/Codexの要求を全てOrca由来と仮定しない。 |
| `environment`、`use-case` | `ai-cost-environment`、`ai-cost-use-case` | 任意の業務情報。production/stagingや用途はworkspaceパスだけでは確実に判定できない。 |

### このポリシーが生成しない他の標準項目

以下は広い[Cost Managementのタグ語彙](https://developer.konghq.com/ai-cost-management/attribution/#standard-tag-keys)に含まれる項目です。対応範囲を明らかにするために示しており、以前にランチャーから送信し、今回削除したという意味ではありません。明示headerは同じ`ai-cost-`prefixの規則で指定できます。

| タグキー | 他の供給元へ委ねる理由 |
|---|---|
| `ticket` | 業務ticketとの関係には明示的な規約が必要。Projectから導かず、`scm-issue`とも自動で同一視しない。 |
| `feature`、`customer-account`、`experiment`、`experiment-variant`、`deployment` | パスresolverが持たない、業務や配備の文脈を表すため。 |
| `agent-name`、`agent-plugin` | 任意のagent/連携metadataはclientや対応する連携が担当する。供給可否は連携の版と入力に依存する。 |
| `ci-provider`、`ci-pipeline`、`ci-run` | Repositoryディレクトリではなく、実際のCI実行から受け取る情報だから。 |
| `chat-provider`、`chat-organization`、`chat-workspace`、`chat-channel`、`chat-channel-id`、`chat-channel-type`、`chat-trigger`、`chat-command` | 実際のchat連携から受け取る情報だから。Botのディレクトリだけではworkspace、channel、triggerを特定できない。 |

**生成しないことは、削除・禁止することではありません。** 本ポリシーは他headerを変更しません。必要な内訳には、呼出元から有効な`ai-cost-*`を送れます。資格情報や個人のパス文字列をタグ値にしないでください。

本ポリシーのProject入力優先順と、最終的な[Attributionのタグ優先順](https://developer.konghq.com/ai-cost-management/attribution/#tag-precedence)は別です。operator tagや設定したheader mappingが`ai-cost-project`より優先する場合があります。導出headerと保存イベントのProjectが違う場合は、帰属設定全体を確認してください。

## クライアント設定との関係

接続URL、モデル選択、TLSの信頼設定、認証連携は、クライアントやruntimeの標準設定で持ちます。設定自体は引き続き必要ですが、Project対応表や追加タグの組立処理をランチャーに残す必要はありません。OAuth経路にはトークン処理だけの薄いadapterを残せます。

移行時はGatewayのresolverを配備・確認してから、最小構成の旧Project lookupと独自Cost headerの注入を除去します。既存の明示headerは自動導出を隠すため、新規起動したclient processで確認してください。ポリシー導入が起動済みprocessの設定を変えたと仮定しません。nativeのsession・agent headerはクライアントが生成してAttributionへ渡す情報なので、独自タグと一緒に除去しないでください。

## 最小クライアント構成

参照構成では、Gateway側の二つの処理でタグを設定します。**このカスタムポリシーは作業情報からProjectを導き、native Attributionはclientの情報からsession・agent・親agent・要求種別のタグを設定します。** clientは自身のnative情報を送り、残るadapterは認証と必要なruntime設定を担当します。この分担で、複数会話・モデルを跨ぐProject別の費用集計を行います。参照構成の集計軸はProjectとnativeの帰属情報です。

OAuthを使うクライアント経路では、ランチャーに残す動的処理の目標はOAuthトークンの取得・更新・受渡しです。接続URL、モデル、TLSの信頼設定はクライアントやruntimeの標準設定で持ちます。本ポリシーは認証やその設定移行を行わないため、導入しただけでランチャー整理まで完了するわけではありません。

移行の完了条件は、旧ランチャーがProject名を解決せず、独自のCostタグを注入しなくなったことです。クライアント自身のnative情報と認証は維持します。Project文脈が不足するnative background要求は、記載した確認範囲内で欠測になり得ます。全項目を埋めるために、除外した情報を再生成しません。

明示Projectや追加タグは、別の用途向けの入力方法として引き続き利用できます。設定できることは、今回の最小構成でタグ設定コードを残す必要や推奨を意味しません。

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

### 機能別の検証範囲

RepositoryとBotの解決は、予定機能ではなく共通handlerに実装されています。[配置規則のケース定義](tests/layout-project-cases.json)には71件あり、現行の契約試験167件の中で71件全てが合格しました。実際のLuaを模擬要求PDKで試験した結果で、71件のlive Costイベントを確認したという意味ではありません。

| 動作 | 代表ケースID | 確認すること |
|---|---|---|
| 標準Orca Worktree | `LAY-05`、`LAY-25` | 両client形式からのWorktree命名。 |
| Repository直下の名前 | `LAY-01`、`LAY-21`、`LAY-19`、`LAY-39`、`LAY-67` | Orca無効時も含む、子名＋`-main`。 |
| Bot直下の名前 | `LAY-03`、`LAY-23` | 両client形式からの`orca-bot-`＋子名。 |
| 固定別名 | `LAY-02`、`LAY-04`、`LAY-22`、`LAY-24`、`LAY-41`、`LAY-42` | Repository/Botの別名と、条件を満たすCodex本文fallback。 |
| 無効化・入力不足 | `LAY-07`、`LAY-08`、`LAY-12`、`LAY-13`、`LAY-32`、`LAY-33` | 集合rootには子名がなく、所属featureを無効にした規則からは導出しないこと。 |
| 優先順と独立性 | `LAY-20`、`LAY-40`、`LAY-43`、`LAY-44` | session間の持越しなし、最長root、Orca fallbackより明示規則が優先すること。 |
| 不正設定・境界 | `LAY-45`〜`LAY-69` | 不正root/field/重複/上限と、受理する境界値。 |

保存した移行設定には6つの**固定root別名**があります。実clientの保存確認は、選別したmain/repository配置をCodexとClaude Codeで、Bot配置を専用Codex Chatで行いました。そこで試した抽出と別名の経路は確認していますが、全設定rootと全clientの組合せを確認したものではなく、全live環境における`-main`や`orca-bot-`の自動命名を独立に証明するものではありません。Botも手動入力の試験であり、scheduler全体の試験ではありません。標準Orca Worktree解決には別のlive確認記録があります。このため、実装の有無、隔離試験、実clientでの確認範囲を分けて記載します。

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

## 参照環境のクライアント移行（2026-12-08）

参照環境のCodexで最小クライアント構成への移行を完了しました。ランチャーはProject名を検索せず、独自のCost headerも生成しません。配備済みPolicyがProjectを導き、クライアントのnative session・要求情報は既設Attributionへ渡します。

| 以前のランチャーの責務 | 現在の担当 |
|---|---|
| Project検索と`ai-cost-project`注入 | 配備済みGateway Policyが対応する要求情報からProjectを導く。 |
| agent識別・親子・種別（従来は`ai-cost-agent-id`、`ai-cost-agent-parent`、`ai-cost-agent-type`で供給） | Gatewayのnative Attributionがclientのagent/thread ID・親ID・agent/subagent種別を読み、イベントの`agent-id`・`agent-parent`・`agent-type`へ設定する。供給元をランチャーの独自値からclient自身の情報へ切り替えた。 |
| workflow実行・起動面・環境ラベル | 参照構成はProject別集計とnative sessionによる会話追跡を採用した。その集計方針に合わせ、workflow実行・起動面・環境ラベルの送信を終了した。 |
| 接続URL、provider定義、既定モデル、model catalog | Codexの標準設定。以前の実効launcher既定別名を維持する。 |
| 認証の選択と資格情報の受渡し | 小さなadapterが既存OAuth provider又は既存Botキー経路を選ぶ。native OAuth処理を維持する。 |
| 公開CAの信頼設定 | adapterが標準の`CODEX_CA_CERTIFICATE`環境変数を指定する。信頼範囲は変えない。 |

導入済みapp-serverは名前付きprofileの選択に対応していないため、adapterは標準設定内のproviderをprocess単位の`model_provider`上書きで選び、公式clientを起動します。独自タグ処理の撤去後も、この認証adapterは残ります。

Codex 0.174.0の新規processを、Kong AI Gateway 2.3.2・Attribution 1.1.0と既存購読経路で確認しました。通常のストリーミング応答が1推論、読み取りtool往復が2推論、モデル上書きなしの既定起動が1推論です。対応する4件のCostイベントすべてで、期待するProject・native session・Codex分類・同一認証主体が一致しました。通信なしの合成試験では通常/Botの認証選択、空又は不正なBotキーの拒否、native provider設定の読込も確認しました。

この結果は新規CLI processの確認で、起動済みOrca会話は再起動していません。Bot scheduler全体、移行後のcompact/resume、全配置、全background要求は再試験していません。過去のPolicy/parser試験は別の証拠として扱います。過去のイベント未照合も未解消で、API単価によるreported costは購読請求ではありません。baseモデルのprobeはprovider混雑で停止し、試験専用設定とsandbox初期化の失敗は別に修正・処理してから既定モデルの成功を確認しました。

## SCM情報とagent名

[Kongの連携一覧](https://developer.konghq.com/ai-cost-management/integrations/)では、二つのclientでnative入力の範囲が異なります。確認したAttribution 1.1.0の実装では、Codexは単一workspaceのremote URLとcommit情報を読み、Claude Codeはnativeのsession・agent headerをタグへ変換します。

| 情報 | Codex | Claude Code |
|---|---|---|
| SCM repository・provider | workspaceのorigin URLがある場合にnative Attributionが取得する。 | 文書化された連携では`ai-cost-scm-repository`・`ai-cost-scm-provider`を明示入力する。Gatewayのroot→repository対応による補完は、別の拡張機能になる。 |
| SCM branch | 文書化された連携では`ai-cost-scm-branch`を明示入力する。 | 同じくbranchを明示入力する。任意のGit文脈に含まれる会話開始時のbranch snapshotは、parserの入力候補になる。 |
| SCM commit | `latest_git_commit_hash`がある場合にnative Attributionが取得する。 | Git snapshotには最近のcommitが含まれる。要求時点のrevisionとして取り出すには、別の規則と検証が必要になる。 |
| 論理agentの表示名 | native情報やcustom roleのラベルはclient固有で、両clientに共通する表示名fieldは確認できていない。 | [Gateway protocol](https://code.claude.com/docs/en/llm-gateway-protocol.md)は、ユーザーが付けたagent名をagent-typeのhint headerへ送らないと明記している。 |

Claudeの[Git文脈](https://code.claude.com/docs/en/settings-reference.md#includegitinstructions)は、会話開始時に取得するbranch・status・最近のcommitのsnapshotで、設定で無効化できます。各要求でGitを再照会した値とは鮮度が異なります。この本文からSCMタグを補う場合は、現在のProject機能に加えて、形式の認識と鮮度の扱いを定義する必要があります。

[Cost Managementの語彙](https://developer.konghq.com/ai-cost-management/attribution/)で`agent-name`はagentの表示名です。`Codex`又は`Claude Code`を固定設定すると、既存の`context.client`と同じclient分類になります。参照構成ではその既存fieldでclientを比較し、論理名は名前付きBotを区別する等の用途で扱います。Botディレクトリのslugを表示名へ対応付ける場合は、命名規則を設定します。

現在の機能選択はProject導出とし、native帰属で取得できる標準項目を併用します。SCM補完やagent名は、その集計用途が必要になった時に独立して有効化できる機能として追加できます。
