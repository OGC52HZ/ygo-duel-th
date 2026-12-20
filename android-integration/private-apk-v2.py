#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Offline APK v2 signature for locally-added user-owned assets. Tested against
# Android's apksigner in CI using ONLY a dummy bundle, never private game files.
import argparse, datetime, hashlib, io, os, shutil, struct, zipfile
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.x509.oid import NameOID
MAGIC=b"APK Sig Block 42"
V2_ID=0x7109871A
PADDING_ID=0x42726577
ALG=0x0103 # RSA PKCS#1 v1.5 with SHA-256
BLOCK=1024*1024
u32=lambda x: struct.pack("<I",x)
u64=lambda x: struct.pack("<Q",x)
lp=lambda x:u32(len(x))+x
def read32(a,p):
 if p+4>len(a):raise ValueError("truncated u32")
 return struct.unpack_from("<I",a,p)[0]
def field(a,p):
 n=read32(a,p); end=p+4+n
 if end>len(a):raise ValueError("truncated LP field")
 return a[p+4:end],end
def sequence(x):
 p=0
 while p<len(x):
  v,p=field(x,p); yield v
def eocd(a):
 p=a.rfind(b"PK\x05\x06",max(0,len(a)-65557))
 if p<0 or p+22>len(a):raise ValueError("No EOCD")
 disk,cd_disk,n_disk,n_total,cd_size,cd_off,comment=struct.unpack_from("<HHHHIIH",a,p+4)
 if disk or cd_disk or n_disk!=n_total or n_total==65535 or p+22+comment!=len(a) or cd_off+cd_size!=p:raise ValueError("Unsupported ZIP structure")
 return p,cd_off
def split(a,allow_unsigned=False):
 e,c=eocd(a)
 if a[c-16:c]!=MAGIC:
  if not allow_unsigned:raise ValueError("No signature block")
  return e,c,c,[]
 size=struct.unpack_from("<Q",a,c-24)[0];off=c-size-8
 if off<0 or struct.unpack_from("<Q",a,off)[0]!=size:raise ValueError("Invalid signature block")
 pairs=[];p=off+8
 while p<c-24:
  n=struct.unpack_from("<Q",a,p)[0]
  if n<4 or p+8+n>c-24:raise ValueError("Bad signature pair")
  kid=read32(a,p+8);pairs.append((kid,a[p+12:p+8+n]));p+=8+n
 if p!=c-24:raise ValueError("Invalid block padding")
 return e,c,off,pairs
def digest(a,start,c,e):
 # Algorithm 0x0103: hash 1MiB chunks of the three signed regions.
 end=bytearray(a[e:]);struct.pack_into("<I",end,16,start)
 parts=(memoryview(a)[:start],memoryview(a)[c:e],memoryview(end))
 hashes=[]
 for part in parts:
  for pos in range(0,len(part),BLOCK):
   piece=part[pos:pos+BLOCK];h=hashlib.sha256(b"\xa5"+u32(len(piece)));h.update(piece);hashes.append(h.digest())
 return hashlib.sha256(b"\x5a"+u32(len(hashes))+b"".join(hashes)).digest()
def verify(path):
 a=Path(path).read_bytes();e,c,start,pairs=split(a)
 found=[v for k,v in pairs if k==V2_ID]
 assert len(found)==1
 signers,end=field(found[0],0);assert end==len(found[0])
 count=0
 for signer in sequence(signers):
  sd,p=field(signer,0);ss,p=field(signer,p);pk,p=field(signer,p);assert p==len(signer)
  ds,p=field(sd,0);cs,p=field(sd,p);attrs,p=field(sd,p)
  certs=list(sequence(cs));assert certs
  cert=x509.load_der_x509_certificate(certs[0])
  pub=cert.public_key()
  assert pub.public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)==pk
  sigs=[s for s in sequence(ss) if read32(s,0)==ALG]
  digs=[d for d in sequence(ds) if read32(d,0)==ALG]
  assert len(sigs)==len(digs)==1
  sg,end=field(sigs[0],4);assert end==len(sigs[0])
  dg,end=field(digs[0],4);assert end==len(digs[0])
  pub.verify(sg,sd,padding.PKCS1v15(),hashes.SHA256())
  assert dg==digest(a,start,c,e),"Content digest mismatch"
  count+=1
 assert count==1
 with zipfile.ZipFile(path) as z: assert z.testzip() is None
 print("PASS v2 RSA signature + content digest + ZIP CRC:",Path(path).name)
def create_key(key_path,cert_path):
 key_path,cert_path=Path(key_path),Path(cert_path)
 if key_path.exists() or cert_path.exists():
  assert key_path.exists() and cert_path.exists()
  key=serialization.load_pem_private_key(key_path.read_bytes(),password=None)
  cert=x509.load_pem_x509_certificate(cert_path.read_bytes())
  assert key.public_key().public_numbers()==cert.public_key().public_numbers()
  return key,cert
 key=rsa.generate_private_key(public_exponent=65537,key_size=3072)
 now=datetime.datetime.now(datetime.timezone.utc)
 name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"DMGX Private Android Test")])
 cert=x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(days=1)).not_valid_after(now+datetime.timedelta(days=7300)).sign(key,hashes.SHA256())
 # Only local; do not publish the signing key or private asset bundle.
 fd=os.open(key_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,"wb") as f:f.write(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
 cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
 return key,cert
def repack(code,data,out):
 code,data,out=map(Path,(code,data,out));assert not out.exists()
 with zipfile.ZipFile(code) as za,zipfile.ZipFile(out,"x",allowZip64=False) as zb:
  assert za.testzip() is None
  assert "assets/dmgx_initial_data.zip" not in za.namelist()
  def copy_entry(i,src):
   n=zipfile.ZipInfo(i.filename,i.date_time)
   n.compress_type=i.compress_type;n.external_attr=i.external_attr;n.create_system=i.create_system
   n.comment=i.comment;n.file_size=i.file_size
   if n.compress_type==zipfile.ZIP_STORED and not i.is_dir():
    align=16384 if n.filename.startswith("lib/") and n.filename.endswith(".so") else 4
    base=zb.fp.tell()+30+len(n.filename.encode("utf-8"))
    delta=(-base)%align
    if 0<delta<4:delta+=align
    if delta:n.extra=struct.pack("<HH",0xD935,delta-4)+bytes(delta-4)
   with zb.open(n,"w") as dst:shutil.copyfileobj(src,dst,1024*1024)
  for i in za.infolist():
   name=i.filename.upper()
   if name.startswith("META-INF/") and (name.endswith((".SF",".RSA",".DSA",".EC")) or name=="META-INF/MANIFEST.MF"):continue
   with za.open(i) as src:copy_entry(i,src)
  n=zipfile.ZipInfo("assets/dmgx_initial_data.zip")
  n.compress_type=zipfile.ZIP_STORED;n.file_size=data.stat().st_size
  with data.open("rb") as src:copy_entry(n,src)
def sign(unsigned,out,key_path,cert_path):
 a=Path(unsigned).read_bytes();e,c,start,pairs=split(a,True)
 assert not pairs and c==start
 key,cert=create_key(key_path,cert_path)
 d=digest(a,start,c,e)
 certder=cert.public_bytes(serialization.Encoding.DER)
 signed=lp(lp(u32(ALG)+lp(d)))+lp(lp(certder))+lp(b"")
 sig=key.sign(signed,padding.PKCS1v15(),hashes.SHA256())
 pub=key.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)
 signer=lp(signed)+lp(lp(u32(ALG)+lp(sig)))+lp(pub)
 value=lp(lp(signer))
 pair=u64(4+len(value))+u32(V2_ID)+value
 # APK signing block is padded to 4096-byte multiple, as official signer does.
 base=8+len(pair)+24
 pad=(-base)%4096
 if pad and pad<12:pad+=4096
 if pad:pair+=u64(pad-8)+u32(PADDING_ID)+bytes(pad-12)
 size=len(pair)+24
 block=u64(size)+pair+u64(size)+MAGIC
 end=bytearray(a[e:]);struct.pack_into("<I",end,16,c+len(block))
 with Path(out).open("xb") as f:
  f.write(memoryview(a)[:c]);f.write(block);f.write(memoryview(a)[c:e]);f.write(end)
 verify(out)
def aligned(path):
 with zipfile.ZipFile(path) as z,open(path,"rb") as f:
  for i in z.infolist():
   if i.compress_type!=zipfile.ZIP_STORED or i.is_dir():continue
   f.seek(i.header_offset+26);nl,xl=struct.unpack("<HH",f.read(4))
   offset=i.header_offset+30+nl+xl
   a=16384 if i.filename.startswith("lib/") and i.filename.endswith(".so") else 4
   assert offset%a==0,(i.filename,offset,a)
 print("PASS ZIP alignment (4 / 16384-byte native)")
if __name__=="__main__":
 p=argparse.ArgumentParser();sp=p.add_subparsers(dest="cmd",required=True)
 for name,args in [("verify",["apk"]),("repack",["code","data","output"]),("sign",["unsigned","output","key","cert"]),("alignment",["apk"])]:
  a=sp.add_parser(name)
  for x in args:a.add_argument(x)
 n=p.parse_args()
 if n.cmd=="verify":verify(n.apk)
 elif n.cmd=="repack":repack(n.code,n.data,n.output)
 elif n.cmd=="sign":sign(n.unsigned,n.output,n.key,n.cert)
 else:aligned(n.apk)
