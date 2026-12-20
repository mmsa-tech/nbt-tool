# SPDX-License-Identifier: GPL-3.0-only
"""Read NBT text.db containers and their NRV-style bit streams.

Format recovered from the user's HmiMain3D (decoder at 0x08d49cac).
No original file is modified. All offsets and decompressed sizes are checked.
"""
import argparse
import hashlib
import json
import struct
from collections import defaultdict,deque
from pathlib import Path

def decompress(payload):
    expected = struct.unpack_from('<I', payload)[0]
    if not 0 < expected <= 32*1024*1024:
        raise ValueError('Invalid decompressed size')
    src=memoryview(payload)[4:]
    pos=0
    bits=0
    out=bytearray()
    last=1
    def byte():
        nonlocal pos
        if pos>=len(src): raise ValueError('Truncated compressed stream')
        value=src[pos]; pos+=1
        return value
    def bit():
        nonlocal bits
        bits <<= 1
        if not bits & 255: bits=byte()*2+1
        return (bits>>8)&1
    while True:
        while bit():
            out.append(byte())
            if len(out)>expected: raise ValueError('Literal exceeds output size')
        offset=1
        while True:
            offset=offset*2+bit()
            if bit(): break
            offset=(offset-1)*2+bit()
            if offset>0x1000002: raise ValueError('Invalid offset code')
        if offset==2:
            offset=last
            length=bit()
        else:
            offset=(offset-3)*256+byte()
            if offset==0xffffffff: break
            length=(~offset)&1
            offset=(offset>>1)+1
            last=offset
        length=length*2+bit()
        if length==0:
            length=1
            while True:
                length=length*2+bit()
                if length>expected: raise ValueError('Invalid match length')
                if bit(): break
            length+=2
        length+=int(offset>0x500)+1
        if offset>len(out) or len(out)+length>expected:
            raise ValueError('Match outside output bounds')
        for _ in range(length): out.append(out[-offset])
    if pos!=len(src) or len(out)!=expected:
        raise ValueError(f'Size mismatch: input {pos}/{len(src)}, output {len(out)}/{expected}')
    return bytes(out)

def blocks(data):
    if data[:4]!=bytes.fromhex('decafbad') or len(data)<1056:
        raise ValueError('Unsupported text database')
    result=[]
    for slot in range(256):
        entry=struct.unpack_from('>I',data,32+slot*4)[0]
        if not entry: continue
        if entry<1056 or entry+24>len(data): raise ValueError('Invalid entry')
        kind,offset,marker,zero,sentinel,count=struct.unpack_from('>6I',data,entry)
        if (kind,marker,zero,sentinel,count)!=(0x22000001,0xdeadbeef,0,0xffffffff,256):
            raise ValueError(f'Unsupported descriptor in slot {slot}')
        mode,size=struct.unpack_from('>II',data,offset)
        if mode!=1 or offset+8+size>len(data): raise ValueError('Unsupported payload')
        raw=decompress(data[offset+8:offset+8+size])
        text=raw.decode('utf-16')
        result.append({'slot':slot,'entry_offset':entry,'payload_offset':offset,
                       'compressed_size':size,'raw_size':len(raw),'text':text})
    return result

def compress(raw, matches=True):
    """Encode bounded LZ matches using the observed native bit-stream format."""
    out=bytearray(struct.pack('<I',len(raw)))
    control=-1
    remaining=0
    def bit(value):
        nonlocal control,remaining
        if not remaining:
            control=len(out); out.append(0); remaining=8
        remaining-=1
        out[control]|=value<<remaining
    def prefix(target):
        tail=[target&1,1]
        previous=target>>1
        while previous!=1:
            b=previous&1
            intermediate=(previous>>1)+1
            tail=[intermediate&1,0,b]+tail
            previous=intermediate>>1
        for value in tail: bit(value)
    positions=defaultdict(lambda:deque(maxlen=32))
    pos=0
    while pos<len(raw):
        best=0;distance=0
        if matches and pos+3<=len(raw):
            for candidate in reversed(positions[raw[pos:pos+3]]):
                dist=pos-candidate
                if dist>65535: break
                length=0
                limit=min(512,len(raw)-pos)
                while length<limit and raw[candidate+length]==raw[pos+length]: length+=1
                if length>best and length>=3+int(dist>0x500):best=length;distance=dist
                if length==limit:break
        if best:
            count=best-1-int(distance>0x500)
            first=count>>1 if count<=3 else 0
            code=2*(distance-1)+(1-first)
            bit(0);prefix((code>>8)+3);out.append(code&255)
            if count<=3:bit(count&1)
            else:
                bit(0)
                binary=bin(count-2)[3:]
                for index,digit in enumerate(binary):
                    bit(int(digit));bit(int(index==len(binary)-1))
            step=best
        else:
            bit(1);out.append(raw[pos]);step=1
        if matches:
            for p in range(pos,pos+step):
                if p+3<=len(raw):positions[raw[p:p+3]].append(p)
        pos+=step
    bit(0)
    prefix(0x1000002)
    out.append(255)
    encoded=bytes(out)
    if decompress(encoded)!=raw: raise ValueError('Encoder round trip failed')
    return encoded

def replace_slot(data,slot,text):
    originals=blocks(data)
    old=next(b for b in originals if b['slot']==slot)
    payload=compress(b'\xff\xfe'+text.encode('utf-16le'))
    result=bytearray(data)
    # Append the new payload; retain all existing blocks and change one pointer.
    struct.pack_into('>I',result,old['entry_offset']+4,len(result))
    result+=struct.pack('>II',1,len(payload))+payload
    after=blocks(result)
    for b in after:
        expected=text if b['slot']==slot else next(x['text'] for x in originals if x['slot']==b['slot'])
        if b['text']!=expected: raise ValueError('Unexpected change to another language')
    return bytes(result)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    data=args.source.read_bytes()
    result=blocks(data)
    args.output.mkdir(parents=True,exist_ok=True)
    for b in result:
        (args.output/f'slot-{b["slot"]:02d}.txt').write_text(b['text'],encoding='utf-8',newline='')
    report={'source':str(args.source.resolve()),'sha256':hashlib.sha256(data).hexdigest(),
            'blocks':[{k:v for k,v in b.items() if k!='text'} for b in result]}
    (args.output/'inventory.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({'blocks':len(result),'output':str(args.output)}))

if __name__=='__main__': main()
