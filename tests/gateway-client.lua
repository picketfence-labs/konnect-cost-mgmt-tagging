local json = require("cjson.safe")
local http = require("resty.http")
local function read(path) local f=assert(io.open(path,"rb")); local s=f:read("*a"); f:close(); return s end
local config=assert(json.decode(read("/fixture/config.json")))
local cases=assert(json.decode(read("/repo/tests/cases.json")))
for _,filename in ipairs({"codex-body-cases.json", "claude-system-cases.json", "layout-project-cases.json"}) do
  local extra=assert(json.decode(read("/repo/tests/"..filename)))
  for _,case in ipairs(extra.cases) do cases.cases[#cases.cases+1]=case end
end
local mode=assert(os.getenv("FIXTURE_MODE"))
local results, failures, revision={},0,0
local function request(url, options)
  local client=http.new(); client:set_timeout(30000)
  local response,err=client:request_uri(url,options); assert(response,err)
  return response
end
local function apply(conf)
  revision=revision+1
  for _,p in ipairs(config.plugins) do
    if p.name=="cost-mgmt-tagging" then p.config=conf end
    if p.name=="fixture-evidence" then p.config.revision=tostring(revision) end
  end
  local r=request("http://127.0.0.1:8001/config",{method="POST",body=assert(json.encode(config)),headers={["content-type"]="application/json"}})
  assert(r.status==201 or r.status==200,"設定適用失敗: "..r.status.." "..r.body:sub(1,200))
end
local function send(r,wanted,label,sse)
  local headers={}
  for _,h in ipairs(r.headers) do
    local key,value=h[1]:lower(),h[2]
    if headers[key]==nil then headers[key]=value
    elseif type(headers[key])=="table" then table.insert(headers[key],value)
    else headers[key]={headers[key],value} end
  end
  if sse then headers["x-fixture-sse"]="true" end
  local response
  for attempt=1,20 do
    response=request("http://127.0.0.1:8000/fixture",{method="POST",body=r.body,headers=headers})
    if (response.headers["X-Fixture-Revision"] or response.headers["x-fixture-revision"])==tostring(revision) then break end
    ngx.sleep(0.02)
  end
  local h={}; for k,v in pairs(response.headers) do h[k:lower()]=v end
  assert(h["x-fixture-revision"]==tostring(revision),"workerへの設定反映を確認できません")
  assert(response.status==200,"HTTP "..response.status.." "..response.body:sub(1,100))
  assert(h["x-fixture-body-md5"]==ngx.md5(r.body),"本文byte列が変わりました")
  assert(h["x-fixture-sandbox"]=="strict","strictを確認できません")
  local project=h["x-fixture-upstream-project"] or ""
  if wanted.project_action=="set" then
    assert(project==wanted.project_value,"Project不一致: "..project)
    assert(h["x-fixture-before-attribution"]==wanted.project_value,"Attributionより前に届いていません")
    if os.getenv("FIXTURE_ATTRIBUTION")=="yes" then
      local tags=assert(json.decode(h["x-fixture-tags"] or "{}"))
      assert(tags.project==wanted.project_value,"最終Attributionタグが不一致")
    end
  elseif wanted.project_action=="none" then assert(project=="","欠測にProjectが混入しました")
  elseif #wanted.project_values==1 and wanted.project_values[1]:match("%S") then
    assert(project==wanted.project_values[1],"明示Projectを変更しました")
  end
  if sse then
    assert(response.body:find("event: message_start",1,true) and response.body:find("event: message_stop",1,true),"SSEが欠落しました")
  end
  return {project=project,body_md5_equal=true,sandbox=h["x-fixture-sandbox"],before_attribution=h["x-fixture-before-attribution"],sse=sse or false}
end
for _,case in ipairs(cases.cases) do
  if case.kind=="request" and not case.faults then
    local observations={}
    local ok,err=pcall(function()
      apply(case.config)
      for index,r in ipairs(case.requests) do
        if r.fixture then r=assert(json.decode(read("/repo/tests/"..r.fixture))) end
        observations[#observations+1]=send(r,case.expected[index],case.id)
      end
    end)
    if not ok then failures=failures+1 end
    results[#results+1]={case_id=case.id,status=ok and "pass" or "fail",error=not ok and tostring(err) or nil,actual=observations}
  end
end
local base=assert(json.decode(read("/repo/tests/fixtures/claude-main.json")))
for _,variant in ipairs({"large-on","large-off","large-existing","sse"}) do
  local ok,err=pcall(function()
    apply({client="all",features={orca_project=variant~="large-off"}})
    local r=assert(json.decode(assert(json.encode(base))))
    local body=assert(json.decode(r.body))
    local wanted={project_action=variant=="large-off" and "none" or "set",project_value="project-a"}
    if variant=="large-existing" then
      r.headers[#r.headers+1]={"ai-cost-project","caller-project"}; wanted={project_action="preserve",project_values={"caller-project"}}
    end
    if variant~="sse" then
      body.messages[#body.messages+1]={role="user",content=""}
      body.messages[#body.messages].content=string.rep("x",33554432-#assert(json.encode(body)))
    end
    r.body=assert(json.encode(body))
    if variant~="sse" then assert(#r.body==33554432) end
    send(r,wanted,variant,variant=="sse")
  end)
  if not ok then failures=failures+1 end
  results[#results+1]={case_id=variant,status=ok and "pass" or "fail",error=not ok and tostring(err) or nil}
end
print(assert(json.encode({kind="gateway",mode=mode,total=#results,failed=failures,results=results,
 attribution=os.getenv("FIXTURE_ATTRIBUTION")=="yes",
 limitations={"DB-lessの実Kong/PDK/strictだが、本物AI Proxyのdeferred pipelineやCP配信ではない。","本文未読カウンターと例外注入は契約試験で検証。","TCP chunkや本番Costイベントはこの結果から保証しない。"}})))
if failures>0 then os.exit(1) end
