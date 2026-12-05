"""重要な要件違反を契約ケースが検出することを、一時コピーで確認する。"""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent


def main():
    original = (ROOT / 'kong/plugins/cost-mgmt-tagging/handler.lua').read_text()
    mutations = [
        ('existing-project', 'if kong.request.get_header("ai-cost-project") ~= nil then return end',
         'if false then return end', 'EX-'),
        ('nested-worktree', '  return name\nend', '  return path:match("([^/]+)$")\nend', 'CLA-02'),
        ('feature-switch', 'if (rule.enabled and rule.enabled(conf)) or (not rule.enabled and conf.features[rule.key] == true) then', 'if true then', 'SW-'),
        ('root-boundary', 'path:sub(1, #rule.root + 1) == rule.root .. "/"',
         'path:sub(1, #rule.root) == rule.root', 'LAY-'),
        ('longest-root', '#rule.root > length', '#rule.root < length', 'LAY-'),
        ('duplicate-root', 'if seen[rule.root] then', 'if false then', 'LAY-'),
    ]
    results = []
    for name, before, after, required_case in mutations:
        if original.count(before) != 1:
            raise SystemExit(name + ': 変更対象が一意ではありません。試験をレビューしてください。')
        with tempfile.TemporaryDirectory(prefix='tagging-mutation-') as temporary:
            target = Path(temporary)
            for folder in ['tests', 'kong']:
                shutil.copytree(ROOT / folder, target / folder)
            (target / 'kong/plugins/cost-mgmt-tagging/handler.lua').write_text(original.replace(before, after, 1))
            command = ['docker', 'run', '--rm', '--pull', 'never', '--network', 'none',
                       '-v', str(target) + ':/repo:ro', '--entrypoint', '/usr/local/openresty/bin/resty',
                       'kong/kong-ai-gateway:2.3.2', '/repo/tests/contract.lua', '/repo']
            run = subprocess.run(command, capture_output=True, text=True)
            lines = [line for line in run.stdout.splitlines() if line.startswith('{')]
            if not lines:
                raise SystemExit(name + ': 契約harnessが開始できず、検出成功とは扱えません。')
            report = json.loads(lines[-1])
            failed = [c['case_id'] for c in report['results'] if c['status'] == 'fail']
            detected = run.returncode != 0 and report['failed'] > 0 and any(c.startswith(required_case) for c in failed)
            results.append({'mutation': name, 'detected': detected, 'failed_cases': failed})
            print(name + ': ' + ('検出' if detected else '未検出'))
    output = ROOT / 'test-results/mutations.json'
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
    if not all(r['detected'] for r in results): raise SystemExit(1)


if __name__ == '__main__':
    main()
