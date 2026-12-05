"""両配布方式の配備前validatorと不正設定の実行時動作を検証する。"""
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent


def main():
    cases = json.loads((ROOT / 'tests/layout-project-cases.json').read_text())['cases']
    plugin = ROOT / 'kong/plugins/cost-mgmt-tagging'
    reports = []
    for mode in ['streaming', 'installed']:
        with tempfile.TemporaryDirectory(prefix='tagging-preflight-cases-') as directory:
            folder = Path(directory)
            definition = {'name': 'cost-mgmt-tagging', 'type': mode,
                          'schema': (plugin / 'schema.lua').read_text()}
            if mode == 'streaming':
                definition['handler'] = (plugin / 'handler.lua').read_text()
            (folder / 'definition.json').write_text(json.dumps(definition))
            entries = []
            for case in cases:
                entries.append({'id': case['id'], 'valid': case['kind'] == 'request',
                                'config': case['config']})
                policy = {'type': 'cost-mgmt-tagging', 'global': True, 'config': case['config']}
                (folder / (case['id'] + '.json')).write_text(json.dumps(policy))
            (folder / 'expectations.json').write_text(json.dumps(entries))
            command = ['docker', 'run', '--rm', '--pull', 'never', '--network', 'none',
                       '-v', str(ROOT) + ':/repo:ro', '-v', str(folder) + ':/inputs:ro',
                       '--entrypoint', '/usr/local/openresty/bin/resty', 'kong/kong-ai-gateway:2.3.2',
                       '/repo/tests/preflight-cases.lua']
            run = subprocess.run(command, capture_output=True, text=True)
            rows = [line for line in run.stdout.splitlines() if line.startswith('{')]
            if not rows:
                raise SystemExit(run.stderr[-1800:])
            report = json.loads(rows[-1]); report['mode'] = mode; report['exit_code'] = run.returncode
            reports.append(report)
            print(mode + ': ' + str(report['total'] - report['failed']) + '/' + str(report['total']))
    output = ROOT / 'test-results/preflight.json'
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(reports, ensure_ascii=False, indent=2) + '\n')
    if any(report['failed'] or report['exit_code'] for report in reports):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
