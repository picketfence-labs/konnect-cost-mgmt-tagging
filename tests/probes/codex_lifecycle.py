"""localhost固定応答で実Codexの要求構築を有限確認する。"""
import datetime,http.server,json,os,queue,shutil,subprocess,tempfile,threading,time,uuid
from pathlib import Path

root=Path(tempfile.mkdtemp(prefix='tagging-codex-lifecycle-',dir='/private/tmp'))
work=root/'orca/workspaces/fixture-repo/lifecycle-a';work.mkdir(parents=True)
subprocess.run(['git','-c','core.hooksPath=/dev/null','init','-q',str(work)],check=True)
subprocess.run(['git','-c','core.hooksPath=/dev/null','-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','--allow-empty','-qm','fixture'],cwd=work,check=True)
binary=Path(os.environ['TAGGING_FIXTURE_CODEX_BINARY']).resolve();captures=[];phase='first';tool_sent=False

def available_tools(tools,prefix=''):
 out=[]
 for t in tools:
  if t.get('type')=='namespace':out+=available_tools(t.get('tools',[]),prefix+t['name']+'.')
  elif t.get('type')=='function':out.append((prefix+t['name'],t['name']))
 return out

class H(http.server.BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def do_GET(self):
  raw=b'{"data":[{"id":"gpt-5","object":"model"}]}';self.send_response(200);self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
 def do_POST(self):
  global tool_sent
  raw=self.rfile.read(int(self.headers.get('Content-Length','0')));body=json.loads(raw)
  captures.append({'phase':phase,'path':self.path,'headers':dict(self.headers),'body':body})
  if self.path.endswith('/compact'):
   response={'id':'resp_compact_'+uuid.uuid4().hex,'object':'response.compaction','created_at':int(time.time()),'output':[{'type':'compaction','id':'compaction_fixture','encrypted_content':'ZmFrZQ=='}],'usage':{'input_tokens':100,'output_tokens':1,'total_tokens':101}}
   payload=json.dumps(response).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(payload)));self.end_headers();self.wfile.write(payload);return
  tools=available_tools(body.get('tools',[]));selected=next((x for x in tools if x[1] in ['exec_command','shell_command','shell']),None)
  if phase=='tool' and not tool_sent and selected:
   tool_sent=True
   args={'cmd':'/usr/bin/printf FIXTURE_TOOL_ACK'} if selected[1]!='shell' else {'command':['/usr/bin/printf','FIXTURE_TOOL_ACK']}
   item={'id':'fc_'+uuid.uuid4().hex,'type':'function_call','call_id':'call_fixture','name':selected[0],'arguments':json.dumps(args)}
  else:item={'id':'msg_'+uuid.uuid4().hex,'type':'message','role':'assistant','status':'completed','content':[{'type':'output_text','text':'FIXTURE_ACK','annotations':[]}]}
  response={'id':'resp_'+uuid.uuid4().hex,'object':'response','status':'completed','model':body.get('model','gpt-5'),'output':[item],'usage':{'input_tokens':100,'output_tokens':1,'total_tokens':101}}
  events=[{'type':'response.created','response':dict(response,status='in_progress',output=[])},{'type':'response.output_item.done','output_index':0,'item':item},{'type':'response.completed','response':response}]
  payload=''.join('event: '+e['type']+'\ndata: '+json.dumps(e)+'\n\n' for e in events).encode();self.send_response(200);self.send_header('Content-Type','text/event-stream');self.send_header('Content-Length',str(len(payload)));self.end_headers();self.wfile.write(payload)

server=http.server.ThreadingHTTPServer(('127.0.0.1',0),H);port=server.server_address[1]
threading.Thread(target=server.serve_forever,daemon=True).start()
state=root/'codex-state';state.mkdir();profile=root/'client.sb'
profile.write_text(f'''(version 1)
(allow default)
(deny network*)
(allow network-outbound (remote ip "localhost:{port}"))
(deny file-write*)
(allow file-write* (subpath "{root}") (subpath "/private/var/folders") (literal "/dev/null"))
(deny file-read* (subpath "{Path.home()}"))
(allow file-read* (subpath "{binary.parent.parent}") (subpath "{root}"))
(deny mach-lookup (global-name "com.apple.securityd"))
''')
env={k:os.environ[k] for k in ['PATH','USER','LOGNAME','SHELL','LANG','TMPDIR'] if k in os.environ}
env.update({'CODEX_HOME':str(state),'FIXTURE_API_KEY':'synthetic-not-a-secret','OTEL_SDK_DISABLED':'true','DO_NOT_TRACK':'1','GIT_CONFIG_GLOBAL':'/dev/null','GIT_CONFIG_NOSYSTEM':'1'})
def command(model='gpt-5',compact=100000):
 args=['/usr/bin/sandbox-exec','-f',str(profile),str(binary),'exec','--ignore-user-config','--ignore-rules','--sandbox','read-only','--json','--color','never','-C',str(work),'-m',model]
 cfg={'model_provider':'"fixture"','model_providers.fixture':f'{{name="Fixture",base_url="http://127.0.0.1:{port}",env_key="FIXTURE_API_KEY",wire_api="responses",requires_openai_auth=false,supports_websockets=false}}','feedback.enabled':'false','features.shell_snapshot':'false','features.shell_tool':'true','features.multi_agent':'false','web_search':'"disabled"','mcp_servers':'{}','approval_policy':'"never"','model_auto_compact_token_limit':str(compact)}
 for k,v in cfg.items():args+=['-c',k+'='+v]
 return args

outcomes=[];sid=None
try:
 for label,model,compact in [('first','gpt-5',100000),('resume','gpt-5',100000),('tool','gpt-5',100000),('compact','gpt-5',1),('model-switch','gpt-5-mini',100000)]:
  phase=label;args=command(model,compact)
  args+=([label+' 合成プロトコル試験。'] if sid is None else ['resume',sid,label+' 合成プロトコル試験。'])
  r=subprocess.run(args,cwd=work,env=env,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=35)
  (root/(label+'.stdout')).write_text(r.stdout);(root/(label+'.stderr')).write_text(r.stderr)
  events=[]
  for line in r.stdout.splitlines():
   try:events.append(json.loads(line))
   except ValueError:pass
  sid=next((x.get('thread_id') for x in events if x.get('type')=='thread.started'),sid)
  outcome={'phase':label,'exit':r.returncode,'completed':any(x.get('type')=='turn.completed' for x in events),'event_types':[x.get('type') for x in events],'requests':sum(x['phase']==label for x in captures)}
  outcomes.append(outcome);print(json.dumps(outcome),flush=True)
finally:server.shutdown()
(root/'captures.json').write_text(json.dumps(captures,ensure_ascii=False,indent=2))
summary={'root':str(root),'binary_version':subprocess.run([str(binary),'--version'],capture_output=True,text=True).stdout.strip(),'outcomes':outcomes,'tool_sent':tool_sent,'captures':len(captures),'compaction_calls':[x['path'] for x in captures if 'compact' in x['path']]}
(root/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2));print('SUMMARY '+json.dumps(summary,ensure_ascii=False),flush=True)
