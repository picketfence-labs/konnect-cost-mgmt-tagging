"""実Kong/PDK/strictで両配布形式を隔離検証する。実DPは変更しない。"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import io
import gzip
import tarfile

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
export KONG_CLIENT_MAX_BODY_SIZE=32m KONG_CLIENT_BODY_BUFFER_SIZE=32m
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


def main(*, client_script='gateway-client.lua', upstream=UPSTREAM, run_template=RUN,
         report_name='gateway.json', instrument=False):
    parser = argparse.ArgumentParser()
    parser.add_argument('--image', default='kong/kong-ai-gateway:2.3.2')
    parser.add_argument('--attribution-handler', type=Path)
    parser.add_argument('--attribution-schema', type=Path)
    parser.add_argument('--only-case')
    parser.add_argument('--report-name')
    args = parser.parse_args()
    if args.report_name:
        if Path(args.report_name).name != args.report_name: parser.error('report-nameはファイル名だけを指定します')
        report_name=args.report_name
    if bool(args.attribution_handler) != bool(args.attribution_schema):
        parser.error('Attributionのhandler/schemaは両方指定してください')
    subprocess.run(['python3', '-I', '-B', str(ROOT / 'scripts/build_release.py')], check=True)
    reports = []
    for mode in ['streaming', 'installed']:
        with tempfile.TemporaryDirectory(prefix='tagging-gateway-') as temporary:
            mount = Path(temporary)
            (mount / 'upstream.conf').write_text(upstream)
            (mount / 'run.sh').write_text(run_template.replace('/repo/tests/gateway-client.lua', '/repo/tests/' + client_script))
            evidence = mount / 'kong/plugins/fixture-evidence'
            evidence.mkdir(parents=True)
            (evidence / 'schema.lua').write_text('return {name="fixture-evidence",fields={{config={type="record",fields={{revision={type="string"}}}}}}}\n')
            capture = 'require("kong.plugins.ai-proxy-advanced.filters.capture-cost-tags"):run({})' if args.attribution_handler else ''
            (evidence / 'handler.lua').write_text('''return {PRIORITY=750,VERSION="0.1.0",rewrite=function(self,conf)
 kong.ctx.shared.fixture_before=kong.request.get_header("ai-cost-project") or ""
 kong.ctx.shared.fixture_revision=conf.revision
 kong.ctx.shared.fixture_sandbox=kong.configuration.untrusted_lua
end,access=function(self,conf) ''' + capture + ' end}\n')
            if instrument:
                observer = mount / 'kong/plugins/fixture-observer'
                observer.mkdir(parents=True)
                (observer / 'schema.lua').write_text('return {name="fixture-observer",fields={{config={type="record",fields={}}}}}\n')
                (observer / 'handler.lua').write_text('''return {PRIORITY=1000,VERSION="0.1.0",rewrite=function()
 ngx.update_time();kong.ctx.shared.fixture_start=ngx.now();kong.ctx.shared.fixture_cpu_start=os.clock()
end}\n''')
                text = (evidence / 'handler.lua').read_text().replace(
                    ' kong.ctx.shared.fixture_before=',
                    ''' ngx.update_time()
 kong.ctx.shared.fixture_policy_wall=(ngx.now()-(kong.ctx.shared.fixture_start or ngx.now()))*1000
 kong.ctx.shared.fixture_policy_cpu=(os.clock()-(kong.ctx.shared.fixture_cpu_start or os.clock()))*1000
 local f=io.open("/proc/self/status","r");local text=f and f:read("*a") or "";if f then f:close() end
 kong.ctx.shared.fixture_hwm=text:match("VmHWM:%s*(%d+)") or "unknown"
 kong.ctx.shared.fixture_pid=ngx.worker.pid()
 kong.ctx.shared.fixture_before=''')
                (evidence / 'handler.lua').write_text(text)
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
            if instrument:
                plugins.append({'name': 'fixture-observer', 'config': {}})
                plugins[2]['config']['header_filter'][0] += '''
kong.response.set_header("X-Fixture-Policy-Wall-MS",kong.ctx.shared.fixture_policy_wall or 0)
kong.response.set_header("X-Fixture-Policy-CPU-MS",kong.ctx.shared.fixture_policy_cpu or 0)
kong.response.set_header("X-Fixture-HWM-KiB",kong.ctx.shared.fixture_hwm or "unknown")
kong.response.set_header("X-Fixture-Worker",kong.ctx.shared.fixture_pid or 0)
'''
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
            if instrument:
                handler = (ROOT / 'kong/plugins/cost-mgmt-tagging/handler.lua').read_text()
                needle = 'kong.service.request.set_header("ai-cost-project", project)'
                assert handler.count(needle) == 1
                candidate = handler.replace('VERSION = "0.1.0"', 'VERSION = "0.1.1"').replace(
                    needle, 'kong.service.request.set_header("ai-cost-project", project .. "-fixture-v2")')
                (mount / 'candidate-handler.lua').write_text(candidate)
                manifest = {'old_sha256': hashlib.sha256(handler.encode()).hexdigest(),
                            'candidate_sha256': hashlib.sha256(candidate.encode()).hexdigest()}
                (mount / 'upgrade-manifest.json').write_text(json.dumps(manifest) + '\n')
                raw_tar = io.BytesIO()
                with tarfile.open(ROOT / 'dist/v0.1.0/konnect-cost-mgmt-tagging-0.1.0.tar.gz', 'r:gz') as old:
                    with tarfile.open(fileobj=raw_tar, mode='w') as new:
                        for entry in old.getmembers():
                            data = old.extractfile(entry).read()
                            name = entry.name.replace('konnect-cost-mgmt-tagging-0.1.0/', 'konnect-cost-mgmt-tagging-0.1.1/', 1)
                            if name.endswith('/handler.lua') and '/kong/plugins/cost-mgmt-tagging/' in name:
                                data = candidate.encode()
                            if name.endswith('kong-plugin-cost-mgmt-tagging-0.1.0-1.rockspec'):
                                name = name.replace('0.1.0-1.rockspec', '0.1.1-1.rockspec')
                                data = data.replace(b'0.1.0', b'0.1.1')
                            info = tarfile.TarInfo(name);info.size=len(data);info.mode=0o644;info.mtime=0
                            new.addfile(info, io.BytesIO(data))
                (mount / 'candidate-source.tar.gz').write_bytes(gzip.compress(raw_tar.getvalue(), mtime=0))
            command = ['docker', 'run', '--rm', '--init', '--pull', 'never', '--network', 'none',
                       '-e', 'FIXTURE_MODE=' + mode, '-e', 'FIXTURE_ATTRIBUTION=' + ('yes' if args.attribution_handler else 'no'),
                       '-e', 'FIXTURE_ONLY_CASE=' + (args.only_case or ''),
                       '-v', str(ROOT) + ':/repo:ro', '-v', str(ROOT / 'dist/v0.1.0') + ':/release:ro',
                       '-v', str(mount) + ':/fixture:ro', '--entrypoint', '/bin/sh', args.image, '/fixture/run.sh']
            if instrument:
                # RUN内の固定plugin一覧も観測用にだけ拡張する。
                run = (mount / 'run.sh').read_text().replace('KONG_PLUGINS=bundled,fixture-evidence', 'KONG_PLUGINS=bundled,fixture-evidence,fixture-observer')
                (mount / 'run.sh').write_text(run)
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
    output = ROOT / 'test-results' / report_name
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(reports, ensure_ascii=False, indent=2) + '\n')
    if any(r['failed'] or r['exit_code'] for r in reports): raise SystemExit(1)


if __name__ == '__main__':
    main()
