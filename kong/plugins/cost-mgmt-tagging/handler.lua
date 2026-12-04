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

local function worktree_name(path)
  if type(path) ~= "string" or #path > MAX_PATH_BYTES or path:sub(1, 1) ~= "/"
    or path:find("\\", 1, true) or path:find("//", 1, true)
    or (path .. "/"):find("/../", 1, true) or (path .. "/"):find("/./", 1, true)
    or not valid_utf8(path, MAX_PATH_BYTES) then return nil end
  local start, finish = path:find(MARKER, 1, true)
  if not start or path:find(MARKER, finish + 1, true) then return nil end
  local repository, name = path:sub(finish + 1):match("^([^/]+)/([^/]+)")
  if not repository or not name or not valid_utf8(name, MAX_PROJECT_CHARACTERS) then return nil end
  return name
end

local function codex_context(raw)
  if type(raw) ~= "string" or #raw > MAX_METADATA_BYTES then return nil end
  local metadata = json.decode(raw)
  if type(metadata) ~= "table" or type(metadata.workspaces) ~= "table" then return nil end
  local count, path = 0, nil
  for root, workspace in pairs(metadata.workspaces) do
    if type(root) ~= "string" or type(workspace) ~= "table" then return nil end
    count, path = count + 1, root
    if count > 1 then return nil end
  end
  if count ~= 1 then return nil end
  return path
end

local function claude_context()
  local body = kong.request.get_body("application/json", nil, MAX_BODY_BYTES)
  if type(body) ~= "table" or type(body.messages) ~= "table" then return nil end
  local found, conflict
  local function consider(text)
    if type(text) ~= "string" or #text > MAX_ENVIRONMENT_BYTES then return end
    if not text:match("^# Environment\r?\nYou have been invoked in the following environment:") then return end
    local path = text:match("\n %- Primary working directory: ([^\r\n]+)")
    if path then
      if found and found ~= path then conflict = true else found = path end
    end
  end
  for _, message in ipairs(body.messages) do
    if type(message) == "table" then
      if type(message.content) == "string" then consider(message.content)
      elseif type(message.content) == "table" then
        for _, block in ipairs(message.content) do
          if type(block) == "table" and block.type == "text" then consider(block.text) end
        end
      end
    end
  end
  if conflict then return nil end
  return found
end

local function client_context(selected)
  -- get_headerは重複の先頭値だけを返すため、曖昧なnative入力は配列で検出する。
  local headers, err = kong.request.get_headers(100)
  if err or type(headers) ~= "table" then return nil end
  local codex = headers["x-codex-turn-metadata"]
  local claude = headers["x-claude-code-session-id"]
  if codex ~= nil and claude ~= nil then return nil end
  if (selected == "all" or selected == "codex") and codex ~= nil then
    return codex_context(codex)
  end
  if (selected == "all" or selected == "claude-code") and type(claude) == "string" and claude ~= "" then
    return claude_context()
  end
  return nil
end

local function orca_project(conf)
  -- 存在だけで優先する。空値・重複の妥当性は既設Attributionへ委ねる。
  if kong.request.get_header("ai-cost-project") ~= nil then return end
  local path = client_context(conf.client or "all")
  local project = worktree_name(path)
  if project then kong.service.request.set_header("ai-cost-project", project) end
end

-- 将来の機能もこの単位で追加し、Projectのスキップで他機能を止めない。
local feature_rules = { { key = "orca_project", run = orca_project } }
local Handler = { PRIORITY = 900, VERSION = "0.1.0" }

function Handler:rewrite(conf)
  if type(conf) ~= "table" or type(conf.features) ~= "table" then return end
  for _, rule in ipairs(feature_rules) do
    if conf.features[rule.key] == true then
      local ok = pcall(rule.run, conf)
      if not ok then
        -- 入力値・path・本文・例外文字列をログへ出さない。
        pcall(kong.log.warn, "[cost-mgmt-tagging] feature skipped: " .. rule.key)
      end
    end
  end
end

return Handler
