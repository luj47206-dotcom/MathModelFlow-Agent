"""Single-scenario baseline only. Cold-start HiGHS, physical execution and rolling orders."""
import os, time, warnings, functools
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import numpy as np, pandas as pd
from scipy import sparse as sp
from scipy.optimize import linprog,OptimizeWarning
from flow import S
warnings.filterwarnings("ignore",message="Unrecognized options.*threads.*",category=OptimizeWarning)
H=5000/6
DATES=pd.date_range('2025-01-01',periods=365)
SHOW=[DATES.get_loc(pd.Timestamp('2025-'+d)) for d in ('03-20','06-21','09-23','12-21')]
class Inputs:
    def __init__(self,q):
        tab=pd.read_csv(S/'data/shared/T0_1_timeline.csv',float_precision='round_trip')
        self.fix=tab.price.to_numpy()[:144]
        self.v0=.9*np.quantile(self.fix,.1)
        self.q=q
        self.single=tab.iloc[:144]
        self.L,self.P,self.p=[tab[c].to_numpy()[144:].reshape(365,144) for c in ['load_kw','pv_kw','price']]
        if q>=3:
            self.F=pd.read_csv(S/'data/shared/T0_2_vintages.csv',float_precision='round_trip').pv_hat_kw.to_numpy().reshape(365,4,24)
    def history(self,d,W):
        assert d>=W+1
        return tuple(z[d-W-1:d-1].mean(axis=0) for z in (self.L,self.P,self.p))
    def forecast(self,d,k,endlabel=False):
        # Anchor at last interval that is complete when the bulletin arrives.
        r=k*36
        start=max(0,r-int(not endlabel))
        idx=(d*144+r-1-int(not endlabel))
        anchor=self.P.ravel()[idx]
        nodes=np.r_[r-int(not endlabel),r+np.arange(1,25)*6]
        return np.interp(np.arange(start+1,145),nodes,np.r_[anchor,self.F[d,k]])

def bill(g,a,p):
    return p*(np.minimum(g,a)+.5*np.maximum(g-a,0)+1.5*np.maximum(a-g,0))

@functools.lru_cache(None)
def matrix(N,eta,free_revision):
    # x = [u, E_end, max(0, n + B(u) - locked), |u|, optional cost in energy units]
    I=sp.eye(N,format='csr')
    O=sp.csr_matrix((N,N))
    D=I-sp.diags(np.ones(N-1),-1,shape=(N,N))
    def row(*a):
        return sp.hstack(list(a)+[O]*(4+int(free_revision)-len(a)),format='csr')
    eq=row(-I,D)
    blocks=[row(I/eta,O,-I),row(I*eta,O,-I),row(I,O,O,-I),row(-I,O,O,-I)]
    if free_revision: blocks += [row(O,O,.5*I,O,-I),row(O,O,1.5*I,O,-I)]
    return eq,sp.vstack(blocks,format='csr')

def lp(n,p,E0,v,log,tag,eta=.9,base=None,locked=None,cycle=False,snapshot=None):
    """In a free order the 5p shortfall is dominated by buying at <=1.5p.
    Eliminate that shortfall exactly. With locked orders optimize only residual shortfall."""
    start=time.perf_counter()
    N=len(n)
    assert np.isfinite(n).all() and (p>0).all() and len(p)==N
    rev=base is not None and locked is None
    eq,A=matrix(N,eta,rev)
    b=np.zeros(N); b[0]=E0
    raw=-n if locked is None else locked-n
    rhs=np.r_[raw,raw,np.zeros(2*N)]
    if rev: rhs=np.r_[rhs,-.5*base,.5*base]
    L=A.shape[1]
    cost=np.zeros(L); cost[2*N-1]=-v
    c0=6000*v
    if locked is not None:
        c0+=bill(base,locked,p).sum()
        cost[2*N:3*N]=5*p
    elif rev:cost[4*N:]=p
    else:cost[2*N:3*N]=p
    lo=np.zeros(L); hi=np.full(L,np.inf)
    lo[:N]=-H/eta; hi[:N]=H*eta
    lo[N:2*N]=1200;hi[N:2*N]=10800
    if cycle:
        hi[:N]=np.minimum(hi[:N],eta*np.maximum(-n,0))
        lo[2*N-1]=hi[2*N-1]=E0
    bounds=np.column_stack((lo,hi))
    obj=cost
    for stage in (1,2):
        for attempt,tol in enumerate([1e-8,1e-9,1e-10,5e-9]):
            opt=dict(threads=1,time_limit=max(.01,20-(time.perf_counter()-start)),presolve=attempt<2,
                     primal_feasibility_tolerance=tol,dual_feasibility_tolerance=tol)
            res=linprog(obj,A,rhs,eq,b,bounds,method='highs-ds',options=opt)
            if not res.success:continue
            x=res.x
            viol=max(0.,np.max(A@x-rhs),np.max(np.abs(eq@x-b)),np.max(lo-x),np.max(x-hi))
            dual=rhs@res.ineqlin.marginals+b@res.eqlin.marginals+lo@res.lower.marginals+np.minimum(hi,1e20)@res.upper.marginals
            gap=abs(dual-res.fun)/max(1.,abs(res.fun))
            if gap<=1e-7 and viol<=1e-6:break
        else:raise RuntimeError((tag,stage,res.message))
        offset=c0 if stage==1 else 0.
        log.append((*tag,stage,attempt,res.status,res.nit,res.fun+offset,dual+offset,gap,viol,time.perf_counter()-start))
        if snapshot:snapshot(stage,x,res.fun+offset)
        if stage==1:
            best=res.fun+c0
            A=sp.vstack([A,sp.csr_matrix(cost[None,:])],format='csr')
            rhs=np.r_[rhs,res.fun+1e-7]
            obj=np.zeros(L);obj[3*N:4*N]=1.
    assert time.perf_counter()-start<=20 and cost@x+c0<=best+1.2e-6
    return best,np.maximum(0,x[2*N:3*N]) if locked is None else locked.copy(),np.clip(x[N:2*N],1200,10800)

def track(E,target,m,eta):
    low=-min(H,max(-m,0),eta*(E-1200))/eta
    high=eta*min(H,max(m,0),(10800-E)/eta)
    u=min(high,max(low,target-E))
    c=max(u,0)/eta
    b=max(-u,0)*eta
    return min(10800.,max(1200.,E+u)),c,b,max(0.,c-b-m),max(0.,m-c+b)

def frame(q,pol,d,L,P,p,ph,nh,g,a,T,E,c,b,e,w,issues,vintages,endlabel=False):
    date=DATES[d]
    t=np.arange(1,145)
    clock=date+pd.to_timedelta(10*(t-int(endlabel)),unit='min')
    charge=bill(g,a,p)
    return pd.DataFrame(dict(question=f'Q{q}',mode='baseline',policy=pol,plan_date=date.strftime('%Y-%m-%d'),
        slot=t,start=clock,end=clock+pd.Timedelta(minutes=10),issue_time=date+pd.to_timedelta(issues,unit='h'),
        history_cutoff=str(date-pd.Timedelta(days=1)+pd.Timedelta(minutes=10)) if q>1 else 'NA',
        forecast_vintage=vintages,load_kw=L,pv_kw=P,price=p,price_hat=ph,net_hat_kwh=nh,plan_kwh=g,
        contract_kwh=a,target_kwh=T,soc_in_kwh=E[:-1],soc_out_kwh=E[1:],charge_kwh=c,discharge_kwh=b,
        emergency_kwh=e,spill_kwh=w,pv_curtail_kwh=np.minimum(P/6,w),paid_unused_kwh=np.maximum(w-P/6,0),
        plan_yuan=p*g,adjust_delta_yuan=charge-p*g,emergency_yuan=5*p*e,total_yuan=charge+5*p*e))

def one(inp,log,run,case='normal',snapshot=None):
    eta=np.sqrt(.9) if case=='eff' else .9
    z=inp.single
    order=np.arange(144) if case=='end' else np.r_[143,np.arange(143)]
    L,P,p=(z[k].to_numpy()[order] for k in ['load_kw','pv_kw','price'])
    if case=='flat':p=np.ones(144);P=np.zeros(144)
    if case=='micro':L=L+.001*(L-P)
    n=(L-P)/6
    _,g,T=lp(n,p,6000,0,log,(run,'Q1',0,case,0,'plan'),eta,cycle=True,snapshot=snapshot)
    E=np.r_[6000,T]
    u=np.diff(E); c=u.clip(min=0)/eta;b=(-u).clip(min=0)*eta
    w=g-n-c+b
    assert w.min()>=-1e-6 and p@g<=p@np.maximum(n,0)+1e-5
    f=frame(1,'Q1',0,L,P,p,p,n,g,g,T,E,c,b,np.zeros(144),w.clip(min=0),np.zeros(144),'NA',True)
    f['slot']=order+1
    f['start']=DATES[0]+pd.to_timedelta(f.slot*10,unit='min')
    f['end']=f.start+pd.Timedelta(minutes=10)
    return f.sort_values('slot').reset_index(drop=True)

def day(inp,d,pol,W,initial,log,run,case='normal',audit=False):
    eta=np.sqrt(.9) if case=='eff' else .9
    endlabel=case=='end'
    q=inp.q
    actual,pred=initial
    lh,hist_pv,hist_price=inp.history(d,W)
    ph=hist_price if q==4 and case!='fixed' else inp.fix
    if case=='oracle':ph=inp.p[d]
    v=0. if case=='nov' else eta*np.quantile(ph,.1)
    pv=hist_pv if pol=='A' else inp.forecast(d,0,endlabel)
    base_pv=pv.copy()
    factor=1.001 if case=='micro' else 1.
    nh=(lh-pv)*factor/6
    logtag=(run,pol,d,case)
    _,g,T=lp(nh,ph,pred,v,log,(*logtag,0,'plan'),eta)
    a=g.copy();init_target=T.copy()
    issues=np.zeros(144,int); versions=[]; delta=np.zeros(144)
    E=np.empty(145);E[0]=actual
    c,b,e,w=np.zeros((4,144))
    L,P=inp.L[d],inp.P[d]
    p=inp.p[d] if q==4 and case!='fixed' else inp.fix
    # Only the current interval is exposed to tracking after the applicable order is locked.
    for t in range(144):
        k=t+int(not endlabel)
        if pol in 'CD' and k in (36,72,108):
            if pol=='D':
                pv[t:]=inp.forecast(d,k//36,endlabel)*({'low':.9,'high':1.1}.get(case,1.))
                nh[t:]=(lh[t:]-pv[t:])*factor/6
            ref=a[t:].copy() if case=='step' else g[t:]
            keep,_,K=lp(nh[t:],ph[t:],E[t],v,log,(*logtag,k//6,'keep'),eta,ref,a[t:])
            free,A,M=lp(nh[t:],ph[t:],E[t],v,log,(*logtag,k//6,'free'),eta,ref)
            accept=bool(keep-free>1e-5)
            old=a[t:].copy()
            if accept:
                a[t:]=A;T[t:]=M
                if case=='step':delta[t:]+=bill(old,A,p[t:])-old*p[t:]
            else:T[t:]=K
            issues[t:]=k//6
            if audit:versions.append((t,old,a[t:].copy(),keep,free,accept,k//36))
        E[t+1],c[t],b[t],e[t],w[t]=track(E[t],T[t],a[t]-(L[t]-P[t])/6,eta)
    charge=g*p+delta if case=='step' else bill(g,a,p)
    total=(charge+5*e*p).sum()
    nxt=(E[-1],T[-1])
    if not audit:return total,nxt,(g,init_target,a,T,E)
    vintages='NA' if pol=='A' else DATES[d]+pd.to_timedelta(issues if pol=='D' else np.zeros(144),unit='h')
    f=frame(q,pol,d,L,P,p,ph,nh,g,a,T,E,c,b,e,w,issues,vintages,endlabel)
    f['pv_hat_kw']=pv; f['pv_midnight_kw']=base_pv
    f['initial_target_kwh']=init_target
    f['pred_start_kwh']=pred
    f['window_days']=W
    assert abs(f.total_yuan.sum()-total)<1e-5
    return f,nxt,versions
