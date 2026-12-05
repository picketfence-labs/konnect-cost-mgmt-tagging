# schemaの移行・復旧と実地確認

対象はKong AI Gateway 2.3.2のStreaming配信です。既存typeのschemaを上書きする方式ではなく、旧type/instanceを保持して別名の新typeへ移します。実装ソースは共通で、新しいaliasに合わせる変更はschemaのnameだけです。

## 配備前に保全するもの

- 旧typeのname/type/schema/handler、旧instanceのtype/config/global/enabled/condition/labels。
- handler/schemaのSHA-256、CP config version、全DPの版と同期状態。
- Project送信を移すランチャーの元bytes・hash・owner/mode。資格情報やlicenseは保全対象に含めません。
- 変更するrootと既存Project別名、新旧の正常要求、固定返答試験の終了方法。

一覧は全pageを取得します。nodes一覧が1件でもnext cursorを返す場合があり、`page[after]`で空の末尾pageまで確認します。部分取得やpendingを完了と扱いません。

## 別名定義を準備する

`dist/v0.1.0/streaming/custom-policy.json`のnameとschema内nameを、例えば`cost-mgmt-tagging-layouts`へ揃えます。handlerは変更しません。instanceのname/typeもaliasへ揃え、合意済みの配置規則をconfigへ設定します。公開例の実環境への流用や、既存認証・Modelの一括再適用はしません。

```sh
python3 -I -B scripts/validate_policy.py --definition alias-definition.json --policy alias-policy.json
```

`alias-definition.json`／`alias-policy.json`は運用者がレビューした実配備ファイルです。生成helperの`apply`は元の登録名を対象とするため、別名移行にそのまま使いません。既存kongctl認証で、対象Gatewayの`/custom-policies`へ定義、`/policies`へinstanceをそれぞれPOSTします。bodyはファイルで渡し、tokenを引数や保存ファイルへ出しません。

実際に使用したAPI経路は次の形です。`GATEWAY_ID`は対象UUID、各JSONは検査・保全したpayloadです。API成功だけでは反映完了にしません。

```sh
kongctl --log-file /dev/null --no-telemetry api post "/v1/ai-gateways/$GATEWAY_ID/custom-policies" --body-file alias-definition.json
kongctl --log-file /dev/null --no-telemetry api post "/v1/ai-gateways/$GATEWAY_ID/policies" --body-file alias-policy.json
```

有効状態の変更は、取得したname/display_name/type/global/configとcondition/labelsを保持し、enabledだけを変えたpayloadをPUTします。`POLICY_ID`はその都度照合した旧又は新のinstance IDです。

```sh
kongctl --log-file /dev/null --no-telemetry api put "/v1/ai-gateways/$GATEWAY_ID/policies/$POLICY_ID" --body-file reviewed-toggle.json
```

```sh
kongctl --log-file /dev/null --no-telemetry api get "/v1/ai-gateways/$GATEWAY_ID/policies/$POLICY_ID"
kongctl --log-file /dev/null --no-telemetry api get "/v1/ai-gateways/$GATEWAY_ID/nodes"
```

nodesのnextがある場合は次のpageも取得し、全DPのstate/versionをCP config versionと照合します。readbackで差が出た時にwriteを自動再送しません。

CPは省略した任意projectをnullへ正規化する場合があります。非fixed規則の省略projectだけがnullになったことを確認し、他のfield/source/scopeが完全一致することを照合します。任意の差を正規化として隠しません。

## 切替の順序

1. 新type/instanceを作成し、旧instanceを有効のまま保持する。
2. CP保存hash/configと全DPのSTATE_IN_SYNC・同じconfig versionを確認する。
3. 両有効の状態で既存Project優先・標準Worktreeを確認する。同じ優先度の実行順へ依存しないよう、新旧が異なるProjectを生成する規則をこの段階へ入れない。今回の固定別名は標準Worktreeに重ならない配置を対象とした。
4. 検証済みの配置だけ、ランチャーのProject送信を解除する。元hash/owner/mode一致を条件にatomic replaceし、他タグ・認証・モデルを維持する。既存起動中sessionは起動時設定を保持するので、専用の新しいChatで反映を確認する。
5. 旧instanceを無効にし、DP同期を待つ。pending中の要求は切替過渡期として区別し、同期完了後の要求で新しい版だけの結果を照合する。
6. 実Orcaの固定返答とCost保存を、native session/request ID/timeで結び付ける。入口Projectなしは専用processの実argv又は限定したlocal boolean確認で証明する。Gatewayへ会話やpathを診断送信しない。

Costイベントは応答成功と別に確認します。イベント未到着を0件の成功へ置き換えず、取得範囲と未確認を記録します。cwdなし補助要求、未対応client版、任意配置のGit rootやbranch判定の保証には広げません。

## 旧版へ復旧する

1. 旧instanceを有効にし、DP同期を確認する。
2. 旧版が導出できない配置について、ランチャーを保全した元bytesへ戻す。現在hashが候補hashと一致しなければ、他者変更を上書きせず停止する。
3. 新instanceを無効化し、CP/DP同期を確認する。
4. 旧ランチャーを読む新しい専用Chatで、Project入力の復旧とCost保存を確認する。

新ランチャーで起動済みのprocessへ、元のProject設定が自動注入されるわけではありません。復旧後も同じprocessを使い続ける場合の制約を記録し、利用者の既存Chatを勝手に停止しません。戻す時は新有効→DP同期→ランチャー候補再適用→旧無効→DP同期の順です。

旧type/instanceは復旧用に残せます。削除する場合だけ、参照解除・全DP反映・保存した復旧先の再確認後に別の削除操作として扱います。今回の移行では旧typeを削除していません。

## 確認済みの範囲

別名schemaと実配置規則を配備前validatorで検査し、隔離2.3.2/strictで旧のみ→両有効→新のみ→旧復旧→再適用の70合成要求を確認しました。実Orcaではmain・通常repoのClaude/Codexと、既存Botの専用Codex Chatを固定返答で確認し、DP同期後の5sessionすべてのProject保存を照合しました。旧版・元ランチャーへ戻し、新しい専用Chatの実Project引数と保存の復旧も確認しています。

Botは専用Chatへの手動入力で、定期scheduler全体の試験ではありません。メール返信の成否とは分け、専用Chatの固定返答とCost保存を照合しています。元の単発未到着因果・全環境の83定義受入・性能SLO・全補助要求のProject保証とは分けます。
