"""実clientの生成要求を一時領域へ取り、本物handlerへ再投入する。"""
import argparse
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys

ROOT=Path(__file__).resolve().parent.parent


def replay(client, directory):
    records=json.loads((directory/'captures.json').read_text())
    for r in records:
        # fixtureで作ったWorktree名が独立の正解。本文から正解を逆算しない。
        r['expected_project']='lifecycle-a'
    (directory/'policy-inputs.json').write_text(json.dumps(records,ensure_ascii=False)+'\n')
    run=subprocess.run(['docker','run','--rm','--pull','never','--network','none',
                        '-v',str(ROOT)+':/repo:ro','-v',str(directory)+':/captures:ro',
                        '--entrypoint','/usr/local/openresty/bin/resty','kong/kong-ai-gateway:2.3.2',
                        '/repo/tests/client-captures.lua','/repo','/captures/policy-inputs.json'],capture_output=True,text=True)
    rows=[x for x in run.stdout.splitlines() if x.startswith('{')]
    if not rows:raise RuntimeError(run.stderr[-1200:])
    result=json.loads(rows[-1]);result['client']=client;result['capture_directory']=str(directory)
    result['runtime_exit_code']=run.returncode
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--codex-binary',type=Path)
    parser.add_argument('--claude-binary',type=Path)
    parser.add_argument('--codex-captures',type=Path)
    parser.add_argument('--claude-captures',type=Path)
    args=parser.parse_args()
    reports=[]
    for client,binary,captures in [('codex',args.codex_binary,args.codex_captures),('claude',args.claude_binary,args.claude_captures)]:
        if captures:
            reports.append(replay(client,captures));continue
        if not binary:continue
        if sys.platform!='darwin':raise SystemExit('外側sandbox-execを使う実client probeはmacOS用です')
        env=os.environ.copy();env['TAGGING_FIXTURE_'+client.upper()+'_BINARY']=str(binary.resolve())
        process=subprocess.Popen([sys.executable,'-I','-B',str(ROOT/'tests/probes'/f'{client}_lifecycle.py')],
                                 env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
        try:output,error=process.communicate(timeout=150)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid,signal.SIGTERM);process.communicate(timeout=5)
            raise SystemExit(client+': 制限時間内に終了しませんでした')
        if process.returncode:raise SystemExit(client+': probe失敗\n'+error[-1500:])
        if client=='codex':
            summary=json.loads(next(x[len('SUMMARY '):] for x in output.splitlines() if x.startswith('SUMMARY ')))
            captures=Path(summary['root'])
        else:
            line=next(x[len('SUMMARY '):] for x in output.splitlines() if x.startswith('SUMMARY '))
            captures=Path(line).parent
            summary=json.loads((captures/'lifecycle-summary.json').read_text())
        result=replay(client,captures);result['lifecycle']=summary
        reports.append(result)
    if not reports:parser.error('binary又はprivate capturesを指定してください')
    target=ROOT/'test-results/clients.json';target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(reports,ensure_ascii=False,indent=2)+'\n')
    for r in reports:print(r['client']+': '+str(r['total']-r['failed'])+'/'+str(r['total'])+'要求合格')
    if any(r['failed'] or r['runtime_exit_code'] for r in reports):raise SystemExit(1)


if __name__=='__main__':main()
