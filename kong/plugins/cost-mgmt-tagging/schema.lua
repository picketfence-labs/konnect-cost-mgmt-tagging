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
          default = { orca_project = false },
          fields = {
            { orca_project = { type = "boolean", default = false } },
          },
        } },
      },
    } },
  },
}
