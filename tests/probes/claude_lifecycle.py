"""localhost固定応答と一時Read fixtureで実Claudeの要求構築を確認する。"""
import hashlib
import http.server
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading

root = Path(tempfile.mkdtemp(prefix='tagging-claude-lifecycle-', dir='/private/tmp'))
os.chmod(root, 0o700)
binary = Path(os.environ['TAGGING_FIXTURE_CLAUDE_BINARY']).resolve()
user_root = str(Path.home())
repo = root / 'fixture-repo'
worktree = root / 'orca/workspaces/fixture-repo/lifecycle-a'
worktree.parent.mkdir(parents=True)
(root/'read-fixture.txt').write_text('SYNTHETIC_READ_DATA\n')

def git(*args, cwd=root):
    subprocess.run(['rtk', 'git', *args], cwd=cwd, check=True, capture_output=True)

git('init', '--initial-branch=main', str(repo))
git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
    '-c', 'core.hooksPath=/dev/null', 'commit', '--allow-empty', '-m', 'local-only-fixture', cwd=repo)
git('worktree', 'add', '-b', 'fixture-worktree', str(worktree), cwd=repo)
(worktree / 'nested').mkdir()
captures = []
received = threading.Event()

phase = 'startup'
tool_sent=False
class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_POST(self):
        global tool_sent
        size=int(self.headers.get('Content-Length','0'))
        if size>4*1024*1024: self.send_error(413);return
        raw=self.rfile.read(size)
        try: request=json.loads(raw)
        except Exception: self.send_error(400);return
        captures.append({'phase':phase,'path':self.path,'headers':dict(self.headers),'body':request})
        if 'count_tokens' in self.path:
            payload=json.dumps({'input_tokens':100}).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(payload)));self.end_headers();self.wfile.write(payload);return
        mid='msg_fixture_'+str(len(captures))
        events=[('message_start',{'type':'message_start','message':{'id':mid,'type':'message','role':'assistant','model':request.get('model','fixture'),'content':[],'stop_reason':None,'stop_sequence':None,'usage':{'input_tokens':100,'output_tokens':0}}}),('content_block_start',{'type':'content_block_start','index':0,'content_block':{'type':'text','text':''}}),('content_block_delta',{'type':'content_block_delta','index':0,'delta':{'type':'text_delta','text':'LOCAL_FIXTURE_ACK'}}),('content_block_stop',{'type':'content_block_stop','index':0}),('message_delta',{'type':'message_delta','delta':{'stop_reason':'end_turn','stop_sequence':None},'usage':{'output_tokens':4}}),('message_stop',{'type':'message_stop'})]
        if phase=='tool' and not tool_sent:
            tool_sent=True
            events=[events[0],('content_block_start',{'type':'content_block_start','index':0,'content_block':{'type':'tool_use','id':'toolu_fixture','name':'Read','input':{}}}),('content_block_delta',{'type':'content_block_delta','index':0,'delta':{'type':'input_json_delta','partial_json':json.dumps({'file_path':str(root/'read-fixture.txt')})}}),('content_block_stop',{'type':'content_block_stop','index':0}),('message_delta',{'type':'message_delta','delta':{'stop_reason':'tool_use','stop_sequence':None},'usage':{'output_tokens':0}}),('message_stop',{'type':'message_stop'})]
        payload=''.join('event: '+name+'\ndata: '+json.dumps(data)+'\n\n' for name,data in events).encode()
        self.send_response(200);self.send_header('Content-Type','text/event-stream');self.send_header('Content-Length',str(len(payload)));self.end_headers();self.wfile.write(payload)

server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
port = server.server_address[1]
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()

profile = root / 'probe.sb'
profile.write_text(f'''(version 1)
(allow default)
(deny network*)
(allow network-outbound (remote ip "localhost:{port}"))
(deny file-write*)
(allow file-write* (subpath "{root}") (subpath "/private/var/folders") (literal "/dev/null"))
(deny file-read* (subpath "{user_root}"))
(allow file-read* (subpath "{binary.parent}") (subpath "{root}"))
(deny mach-lookup (global-name "com.apple.securityd"))
''')

def matches(value, path='$'):
    found = []
    if isinstance(value, dict):
        for key, item in value.items():
            found += matches(item, path + '.' + key)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found += matches(item, f'{path}[{index}]')
    elif isinstance(value, str):
        for line in value.splitlines():
            if 'lifecycle-a' in line:
                found.append({'json_path': path, 'line': line[:1200].replace(str(root), '<fixture-root>'), 'block_prefix': value[:1800].replace(str(root), '<fixture-root>')})
    return found


import queue
import time
import uuid

config=root/'config';config.mkdir()
env={key:os.environ[key] for key in ['PATH','USER','LOGNAME','SHELL','LANG','TMPDIR'] if key in os.environ}
env.update({'CLAUDE_CONFIG_DIR':str(config),'ANTHROPIC_BASE_URL':f'http://127.0.0.1:{port}','ANTHROPIC_API_KEY':'fixture-not-a-secret','CLAUDE_CODE_GATEWAY_HINT_HEADERS':'1','CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC':'1','CLAUDE_CODE_DISABLE_AUTO_MEMORY':'1','DISABLE_TELEMETRY':'1','DISABLE_ERROR_REPORTING':'1','DISABLE_AUTOUPDATER':'1','NO_PROXY':'127.0.0.1','ANTHROPIC_DEFAULT_OPUS_MODEL':'claude-opus-latest','ANTHROPIC_DEFAULT_SONNET_MODEL':'claude-sonnet-latest','ANTHROPIC_DEFAULT_HAIKU_MODEL':'claude-haiku-latest'})
base=['/usr/bin/sandbox-exec','-f',str(profile),str(binary),'--print','--input-format','stream-json','--output-format','stream-json','--verbose','--tools','Read','--allowedTools','Read','--permission-prompts','none','--strict-mcp-config','--mcp-config','{"mcpServers":{}}','--setting-sources','','--settings',json.dumps({'disableAllHooks':True}),'--model','claude-sonnet-latest']

class Client:
    def __init__(self,args,cwd=worktree):
        self.events=queue.Queue();self.errors=[];self.all_events=[]
        self.process=subprocess.Popen(base+args,cwd=cwd,env=env,text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=1)
        def read_events():
            for line in self.process.stdout:
                try: item=json.loads(line)
                except Exception: continue
                self.events.put(item);self.all_events.append(item)
        def read_errors():
            for line in self.process.stderr:
                if len(self.errors)<10:self.errors.append(line[:300])
        threading.Thread(target=read_events,daemon=True).start();threading.Thread(target=read_errors,daemon=True).start()
    def send(self,obj):
        self.process.stdin.write(json.dumps(obj)+'\n');self.process.stdin.flush()
    def user(self,text):self.send({'type':'user','message':{'role':'user','content':text}})
    def wait(self,predicate,seconds=12):
        end=time.monotonic()+seconds;seen=[]
        while time.monotonic()<end:
            try: item=self.events.get(timeout=min(0.2,max(0.01,end-time.monotonic())))
            except queue.Empty:
                if self.process.poll() is not None:break
                continue
            seen.append({'type':item.get('type'),'subtype':item.get('subtype'),'is_error':item.get('is_error')})
            if predicate(item):return {'matched':True,'events':seen,'result_error':item.get('is_error'),'session_id':item.get('session_id')}
        return {'matched':False,'events':seen,'exit':self.process.poll(),'stderr':self.errors}
    def close(self):
        self.process.stdin.close()
        try:self.process.wait(timeout=4)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            try:self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:self.process.kill();self.process.wait()
        return self.process.returncode

outcomes=[]
client=Client(['--session-id',str(uuid.uuid4())])
phase='main-first';client.user('LOCAL_FIXTURE_FIRST');first=client.wait(lambda e:e.get('type')=='result');outcomes.append({'phase':phase,**first});print(json.dumps(outcomes[-1]),flush=True)
if not first['matched'] or first.get('result_error'):
    client.close();server.shutdown();raise SystemExit('fixture response did not complete first turn')
session=first['session_id']
phase='main-second';client.user('LOCAL_FIXTURE_SECOND');outcomes.append({'phase':phase,**client.wait(lambda e:e.get('type')=='result')});print(json.dumps(outcomes[-1]),flush=True)
phase='tool';client.user('LOCAL_FIXTURE_READ_ONLY_TOOL');outcomes.append({'phase':phase,**client.wait(lambda e:e.get('type')=='result')});print(json.dumps(outcomes[-1]),flush=True)
phase='model-switch';client.send({'type':'control_request','request_id':'fixture-model-switch','request':{'subtype':'set_model','model':'claude-opus-latest'}});outcomes.append({'phase':phase,**client.wait(lambda e:e.get('type')=='control_response' and e.get('response',{}).get('request_id')=='fixture-model-switch',5)});print(json.dumps(outcomes[-1]),flush=True)
phase='after-model-switch';client.user('LOCAL_FIXTURE_AFTER_MODEL_SWITCH');outcomes.append({'phase':phase,**client.wait(lambda e:e.get('type')=='result')});print(json.dumps(outcomes[-1]),flush=True)
phase='manual-compact';client.user('/compact');outcomes.append({'phase':phase,**client.wait(lambda e:e.get('type')=='result',15)});print(json.dumps(outcomes[-1]),flush=True)
phase='after-compact';client.user('LOCAL_FIXTURE_AFTER_COMPACT');outcomes.append({'phase':phase,**client.wait(lambda e:e.get('type')=='result')});print(json.dumps(outcomes[-1]),flush=True)
client.close()
phase='resume';resumed=Client(['--resume',session]);resumed.user('LOCAL_FIXTURE_RESUMED');outcomes.append({'phase':phase,**resumed.wait(lambda e:e.get('type')=='result')});print(json.dumps(outcomes[-1]),flush=True);resumed.close()
server.shutdown()
(root/'captures.json').write_text(json.dumps(captures,ensure_ascii=False,indent=2)+'\n')
requests=[]
for capture in captures:
    body=capture['body'];headers={k.lower():v for k,v in capture['headers'].items()}
    requests.append({'phase':capture['phase'],'path':capture['path'],'model':body.get('model'),'request_class':headers.get('x-claude-code-request-class'),'session_id':headers.get('x-claude-code-session-id'),'worktree_matches':matches(body),'message_count':len(body.get('messages',[]))})
output={'date':__import__('datetime').date.today().isoformat(),'runtime':subprocess.run([str(binary),'--version'],text=True,capture_output=True).stdout.strip(),'binary_sha256':hashlib.sha256(binary.read_bytes()).hexdigest(),'backend':'ローカル合成SSEのみ。プロバイダー推論・実資格情報なし','outcomes':outcomes,'compact_boundaries':sum(e.get('type')=='system' and e.get('subtype')=='compact_boundary' for e in client.all_events),'requests':requests,'limits':['模擬SSEで要求構築を確認。実モデルの動作試験ではない','合成API-keyモード。実Orca購読初期化の試験ではない','native subagentは起動しない']}
(root/'lifecycle-summary.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n')
print('SUMMARY',root/'lifecycle-summary.json',flush=True)
print(json.dumps({'requests':len(requests),'compact_boundaries':output['compact_boundaries'],'path_presence':[{'phase':r['phase'],'model':r['model'],'class':r['request_class'],'cwd_found':bool(r['worktree_matches'])} for r in requests]}),flush=True)
