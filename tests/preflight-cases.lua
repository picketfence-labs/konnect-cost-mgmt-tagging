-- 実際の配備前入口と、未検査設定を渡された実行時の安全な欠測を確認する。
local json = require("cjson.safe")
local function read(path)
  local file = assert(io.open(path)); local value = file:read("*a"); file:close(); return value
end
local entries = assert(json.decode(read("/inputs/expectations.json")))
local runner = assert(loadfile("/repo/tests/validate-policy.lua"))
local handler = assert(loadfile("/repo/kong/plugins/cost-mgmt-tagging/handler.lua"))()
local results, failed, reads, writes, logs = {}, 0, 0, 0, {}
kong = {
  request = { get_header = function() return nil end,
    get_headers = function() reads = reads + 1; return {} end,
    get_body = function() reads = reads + 1; return {} end },
  service = { request = { set_header = function() writes = writes + 1 end } },
  log = { warn = function(value) logs[#logs + 1] = value end },
}
for _, entry in ipairs(entries) do
  arg = { "/inputs/definition.json", "/inputs/" .. entry.id .. ".json" }
  local accepted = pcall(runner)
  local ok = accepted == entry.valid
  if not entry.valid then
    reads, writes, logs = 0, 0, {}
    local call_ok = pcall(handler.rewrite, handler, entry.config)
    ok = ok and call_ok and reads == 0 and writes == 0
    for _, value in ipairs(logs) do
      ok = ok and (value == "[cost-mgmt-tagging] invalid project rules skipped")
    end
  end
  if not ok then failed = failed + 1 end
  results[#results + 1] = { case_id = entry.id, accepted = accepted, expected_valid = entry.valid,
    status = ok and "pass" or "fail" }
end
print(assert(json.encode({ total = #results, failed = failed, results = results })))
assert(failed == 0)
