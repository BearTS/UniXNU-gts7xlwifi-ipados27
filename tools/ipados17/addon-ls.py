# List the files in a package.
import struct,sys
d=open(sys.argv[1],'rb').read(); n=struct.unpack_from('<I',d,8)[0]; a=24
for _ in range(n):
    p,m,s,z=struct.unpack_from('<IIQQ',d,a); a+=24; print(oct(m),s,d[a:a+p-1].decode()); a+=(p+7)&~7; a+=(z+7)&~7
