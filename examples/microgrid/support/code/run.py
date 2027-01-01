from pathlib import Path
import sys, os
from concurrent.futures import ProcessPoolExecutor
import main_dispatch as main
import dispatch as base
from main_dispatch import pd,np,DATES,S,SHOW
from openpyxl import load_workbook
def hh(i):
    return f'{i//6%24}:{i%6}0'+('+1' if i>=144 else '')

def civil(f,q):
    cols=['charge_kwh','discharge_kwh','soc_in_kwh','soc_out_kwh']
    m=f[cols].to_numpy()
    if q==1:m=np.roll(m,1,axis=0)
    else:m=np.vstack(([0.,0.,6000.,6000.],m[:-1]))
    x=m.reshape(-1,6,24,4)
    assert np.max(np.abs(m[:-1,3]-m[1:,2]))<=1e-6
    rows=[]
    for d,z in zip(f.plan_date.unique(),x):
        for j in range(6):
            rows.append((d,f'{4*j}:00-{4*j+4}:00',*z[j,:,:2].sum(axis=0),['0:00','24:00','','','',''][j],
                         [z[0,0,2],z[-1,-1,3],None,None,None,None][j]))
    return rows

def event_rows(f):
    out=[]
    for d,e in zip(f.plan_date.unique(),f.emergency_kwh.to_numpy().reshape(-1,144)):
        cut=np.flatnonzero(np.diff(np.r_[False,e>1e-7,False]))
        if not len(cut):out.append((d,'无',0.))
        for i,j in cut.reshape(-1,2):
            out.append((d,hh(i+1)+'-'+hh(j+1),e[i:j].sum()))
    return out

BOOK={(1,'Q1'):'1',(2,'A'):'2',(3,'D'):'3',(4,'A'):'4-2',(4,'D'):'4-3'}
def writebook(q,p,f,folder):
    name='result'+BOOK[q,p]+'.xlsx'
    book=load_workbook(folder/'附件5'/name)
    for tab,col,amt in [('计划购电量','plan_kwh','plan_yuan'),('调整购电量','contract_kwh','contract_yuan')]:
        if tab not in book.sheetnames:continue
        ws=book[tab]
        for i,(_,z) in enumerate(f.groupby('plan_date'),2):
            for j,val in enumerate(z[col],2):
                if q==1:ws.cell(j,2,float(val))
                else:ws.cell(i,j,float(val))
            if q>1:
                ws.cell(i,146,'=SUM(B%d:EO%d)'%(i,i))
                ws.cell(i,147,float(z[amt].sum()))
    ws=book['充放电量']
    if q>1:
        for rng in list(ws.merged_cells.ranges):ws.unmerge_cells(str(rng))
        ws.delete_rows(2,ws.max_row-1)
    for i,(d,t,c,b,at,E) in enumerate(civil(f,q),2):
        off=int(q>1)
        if off and (i-2)%6==0:ws.cell(i,1).value=pd.Timestamp(d).to_pydatetime()
        ws.cell(i,off+1).value=t
        ws.cell(i,off+2).value=float(c)
        ws.cell(i,off+3).value=float(b)
        if at:
            ws.cell(i,off+4).value=at
            ws.cell(i,off+5).value=float(E)
    if q>1:
        ws=book['紧急购电量']
        for rng in list(ws.merged_cells.ranges):ws.unmerge_cells(str(rng))
        if ws.max_row>1:ws.delete_rows(2,ws.max_row-1)
        prev=None
        for d,t,e in event_rows(f):
            ws.append([pd.Timestamp(d).to_pydatetime() if prev!=d else None,t,float(e)])
            prev=d
    book.save(S/name)
def select_jan(q,pol,module):
    z=module.Inputs(q)
    for x in [z.L,z.P,z.p]+([z.F] if q>=3 else []):x[31:]=np.nan
    ref='A' if pol=='A' else 'B'
    def score(p,w):
        s=(6000.,6000.)
        total=0
        for d in range(23,30):
            cost,s,_=module.day(z,d,p,w,s,[],0)
            total+=cost
        return total+z.v0*(6000-s[0])
    models=['single'] if module is base else list(dict.fromkeys(main.canonical(q,pol,v) for v in main.VARIANTS))
    scores=[]
    for i,v in enumerate(models):
        if module is main:main.select(z,pol,v)
        a,b=score(ref,7),score(ref,14)
        w=7 if a<=b+1e-5 else 14
        if v!='E0':scores.append((score(pol,w),len(getattr(z,'mods','')),i,w,v))
    return min([r for r in scores if r[0]<=min(scores)[0]+1e-5],key=lambda r:r[1:3])[3:]
def solve(job):
    q,p,mode,folder=job
    mod=base if mode=='base' else main
    z=mod.Inputs(q)
    log=[]
    if q==1:f=mod.one(z,log,1)
    else:
        w,v=select_jan(q,'A' if p=='A' else 'D',mod)
        if mod is main:main.select(z,p,v)
        state=(6000.,6000.)
        rows=[]
        for d in range(31,365):
            r,state,_=mod.day(z,d,p,w,state,log,1,audit=True)
            rows.append(r)
        f=pd.concat(rows,ignore_index=True)
    f['contract_yuan']=f.plan_yuan+f.adjust_delta_yuan
    assert abs(f.contract_kwh+f.emergency_kwh+(f.pv_kw-f.load_kw)/6+
               f.discharge_kwh-f.charge_kwh-f.spill_kwh).max()<1e-6
    cols=['plan_kwh','contract_kwh','plan_yuan','contract_yuan','emergency_kwh','emergency_yuan','total_yuan']
    daily=f.groupby('plan_date')[cols].sum()
    daily['end_kwh']=f.groupby('plan_date').soc_out_kwh.last()
    daily.to_csv(S/f'{mode}{q}{p}.csv')
    if mod is main and (q,p) in BOOK:writebook(q,p,f,folder)
    return mode,q,p,f.total_yuan.sum(),len(log)
if __name__=='__main__':
    folder=Path(sys.argv[1]).resolve()
    assert (folder/'附件1.xlsx').is_file()
    from prepare import normalize
    normalize(folder)
    paths=[(1,'Q1'),(2,'A'),(3,'B'),(3,'C'),(3,'D'),(4,'A'),(4,'B'),(4,'C'),(4,'D')]
    modes=['main','base'] if '--base' in sys.argv else ['main']
    with ProcessPoolExecutor(max_workers=min(6,os.cpu_count() or 1)) as pool:
        for result in pool.map(solve,[(q,p,m,folder) for m in modes for q,p in paths]):
            print(*result,flush=True)
