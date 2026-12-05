package = "kong-plugin-cost-mgmt-tagging"
version = "0.1.0-1"
source = {
  url = "https://github.com/picketfence-labs/konnect-cost-mgmt-tagging/releases/download/v0.1.0/konnect-cost-mgmt-tagging-0.1.0.tar.gz",
  dir = "konnect-cost-mgmt-tagging-0.1.0",
}
description = {
  summary = "リクエストからKonnect Cost Management用のProjectタグを導出する",
  homepage = "https://github.com/picketfence-labs/konnect-cost-mgmt-tagging",
  license = "MIT",
}
dependencies = { "lua >= 5.1, < 5.5" }
build = {
  type = "builtin",
  modules = {
    ["kong.plugins.cost-mgmt-tagging.handler"] = "kong/plugins/cost-mgmt-tagging/handler.lua",
    ["kong.plugins.cost-mgmt-tagging.schema"] = "kong/plugins/cost-mgmt-tagging/schema.lua",
  },
}
