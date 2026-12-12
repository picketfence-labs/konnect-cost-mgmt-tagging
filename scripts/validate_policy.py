"""CPへ送る前に登録名・実スキーマ・handlerを隔離環境で検査する。"""
import argparse
from pathlib import Path
import subprocess
import tempfile
import shutil

ROOT=Path(__file__).resolve().parent.parent


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--definition',type=Path,default=ROOT/'dist/v0.1.0/streaming/custom-policy.json')
    p.add_argument('--policy',type=Path,default=ROOT/'dist/v0.1.0/streaming/policy.json')
    a=p.parse_args()
    with tempfile.TemporaryDirectory(prefix='tagging-preflight-') as tmp:
        t=Path(tmp);shutil.copyfile(a.definition,t/'definition.json');shutil.copyfile(a.policy,t/'policy.json')
        r=subprocess.run(['docker','run','--rm','--pull','never','--network','none',
                          '-v',str(ROOT)+':/repo:ro','-v',str(t)+':/inputs:ro',
                          '--entrypoint','/usr/local/openresty/bin/resty','kong/kong-ai-gateway:2.3.2',
                          '/repo/tests/validate-policy.lua','/inputs/definition.json','/inputs/policy.json'],
                         capture_output=True,text=True)
        if r.returncode:
            print(r.stderr[-1800:]);raise SystemExit(r.returncode)
        print('配備前検査OK: name/schema/type/global/config/handler')


if __name__=='__main__':main()
