"""実Kong/PDK/strictで両配布形式を隔離検証する。実DPは変更しない。"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent

UPSTREAM = r'''
server {
 listen 127.0.0.1:18080;
 location / {
  content_by_lua_block {
   ngx.req.read_body()
   local body=ngx.req.get_body_data()
   if not body then error("fixture body not in buffer") end
   ngx.header["X-Fixture-Body-MD5"]=ngx.md5(body)
   ngx.header["X-Fixture-Upstream-Project"]=ngx.req.get_headers()["ai-cost-project"] or ""
   if ngx.req.get_headers()["x-fixture-sse"] then
    ngx.header.content_type="text/event-stream"
    ngx.print('event: message_start\ndata: {"type":"message_start"}\n\n'); ngx.flush(true)
    ngx.sleep(0.01)
    ngx.print('event: message_stop\ndata: {"type":"message_stop"}\n\n')
   else ngx.header.content_type="application/json"; ngx.print('{"ok":true}') end
  }
 }
}
'''

RUN = '''set -eu
export KONG_DATABASE=off KONG_DECLARATIVE_CONFIG=/fixture/config.json KONG_PREFIX=/tmp/tagging-kong
export KONG_PROXY_LISTEN=127.0.0.1:8000 KONG_ADMIN_LISTEN=127.0.0.1:8001 KONG_STATUS_LISTEN=off
export KONG_ANONYMOUS_REPORTS=off KONG_VITALS=off KONG_NGINX_WORKER_PROCESSES=1 KONG_UNTRUSTED_LUA=strict
export KONG_CUSTOM_PLUGIN_STREAMING_ENABLED=on KONG_NGINX_HTTP_INCLUDE=/fixture/upstream.conf
export KONG_NGINX_HTTP_CLIENT_MAX_BODY_SIZE=32m KONG_NGINX_HTTP_CLIENT_BODY_BUFFER_SIZE=32m
export KONG_LUA_PACKAGE_PATH='/tmp/tagging-rocks/share/lua/5.1/?.lua;/fixture/?.lua;;'
export KONG_PLUGINS=bundled,fixture-evidence
if [ "$FIXTURE_MODE" = installed ]; then
 mkdir /tmp/tagging-source
 tar -xzf /release/konnect-cost-mgmt-tagging-0.1.0.tar.gz -C /tmp/tagging-source
 (cd /tmp/tagging-source/konnect-cost-mgmt-tagging-0.1.0; luarocks make --deps-mode none --tree /tmp/tagging-rocks kong-plugin-cost-mgmt-tagging-0.1.0-1.rockspec) >/tmp/fixture-package.log 2>&1
 export KONG_PLUGINS="$KONG_PLUGINS,cost-mgmt-tagging"
fi
if [ "$FIXTURE_ATTRIBUTION" = yes ]; then export KONG_PLUGINS="$KONG_PLUGINS,ai-cost-attribution"; fi
mkdir -p "$KONG_PREFIX"
trap 'kong stop >/dev/null 2>&1 || true' EXIT
kong start >/tmp/fixture-start.log 2>&1 || { tail -n 40 /tmp/fixture-start.log; exit 1; }
/usr/local/openresty/bin/resty /repo/tests/gateway-client.lua
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--image', default='kong/kong-ai-gateway:2.3.2')
    parser.add_argument('--attribution-handler', type=Path)
    parser.add_argument('--attribution-schema', type=Path)
    args = parser.parse_args()
    if bool(args.attribution_handler) != bool(args.attribution_schema):
        parser.error('Attributionのhandler/schemaは両方指定してください')
    subprocess.run(['python3', '-I', '-B', str(ROOT / 'scripts/build_release.py')], check=True)
    reports = []
    for mode in ['streaming', 'installed']:
        with tempfile.TemporaryDirectory(prefix='tagging-gateway-') as temporary:
            mount = Path(temporary)
            (mount / 'upstream.conf').write_text(UPSTREAM)
            (mount / 'run.sh').write_text(RUN)
            evidence = mount / 'kong/plugins/fixture-evidence'
            evidence.mkdir(parents=True)
            (evidence / 'schema.lua').write_text('return {name="fixture-evidence",fields={{config={type="record",fields={{revision={type="string"}}}}}}}\n')
            capture = 'require("kong.plugins.ai-proxy-advanced.filters.capture-cost-tags"):run({})' if args.attribution_handler else ''
            (evidence / 'handler.lua').write_text('''return {PRIORITY=750,VERSION="0.1.0",rewrite=function(self,conf)
 kong.ctx.shared.fixture_before=kong.request.get_header("ai-cost-project") or ""
 kong.ctx.shared.fixture_revision=conf.revision
 kong.ctx.shared.fixture_sandbox=kong.configuration.untrusted_lua
end,access=function(self,conf) ''' + capture + ' end}\n')
            plugins = [
                {'name': 'cost-mgmt-tagging', 'config': {'client': 'all', 'features': {'orca_project': True}}},
                {'name': 'fixture-evidence', 'config': {'revision': '0'}},
                {'name': 'post-function', 'config': {'header_filter': ['''
kong.response.set_header("X-Fixture-Before-Attribution",kong.ctx.shared.fixture_before or "")
kong.response.set_header("X-Fixture-Revision",kong.ctx.shared.fixture_revision or "")
kong.response.set_header("X-Fixture-Sandbox",kong.ctx.shared.fixture_sandbox or "")
kong.response.set_header("X-Fixture-Tags",require("cjson.safe").encode(kong.ctx.shared.ai_cost_tags or {}))
''']}},
            ]
            if args.attribution_handler:
                attribution = mount / 'kong/plugins/ai-cost-attribution'
                attribution.mkdir(parents=True)
                shutil.copyfile(args.attribution_handler, attribution / 'handler.lua')
                shutil.copyfile(args.attribution_schema, attribution / 'schema.lua')
                plugins.append({'name': 'ai-cost-attribution', 'config': {'integrations': ['codex', 'claude-code'], 'headers': [], 'prefixes': [], 'operator_tags': {}, 'group_patterns': []}})
            config = {'_format_version': '3.0', 'services': [{'name': 'fixture', 'url': 'http://127.0.0.1:18080', 'routes': [{'name': 'fixture', 'paths': ['/fixture'], 'protocols': ['http', 'https']}]}], 'plugins': plugins}
            if mode == 'streaming':
                config['custom_plugins'] = [{'name': 'cost-mgmt-tagging',
                    'schema': (ROOT / 'kong/plugins/cost-mgmt-tagging/schema.lua').read_text(),
                    'handler': (ROOT / 'kong/plugins/cost-mgmt-tagging/handler.lua').read_text()}]
            (mount / 'config.json').write_text(json.dumps(config, ensure_ascii=False) + '\n')
            command = ['docker', 'run', '--rm', '--pull', 'never', '--network', 'none',
                       '-e', 'FIXTURE_MODE=' + mode, '-e', 'FIXTURE_ATTRIBUTION=' + ('yes' if args.attribution_handler else 'no'),
                       '-v', str(ROOT) + ':/repo:ro', '-v', str(ROOT / 'dist/v0.1.0') + ':/release:ro',
                       '-v', str(mount) + ':/fixture:ro', '--entrypoint', '/bin/sh', args.image, '/fixture/run.sh']
            result = subprocess.run(command, capture_output=True, text=True)
            lines = [line for line in result.stdout.splitlines() if line.startswith('{')]
            if not lines:
                raise SystemExit(result.stdout + result.stderr)
            report = json.loads(lines[-1])
            report['exit_code'] = result.returncode
            report['image'] = args.image
            report['handler_sha256'] = hashlib.sha256((ROOT / 'kong/plugins/cost-mgmt-tagging/handler.lua').read_bytes()).hexdigest()
            reports.append(report)
            print(f'{mode}: {report["total"] - report["failed"]}/{report["total"]}件合格')
            for case in [r for r in report['results'] if r['status'] != 'pass'][:8]:
                if case['status'] != 'pass': print(case['case_id'] + ': ' + case.get('error', '失敗'))
    output = ROOT / 'test-results/gateway.json'
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(reports, ensure_ascii=False, indent=2) + '\n')
    if any(r['failed'] or r['exit_code'] for r in reports): raise SystemExit(1)


if __name__ == '__main__':
    main()
