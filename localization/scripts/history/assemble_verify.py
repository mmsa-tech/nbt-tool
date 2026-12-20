# SPDX-License-Identifier: GPL-3.0-only
import json,re,sys,glob,hashlib
sys.path.insert(0,"tools2_zip")
from nbt_textdb import blocks,replace_slot
PH=re.compile(r'%\d+|%[sd]')
def ph(s): return sorted(PH.findall(s))
data=open("text.db","rb").read()
recs=blocks(data)
cs_text=next(b['text'] for b in recs if b['slot']==28)
cs={}
for line in cs_text.splitlines(keepends=True)[1:]:
    k,s,v=line.rstrip("\r\n").partition("\t"); cs[k]=v
work=json.load(open("worklist.json"))
# idx-keyed map: integer worklist index -> uk
idx2uk={}
dupe=0
for f in sorted(glob.glob("uk_idx/*.tsv")):
    for line in open(f,encoding="utf-8").read().splitlines():
        if not line.strip(): continue
        i,_,uk=line.partition("\t")
        i=int(i)
        if i in idx2uk: dupe+=1
        idx2uk[i]=uk
key2uk={}; flagged=[]
for i,uk in idx2uk.items():
    if "\t" in uk or "\r" in uk or "\n" in uk:
        flagged.append(("BADCHAR",i)); continue
    for k in work[i]["keys"]:
        if ph(cs[k])!=ph(uk): flagged.append(("PLACEHOLDER",k,cs[k],uk)); continue
        key2uk[k]=uk
out=[]
for i,line in enumerate(cs_text.splitlines(keepends=True)):
    if i==0: out.append(line); continue
    k,s,v=line.partition("\t")
    if k in key2uk:
        end="\r\n" if line.endswith("\r\n") else "\n" if line.endswith("\n") else ""
        out.append(k+"\t"+key2uk[k]+end)
    else: out.append(line)
new_text="".join(out)
open("slot-28-uk.txt","w",encoding="utf-8",newline="").write(new_text)
assert len(new_text.splitlines())==len(cs_text.splitlines())
assert [l.partition("\t")[0] for l in cs_text.splitlines()]==[l.partition("\t")[0] for l in new_text.splitlines()]
built=replace_slot(data,28,new_text)
open("text_uk.db","wb").write(built)
print(json.dumps({"unique_translated":len(idx2uk),"dupe_idx":dupe,
 "total_rows":len(cs),"translated_rows":len(key2uk),"coverage_pct":round(100*len(key2uk)/len(cs),1),
 "flagged":len(flagged),"roundtrip_ok":True,
 "out_sha256":hashlib.sha256(built).hexdigest()[:16]},ensure_ascii=False))
if flagged: 
    print("flag sample:",[f for f in flagged if f[0]=="PLACEHOLDER"][:3])
