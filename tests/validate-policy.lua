package.path="/usr/local/share/lua/5.1/?.ljbc;/usr/local/share/lua/5.1/?/init.ljbc;"..package.path
local json=require("cjson.safe")
local Schema=require("kong.db.schema")
local function read(p) local f=assert(io.open(p));local v=f:read("*a");f:close();return v end
local def=assert(json.decode(read(arg[1])))
local policy=assert(json.decode(read(arg[2])))
assert(def.type=="streaming" or def.type=="installed","配布typeが不正です")
local schema=assert(loadstring(def.schema))()
assert(schema.name==def.name,"登録nameとschema.nameが一致しません")
assert(policy.type==def.name,"Policy typeが一致しません")
assert(policy.global==true,"global rewrite専用です")
local Meta=require("kong.db.schema.metaschema")
local accepted,problems=Meta.RestrictedMetaSubSchema:validate(schema)
assert(accepted,json.encode(problems))
local s=assert(Schema.new(schema))
local data=assert(s:process_auto_fields({config=policy.config},"insert"))
local ok,err=s:validate(data);assert(ok,json.encode(err))
if def.type=="streaming" then
 local h=assert(loadstring(def.handler))()
 assert(type(h.PRIORITY)=="number" and type(h.VERSION)=="string","handlerの版/優先度がありません")
 assert(type(h.rewrite)=="function" and h.init_worker==nil,"global rewriteの実行契約と異なります")
end
print('{"valid":true}')
