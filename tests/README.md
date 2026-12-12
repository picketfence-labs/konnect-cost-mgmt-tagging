# Test definitions and runners

[English test guide](../POLICY.md#run-the-tests) | [日本語のテスト手順](../POLICY.ja.md#テストの実行)

Read [POLICY](../POLICY.md) for the processing contract, test layers, recorded results, and limitations. Use the [case catalog](../docs/test-cases.md) to locate exact inputs and expectations. [INSTRUCTION](../INSTRUCTION.md) lists Docker, client, package-image, and authentication prerequisites.

`cases.json` holds the original contract and integration scenarios. `codex-body-cases.json`, `claude-system-cases.json`, and `layout-project-cases.json` add regression inputs. Definitions retain `not_run`; actual evidence belongs in ignored `test-results/`. Synthetic requests must not contain real credentials or conversation content.

The project actions are `set` (write one derived value), `preserve` (keep existing values and skip extraction), and `none` (add no project). `body_read: forbidden` prohibits the relevant request-body API call. `allowed` permits it without prescribing an implementation-specific call count. Completed writes and attempted writes are counted separately when an injected exception occurs.

日本語では[POLICY](../POLICY.ja.md)で処理と試験範囲、[ケース一覧](../docs/test-cases.ja.md)で入力と期待値、[INSTRUCTION](../INSTRUCTION.ja.md)で実行前提を確認してください。定義の`not_run`を合格結果へ書き換えず、実行記録と分けます。実資格情報や会話本文はfixtureへ含めません。
