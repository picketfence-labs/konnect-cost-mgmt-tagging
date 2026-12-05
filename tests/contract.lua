-- 実スキーマと本物のhandlerを、要求APIだけ模擬して契約ケースへ接続する。
package.path = "/usr/local/share/lua/5.1/?.ljbc;/usr/local/share/lua/5.1/?/init.ljbc;" .. package.path
local json = require("cjson.safe")
local Schema = require("kong.db.schema")
local root = assert(arg[1], "repoのpathが必要です")
local function read(path)
  local f = assert(io.open(path, "rb"))
  local value = f:read("*a"); f:close(); return value
end
local function copy(value) return assert(json.decode(assert(json.encode(value)))) end
local function equal(actual, wanted, label)
  if type(wanted) ~= "table" then
    assert(actual == wanted, label .. ": " .. tostring(actual) .. " ~= " .. tostring(wanted))
    return
  end
  assert(type(actual) == "table", label .. ": tableではありません")
  for k, v in pairs(wanted) do equal(actual[k], v, label .. "." .. tostring(k)) end
  for k in pairs(actual) do assert(wanted[k] ~= nil, label .. ": 余分な項目です") end
end
local catalog = assert(json.decode(read(root .. "/tests/cases.json")))
local initial_count=#catalog.cases
for _,filename in ipairs({"codex-body-cases.json", "claude-system-cases.json", "layout-project-cases.json"}) do
 local extra_file=assert(io.open(root.."/tests/"..filename,"r"))
 local extra=assert(json.decode(extra_file:read("*a")));extra_file:close()
 for _,case in ipairs(extra.cases) do catalog.cases[#catalog.cases+1]=case end
end
local definition = assert(loadfile(root .. "/kong/plugins/cost-mgmt-tagging/schema.lua"))()
local schema = assert(Schema.new(definition))
local handler
local function configured(conf)
  local data, err = schema:process_auto_fields({ config = copy(conf) }, "insert")
  if not data then return nil, err end
  local ok, errors = schema:validate(data)
  if not ok then return nil, errors end
  if handler and handler.validate_config then
    local valid, reason = handler.validate_config(data.config)
    if not valid then return nil, reason end
  end
  return data.config
end
local current, counters, faults
local function fault(name) if faults[name] then error("SYNTHETIC_PRIVATE_EXCEPTION_794:" .. name) end end
local function headers()
  fault("read_headers:before_read")
  local values = {}
  for _, entry in ipairs(current.headers) do
    local key, value = entry[1]:lower(), entry[2]
    if values[key] == nil then values[key] = value
    elseif type(values[key]) == "table" then table.insert(values[key], value)
    else values[key] = { values[key], value } end
  end
  return values
end
local function body()
  counters.body_reads = counters.body_reads + 1
  fault("read_body:before_read")
  return current.body
end
kong = {
  request = {
    get_headers = headers,
    get_header = function(name)
      local value = headers()[name:lower()]
      return type(value) == "table" and value[1] or value
    end,
    get_raw_body = body,
    get_body = function() return json.decode(body()) end,
    get_method = function() return current.method end,
    get_path = function() return current.path end,
  },
  service = { request = { set_header = function(name, value)
    counters.write_attempts = counters.write_attempts + 1
    fault("set_header:before_write")
    local kept = {}
    for _, h in ipairs(current.headers) do if h[1]:lower() ~= name:lower() then kept[#kept + 1] = h end end
    kept[#kept + 1] = { name, value }; current.headers = kept
    counters.writes = counters.writes + 1
  end } },
  response = { exit = function() counters.exits = counters.exits + 1; error("応答終了は禁止") end },
  ctx = { plugin = {}, shared = {} },
  log = { warn = function(...)
    counters.warnings = counters.warnings + 1
    for _,v in ipairs({...}) do
      if tostring(v):find("SYNTHETIC_PRIVATE",1,true) then counters.log_leak=true end
    end
  end },
}
handler = assert(loadfile(root .. "/kong/plugins/cost-mgmt-tagging/handler.lua"))()
assert(type(handler.rewrite) == "function", "共通rewriteがありません")
assert(handler.PRIORITY > 700, "Attribution 1.1より先のpriorityが必要です")
assert(handler.access == nil, "client別access処理は設けません")
local function project_values(request)
  local values = {}
  for _, h in ipairs(request.headers) do if h[1]:lower() == "ai-cost-project" then values[#values + 1] = h[2] end end
  return values
end
local function other_headers(request)
  local values = {}
  for _, h in ipairs(request.headers) do if h[1]:lower() ~= "ai-cost-project" then values[#values + 1] = h end end
  return values
end
local function trace(event)
  if event == "call" then
    local info = debug.getinfo(2, "n")
    if info and info.name == "worktree_name" then counters.extractions = counters.extractions + 1 end
  end
end
local results, failed = {}, 0
for _, case in ipairs(catalog.cases) do
  local observations = {}
  local ok, err = pcall(function()
    local conf, config_error = configured(case.config)
    if case.kind == "configuration" then
      assert(conf == nil and config_error ~= nil, "無効設定を拒否できませんでした")
      return
    end
    assert(conf, "有効設定が拒否されました: " .. tostring(config_error))
    for index, request in ipairs(case.requests) do
      if request.fixture then request = assert(json.decode(read(root .. "/tests/" .. request.fixture))) end
      local original = copy(request)
      current, counters, faults = copy(request), { body_reads = 0, writes = 0, write_attempts = 0, exits = 0, extractions = 0, warnings = 0 }, {}
      kong.ctx = { plugin = {}, shared = {} }
      for _, name in ipairs(case.faults or {}) do faults[name] = true end
      debug.sethook(trace, "c")
      local completed, call_error = pcall(handler.rewrite, handler, conf)
      debug.sethook()
      assert(completed, "未捕捉例外: " .. tostring(call_error))
      local wanted, values = case.expected[index], project_values(current)
      if wanted.project_action == "set" then equal(values, { wanted.project_value }, "Project")
      elseif wanted.project_action == "preserve" then equal(values, wanted.project_values, "既存Project")
      else equal(values, {}, "Project欠測") end
      equal(current.body, original.body, "body byte列")
      equal(other_headers(current), other_headers(original), "他ヘッダー")
      equal(counters.writes, wanted.project_write_calls, "完了した書込回数")
      equal(counters.exits, wanted.policy_response_exit_calls, "応答終了回数")
      assert(not counters.log_leak,"入力又は例外原文をログへ出しました")
      if wanted.body_read == "forbidden" then equal(counters.body_reads, 0, "本文読取回数") end
      if wanted.worktree_extraction_calls ~= nil then equal(counters.extractions, wanted.worktree_extraction_calls, "Worktree解析回数") end
      observations[#observations + 1] = { body_reads = counters.body_reads, project_writes = counters.writes,
        project_write_attempts = counters.write_attempts, worktree_extractions = counters.extractions, project_values = values }
    end
  end)
  debug.sethook()
  if not ok then failed = failed + 1 end
  results[#results + 1] = { case_id = case.id, status = ok and "pass" or "fail", actual = observations, error = not ok and tostring(err) or nil }
end
-- 製品設定を増やさず、試験中だけ将来featureを注入して独立性を観測する。
local extension_ok, extension_error = pcall(function()
  local rules
  for index = 1, 20 do
    local name, value = debug.getupvalue(handler.rewrite, index)
    if not name then break end
    if name == "feature_rules" then rules = value; break end
  end
  assert(rules, "featureの観測点が見つかりません")
  local calls = 0
  rules[#rules + 1] = { key = "_fixture_extra", run = function() calls = calls + 1 end }
  for _, state in ipairs({ "disabled", "existing", "other-disabled" }) do
    current = assert(json.decode(read(root .. "/tests/fixtures/claude-main.json")))
    if state == "existing" then current.headers[#current.headers + 1] = { "ai-cost-project", "caller-project" } end
    counters, faults = { body_reads = 0, writes = 0, write_attempts = 0, exits = 0, extractions = 0, warnings = 0 }, {}
    handler:rewrite({ client = "all", features = { orca_project = state == "existing", _fixture_extra = state ~= "other-disabled" } })
    equal(counters.body_reads, 0, "feature独立時の本文未読")
  end
  equal(calls, 2, "追加featureの独立ON/OFF")
  table.remove(rules)
end)
print(assert(json.encode({ kind = "contract", total = #results, failed = failed, results = results,
  original_cases=initial_count,regression_cases=#results-initial_count,
  extension = { case_id = "EXT-01", status = extension_ok and "pass" or "fail", error = not extension_ok and tostring(extension_error) or nil },
  limitations = { "要求PDKとngx実行順序は模擬。実Gateway/CP配信/Costイベント試験ではない。", "設定は2.3.2に同梱された実スキーマで検証。" } })))
if failed > 0 or not extension_ok then os.exit(1) end
