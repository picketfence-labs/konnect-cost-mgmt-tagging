"""unzipを備えた既存試験imageでsrc.rockを直接導入する。"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--image', required=True,
                        help='2.3.2にunzipだけを追加した、事前構築済みのローカルimage')
    args = parser.parse_args()
    rock = ROOT / 'dist/v0.1.0/kong-plugin-cost-mgmt-tagging-0.1.0-1.src.rock'
    command = r'''set -eu
luarocks install --deps-mode none --tree /tmp/package-rocks /release/kong-plugin-cost-mgmt-tagging-0.1.0-1.src.rock >/tmp/package-install.log 2>&1 || { cat /tmp/package-install.log; exit 1; }
cmp /tmp/package-rocks/share/lua/5.1/kong/plugins/cost-mgmt-tagging/handler.lua /repo/kong/plugins/cost-mgmt-tagging/handler.lua
cmp /tmp/package-rocks/share/lua/5.1/kong/plugins/cost-mgmt-tagging/schema.lua /repo/kong/plugins/cost-mgmt-tagging/schema.lua
/usr/local/openresty/bin/resty -e 'package.path="/tmp/package-rocks/share/lua/5.1/?.lua;"..package.path; local h=require("kong.plugins.cost-mgmt-tagging.handler"); assert(h.VERSION=="0.1.0" and type(h.rewrite)=="function"); print("package-loaded")'
'''
    result = subprocess.run([
        'docker', 'run', '--rm', '--pull', 'never', '--network', 'none',
        '-v', str(ROOT) + ':/repo:ro', '-v', str(rock.parent) + ':/release:ro',
        '--entrypoint', '/bin/sh', args.image, '-c', command,
    ], text=True, capture_output=True)
    image_id = subprocess.run(['docker', 'image', 'inspect', '--format', '{{.Id}}', args.image],
                              text=True, capture_output=True, check=True).stdout.strip()
    report = {'case_id': 'PKG-02', 'status': 'pass' if result.returncode == 0 else 'fail',
              'image': args.image, 'image_id': image_id, 'network': 'none',
              'rock_sha256': hashlib.sha256(rock.read_bytes()).hexdigest(),
              'handler_sha256': hashlib.sha256((ROOT / 'kong/plugins/cost-mgmt-tagging/handler.lua').read_bytes()).hexdigest(),
              'exit_code': result.returncode,
              'scope': 'src.rockの直接導入・両Luaファイルの一致・handlerロード。実Gateway動作は別試験。'}
    target = ROOT / 'test-results/package.json'
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    if result.returncode:
        print((result.stdout + result.stderr)[-1800:])
        raise SystemExit(result.returncode)
    print('PKG-02: src.rock直接導入・同一source・handlerロード合格')


if __name__ == '__main__':
    main()
