"""ケース定義の整合性だけを検査する。Policyの動作試験は実行しない。"""
import json
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / 'tests'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_request(request):
    if set(request) == {'fixture'}:
        path = (TESTS / request['fixture']).resolve()
        require(path.is_relative_to(TESTS / 'fixtures'), '入力参照がfixturesの範囲外です')
        request = json.loads(path.read_text())
    require(set(request) == {'method', 'path', 'headers', 'body'}, '要求の項目が不正です')
    require(isinstance(request['method'], str), 'methodは文字列が必要です')
    require(isinstance(request['path'], str), 'pathは文字列が必要です')
    require(isinstance(request['body'], str), 'bodyは送信前のbyte列へ変換する文字列が必要です')
    require(isinstance(request['headers'], list), 'headersは重複を維持する配列が必要です')
    for header in request['headers']:
        require(isinstance(header, list) and len(header) == 2, 'headerは名前と値の組が必要です')
        require(all(isinstance(value, str) for value in header), 'headerの名前と値は文字列が必要です')


def main():
    catalog = json.loads((TESTS / 'cases.json').read_text())
    require(catalog['format_version'] == 1, '未対応のケース形式です')
    requirements = catalog['requirements']
    cases = catalog['cases'] + catalog['integration_cases'] + json.loads((TESTS / 'layout-project-cases.json').read_text())['cases']
    ids = [case['id'] for case in cases]
    require(len(ids) == len(set(ids)), 'ケースIDが重複しています')
    covered = set()
    for case in cases:
        prefix = case['id'] + ': '
        require(re.fullmatch(r'[A-Z]+-\d{2}', case['id']), prefix + 'ID形式が不正です')
        require(case['title'].strip(), prefix + '説明がありません')
        require(case['status'] == 'not_run', prefix + '定義の状態を動作合格へ変更しないでください')
        require(case['requirements'], prefix + '対応要件がありません')
        for ref in case['requirements']:
            require(ref in requirements, prefix + '存在しない要件です: ' + ref)
            covered.add(ref)
        if case['kind'] == 'request':
            require(len(case['requests']) == len(case['expected']) > 0, prefix + '入力と期待値の数が違います')
            for request, result in zip(case['requests'], case['expected']):
                validate_request(request)
                action = result['project_action']
                require(action in {'set', 'preserve', 'none'}, prefix + '未知の期待動作です')
                require(result['body_read'] in {'allowed', 'forbidden'}, prefix + '本文観測条件が不正です')
                require(result['project_write_calls'] == (1 if action == 'set' else 0), prefix + '書込回数が不整合です')
                require(result['body_bytes'] == result['other_headers'] == 'unchanged', prefix + '入力不変の条件がありません')
                require(result['policy_response_exit_calls'] == 0, prefix + '応答を終了しない条件がありません')
                require(result['uncaught_exception'] is False, prefix + '未捕捉例外を出さない条件がありません')
                if action == 'set':
                    require(isinstance(result['project_value'], str) and result['project_value'], prefix + '出力期待値がありません')
                if action == 'preserve':
                    require(isinstance(result['project_values'], list), prefix + '既存値の期待値がありません')
                    require(result['body_read'] == 'forbidden' and result['worktree_extraction_calls'] == 0,
                            prefix + '既存Projectの解析スキップ条件がありません')
        elif case['kind'] == 'configuration':
            require(case['expected'] == {'valid': False, 'request_sent': False}, prefix + '設定拒否条件が不整合です')
        elif case['kind'] == 'integration':
            for key in ['environment', 'steps', 'expected', 'evidence', 'cleanup']:
                require(case[key], prefix + key + 'がありません')
        else:
            raise ValueError(prefix + '未知のケース種別です')
    require(covered == set(requirements), '未対応の要件があります: ' + ','.join(set(requirements) - covered))
    document = (ROOT / 'docs' / 'test-cases.md').read_text()
    documented = re.findall(r'\| `([A-Z]+-\d{2})` \|', document)
    require(set(documented) == set(ids) and len(documented) == len(ids), '文書のケース一覧とJSONが一致しません')
    for fixture in (TESTS / 'fixtures').glob('*.json'):
        request = json.loads(fixture.read_text())
        validate_request(request)
        json.loads(request['body'])
    template = json.loads((TESTS / 'results.template.json').read_text())
    require(template['results'] == [], '結果テンプレートへ合格実績を混入しないでください')
    print(f'定義検査OK: 契約{len(cases)-len(catalog["integration_cases"])}件（追加layoutを含む）、統合{len(catalog["integration_cases"])}件、要件{len(requirements)}件。この検査はPolicyを実行しません。')


if __name__ == '__main__':
    try:
        main()
    except (KeyError, TypeError, ValueError, OSError) as error:
        print('定義検査失敗: ' + str(error), file=sys.stderr)
        raise SystemExit(1)
