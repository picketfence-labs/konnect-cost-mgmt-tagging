"""既存AI Gateway image内で契約ケースを実行し、実測結果を保存する。"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--image', default='kong/kong-ai-gateway:2.3.2')
    args = parser.parse_args()
    subprocess.run([sys.executable, '-I', '-B', str(ROOT / 'tests/validate_cases.py')], check=True)
    result = subprocess.run([
        'docker', 'run', '--rm', '--pull', 'never', '--network', 'none',
        '-v', str(ROOT) + ':/repo:ro', '--entrypoint', '/usr/local/openresty/bin/resty',
        args.image, '/repo/tests/contract.lua', '/repo',
    ], text=True, capture_output=True)
    lines = [line for line in result.stdout.splitlines() if line.startswith('{')]
    if not lines:
        print('契約試験を開始できませんでした:\n' + result.stderr, file=sys.stderr)
        return result.returncode or 1
    report = json.loads(lines[-1])
    report['environment'] = {'image': args.image, 'network': 'none', 'request_pdk': 'mock'}
    report['tested_commit'] = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT,
                                               text=True, capture_output=True, check=True).stdout.strip()
    report['working_tree_dirty'] = bool(subprocess.run(['git', 'status', '--porcelain'], cwd=ROOT,
                                                       text=True, capture_output=True, check=True).stdout.strip())
    report['artifact_hashes'] = {
        name: hashlib.sha256((ROOT / 'kong/plugins/cost-mgmt-tagging' / name).read_bytes()).hexdigest()
        for name in ['handler.lua', 'schema.lua']
    }
    report['case_definition_sha256'] = hashlib.sha256((ROOT / 'tests/cases.json').read_bytes()).hexdigest()
    report['regression_definition_sha256'] = {name: hashlib.sha256((ROOT / 'tests' / name).read_bytes()).hexdigest()
        for name in ['codex-body-cases.json', 'claude-system-cases.json', 'layout-project-cases.json']}
    report['harness_sha256'] = hashlib.sha256((ROOT / 'tests/contract.lua').read_bytes()).hexdigest()
    output = ROOT / 'test-results/contract.json'
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(f'契約試験: {report["total"] - report["failed"]}/{report["total"]}件合格。結果: {output}')
    for case in report['results']:
        if case['status'] != 'pass':
            print(case['case_id'] + ': ' + case.get('error', '失敗'))
    print('EXT-01: ' + report['extension']['status'])
    return result.returncode or (1 if report['failed'] else 0)


if __name__ == '__main__':
    raise SystemExit(main())
