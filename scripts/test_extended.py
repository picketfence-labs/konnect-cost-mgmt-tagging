"""残る境界・SSE・並行・性能・更新を隔離DPで検証する。"""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location('tagging_gateway_fixture', Path(__file__).with_name('test_gateway.py'))
test_gateway = importlib.util.module_from_spec(spec)
spec.loader.exec_module(test_gateway)

UPSTREAM = r'''
server {
 listen 127.0.0.1:18080;
 location / {
  content_by_lua_block {
   ngx.req.read_body()
   local body=ngx.req.get_body_data()
   if not body then error("fixture body not in buffer") end
   ngx.header["X-Fixture-Body-MD5"]=ngx.md5(body)
   ngx.header["X-Fixture-Upstream-Project"]=ngx.req.get_headers()["ai-cost-project"] or ""
   local mode=ngx.req.get_headers()["x-fixture-sse"]
   if ngx.req.get_headers()["x-fixture-upstream-error"] then
    ngx.status=503;ngx.print('{"error":"synthetic-upstream"}');return
   end
   if mode then
    ngx.header.content_type="text/event-stream"
    local f=assert(io.open("/repo/tests/streams/events.json","r"))
    local cases=require("cjson.safe").decode(f:read("*a"));f:close()
    local frames=cases[mode=="long" and "final" or mode]
    if mode=="long" then
     for i=1,100 do ngx.print(frames[1]);ngx.flush(true);ngx.sleep(0.02) end
    else
     for _,frame in ipairs(frames) do ngx.print(frame);ngx.flush(true);ngx.sleep(0.015) end
    end
   else ngx.header.content_type="application/json";ngx.print('{"ok":true}') end
  }
 }
}
'''

if __name__ == '__main__':
    test_gateway.main(client_script='gateway-extended.lua', upstream=UPSTREAM,
                      run_template=test_gateway.RUN.replace('KONG_NGINX_WORKER_PROCESSES=1', 'KONG_NGINX_WORKER_PROCESSES=2').replace(
                          'KONG_PROXY_LISTEN=127.0.0.1:8000 ', "KONG_PROXY_LISTEN='127.0.0.1:8000 reuseport' "),
                      report_name='extended.json', instrument=True)
