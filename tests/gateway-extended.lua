local json=require("cjson.safe")
local http=require("resty.http")
local function read(p) local f=assert(io.open(p,"rb"));local s=f:read("*a");f:close();return s end
local function clone(t) return assert(json.decode(assert(json.encode(t)))) end
local config=assert(json.decode(read("/fixture/config.json")))
local original_plugins=clone(config.plugins)
local base=assert(json.decode(read("/repo/tests/fixtures/claude-main.json")))
local codex=assert(json.decode(read("/repo/tests/fixtures/codex-main.json")))
local frames=assert(json.decode(read("/repo/tests/streams/events.json")))
local mode=assert(os.getenv("FIXTURE_MODE"))
local revision,results,failures=0,{},0
local function execute(command)
 command="export KONG_PREFIX=/tmp/tagging-kong KONG_UNTRUSTED_LUA=strict; "..command
 local ok,_,code=os.execute(command)
 return ok==0 or (ok==true and (code==nil or code==0))
end
local function stop_node()
 execute("kong stop >/tmp/stop.log 2>&1")
 for i=1,100 do
  local f=io.open("/tmp/tagging-kong/pids/nginx.pid");local pid=f and f:read("*l");if f then f:close() end
  if not pid or not pid:match("^%d+$") or not execute("kill -0 "..pid.." 2>/dev/null") then return end
  ngx.sleep(0.05)
 end
 error("停止したmasterが残っています")
end
local function hdr(h) local r={};for k,v in pairs(h) do r[k:lower()]=v end;return r end
local function request(url,opts)
 local c=http.new();c:set_timeout(30000);opts.keepalive=false
 local r,e=c:request_uri(url,opts);assert(r,e);r.h=hdr(r.headers);return r
end
local function apply(state)
 revision=revision+1;config.plugins=clone(original_plugins)
 for _,p in ipairs(config.plugins) do
  if p.name=="cost-mgmt-tagging" then
   p.enabled=state~="baseline";p.config={client="all",features={orca_project=state~="off"}}
  elseif p.name=="fixture-evidence" then p.config.revision=tostring(revision) end
 end
 local r=request("http://127.0.0.1:8001/config",{method="POST",body=assert(json.encode(config)),headers={["content-type"]="application/json"}})
 assert(r.status==200 or r.status==201,"config rejected: "..r.status.." "..r.body:sub(1,250))
end
local function headers(r)
 local h={};for _,x in ipairs(r.headers) do h[x[1]:lower()]=x[2] end;return h
end
local function send(r,project,extra)
 local h=headers(r);for k,v in pairs(extra or {}) do h[k]=v end
 local response
 for n=1,50 do
  response=request("http://127.0.0.1:8000/fixture",{method="POST",body=r.body,headers=h})
  if response.h["x-fixture-revision"]==tostring(revision) then break end
  ngx.sleep(0.02)
 end
 assert(response.h["x-fixture-revision"]==tostring(revision),"設定同期未確認")
 assert(response.status==200,"HTTP "..response.status)
 assert((response.h["x-fixture-upstream-project"] or "")==project,"Project不一致")
 assert(response.h["x-fixture-body-md5"]==ngx.md5(r.body),"本文不一致")
 return response
end
local function test(id,fn)
 local only=os.getenv("FIXTURE_ONLY_CASE")
 if only and only~="" and only~=id then return end
 local ok,actual=pcall(fn)
 if not ok then failures=failures+1 end
 results[#results+1]={case_id=id,status=ok and "pass" or "fail",actual=ok and actual or nil,error=not ok and tostring(actual) or nil}
end
local function sized(n)
 local r=clone(base);local b=assert(json.decode(r.body))
 b.messages[#b.messages+1]={role="user",content=""}
 b.messages[#b.messages].content=string.rep("x",n-#assert(json.encode(b)))
 r.body=assert(json.encode(b));assert(#r.body==n);return r
end
test("GW-04",function()
 local observed={};local B=33554432
 for _,state in ipairs({"baseline","on","off","existing"}) do
  apply(state)
  for _,size in ipairs({B-1,B}) do
   local r=sized(size);local expected=state=="on" and "project-a" or ""
   if state=="existing" then r.headers[#r.headers+1]={"ai-cost-project","caller-project"};expected="caller-project" end
   local response=send(r,expected);observed[#observed+1]={state=state,bytes=size,status=response.status,md5_equal=true}
  end
  -- 上限超過はHTTP headerだけで拒否される。送信byte数も明記する。
  local h=headers(base);h["content-length"]=tostring(B+1)
  local r=request("http://127.0.0.1:8000/fixture",{method="POST",headers=h})
  assert(r.status==413,"上限超過の基準拒否が変わりました: "..r.status)
  observed[#observed+1]={state=state,declared_bytes=B+1,sent_body_bytes=0,status=r.status}
 end
 return {configured_limit_bytes=B,comparisons=observed}
end)
local function stream(r,stream_mode,cancel)
 local h=headers(r);h["x-fixture-sse"]=stream_mode
 local c=http.new();c:set_timeout(20000);assert(c:connect("127.0.0.1",8000))
 ngx.update_time();local started=ngx.now()
 local res,err=c:request({method="POST",path="/fixture",headers=h,body=r.body});assert(res,err);assert(res.status==200)
 local chunks,first={},nil
 while true do
  local chunk,e=res.body_reader(1024);assert(not e,e)
  if not chunk then break end
  ngx.update_time();if not first then first=(ngx.now()-started)*1000 end
  chunks[#chunks+1]=chunk
  if cancel then c:close();return {first_data_ms=first,canceled=true} end
 end
 c:close();ngx.update_time()
 local text=table.concat(chunks);assert(text==table.concat(frames[stream_mode]),"SSE列の内容又は順序が変わりました")
 assert(first and first<(ngx.now()-started)*1000,"逐次到着を確認できません")
 return {first_data_ms=first,total_ms=(ngx.now()-started)*1000,logical_stream_equal=true,chunks=#chunks}
end
test("GW-05",function()
 local out={}
 for _,state in ipairs({"baseline","on"}) do
  apply(state);send(base,state=="on" and "project-a" or "")
  out[#out+1]={state=state,first=stream(base,"tool")}
  local r=clone(base);local b=assert(json.decode(r.body))
  b.messages[#b.messages+1]={role="assistant",content={{type="tool_use",id="fixture-tool",name="fixture_tool",input={query="合成"}}}}
  b.messages[#b.messages+1]={role="user",content={{type="tool_result",tool_use_id="fixture-tool",content="合成結果"}}}
  r.body=assert(json.encode(b));out[#out+1]={state=state,followup=stream(r,"final")}
  out[#out+1]={state=state,disconnect=stream(base,"long",true)}
  send(base,state=="on" and "project-a" or "")
  local e=request("http://127.0.0.1:8000/fixture",{method="POST",body=base.body,headers={
   ["content-type"]="application/json",["x-claude-code-session-id"]="fixture-session",["x-fixture-upstream-error"]="true"}})
  assert(e.status==503 and e.body=='{"error":"synthetic-upstream"}',"上流エラーを変えました")
 end
 return out
end)
test("GW-07",function()
 apply("on");send(base,"project-a")
 local threads={}
 for i=1,32 do
  threads[i]=ngx.thread.spawn(function()
   local r=clone(i%2==0 and base or codex)
   local project=i%3==0 and "project-b" or "project-a"
   r.body=r.body:gsub("project%-a",project)
   for _,h in ipairs(r.headers) do h[2]=h[2]:gsub("project%-a",project) end
   local body=assert(json.decode(r.body));body.model="fixture-model-"..(i%3)
   r.body=assert(json.encode(body))
   for _,h in ipairs(r.headers) do
    if h[1]=="x-codex-turn-metadata" then
     local metadata=assert(json.decode(h[2]));metadata.session_id="fixture-session-"..i;h[2]=assert(json.encode(metadata))
    elseif h[1]=="session-id" or h[1]=="x-claude-code-session-id" then h[2]="fixture-session-"..i end
   end
   if i%4==0 then
    project=""
    if i%2==0 then local b=json.decode(r.body);b.messages={};r.body=json.encode(b)
    else for _,h in ipairs(r.headers) do if h[1]=="x-codex-turn-metadata" then h[2]="{}" end end end
   end
   if i%5==0 then project="caller-project";r.headers[#r.headers+1]={"ai-cost-project",project} end
   local response=send(r,project)
   return {case=i,project=project,session="fixture-session-"..i,model=body.model,worker=response.h["x-fixture-worker"]}
  end)
 end
 local out={};for _,t in ipairs(threads) do local ok,r=ngx.thread.wait(t);assert(ok,r);out[#out+1]=r end
 local workers={};for _,r in ipairs(out) do workers[r.worker]=true end
 local count=0;for _ in pairs(workers) do count=count+1 end
 assert(count==2,"設定だけでなく両workerの処理を観測する必要があります")
 return {concurrent_requests=#out,requests=out,configured_workers=2,observed_workers=count}
end)
test("GW-08",function()
 apply("on")
 local r=clone(base);r.body=r.body:gsub("/home/fixture/", "/home/SYNTHETIC_PRIVATE_PATH_794/")
 local b=json.decode(r.body);b.messages[#b.messages+1]={role="user",content="SYNTHETIC_PRIVATE_BODY_794"};r.body=json.encode(b)
 send(r,"project-a")
 r.body="{SYNTHETIC_PRIVATE_BODY_794";send(r,"")
 local logs=read("/tmp/tagging-kong/logs/error.log")
 assert(not logs:find("SYNTHETIC_PRIVATE_BODY_794",1,true),"本文がログにあります")
 assert(not logs:find("SYNTHETIC_PRIVATE_PATH_794",1,true),"pathがログにあります")
 return {request_sentinels_absent_from_error_log=true,exception_branch="契約ERR群で別検証"}
end)
test("GW-09",function()
 local out={};local r=sized(33554432)
 for _,state in ipairs({"baseline","on","off","existing"}) do
  apply(state);local input=clone(r);local expected=state=="on" and "project-a" or ""
  if state=="existing" then input.headers[#input.headers+1]={"ai-cost-project","caller-project"};expected="caller-project" end
  send(input,expected)
  for sample=1,3 do
   ngx.update_time();local start=ngx.now();local res=send(input,expected);ngx.update_time()
   out[#out+1]={state=state,sample=sample,total_ms=(ngx.now()-start)*1000,
    policy_cpu_ms=tonumber(res.h["x-fixture-policy-cpu-ms"]),policy_wall_ms=tonumber(res.h["x-fixture-policy-wall-ms"]),
    worker_hwm_kib=tonumber(res.h["x-fixture-hwm-kib"]),worker=res.h["x-fixture-worker"]}
  end
 end
 for _,r in ipairs(out) do assert(r.policy_cpu_ms and r.policy_wall_ms and r.worker_hwm_kib,"計測値が欠けています") end
 return {samples=out,scope="observer(priority1000)から次のfixture(priority750)まで。HWMはworker全体。SLOなし。"}
end)
test("STR-02",function()
 local observations={}
 local bad=clone(config)
 for _,p in ipairs(bad.plugins) do if p.name=="cost-mgmt-tagging" then p.config.features.orca_project="not-boolean" end end
 local r=request("http://127.0.0.1:8001/config",{method="POST",headers={["content-type"]="application/json"},body=json.encode(bad)})
 assert(r.status==400,"不正configを拒否しませんでした");observations.config_status=r.status
 if mode=="streaming" then
  bad=clone(config);bad.custom_plugins[1].handler="not valid lua"
  r=request("http://127.0.0.1:8001/config",{method="POST",headers={["content-type"]="application/json"},body=json.encode(bad)})
  assert(r.status==400,"不正Luaを拒否しませんでした");observations.handler_status=r.status
  bad=clone(config);bad.custom_plugins[1].schema="not valid lua schema"
  r=request("http://127.0.0.1:8001/config",{method="POST",headers={["content-type"]="application/json"},body=json.encode(bad)})
  assert(r.status==400,"不正schemaを拒否しませんでした");observations.schema_status=r.status
 end
 apply("on");send(base,"project-a");return observations
end)
test(mode=="streaming" and "UPD-01" or "UPD-02",function()
 local manifest=json.decode(read("/fixture/upgrade-manifest.json"))
 if mode=="streaming" then
  local original=config.custom_plugins[1].handler
  config.custom_plugins[1].handler=read("/fixture/candidate-handler.lua");apply("on");send(base,"project-a-fixture-v2")
  config.custom_plugins[1].handler=original;apply("on");send(base,"project-a")
 else
  local cmd="mkdir -p /tmp/tagging-candidate; tar -xzf /fixture/candidate-source.tar.gz -C /tmp/tagging-candidate; cd /tmp/tagging-candidate/konnect-cost-mgmt-tagging-0.1.1; luarocks make --force --deps-mode none --tree /tmp/tagging-rocks kong-plugin-cost-mgmt-tagging-0.1.1-1.rockspec >/tmp/upgrade.log 2>&1"
  assert(execute(cmd),"候補パッケージの設置失敗: "..read("/tmp/upgrade.log"):sub(-1500))
  stop_node();assert(execute("kong start >/tmp/reload.log 2>&1"),"再起動失敗: "..read("/tmp/reload.log"):sub(-1000))
  apply("on");local upgraded=false
  for i=1,30 do local ok=pcall(send,base,"project-a-fixture-v2");if ok then upgraded=true;break end;ngx.sleep(0.1) end
  assert(upgraded,"新版の効果を確認できません")
  assert(execute("cd /tmp/tagging-source/konnect-cost-mgmt-tagging-0.1.0; luarocks make --force --deps-mode none --tree /tmp/tagging-rocks kong-plugin-cost-mgmt-tagging-0.1.0-1.rockspec >/tmp/restore.log 2>&1"),"旧パッケージ復旧失敗")
  stop_node();assert(execute("kong start >/tmp/reload.log 2>&1"))
  apply("on");local restored=false
  for i=1,30 do local ok=pcall(send,base,"project-a");if ok then restored=true;break end;ngx.sleep(0.1) end
  assert(restored,"旧版の効果を確認できません")
 end
 return {candidate_version="0.1.1-fixture",old_version="0.1.0",hashes=manifest,new_effect="project-a-fixture-v2",restored_effect="project-a"}
end)
test("MODE-01",function()
 local original=clone(config)
 local original_env=assert(os.getenv("KONG_PLUGINS"));assert(original_env:match("^[a-z0-9,%-]+$"))
 local core_source=read("/repo/kong/plugins/cost-mgmt-tagging/handler.lua")
 local core_schema=read("/repo/kong/plugins/cost-mgmt-tagging/schema.lua")
 local transitions={}
 local function start_as(target)
  local c=clone(original)
  local plugin_env=original_env:gsub(",cost%-mgmt%-tagging","")
  if target=="installed" then
   if not io.open("/tmp/tagging-source/konnect-cost-mgmt-tagging-0.1.0/README.md") then
    assert(execute("mkdir -p /tmp/tagging-source; tar -xzf /release/konnect-cost-mgmt-tagging-0.1.0.tar.gz -C /tmp/tagging-source; cd /tmp/tagging-source/konnect-cost-mgmt-tagging-0.1.0; luarocks make --deps-mode none --tree /tmp/tagging-rocks kong-plugin-cost-mgmt-tagging-0.1.0-1.rockspec >/tmp/mode-package.log 2>&1"))
   end
   plugin_env=plugin_env..",cost-mgmt-tagging";c.custom_plugins=nil
  else c.custom_plugins={{name="cost-mgmt-tagging",handler=core_source,schema=core_schema}} end
  local f=assert(io.open("/tmp/mode-switch.json","w"));f:write(assert(json.encode(c)));f:close()
  stop_node()
  assert(execute("KONG_PLUGINS="..plugin_env.." KONG_DECLARATIVE_CONFIG=/tmp/mode-switch.json kong start >/tmp/mode-start.log 2>&1"),"方式切替start失敗: "..read("/tmp/mode-start.log"):sub(-1000))
  config=c;apply("on");send(base,"project-a")
  if target=="installed" then
   local collision=clone(config);collision.custom_plugins={{name="cost-mgmt-tagging",handler=core_source,schema=core_schema}}
   local r=request("http://127.0.0.1:8001/config",{method="POST",headers={["content-type"]="application/json"},body=json.encode(collision)})
   ngx.sleep(0.2)
   local logs=read("/tmp/tagging-kong/logs/error.log")
   local rejected=r.status==400 or logs:find("name conflicts with loaded plugins",1,true)
   assert(rejected,"同名load拒否を確認できません: HTTP "..r.status.." "..logs:sub(-1200))
   apply("on");send(base,"project-a")
  end
  transitions[#transitions+1]={mode=target,project="project-a",same_name_collision_checked=target=="installed"}
 end
 start_as(mode=="streaming" and "installed" or "streaming")
 start_as(mode)
 return {transitions=transitions,restored_mode=mode,scope="隔離DPの明示的stop/config/start。CP typeのPUT切替は行わない。"}
end)
assert(#results>0,"指定した試験caseがありません")
print(assert(json.encode({kind="gateway-extended",mode=mode,total=#results,failed=failures,results=results,
 limitations={"隔離DB-less。稼働CPの二版更新ではない。","SSEとツール往復は合成wire試験。実clientは別ケース。","CPUは試験用観測点の区間、HWMはworker全体。"}})))
if failures>0 then os.exit(1) end
