"""生成済みPolicyの差分確認・適用・状態取得。認証値を表示/保存しない。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import uuid

ROOT = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['plan', 'apply', 'status', 'disable', 'enable'])
    parser.add_argument('--gateway-id', required=True)
    parser.add_argument('--release', type=Path, default=ROOT / 'dist/v0.1.0')
    parser.add_argument('--credential-env', default='KONNECT_PAT')
    parser.add_argument('--region', default='us')
    args = parser.parse_args()
    try:
        args.gateway_id = str(uuid.UUID(args.gateway_id))
    except ValueError:
        parser.error('gateway-idはUUIDで指定してください')
    env = os.environ.copy()
    if args.credential_env in env:
        env['KONGCTL_DEFAULT_KONNECT_PAT'] = env[args.credential_env]
    base = ['kongctl', '--log-file', '/dev/null', '--no-telemetry', 'api']
    route = '/v1/ai-gateways/' + args.gateway_id

    def api(method, endpoint, body=None):
        command = base + [method, route + endpoint, '--region', args.region]
        if body is not None: command += ['--body-file', str(body)]
        result = subprocess.run(command, env=env, text=True, capture_output=True)
        if result.returncode:
            raise SystemExit(result.stderr or 'API操作に失敗しました。結果を確認してから再実行してください。')
        return json.loads(result.stdout) if result.stdout.strip() else None

    def listing(path):
        response = api('get', path)
        if response.get('meta', {}).get('page', {}).get('next'):
            raise SystemExit('一覧に次pageがあります。全件を確認できるまで適用しません。')
        return response['data']

    desired = json.loads((args.release / 'streaming/custom-policy.json').read_text())
    policy = json.loads((args.release / 'streaming/policy.json').read_text())
    if not (desired['name'] == policy['name'] == policy['type'] == 'cost-mgmt-tagging'):
        raise SystemExit('このhelperの対象はcost-mgmt-taggingだけです')
    types = [x for x in listing('/custom-policies') if x['name'] == desired['name']]
    policies = [x for x in listing('/policies') if x['name'] == policy['name']]
    if len(types) > 1 or len(policies) > 1: raise SystemExit('同名の対象が一意ではありません')
    current_type, current_policy = (types[0] if types else None), (policies[0] if policies else None)
    same = current_type is not None and all(current_type.get(k) == desired[k] for k in ['name', 'type', 'schema', 'handler'])
    summary = {'gateway_id': args.gateway_id, 'type_exists': bool(current_type),
               'type_matches': same, 'policy_exists': bool(current_policy),
               'policy_enabled': current_policy.get('enabled') if current_policy else None,
               'handler_sha256': hashlib.sha256(desired['handler'].encode()).hexdigest()}
    if args.action in ['plan', 'status']:
        print(json.dumps(summary, ensure_ascii=False, indent=2)); return
    subprocess.run(['python3', '-I', '-B', str(ROOT / 'scripts/verify_release.py'), str(args.release)], check=True)
    if current_type and not same:
        raise SystemExit('既存typeが別の内容です。自動上書きせず、更新差分と旧版を確認してください。')
    if current_policy and (current_policy.get('type') != desired['name'] or current_policy.get('global') is not True):
        raise SystemExit('既存Policyのtype/scopeが異なります。変更しません。')
    expected_config = policy['config'] if args.action == 'apply' else current_policy['config'] if current_policy else None
    if args.action == 'apply' and current_policy and current_policy.get('config') != expected_config:
        raise SystemExit('既存Policy設定が異なります。自動上書きせず差分を確認してください。')
    if args.action == 'apply' and current_policy and current_policy.get('condition') != policy.get('condition'):
        raise SystemExit('既存Policyのconditionが異なります。自動変更しません。')
    if args.action == 'apply':
        subprocess.run(['python3', '-I', '-B', str(ROOT / 'scripts/validate_policy.py'), '--definition', str(args.release / 'streaming/custom-policy.json'), '--policy', str(args.release / 'streaming/policy.json')], check=True)
        if not current_type: api('post', '/custom-policies', args.release / 'streaming/custom-policy.json')
        if not current_policy: api('post', '/policies', args.release / 'streaming/policy.json')
    else:
        if not current_policy: raise SystemExit('対象Policyがありません')
        payload = {k: current_policy[k] for k in ['name', 'display_name', 'type', 'global', 'config']}
        for optional in ['condition', 'labels']:
            if current_policy.get(optional) is not None:
                payload[optional] = current_policy[optional]
        payload['enabled'] = args.action == 'enable'
        output = ROOT / 'test-results/policy-toggle.json'
        output.parent.mkdir(exist_ok=True)
        output.write_text(json.dumps(payload, ensure_ascii=False) + '\n')
        api('put', '/policies/' + current_policy['id'], output)
    after_type = [x for x in listing('/custom-policies') if x['name'] == desired['name']][0]
    after_policy = [x for x in listing('/policies') if x['name'] == policy['name']][0]
    if not all(after_type.get(k) == desired[k] for k in ['name', 'type', 'schema', 'handler']):
        raise SystemExit('保存されたtypeが一致しません')
    if after_policy.get('config') != expected_config:
        raise SystemExit('保存されたPolicy設定が一致しません')
    if args.action in ['disable', 'enable'] and after_policy['enabled'] != (args.action == 'enable'):
        raise SystemExit('有効状態の保存値が一致しません')
    if current_policy and after_policy.get('condition') != current_policy.get('condition'):
        raise SystemExit('conditionの保存値が変わりました')
    summary.update({'type_id': after_type['id'], 'policy_id': after_policy['id'],
                    'policy_enabled': after_policy['enabled'], 'cp_readback': True,
                    'dp_verification': '要求とDP同期を別途確認してください'})
    output = ROOT / 'test-results/deployment.json'
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
