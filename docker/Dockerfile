ARG BASE_IMAGE=kong/kong-ai-gateway:2.3.2
FROM ${BASE_IMAGE}
USER root
COPY kong/plugins/cost-mgmt-tagging/handler.lua kong/plugins/cost-mgmt-tagging/schema.lua /usr/local/share/lua/5.1/kong/plugins/cost-mgmt-tagging/
COPY LICENSE /usr/local/share/licenses/cost-mgmt-tagging/LICENSE
ENV KONG_PLUGINS=bundled,cost-mgmt-tagging
USER kong
