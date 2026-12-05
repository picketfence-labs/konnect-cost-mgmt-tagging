-- SPDX-License-Identifier: MIT
-- Copyright (c) 2026 picketfence-labs
-- ライセンス全文は配布物のLICENSEを参照。
return {
  name = "cost-mgmt-tagging",
  fields = {
    { config = {
      type = "record",
      required = true,
      default = {},
      fields = {
        { client = { type = "string", one_of = { "all", "claude-code", "codex" }, default = "all" } },
        { features = {
          type = "record",
          default = { orca_project = false, repository_project = false, bot_project = false },
          fields = {
            { orca_project = { type = "boolean", default = false } },
            { repository_project = { type = "boolean", default = false } },
            { bot_project = { type = "boolean", default = false } },
          },
        } },
        { project_rules = {
          type = "array", default = {}, len_max = 128,
          elements = { type = "record", fields = {
            { feature = { type = "string", required = true, one_of = { "repository_project", "bot_project" } } },
            { root = { type = "string", required = true, len_min = 2, len_max = 4096 } },
            { mode = { type = "string", required = true, one_of = { "repository", "bot", "fixed" } } },
            { project = { type = "string", required = false } },
          } },
        } },
      },
    } },
  },
}
