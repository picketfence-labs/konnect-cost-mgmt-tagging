# ポリシーの配備と運用

[English](INSTRUCTION.md) | [日本語](INSTRUCTION.ja.md) · [概要](README.ja.md) · [処理とテスト](POLICY.ja.md)

対応するclientの作業情報から**Project名を設定するポリシー**を配備します。集計規則を選び、**Plugin Streamingと`kongctl`の宣言的設定**で反映して、保存された`project`タグを確認します。YAMLにCustom Policyの定義とglobal instanceを記述し、`!file`で共通Luaを直接読み込みます。この方式には、リポジトリ専用の配備scriptや生成packageは必要ありません。

本手順は`main`のsourceを使います。Plugin Streamingを主手順とし、コードをカスタムイメージに含める必要がある環境には、[DP設置型](#カスタムdpイメージで配備する)の代替手順を用意します。

## 開始前に用意するもの

次のものが必要です。

- Gitと[kongctl 1.31.0](https://github.com/Kong/kongctl/releases/tag/v1.31.0)。宣言例を確認した版です。1.13.0を含む旧版には必要なCustom Policy資源の対応がないため、別版を使う場合は対応を確認してください。
- 既存のKonnect AI GatewayとそのUUID、およびCustom Policyの定義・instanceを管理する権限。
- **Kong AI Gateway 2.3.2**のデータプレーン（DP）。利用権限とライセンス条件は満たしておきます。
- 設定済みのCost Management。Gatewayは`ai-cost-*`headerを利用イベントのタグとして取り込みます。native clientからの帰属情報も使う場合は、Attribution連携を別途設定します。
- 代替のカスタムイメージを構築する場合はDocker。

Konnectのコントロールプレーン（CP）へ定義と設定を保存し、DPが配信された設定で要求を処理します。CPへの保存だけでは、全DPでの読込確認にはなりません。

例は`_external.id`で**既存Gateway**を参照し、新しいGateway、Model、Provider、資格情報は宣言しません。このポリシーの資源に固有のnamespaceを使います。例のnamespaceは`cost-mgmt-tagging`です。

宣言資源の仕様は[kongctl Custom Policies](https://github.com/Kong/kongctl/blob/v1.31.0/docs/ai-gateway-custom-policy-ownership.md)を参照してください。この資源はkongctlではbetaであり、backendにもCustom Policy APIの対応が必要です。

## 1. Sourceの取得と認証

```sh
git clone --branch main https://github.com/picketfence-labs/konnect-cost-mgmt-tagging.git
```

```sh
cd konnect-cost-mgmt-tagging
```

```sh
git rev-parse HEAD
```

同じLuaと設定へ戻せるよう、commitを配備記録に残します。以降のコマンドはリポジトリrootで実行します。

```sh
kongctl version
```

既存の認証済みprofileを使うか、CLIの標準フローでログインします。

```sh
kongctl login --profile PROFILE_NAME
```

以降の`PROFILE_NAME`と`REGION`は、自分のprofile名とKonnectのregionに置き換えます。認証はkongctlの通常の設定で扱い、資格情報をYAMLへ書きません。

## 2. Streamingの宣言ファイルを準備する

```sh
mkdir -p local-config
```

```sh
cp deploy/streaming.yaml local-config/policy.yaml
```

planの前に、コピーしたファイルを編集します。

- `_external.id`を既存GatewayのUUIDへ変更します。
- `/home/example/repos`をクライアントが送るrepository rootへ変更します。`mode: repository`では、その直下の子名がProjectになります。例えば`/home/example/repos/atlas/src`なら`atlas-main`です。
- 必要な機能を選びます。例ではrepository規則を有効にし、Orca WorktreeとBotの機能は無効にしています。標準Orca Worktree配置を扱う場合は`orca_project`を有効にし、Botを扱う場合は規則も追加します。
- `global: true`を維持し、定義の`name`、schema名、instanceの`type`を揃えます。

このファイルはGit管理外なので、実環境のパスを公開sourceへ含めずに設定できます。`!file`は`../kong/plugins/cost-mgmt-tagging/handler.lua`と`schema.lua`を読みます。例と同じくmanifestをroot直下のディレクトリに置くか、配置に合わせて相対パスを直してください。後述の`--base-dir`は、repository内のこれらのファイルを参照可能にします。

設定全体と優先順は[POLICY](POLICY.ja.md#設定)を参照し、項目間の規則も確認してください。kongctlのplan成功だけではLua resolverの実行やclientパスの一致までは確認できません。宣言例のrepository専用設定は、任意で使うpackage builderが生成するOrca専用JSON instanceとは異なります。同じ配備へ両方を適用しません。

## 3. DPでPlugin Streamingを有効にする

既存のruntime設定を通して、対象DPへ次を追加します。

```yaml
environment:
  KONG_CUSTOM_PLUGIN_STREAMING_ENABLED: "on"
  KONG_UNTRUSTED_LUA: strict
```

これは環境変数の断片で、完全なCompose定義ではありません。CP接続、証明書、ライセンス、port、volume、他の設定は維持します。環境を変えた場合はDPを再起動又はrolloutしてください。既にStreamingが有効なら、このポリシー用のカスタムイメージは不要です。同じDPに設置済み`cost-mgmt-tagging`を重ねて読み込みません。

## 4. 宣言的なplanを確認して適用する

作成・更新用のplanを生成します。

```sh
kongctl --profile PROFILE_NAME --log-file /dev/null --no-telemetry plan --region REGION --mode apply --require-namespace cost-mgmt-tagging --base-dir "$(pwd)" -f local-config/policy.yaml --output-file local-config/plan.json
```

保存したplanを適用前に確認します。新規導入では、ポリシー定義とglobal instanceの作成が想定されます。既存Gatewayや無関係な資源の作成・更新・削除が含まれていないことを確認してください。更新時はschema、handler、設定、有効状態を全体で確認します。`apply`は作成・更新を行い、省略した資源を自動削除しません。

```sh
kongctl --profile PROFILE_NAME --log-file /dev/null --no-telemetry apply --region REGION --plan local-config/plan.json -o text
```

kongctlは定義を、その定義を使うinstanceより先に適用します。書込結果が不明な場合は未解決として扱い、現状を確認してから次のplanを作ります。

**既存定義には所有権の確認が必要です。** 名前が同じだけでは管理対象へ取り込めません。既存の定義やinstanceが未管理又は別namespaceなら、owner、完全な定義、labels、参照、復旧要件を確認してください。例を通すために予約済みの所有権metadataを上書きしません。Custom Policyのadoptionは別操作で、本書の新規導入手順では行いません。

## 5. 配備結果を確認する

同じ宣言入力に、意図した差分が残っていないことを確認します。

```sh
kongctl --profile PROFILE_NAME --log-file /dev/null --no-telemetry diff --region REGION --mode apply --require-namespace cost-mgmt-tagging --base-dir "$(pwd)" -f local-config/policy.yaml -o text
```

続いて、全対象DPが意図したCP config versionで`STATE_IN_SYNC`となったことを確認します。既存のDP状態画面又はnodes APIを使い、一覧取得時は全pageを確認してください。CPの差分解消とDP同期は別の確認です。

[最小クライアント構成](POLICY.ja.md#最小クライアント構成)では、DP同期を確認してから、旧Project lookupとランチャーによる独自Cost headerの生成を除去します。native情報と認証は維持し、接続・モデル・TLS等の固定設定は通常のクライアント設定へ置きます。新規client processで、起動時に注入された旧headerが残らないことを確認してください。除外したworkflow/Role/Issue等を別処理で補う必要はありません。

対応するクライアントから、既知の作業パス、明示Project、文脈不足の3条件で制御された要求を送ります。期待する結果は、それぞれProject導出、明示値維持、導出なしです。最初の条件がクライアントの明示値で隠れていないことも確認します。通常応答とstreaming終端は、利用イベントの保存と分けて確認してください。

request/session/timeを使って各イベントを対応付け、Project、model、認証主体、利用量を比較します。見つからないイベントは未照合であり、0使用量や保存成功にはしません。

### ランチャーのタグを外した後にclientを確認する

Policyの配備とclientの移行は分けて確認します。旧タグ生成を除去するときもnative情報、既存OAuth又はキー認証、TLSの信頼を維持します。固定の接続先とモデルは標準設定へ移し、導入済みclientに必要な認証adapterとruntime設定だけを残します。app-serverの起動にprofile選択を使う前に、その版が対応しているか確認してください。

新規processで通常のストリーミング応答、読み取りtool往復、実効既定モデルを確認し、保存イベントのProject・session・client・認証主体を照合します。元clientファイルを保全し、復旧が必要なら変更後の内容が一致するファイルだけを戻します。[参照環境の移行結果](POLICY.ja.md#参照環境のクライアント移行2026-12-08)に実測範囲を示します。汎用のlauncher installerではありません。

## 更新・無効化・復旧

同じYAMLを設定の正本として使います。featureや規則を編集するか、レビューしたsource版で参照先Luaを更新し、plan・確認・apply・検証を繰り返します。通常更新のために命令的helperへ切り替えません。

無効化する場合は、manifestの`policies[].enabled: false`を宣言し、確認したplanを適用します。戻す場合は`true`へ変更してplan/applyします。定義を残したまま、望む状態をYAMLで管理できます。

旧版へ戻す場合は、以前のレビュー済みmanifestと対応するLuaを復元し、新しいapply planを生成します。既存GatewayのUUIDとnamespaceは維持します。旧版がクライアントのProject入力を必要とする場合は、新resolverを無効にする前にその入力を戻してください。復旧後もDP同期、要求、イベントを確認します。

### schemaを別typeへ移す

定義の名前とinstalled/streamingの種別は変更できません。置き換える場合は別名の定義と一致するschema名を宣言し、instanceを新typeへ向けます。Luaも別ファイルにして`!file`で参照し、置換内容と参照関係を確認してから適用します。

旧・新instanceを一時的に重ねる場合は結果を一致させ、同優先度の実行順には依存しません。旧定義の削除を考える前に、参照をなくします。通常配備はapply modeなので、YAMLから消すだけでは資源は削除されません。このポリシーの片付けに、組織全体のsyncを使わないでください。

## カスタムDPイメージで配備する

**DP設置型**が必要な場合の代替方式です。共通Luaを使い、Streamingでhandlerを配布する代わりに自分のイメージへ含めます。どちらの方式でも定義とinstanceは宣言的に登録します。

[`docker/Dockerfile`](docker/Dockerfile)は、handler、schema、MITライセンスだけをbase imageへコピーします。rootの`.dockerignore`はbuild contextもこれらの入力とrecipeに限定し、資格情報、ローカル設定、試験証拠を除外します。

```dockerfile
ARG BASE_IMAGE=kong/kong-ai-gateway:2.3.2
FROM ${BASE_IMAGE}
USER root
COPY kong/plugins/cost-mgmt-tagging/handler.lua kong/plugins/cost-mgmt-tagging/schema.lua /usr/local/share/lua/5.1/kong/plugins/cost-mgmt-tagging/
COPY LICENSE /usr/local/share/licenses/cost-mgmt-tagging/LICENSE
ENV KONG_PLUGINS=bundled,cost-mgmt-tagging
USER kong
```

必要なbase imageを用意し、repository rootから構築します。

```sh
docker build --pull=false -f docker/Dockerfile -t cost-mgmt-tagging-dp:0.1.0 .
```

Gateway接続やprovider通信なしでmodule読込を確認します。

```sh
docker run --rm --pull never --network none --entrypoint /usr/local/openresty/bin/resty cost-mgmt-tagging-dp:0.1.0 -e 'local h=require("kong.plugins.cost-mgmt-tagging.handler"); assert(h.VERSION=="0.1.0" and type(h.rewrite)=="function"); print("policy module loaded")'
```

既存の配備定義を使い、全対象DPへこのイメージをrolloutします。接続設定と秘密はイメージの外で管理します。Dockerfileは`KONG_PLUGINS=bundled,cost-mgmt-tagging`を設定するため、他にも設置済みPluginを使っている場合は、それらを含む完全な一覧を指定してください。base imageのentrypointと起動コマンドは継承します。

設置型のmanifestを準備します。

```sh
cp deploy/installed.yaml local-config/policy.yaml
```

Streamingの手順と同じくGateway UUIDとProject規則を設定します。定義は`type: installed`とschemaを持ち、コードはイメージが提供するためhandler fieldを含めません。イメージのrollout後、同じ宣言的plan/apply/diffとDP・要求確認を行います。

2つのmanifestは代替です。同じ定義名で両方を適用せず、既存定義のtypeを`streaming`から`installed`へ変更しません。方式切替には、別の定義名と段階的なDP rolloutを計画してください。設置型の置換では、その新しいPlugin名の配下にLua moduleも必要です。同梱Dockerfileが設置するのは元の名前だけです。復旧時は旧イメージと対応する宣言設定を両方戻します。

## 失敗した段階で切り分ける

| 状況 | 確認すること |
|---|---|
| CLIが`custom_policies`を拒否する | kongctlの版と`kongctl explain ai_gateways.custom_policies`を確認する。旧版には必要な対応がない。 |
| `!file`を読めない | manifestからの相対パスと、`--base-dir`で指定したrepository境界を確認する。 |
| planで所有権の競合になる | namespaceと既存ownerを確認する。名前一致だけでadoptionはできない。 |
| CPは一致するが旧動作になる | 全DPの版・同期と、設置型ならイメージも確認する。 |
| Projectが付かない | 有効feature、client情報、[POLICY](POLICY.ja.md#制限と信頼境界)のパス規則を確認する。 |
| 応答は成功したがイベントを照合できない | 識別子と検索範囲を保全し、保存を別の未解決確認として扱う。 |

隔離した動作試験と配布物試験は[POLICY](POLICY.ja.md#テストの実行)を参照してください。配備後の要求確認を補うもので、それに代わる試験ではありません。
