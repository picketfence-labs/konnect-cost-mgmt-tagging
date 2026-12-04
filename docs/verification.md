# 検証記録

この文書は実装の確認範囲を示します。83件のケース定義を、全件合格したと報告するものではありません。実測原本は`test-results/`へ保存し、実環境のIDや個別設定を公開資料へ転記しません。

## 確認済みの範囲

| 検証 | 結果 | 境界 |
|---|---|---|
| 設定・要求契約 | 63件合格 | 2.3.2の実スキーマと本物handlerを使用。要求PDKは模擬。 |
| 将来featureの独立性 | EXT-01合格 | harness内だけでdoubleを注入。製品featureや設定は追加していない。 |
| 重要な不具合の検出 | 3変異を検出 | 既存Project優先、nested Worktree、feature無効を故意に壊し、対応ケースが失敗することを確認。 |
| 実Kong・Streaming形式 | 59ケース群合格 | DB-less・実PDK・strict・既存Attributionとcapture adapter。CP配信や本物AI Proxy全体の代替ではない。 |
| 実Kong・DP設置形式 | 59ケース群合格 | 生成ソースアーカイブから実際にLuaRocks設置して実行。 |
| 大きな本文・SSE | 上記に32MiBの有効／無効／既存ProjectとSSEを含む | 本文MD5とSSE開始／終了を確認。上限前後、全ツール往復、切断、性能SLOは別。 |
| 配布物 | 共通ソース・MIT・version・hash・rock形式を確認 | `.src.rock`直接導入は`unzip`前提のため未実行。 |
| 再生成 | 同じソースから同じ成果物hashを確認 | 正式Releaseの公開はまだ行っていない。 |
| Local AI GatewayのStreaming配信 | 新typeとglobal Policyを追加し、DPの同期を確認 | 既設Attribution・認証・既存Modelは変更しない。 |
| Local AI Gatewayの合成要求 | 両client計8要求で200、Projectと本文MD5が一致 | 外部プロバイダーではなく、Docker内部の一時模擬上流を使用。 |
| 保存Costイベント | 同じ8 request IDに対するProjectと記録費用0を照合 | 最初の照会失敗・未到着を成功扱いせず、修正した照会と到着待ちで確認。 |
| 初回配備の復旧 | 追加Policyの無効化→再有効化、CP保存とDP同期を確認 | 既存認証経路は両段階で401。handler二版更新の試験とは区別する。 |
| Codex native sessionの補足 | 正しいメタデータを持つ2要求は200、保存1件でsession一致 | 通常要求側の保存1件は未到着。追加要求で無制限に追わず、未照合として残す。 |

## ケース定義との関係

`tests/cases.json`の`not_run`は定義の初期状態として保持し、実測結果は別ファイルへ記録します。実装に合わせて期待Project、config、case IDを変更していません。

Codex合成入力の`session_id`ヘッダーは、既存Attributionが受ける`session-id`又はメタデータ内の`session_id`と異なっていました。独立の既存仕様を確認して入力表記を補正しました。この変更でProjectの期待値は変えていません。元の入力でsessionが欠測だった結果も、Policyによるnative情報の消失とは区別します。

実地検証用のModel／Provider／コンテナは撤去済みです。本PolicyはLocal AI Gateway上で有効な開発版として残しています。通常利用のランチャー設定は変更しておらず、既存Project付き要求は優先して維持します。

## 継続して検証する範囲

- GW-04の上限B前後と拒否時の比較全体。
- GW-05の全SSE列、ツール往復、切断・上流エラーの組合せ。
- GW-06の実clientの全ライフサイクル、GW-07の実環境での並行負荷。
- GW-08の診断ログの全異常系、GW-09のRSS・TTFT・CPUの定量比較。
- STR-02の不正成果物の隔離配備検証、UPD-01／UPD-02の二版更新・復旧全体、MODE-01の方式切替。

これらは未実行又は部分確認のため、正式リリースの受入時に記録を補います。先行調査のfixture合格を、この実装の未実行ケースへ転記しません。

## 実地検証の終了条件

一時的なProvider、Model、模擬上流は、保存照合後に撤去します。CP側の参照解除だけでなくDP同期とコンテナ停止も確認します。本Policyは適用状態を別に記録し、試験資源と一緒に無断で削除しません。

生の要求本文、資格情報、実環境のresource ID、個人のpathを公開の結果ファイルへ追加しません。Gatewayライセンス値の取得や新しい購読資格情報の登録は、この検証では行っていません。
