"""Range-fetch only official RoboTAP split0; verify ZIP CRC and uncompressed size."""
import io,json,urllib.request,zipfile,struct,zlib,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
URL='https://storage.googleapis.com/dm-tapnet/robotap/robotap.zip'
class Remote(io.RawIOBase):
 def __init__(self):
  self.pos=0
  with urllib.request.urlopen(urllib.request.Request(URL,method='HEAD'),timeout=30) as r:self.size=int(r.headers['Content-Length'])
 def seek(self,p,w=0): self.pos=p if w==0 else self.pos+p if w==1 else self.size+p;return self.pos
 def tell(self):return self.pos
 def read(self,n=-1):
  n=self.size-self.pos if n<0 else min(n,self.size-self.pos)
  if n<=0:return b''
  with urllib.request.urlopen(urllib.request.Request(URL,headers={'Range':f'bytes={self.pos}-{self.pos+n-1}'}),timeout=120) as r:
   assert r.status==206;d=r.read()
  assert len(d)==n;self.pos+=len(d);return d
 def seekable(self):return True

def main():
 dest=ROOT/'data/robotap/robotap_split0.pkl';dest.parent.mkdir(parents=True,exist_ok=True)
 if dest.exists(): print('Already present',dest);return
 remote=Remote();z=zipfile.ZipFile(remote);info=z.getinfo('robotap/robotap_split0.pkl')
 remote.seek(info.header_offset);header=struct.unpack('<4s5H3I2H',remote.read(30))
 start=info.header_offset+30+header[-2]+header[-1]
 print('Downloading compressed bytes',info.compress_size,flush=True)
 req=urllib.request.Request(URL,headers={'Range':f'bytes={start}-{start+info.compress_size-1}'})
 dec=zlib.decompressobj(-15);crc=0;size=0;sha=hashlib.sha256();compressed=0
 tmp=dest.with_suffix('.partial')
 with urllib.request.urlopen(req,timeout=120) as r,tmp.open('wb') as f:
  assert r.status==206
  while chunk:=r.read(4*1024*1024):
   compressed+=len(chunk);out=dec.decompress(chunk);f.write(out);crc=zlib.crc32(out,crc);sha.update(out);size+=len(out)
  out=dec.flush();f.write(out);crc=zlib.crc32(out,crc);sha.update(out);size+=len(out)
 assert compressed==info.compress_size and size==info.file_size and crc==info.CRC and dec.eof
 tmp.rename(dest)
 (dest.parent/'download_manifest.json').write_text(json.dumps({'source':URL,'zip_member':info.filename,'bytes':size,'sha256':sha.hexdigest(),'zip_crc_verified':True},indent=2))
 print('Verified',dest,size,flush=True)
if __name__=='__main__':main()
