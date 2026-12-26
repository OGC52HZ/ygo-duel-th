#!/usr/bin/env python3
"""Read-only ELF64 AArch64 section identity inventory (no binary content emitted)."""
import hashlib,json,pathlib,struct,sys
p=pathlib.Path(sys.argv[1]); b=p.read_bytes()
assert b[:6]==b"\x7fELF\x02\x01" and struct.unpack_from("<H",b,18)[0]==183
offset=struct.unpack_from("<Q",b,40)[0]
size,count,shstr=struct.unpack_from("<HHH",b,58)
assert size==64 and 0<count<65535 and shstr<count and offset+size*count<=len(b)
h=[struct.unpack_from("<IIQQQQIIQQ",b,offset+i*size) for i in range(count)]
name_pool=h[shstr]
assert name_pool[4]+name_pool[5]<=len(b)
names=b[name_pool[4]:name_pool[4]+name_pool[5]]
sections=[]
for n,t,flags,addr,off,l,link,info,align,ents in h:
    assert n<len(names)
    e=names.find(b"\0",n);assert e>=n
    name=names[n:e].decode("utf-8")
    d={"name":name,"type":t,"size":l,"align":align,"flags":flags}
    if t!=8:
        assert off+l<=len(b)
        d["sha256"]=hashlib.sha256(b[off:off+l]).hexdigest()
    sections.append(d)
print(json.dumps({"sha256":hashlib.sha256(b).hexdigest(),"size":len(b),"sections":sections},indent=2))
