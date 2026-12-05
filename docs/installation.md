# 導入・生成・更新・復旧

現在は`0.1.0`の開発実装です。GitHub Releaseの公開はまだ行っていません。検証した範囲は[検証記録](verification.md)を参照してください。

## 動作仕様

対象はKong AI Gateway 2.3.2です。Kong Gateway 3.xや別版の互換性は宣言しません。

```yaml
config:
  client: all
  features:
    orca_project: true
```

| 設定 | 値と既定値 |
|---|---|
| `client` | `all`、`claude-code`、`codex`。既定値は`all`。 |
| `features.orca_project` | boolean。既定false。標準Worktree名から導出。 |
| `features.repository_project` | boolean。既定false。repo集合／固定別名の規則を使う。 |
| `features.bot_project` | boolean。既定false。Bot集合／固定別名の規則を使う。 |
| `project_rules` | 既定空配列、最大128件。所属feature、絶対root、modeと必要時固定Project。 |

既存の`ai-cost-project`があれば、空値や重複も含めて変更せず、この機能の解析をスキップします。上書きモードはありません。ネイティブのセッション・本人帰属・費用収集は、既存Attributionを使います。

認識するパスは`.../orca/workspaces/<repository>/<worktree>/...`です。配下のcwdでもWorktree部分を使います。POSIX絶対パスが初期対象で、未確認の配置やWindows形式は推測しません。同名Worktreeは別repoでも同じProject値になります。別の識別子を使う場合は既存Projectタグを明示してください。

Codexは`x-codex-turn-metadata.workspaces`を優先します。単一ルートがない通常／compaction要求では、native sessionと要求種別を確認して本文のネイティブ`environment_context`内のcwdを補完元にします。複数ルートや壊れたメタデータでは補完しません。Claudeは`x-claude-code-session-id`でクライアントを識別し、既知のネイティブ環境ブロックからcwdを読みます。compact後にsystemテキストへ統合された定型Environment節にも対応します。任意user本文やtool結果へ探索範囲を広げず、system節の境界・引用除外・候補矛盾を検証します。両クライアントの信号が同時にあれば欠測にします。本文・環境文言の将来変更に対する互換性は、追加fixtureで検証してください。

入力はpath 4,096 byte、Codexメタデータと環境ブロック各64 KiB、本文32 MiB、Project値256 Unicode文字を上限に扱います。長いProjectを切り詰めたり、情報のない要求へ別sessionの値を補ったりしません。ヘッダー取得が不完全な場合も導出しません。

main・通常repo・Botの設定は[合成の完全例](../examples/layout-policy.json)と[規則の仕様](design.md#設定)を参照してください。実配置のrootと既存の集計名はGateway側で指定します。最長root一致・既存Project優先で処理し、規則の重複・種類の不一致等は配備前に拒否します。

## ローカルで検証する

Python 3.10以降とDockerを使います。実Kongの試験には事前取得済みの`kong/kong-ai-gateway:2.3.2`が必要です。試験scriptは`--pull never --network none`を使い、自動取得・実プロバイダー呼出しをしません。

```sh
python3 -I -B tests/validate_cases.py
```

```sh
python3 -I -B scripts/test_contract.py
```

```sh
python3 -I -B scripts/test_mutations.py
```

main/repo/Botの設定ケースを両配布方式の配備前入口へ通し、不正設定時の本文未読・無変更も検証します。

```sh
python3 -I -B scripts/test_preflight.py
```

実Kong・PDK・strictの試験は次で実行できます。

```sh
python3 -I -B scripts/test_gateway.py
```

既存Attributionの原文を自分の環境で参照できる場合は、`--attribution-handler HANDLER_FILE --attribution-schema SCHEMA_FILE`を追加すると連携も検証します。参照ファイルは一時mountへ置き、このrepoや配布物へ複写しません。省略時はAttribution連携を検証したと報告しません。

上限境界、SSE、並行要求、ログ、性能標本、不正配備、二版更新・復旧、方式切替は次で検証します。

```sh
python3 -I -B scripts/test_extended.py
```

実clientの要求構築はmacOSの`sandbox-exec`で外部通信と通常の資格情報を遮断し、localhostの固定応答で確認します。任意のmodel名は模擬応答の選択用で、プロバイダー推論は実行しません。

```sh
python3 -I -B scripts/test_clients.py --codex-binary CODEX_BINARY --claude-binary CLAUDE_BINARY
```

`CODEX_BINARY`と`CLAUDE_BINARY`には設置済み実行ファイルの絶対パスを指定します。生成要求は非公開の一時領域へ置き、実装へ再投入した結果だけを`test-results/clients.json`へ保存します。Orcaの購読初期化や実プロバイダーの応答品質を検証する試験ではありません。

直接パッケージ導入の試験には、2.3.2へunzipを追加した事前構築済みimageを明示します。`tests/Dockerfile.package-test`は隔離試験用で、imageを自動取得・公開しません。

```sh
python3 -I -B scripts/test_package.py --image PACKAGE_TEST_IMAGE
```

結果はgitignoreされた`test-results/`へ保存します。契約試験は模擬PDK、Gateway試験は本物AI Proxyの代わりに明示的なcapture adapterを使います。どちらも単独でCP配信・実AI経路・Cost保存を保証しません。

## 両形式の配布物を生成する

```sh
python3 -I -B scripts/build_release.py
```

```sh
python3 -I -B scripts/verify_release.py dist/v0.1.0
```

正式配布前は`--require-clean`を付けて、差分のある作業コピーからの生成を拒否します。検証は全成果物の一覧とhash、登録JSONと同梱Luaの一致、両方式の設定・LICENSE・版を照合します。チェックサムは配布元の信頼性を証明する署名ではないため、対象commitと配布元も確認してください。

```sh
python3 -I -B scripts/verify_release.py dist/v0.1.0 --require-clean
python3 -I -B scripts/test_release.py
```

後者は一時コピーへ意図的な改変を加え、検出と同一commitからの再現性を確認します。ソースアーカイブはGit追跡済みの対象ファイルだけを収録し、ignored/untrackedなローカル入力を含めません。新しいソースはGitへ追加してから生成してください。生成先に余分なファイルやsymlinkがあればビルドは停止します。必要なファイルを別に保全し、空の生成先からやり直してください。想定外のファイルを削除したり配布物へ取り込んだりはしません。

生成先にはLuaRocksの`.src.rock`、ソースアーカイブ、両方式の登録JSON、schema／handler、LICENSE、manifest、SHA256SUMSを含みます。日時・所有者を固定して生成します。manifestには対象commit、作業差分の有無、ソースと成果物のhashを記録します。正式公開には差分のないcommitを使い、タグ・VERSION・rockspec版を揃えてください。

## Streaming型で導入する

DP側で`KONG_CUSTOM_PLUGIN_STREAMING_ENABLED=on`を設定し、`strict`を維持します。既に有効ならDPの再起動やimage変更は不要です。Streaming版の名前を設置用の`KONG_PLUGINS`へ重複追加しません。

管理操作には`kongctl`と、対象組織に対する既存ログイン又は環境認証を使います。helperは既定で`KONNECT_PAT`を標準CLIの認証環境へ内部で渡します。値をCLI引数へ埋め込んだり、ファイルへ保存したりしません。別名は`--credential-env`、別regionは`--region`で指定します。

生成済み定義のLua構文・name・実スキーマ・global設定を、ネットワークを使わない隔離コンテナで先に検査します。

```sh
python3 -I -B scripts/validate_policy.py
```

例の設定を使う場合も、実際に配備するJSONを明示して検証します。例のパスを実環境へそのまま配備しないでください。

```sh
python3 -I -B scripts/validate_policy.py --policy examples/layout-policy.json
```

`konnect_policy.py apply`も生成済み設定のこの検査をCP書込前に呼びます。別途手動更新する時は、変更する定義とPolicyの両方を`--definition`／`--policy`で検査してください。

対象GatewayのDP版・同期状態・既存Policyを読み取り、`GATEWAY_ID`を対象のUUIDへ置き換えて差分を確認します。

```sh
python3 -I -B scripts/konnect_policy.py plan --gateway-id GATEWAY_ID
```

```sh
python3 -I -B scripts/konnect_policy.py apply --gateway-id GATEWAY_ID
```

生成JSONはglobal Policy・`client: all`・Orca機能有効です。変更する場合は生成元と設定仕様をレビューしてから配備してください。helperは既存type／設定／conditionが異なる場合、自動上書きしません。

```sh
python3 -I -B scripts/konnect_policy.py status --gateway-id GATEWAY_ID
```

`cp_readback`はCP保存値の一致だけです。DPの`STATE_IN_SYNC`、対象要求のProjectと本文、保存Costイベントを別に確認します。単なるAPI成功を配布完了としません。

## DP設置型で導入する

生成ソースアーカイブを各DPへ展開し、同梱rockspecからLuaRocksで設置できます。検証では一時treeへ`luarocks make --deps-mode none --tree TREE_PATH ROCKSPEC_FILE`を実行しました。`TREE_PATH`には運用する設置先、`ROCKSPEC_FILE`には展開した`0.1.0-1.rockspec`を指定します。

`.src.rock`を直接`luarocks install`する方法には`unzip`が必要です。標準2.3.2 imageには含まれていません。ソースアーカイブからの設置に加え、unzipだけを追加した隔離imageで、生成`.src.rock`の直接導入・両Luaファイルの一致・handlerロードを確認しました。稼働DPのimageは変更していません。

既存の`KONG_PLUGINS`一覧を保持して`cost-mgmt-tagging`を追加し、独自treeなら`KONG_LUA_PACKAGE_PATH`に`TREE_PATH/share/lua/5.1/?.lua;;`を追加します。運用手順に従ってreloadし、Konnectには`dist/v0.1.0/installed/custom-policy.json`のschemaだけを`installed`として登録します。Policy instanceは同ディレクトリの`policy.json`です。

## 更新・復旧する

schema変更を伴う別名配信の具体的な切替・復旧順序は、[schema移行・復旧手順](schema-migration.md)を参照してください。

初回配備の復旧では、追加Policyを無効にして、追加前のタグ供給経路へ戻します。認証・Model・Attributionをまとめて再適用しません。

```sh
python3 -I -B scripts/konnect_policy.py disable --gateway-id GATEWAY_ID
```

```sh
python3 -I -B scripts/konnect_policy.py enable --gateway-id GATEWAY_ID
```

両操作は既存configとconditionを保持します。DP同期と基準要求を確認し、最終的に選んだ有効状態を保存してください。

handlerの版更新では、旧版の登録JSON・設定・hashを保持します。schemaが同じhandler更新は、KonnectのCustom Policy APIへ必要な定義全体をPUTして反映します。配布helperの`apply`は別内容を自動上書きしないため、版更新にはレビューした明示的な更新操作を使ってください。

main/repo/Bot対応はschemaも変更します。旧handlerだけをPUTする更新では導入できません。稼働type/instanceの旧定義・旧設定を保全し、参照解除又は別名typeへの移行と復旧を先に準備してください。この拡張は別名Streaming typeで稼働適用し、既存6配置のランチャー解除・実Orca保存・旧版復旧を確認しました。詳細と未確認範囲はschema移行手順・検証記録を参照してください。

参照中のschema変更や`installed`／`streaming`の切替は、単なるtype変更PUTでは行えません。参照解除又は別名typeへの移行、DP側の同名衝突回避、旧版への戻し方を先に検証します。DP設置型では旧パッケージ・旧設定へ戻してreloadし、基準要求を確認します。これらの二版更新・方式切替の実行状況は検証記録で区別します。

試験専用Model／Provider／模擬上流は、所有する名前とIDを確認して逆依存順に撤去します。typeの削除は参照解除後に行います。稼働Policyを残すか無効にするかと、試験資源の撤去を混同しません。
