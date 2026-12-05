-- SPDX-License-Identifier: MIT
-- Copyright (c) 2026 picketfence-labs
-- ライセンス全文は配布物のLICENSEを参照。
local json = require("cjson.safe")

local MAX_PATH_BYTES = 4096
local MAX_PROJECT_CHARACTERS = 256
local MAX_METADATA_BYTES = 65536
local MAX_ENVIRONMENT_BYTES = 65536
local MAX_BODY_BYTES = 33554432
local MARKER = "/orca/workspaces/"

-- 不正UTF-8や長い値を、切り詰めて別のProjectにしない。
local function valid_utf8(value, limit)
  local position, count, size = 1, 0, #value
  while position <= size do
    local first = value:byte(position)
    local width = 1
    if first < 128 then
      if first < 32 or first == 127 then return false end
    elseif first >= 194 and first <= 223 then width = 2
    elseif first >= 224 and first <= 239 then width = 3
    elseif first >= 240 and first <= 244 then width = 4
    else return false end
    if position + width - 1 > size then return false end
    for offset = 1, width - 1 do
      local byte = value:byte(position + offset)
      if byte < 128 or byte > 191 then return false end
    end
    local second = value:byte(position + 1)
    if (first == 224 and second < 160) or (first == 237 and second > 159)
      or (first == 240 and second < 144) or (first == 244 and second > 143) then return false end
    count = count + 1
    if count > limit then return false end
    position = position + width
  end
  return count > 0
end

local function valid_path(path)
  if type(path) ~= "string" or #path > MAX_PATH_BYTES or path:sub(1, 1) ~= "/"
    or path:find("\\", 1, true) or path:find("//", 1, true)
    or (path .. "/"):find("/../", 1, true) or (path .. "/"):find("/./", 1, true)
    or not valid_utf8(path, MAX_PATH_BYTES) then return false end
  return true
end

local function worktree_name(path)
  if not valid_path(path) then return nil end
  local start, finish = path:find(MARKER, 1, true)
  if not start or path:find(MARKER, finish + 1, true) then return nil end
  local repository, name = path:sub(finish + 1):match("^([^/]+)/([^/]+)")
  if not repository or not name or not valid_utf8(name, MAX_PROJECT_CHARACTERS) then return nil end
  return name
end

-- Streamingでcallback付きschemaを使わず、配備前と実行時で同じ交差条件を検査する。
local function validate_config(conf)
  if type(conf) ~= "table" then return false, "invalid_config" end
  if conf.client ~= nil and conf.client ~= "all" and conf.client ~= "codex" and conf.client ~= "claude-code" then return false, "invalid_client" end
  if type(conf.features) ~= "table" then return false, "invalid_features" end
  for _, key in ipairs({ "orca_project", "repository_project", "bot_project" }) do
    local value = conf.features[key]
    if value ~= nil and value ~= json.null and type(value) ~= "boolean" then return false, "invalid_features" end
  end
  local rules = conf.project_rules
  if rules == nil or rules == json.null then return true end
  if type(rules) ~= "table" or #rules > 128 then return false, "invalid_rules" end
  local seen, count = {}, 0
  for index, rule in pairs(rules) do
    count = count + 1
    if type(index) ~= "number" or index < 1 or index % 1 ~= 0 or index > #rules
      or type(rule) ~= "table" then return false, "invalid_rules" end
    for key in pairs(rule) do
      if key ~= "feature" and key ~= "root" and key ~= "mode" and key ~= "project" then return false, "invalid_rule_fields" end
    end
    if rule.feature ~= "repository_project" and rule.feature ~= "bot_project" then return false, "invalid_feature" end
    if not valid_path(rule.root) or rule.root == "/" or rule.root:sub(-1) == "/" then return false, "invalid_root" end
    if seen[rule.root] then return false, "duplicate_root" end
    seen[rule.root] = true
    local has_project = rule.project ~= nil and rule.project ~= json.null
    if rule.mode == "fixed" then
      if type(rule.project) ~= "string" or not valid_utf8(rule.project, MAX_PROJECT_CHARACTERS) then return false, "invalid_project" end
    elseif rule.mode == "repository" or rule.mode == "bot" then
      if has_project then return false, "unexpected_project" end
      if (rule.mode == "repository" and rule.feature ~= "repository_project")
        or (rule.mode == "bot" and rule.feature ~= "bot_project") then return false, "mode_feature_mismatch" end
    else return false, "invalid_mode" end
  end
  if count ~= #rules then return false, "invalid_rules" end
  return true
end

local function resolve_project(path, conf)
  if not valid_path(path) then return nil end
  local selected, length = nil, 0
  for _, rule in ipairs(type(conf.project_rules) == "table" and conf.project_rules or {}) do
    if conf.features[rule.feature] == true and #rule.root > length
      and (path == rule.root or path:sub(1, #rule.root + 1) == rule.root .. "/") then
      selected, length = rule, #rule.root
    end
  end
  if selected then
    local project
    if selected.mode == "fixed" then project = selected.project
    else
      local child = path:sub(length + 2):match("^([^/]+)")
      if child and selected.mode == "repository" then project = child .. "-main"
      elseif child and selected.mode == "bot" then project = "orca-bot-" .. child end
    end
    if type(project) == "string" and valid_utf8(project, MAX_PROJECT_CHARACTERS) then return project end
    return nil
  end
  if conf.features.orca_project == true then return worktree_name(path) end
  return nil
end

local function codex_body_context(resolve)
  local body = kong.request.get_body("application/json", nil, MAX_BODY_BYTES)
  if type(body) ~= "table" or type(body.input) ~= "table" then return nil end
  local found, conflict
  local function consider(text)
    if type(text) ~= "string" or #text > MAX_ENVIRONMENT_BYTES then return end
    if not text:match("^<environment_context>[%s]*<cwd>") then return end
    local path = text:match("^<environment_context>[%s]*<cwd>([^<]+)</cwd>")
    if path then
      -- XMLの文字参照だけを戻す。URL復号や任意の文章探索はしない。
      path = path:gsub("&lt;", "<"):gsub("&gt;", ">"):gsub("&quot;", '"'):gsub("&apos;", "'"):gsub("&amp;", "&")
      local project = resolve(path)
      if not project or (found and resolve(found) ~= project) then conflict = true else found = path end
    end
  end
  for _, item in ipairs(body.input) do
    if type(item) == "table" and item.type == "message" and item.role == "user" then
      if type(item.content) == "string" then consider(item.content)
      elseif type(item.content) == "table" then
        for _, block in ipairs(item.content) do
          if type(block) == "table" and block.type == "input_text" then consider(block.text) end
        end
      end
    end
  end
  return not conflict and found or nil
end

local function codex_context(raw, resolve)
  if type(raw) ~= "string" or #raw > MAX_METADATA_BYTES then return nil end
  local metadata = json.decode(raw)
  if type(metadata) ~= "table" then return nil end
  local workspaces = metadata.workspaces
  local can_fallback = (metadata.request_kind == "turn" or metadata.request_kind == "compaction")
    and type(metadata.session_id) == "string" and metadata.session_id ~= "" and #metadata.session_id <= 1024
  if workspaces == nil then return can_fallback and codex_body_context(resolve) or nil end
  if type(workspaces) ~= "table" then return nil end
  local count, path = 0, nil
  for root, workspace in pairs(workspaces) do
    if type(root) ~= "string" or type(workspace) ~= "table" then return nil end
    count, path = count + 1, root
    if count > 1 then return nil end
  end
  if count == 0 then return can_fallback and codex_body_context(resolve) or nil end
  return path
end

local function claude_context()
  local body = kong.request.get_body("application/json", nil, MAX_BODY_BYTES)
  if type(body) ~= "table" then return nil end
  local found, conflict
  local function consider(text)
    if type(text) ~= "string" or #text > MAX_ENVIRONMENT_BYTES then return end
    if not text:match("^# Environment\r?\nYou have been invoked in the following environment:") then return end
    local path = text:match("\n %- Primary working directory: ([^\r\n]+)")
    if path then
      if found and found ~= path then conflict = true else found = path end
    end
  end
  -- compactでsystemメタデータが結合されても、定型のroot節だけを読む。
  -- 64KiBは結合済みsystem全体ではなく、取り出した環境節に適用する。
  local function consider_system(text)
    if type(text) ~= "string" or #text > MAX_BODY_BYTES then return end
    local position, environment_start = 1, nil
    local fence_character, fence_length
    local function finish(last)
      if environment_start and last - environment_start + 1 <= MAX_ENVIRONMENT_BYTES then
        consider(text:sub(environment_start, last))
      end
      environment_start = nil
    end
    while position <= #text do
      local newline = text:find("\n", position, true)
      local last = newline and newline - 1 or #text
      local line = text:sub(position, last):gsub("\r$", "")
      if fence_character then
        local closing = line:match("^%s*(" .. fence_character .. "+)%s*$")
        if closing and #closing >= fence_length then fence_character, fence_length = nil, nil end
      else
        local opening = line:match("^%s*(```+)") or line:match("^%s*(~~~+)")
        if opening then
          fence_character, fence_length = opening:sub(1, 1), #opening
        elseif line:match("^# ") then
          finish(position - 1)
          if line == "# Environment" then environment_start = position end
        end
      end
      if not newline then break end
      position = newline + 1
    end
    finish(#text)
  end
  if type(body.system) == "string" then consider_system(body.system)
  elseif type(body.system) == "table" then
    for _, block in ipairs(body.system) do
      if type(block) == "table" and block.type == "text" then consider_system(block.text) end
    end
  end
  for _, message in ipairs(type(body.messages) == "table" and body.messages or {}) do
    if type(message) == "table" then
      local read_context = message.role == "system" and consider_system or consider
      if type(message.content) == "string" then read_context(message.content)
      elseif type(message.content) == "table" then
        for _, block in ipairs(message.content) do
          if type(block) == "table" and block.type == "text" then read_context(block.text) end
        end
      end
    end
  end
  if conflict then return nil end
  return found
end

local function client_context(selected, resolve)
  -- get_headerは重複の先頭値だけを返すため、曖昧なnative入力は配列で検出する。
  local headers, err = kong.request.get_headers(100)
  if err or type(headers) ~= "table" then return nil end
  local codex = headers["x-codex-turn-metadata"]
  local claude = headers["x-claude-code-session-id"]
  if codex ~= nil and claude ~= nil then return nil end
  if (selected == "all" or selected == "codex") and codex ~= nil then
    return codex_context(codex, resolve)
  end
  if (selected == "all" or selected == "claude-code") and type(claude) == "string" and claude ~= "" then
    return claude_context()
  end
  return nil
end

local function orca_project(conf)
  -- 存在だけで優先する。空値・重複の妥当性は既設Attributionへ委ねる。
  if kong.request.get_header("ai-cost-project") ~= nil then return end
  local valid = validate_config(conf)
  if not valid then
    kong.log.warn("[cost-mgmt-tagging] invalid project rules skipped")
    return
  end
  local function resolve(path) return resolve_project(path, conf) end
  local path = client_context(conf.client or "all", resolve)
  local project = resolve(path)
  if project then kong.service.request.set_header("ai-cost-project", project) end
end

-- 将来の機能もこの単位で追加し、Projectのスキップで他機能を止めない。
local function project_enabled(conf)
  return conf.features.orca_project == true or conf.features.repository_project == true or conf.features.bot_project == true
end
local feature_rules = { { key = "orca_project", run = orca_project, enabled = project_enabled } }
local Handler = { PRIORITY = 900, VERSION = "0.1.0", validate_config = validate_config }

function Handler:rewrite(conf)
  if type(conf) ~= "table" or type(conf.features) ~= "table" then return end
  for _, rule in ipairs(feature_rules) do
    if (rule.enabled and rule.enabled(conf)) or (not rule.enabled and conf.features[rule.key] == true) then
      local ok = pcall(rule.run, conf)
      if not ok then
        -- 入力値・path・本文・例外文字列をログへ出さない。
        pcall(kong.log.warn, "[cost-mgmt-tagging] feature skipped: " .. rule.key)
      end
    end
  end
end

return Handler
