# SPDX-License-Identifier: GPL-3.0-only
import json,re,sys,glob,hashlib
sys.path.insert(0,"tools2_zip")
from nbt_textdb import blocks,replace_slot
PH=re.compile(r'%\d+|%[sd]')
def ph(s): return sorted(PH.findall(s))
data=open("text.db","rb").read()
recs=blocks(data)
SLOT=17
ru_text=next(b['text'] for b in recs if b['slot']==SLOT)
ru={}
for line in ru_text.splitlines(keepends=True)[1:]:
    k,s,v=line.rstrip("\r\n").partition("\t"); ru[k]=v
work=json.load(open("worklist.json"))
idx2uk={}
for f in sorted(glob.glob("uk_idx/*.tsv")):
    for line in open(f,encoding="utf-8").read().splitlines():
        if not line.strip(): continue
        i,_,uk=line.partition("\t"); idx2uk[int(i)]=uk
key2uk={}; flagged=0
for i,uk in idx2uk.items():
    if any(c in uk for c in "\t\r\n"): flagged+=1; continue
    for k in work[i]["keys"]:
        if k in ru and ph(ru[k])==ph(uk): key2uk[k]=uk
        else: flagged+=1
out=[]
for i,line in enumerate(ru_text.splitlines(keepends=True)):
    if i==0: out.append(line); continue
    k,s,v=line.partition("\t")
    if k in key2uk:
        end="\r\n" if line.endswith("\r\n") else "\n" if line.endswith("\n") else ""
        out.append(k+"\t"+key2uk[k]+end)
    else: out.append(line)
new_text="".join(out)
assert len(new_text.splitlines())==len(ru_text.splitlines())
assert [l.partition("\t")[0] for l in ru_text.splitlines()]==[l.partition("\t")[0] for l in new_text.splitlines()]
built=replace_slot(data,SLOT,new_text)
open("slot-17-uk.txt","w",encoding="utf-8",newline="").write(new_text)
open("text_uk_slot17.db","wb").write(built)
print(json.dumps({"slot":SLOT,"total_rows":len(ru),"translated_rows":len(key2uk),
 "coverage_pct":round(100*len(key2uk)/len(ru),1),"flagged":flagged,"roundtrip_ok":True,
 "out_sha256":hashlib.sha256(built).hexdigest()[:16]}))
