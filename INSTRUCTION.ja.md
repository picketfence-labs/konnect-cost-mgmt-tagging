# ポリシーの配備と運用

[English](INSTRUCTION.md) | [日本語](INSTRUCTION.ja.md) · [概要](README.ja.md) · [処理とテスト](POLICY.ja.md)

この手順では、配布物を生成し、一つの方式で配備して結果を確認し、必要に応じて旧構成へ戻します。対象は**Kong AI Gateway 2.3.2**です。Kong Gateway 3.xやほかの版の互換性は確認していません。

## 開始前に用意するもの

Konnectはコントロールプレーン（CP）にポリシーの定義と設定を保存し、データプレーン（DP）がその設定を使って要求を処理します。全対象DPへ意図した設定が届き、要求試験が通るまでを配備の確認範囲とします。

Git、Python 3.10以降、対象Gatewayの設定権限が必要です。Konnectの操作には設置済み`kongctl`と既存ログイン又は承認済み認証環境を使います。helperは`KONNECT_PAT`が存在する場合に、内部で`KONGCTL_DEFAULT_KONNECT_PAT`へ渡します。別の変数は`--credential-env`、別regionは`--region`で指定し、既定regionは`us`です。token値をコマンド引数や設定例へ入れません。

配備前検査とruntime試験にはDockerと取得済みの`kong/kong-ai-gateway:2.3.2`imageが必要です。scriptは`--pull never`を使い、隔離コンテナは`--network none`で動きます。imageの取得権限・ライセンス条件は利用環境で満たしてください。scriptがDockerやimageを自動導入することはありません。

以下の`GATEWAY_ID`、`POLICY_ID`、`TREE_PATH`、`PACKAGE_TEST_IMAGE`は置換する値です。実環境の値へ変えてください。変更前に既存Policy、source hash、有効状態、CP config version、DP同期状態を保全します。

## 1. 開発版を取得する

正式Releaseはまだありません。現在のレビュー候補は実装ブランチから取得します。

```sh
git clone --branch feat/request-tagging --single-branch https://github.com/picketfence-labs/konnect-cost-mgmt-tagging.git
```

```sh
cd konnect-cost-mgmt-tagging
```

```sh
git rev-parse HEAD
```

取得commitを検証記録と一緒に残します。正式発行後は公開tagとchecksumを指定して取得します。現時点の`0.1.0`は候補版で、ダウンロードできるReleaseがあるという意味ではありません。以降のコマンドはリポジトリrootで実行します。

## 2. 配布物を生成して確認する

```sh
python3 -I -B tests/validate_cases.py
```

これはケース定義と文書の整合確認で、Policyの動作試験ではありません。

```sh
python3 -I -B scripts/build_release.py
```

```sh
python3 -I -B scripts/verify_release.py dist/v0.1.0
```

source archive、LuaRocks source package、両方式の登録JSON、共通Lua、LICENSE、manifest、`SHA256SUMS`を生成します。source archiveには英語・日本語の文書も入ります。manifestにはsource commitと作業差分の有無を記録します。

正式配布にはcleanなsource commitを使います。

```sh
python3 -I -B scripts/verify_release.py dist/v0.1.0 --require-clean
```

生成先に想定外のファイルやsymlinkがあると、ビルドはそれを削除せず停止します。必要なものを保全し、生成先を整理してから再実行してください。checksumは成果物の整合検査です。source commitと配布元の確認は別に行います。

## 3. 配備方式を選ぶ

| 方式 | コード配布 | DPでの準備 | Konnectへの登録 |
|---|---|---|---|
| Plugin Streaming | KonnectからDPへhandlerを配布する。 | Plugin Streamingを有効にする。 | schemaとhandlerを`streaming`として登録する。 |
| DP設置型 | 各DPへpackageを設置する。 | Lua moduleを設置してPluginを有効にする。 | schemaを`installed`として登録する。 |

どちらも共通のhandler、schema、設定仕様を使います。同じDPの同じPlugin名には一方を選びます。設置型とStreaming型の同名コードを重ねると衝突するため、方式切替には移行計画が必要です。登録の`type`だけを書き換える方法は使いません。

### Plugin Streaming

1. DPで`KONG_CUSTOM_PLUGIN_STREAMING_ENABLED=on`を設定し、`strict`のsandboxを維持します。既にStreamingが有効なら、このPolicyだけのためにimageを交換する必要はありません。Streamingの名前を、別の設置済みコードとして`KONG_PLUGINS`へ追加しません。
2. CPへ書き込む前に生成済みの定義とPolicyを検査します。

```sh
python3 -I -B scripts/validate_policy.py
```

3. 対象GatewayのUUIDを指定して状態を確認します。

```sh
python3 -I -B scripts/konnect_policy.py plan --gateway-id GATEWAY_ID
```

4. 対象と復旧元を確認してから、生成済みの既定Policyを適用します。

```sh
python3 -I -B scripts/konnect_policy.py apply --gateway-id GATEWAY_ID
```

5. CP保存値を確認します。

```sh
python3 -I -B scripts/konnect_policy.py status --gateway-id GATEWAY_ID
```

helperが扱うのは、生成した`cost-mgmt-tagging`のStreaming定義と既定global Policyだけです。既存の定義、scope、config、conditionが異なると上書きせず停止し、一覧に次pageがある場合も部分取得から判断しません。任意aliasや`examples/layout-policy.json`を自動適用するものではありません。

`apply`は不足する資源を作成し、一致する既存資源を確認します。既存の無効なinstanceを再度有効にする操作ではありません。有効化する場合は`enable`を使います。

生成するPolicyは`client: all`、`orca_project`有効です。repo・Bot機能を使う場合は、別途レビューした設定を配備します。`cp_readback`はCP一致までの確認で、後述のDP・実要求確認が必要です。

### DP設置型

1. 生成packageを各DPから参照できる場所へ置きます。`.src.rock`の直接導入には`unzip`が必要で、記録した試験の標準imageには含まれていません。必要なツールは利用環境のimage管理で用意します。

```sh
luarocks install --deps-mode none --tree TREE_PATH dist/v0.1.0/kong-plugin-cost-mgmt-tagging-0.1.0-1.src.rock
```

source archiveを展開し、その最上位ディレクトリで次のコマンドを実行する方法もあります。以降の手順ではリポジトリrootへ戻ってください。

```sh
luarocks make --deps-mode none --tree TREE_PATH kong-plugin-cost-mgmt-tagging-0.1.0-1.rockspec
```

2. 既存の`KONG_PLUGINS`を維持して`cost-mgmt-tagging`を追加します。独自treeでは`KONG_LUA_PACKAGE_PATH`に`TREE_PATH/share/lua/5.1/?.lua;;`を含めます。環境の手順でreloadし、全対象DPでmoduleが読めることを確認します。
3. 設置型の定義とinstanceを検査します。

```sh
python3 -I -B scripts/validate_policy.py --definition dist/v0.1.0/installed/custom-policy.json --policy dist/v0.1.0/installed/policy.json
```

4. CPの定義とinstanceを一覧し、`cost-mgmt-tagging`の有無と内容を作成前に確認します。shellの`GATEWAY_ID`へ対象UUIDを設定します。

```sh
kongctl --log-file /dev/null --no-telemetry api get "/v1/ai-gateways/$GATEWAY_ID/custom-policies"
```

```sh
kongctl --log-file /dev/null --no-telemetry api get "/v1/ai-gateways/$GATEWAY_ID/policies"
```

paginationがあれば全pageを確認してから不存在を判断します。両方とも存在しなければ、`dist/v0.1.0/installed/custom-policy.json`と`dist/v0.1.0/installed/policy.json`をそれぞれ登録します。shellの`GATEWAY_ID`へ対象UUIDを設定した場合の例です。

```sh
kongctl --log-file /dev/null --no-telemetry api post "/v1/ai-gateways/$GATEWAY_ID/custom-policies" --body-file dist/v0.1.0/installed/custom-policy.json
```

```sh
kongctl --log-file /dev/null --no-telemetry api post "/v1/ai-gateways/$GATEWAY_ID/policies" --body-file dist/v0.1.0/installed/policy.json
```

設置型の登録にはschemaだけを含み、handlerは含めません。Streaming専用の`konnect_policy.py apply`はこの方式へ使いません。同名があれば定義を比較して更新を計画し、作成要求を反復しません。

## 4. 独自のProject規則を配備する

[examples/layout-policy.json](examples/layout-policy.json)はrepo・Bot・固定名の例です。rootは架空なので、実配置と名称へ置き換えてレビューします。実設定のpayloadはGit管理外、例えばignoredの`local-config/`へ置きます。

`dist/`は検証済み配布物として維持します。生成JSONを編集するとmanifest/checksumが合わなくなるため、別のinstance payloadを選択した定義に対して検査します。

```sh
python3 -I -B scripts/validate_policy.py --definition dist/v0.1.0/streaming/custom-policy.json --policy local-config/policy.json
```

対象typeとinstanceを確認後、レビュー済みpayloadをpolicies APIへPOSTするか、照合したIDへ完全なpayloadをPUTします。必要な`name`、`display_name`、`type`、`global`、`condition`、`labels`を保持してください。既存instanceを更新する場合は、直前に照合したIDを`POLICY_ID`へ設定し、レビュー済みの完全なpayloadを送ります。

```sh
kongctl --log-file /dev/null --no-telemetry api put "/v1/ai-gateways/$GATEWAY_ID/policies/$POLICY_ID" --body-file local-config/policy.json
```

既定helperはこのpayloadを適用しません。rootを重ねる前に[導出順序](POLICY.ja.md#導出順序)を確認します。

## 5. 配備結果を確認する

CPに保存した登録sourceとinstance設定を、レビュー済みファイルと比較します。その後、DP一覧を取得します。

```sh
kongctl --log-file /dev/null --no-telemetry api get "/v1/ai-gateways/$GATEWAY_ID/nodes"
```

`meta.page.next`があれば`page[after]`で全pageを辿ります。APIが空の終端pageを返す場合も確認します。全対象DPが意図したCP config versionで`STATE_IN_SYNC`となったことを照合してください。

小さい制御された要求で、既知Project、明示Project、文脈不足の要求を確認します。応答、本文の維持、streamingの終端は、Costイベントと分けて確認します。request/session/timeを使って保存と対応付け、Project、model、認証主体、利用量を比較します。見つからないイベントは未照合であり、0使用量や照合成功にはしません。

ランチャーのheader変更は、設定を読み直す新規起動・再開から確認します。既存processは起動時設定を保持します。Policyによる導出と判断する前に、入口に明示Projectがないことも確認してください。

## 更新・無効化・復旧

既定Streaming instanceでは、次の操作が現在のconfig/conditionを保ったまま有効状態を変えます。

```sh
python3 -I -B scripts/konnect_policy.py disable --gateway-id GATEWAY_ID
```

```sh
python3 -I -B scripts/konnect_policy.py enable --gateway-id GATEWAY_ID
```

更新前に旧登録、handler、設定、hashを保全します。`apply`は別内容を拒否するため、schemaが同じhandler更新にも、レビューした完全な更新payloadを使います。書込後はCP保存値、DP同期、基準要求を確認し、結果不明の書込を自動再送しません。

### schemaを別typeへ移す

参照中schemaの変更には段階移行が必要です。例えば`cost-mgmt-tagging-layouts`という別名の登録を作り、登録nameとschema内nameを揃え、同じname/typeと新規則を持つinstanceを用意します。`validate_policy.py --definition ... --policy ...`で両方を検査します。既定helperはこのaliasを扱いません。

1. 旧instanceを復旧元に残して新type/instanceを作成します。両方を一時的に有効にする場合は、重なるパスで同じProjectになることを確認し、同優先度の実行順に依存しません。
2. CP内容と全対象DPの同期を確認します。
3. 検証済みのランチャー配置だけ明示Project送信を止めます。他設定と復旧用原本は保持します。
4. 旧instanceを無効化し、同期後の新規要求と保存イベントを確認します。

旧経路へ戻す時は、旧instanceを有効にして同期し、旧版で解決できない配置のランチャー入力を復元してから、新instanceを無効にして再確認します。旧入力がないまま新resolverを先に止めないでください。旧typeは参照と復旧要件を確認するまで保持します。

DP設置型では、全DPで旧packageと旧設定へ戻し、通常手順でreloadします。試験用Model・Provider・mockは逆依存順で撤去します。稼働Policyを保持する判断と、試験資源を片付ける判断は分けます。

## 問題を切り分ける

| 状況 | 確認すること |
|---|---|
| Projectが付かない | feature、client入力、パス規則、[制限](POLICY.ja.md#制限と信頼境界)を確認する。 |
| 既存Projectが変わらない | 空値・重複を含め既存値を優先する仕様。 |
| CPは一致するが旧動作になる | 全DPの同期/版と、client processに残る旧headerを確認する。 |
| helperが既存Policyを拒否する | 定義・scope・config・conditionを比較し、上書きではなく更新/移行手順へ進む。 |
| 配備できたがCostを照合できない | 応答・タグ・保存を分け、識別子と検索範囲を保全する。 |

Konnectへ配備しない隔離試験は[POLICY](POLICY.ja.md#テストの実行)を参照してください。
