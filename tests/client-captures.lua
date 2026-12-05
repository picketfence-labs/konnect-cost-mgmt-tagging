local j=require("cjson.safe")
local function read(p) local f=assert(io.open(p));local s=f:read("*a");f:close();return s end
local records=assert(j.decode(read(arg[2])))
local current,project,body_reads,header_table
kong={request={get_header=function(k)return header_table[k:lower()] end,get_headers=function()return header_table end,
 get_body=function()body_reads=body_reads+1;return current.body end},
 service={request={set_header=function(k,v)assert(k=="ai-cost-project");project=v end}},log={warn=function()end}}
local h=assert(loadfile(arg[1].."/kong/plugins/cost-mgmt-tagging/handler.lua"))()
local results,failed={},0
for _,r in ipairs(records) do
 current=r;project=nil;body_reads=0;header_table={};for k,v in pairs(r.headers) do header_table[k:lower()]=v end
 local ok,err=pcall(h.rewrite,h,r.config or {client="all",features={orca_project=true}})
 if not ok or project~=r.expected_project then failed=failed+1 end
 results[#results+1]={phase=r.phase,path=r.path,status=(ok and project==r.expected_project) and "pass" or "fail",
  project=project,expected_project=r.expected_project,body_reads=body_reads,error=not ok and tostring(err) or nil}
end
print(assert(j.encode({total=#results,failed=failed,results=results})))
if failed>0 then os.exit(1) end
