import secrets,socket,struct,ipaddress,sys,importlib.util,time
sys.dont_write_bytecode=True
s=importlib.util.spec_from_file_location('probe','tests/internet_direct_probe.py')
p=importlib.util.module_from_spec(s); s.loader.exec_module(p)
cookie=0x2112a442
def stun(sock, host,port):
 trans=secrets.token_bytes(12)
 msg=struct.pack('!HHI12s',1,0,cookie,trans)
 sock.sendto(msg,(host,port))
 end=time.monotonic()+4
 while time.monotonic()<end:
  try: d,source=sock.recvfrom(2048)
  except socket.timeout: continue
  if len(d)<20: continue
  typ,length,magic,tid=struct.unpack_from('!HHI12s',d)
  if (typ,magic,tid)!=(0x101,cookie,trans): continue
  if len(d)<20+length: raise ValueError("truncated")
  pos=20
  while pos+4 <= 20+length:
   atype,alen=struct.unpack_from('!HH',d,pos)
   val=d[pos+4:pos+4+alen]
   pos+=4+((alen+3)//4)*4
   if atype in (0x20,1) and len(val)>=8 and val[1]==1:
    port=struct.unpack_from('!H',val,2)[0]
    addr=struct.unpack_from('!I',val,4)[0]
    if atype==0x20: port^=cookie>>16; addr^=cookie
    return (str(ipaddress.IPv4Address(addr)),port)
 raise TimeoutError
with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
 sock.bind(('',28840));sock.settimeout(.5)
 origin=p.discover(sock)
 print('Sonic server reported a public address')
 results=[]
 for name,port in [('stun.l.google.com',19302),('stun1.l.google.com',19302),('stun.cloudflare.com',3478)]:
  try:
   result=stun(sock,name,port)
   results.append(result)
   print(name, 'same address:',result[0]==origin[0], 'same port:',result[1]==origin[1])
  except Exception as e: print(name, type(e).__name__)
 again=p.discover(sock)
 print('Original destination mapping remained stable:',again==origin)
 if len(results)==3:
  ports=[origin[1],*[v[1] for v in results]]
  steps=[(b-a) % 65536 for a,b in zip(ports,ports[1:])]
  print('Mappings allocate successive ports:', all(v==1 for v in steps))
  print('Other three mappings use one port:', len(set(ports[1:]))==1)
