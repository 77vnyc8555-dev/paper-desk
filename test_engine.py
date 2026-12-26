import os, tempfile
from paper_engine import *
def flat(): return [(i,100,100.2,99.8,100,10) for i in range(20)]
def trend(d): return [(i,100,101,99,100+d*i*0.1,10) for i in range(21)]
def brk(d, vol=40): return flat()+[(20,100,100+max(d,0)+.1,100+min(d,0)-.1,100+d*.8,vol)]
results=[]
for d,side in ((1,"LONG"),(-1,"SHORT")):
    assert signal(brk(d),trend(d))==side
    assert signal(brk(d),trend(-d)) is None      # BTC against
    assert signal(brk(d,25),trend(d)) is None    # volume exactly 2.5x
    for kind in ("TP","SL"):
        p=tempfile.mktemp(); c=db(p); k=brk(d); step(c,"T",k,trend(d))
        e=k[-1][4]; m=d*(.03 if kind=="TP" else -.02); x=e*(1+m)
        step(c,"T",k+[(21,e,max(e,x),min(e,x),x,10)],trend(d)); c.close()
        c=db(p); r=report(c)                     # reopened from disk
        row=c.execute("SELECT reason,pnl,fees FROM trades").fetchone()
        assert row[0]==kind and r["closed"]==1
        results.append((side,kind,round(row[1],4),round(row[2],4),r["balance"])); c.close(); os.remove(p)
for r in results: print(*r)
print("ALL PASSED")
# catch-up: signal then target, processed in separate runs
c=db(tempfile.mktemp()); k=brk(1); b=trend(1)
run(c,{"T":k[:-1]},b); run(c,{"T":k},b); e=k[-1][4]
k2=k+[(21,e,e*1.03,e,e*1.02,10)]; run(c,{"T":k2},b); run(c,{"T":k2},b)
assert report(c)["closed"]==1 and report(c)["open"]==0
print("CATCH-UP PASSED")
