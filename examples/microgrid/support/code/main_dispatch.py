"""Full-domain rolling linear programs. Cold-start HiGHS, physical execution and rolling orders."""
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
        if q>1:
            self.means,self.threshold,self.group=self.fit(self.L)
        if q>=3:
            self.F=pd.read_csv(S/'data/shared/T0_2_vintages.csv',float_precision='round_trip').pv_hat_kw.to_numpy().reshape(365,4,24)
    @staticmethod
    def fit(L):
        means=L[:14].reshape(2,7,144).mean(axis=(0,2))
        values=np.sort(means)
        i=np.argmax(np.diff(values))
        cut=values[i:i+2].mean()
        return means,cut,means>cut
    def members(self,d,W):
        assert W in (7,14) and d>=15
        ids=np.arange(d-W-1,d-1)
        keep=ids[self.group[ids%7]==self.group[d%7]]
        assert d-7 in keep and max(keep)<=d-2
        return keep
    def history(self,d,W):
        keep=self.members(d,W)
        return self.L[keep].mean(axis=0),self.P[d-W-1:d-1].mean(axis=0),self.p[keep].mean(axis=0)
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
def matrix(N,eta,s,rev):
    # blocks u, E, order, |u|, scenario-specific shortfall, revised fee/p
    I=sp.eye(N,format='csr');O=sp.csr_matrix((N,N))
    D=I-sp.diags(np.ones(N-1),-1,shape=(N,N))
    def row(*a):
        return sp.hstack(list(a)+[O]*(4+s+int(rev)-len(a)),format='csr')
    eq=row(-I,D)
    blocks=[row(I,O,O,-I),row(-I,O,O,-I)]
    for j in range(s):
        for slope in (1/eta,eta):
            blocks.append(row(I*slope,O,-I,O,*([O]*j),-I))
    if rev:
        for slope in (.5,1.5):blocks.append(row(O,O,I*slope,O,*([O]*s),-I))
    A=sp.vstack(blocks,format='csr')
    assert np.all(A.getnnz(axis=0)+eq.getnnz(axis=0)>0)
    return eq,A

def lp(n,p,E0,v,log,tag,eta=.9,base=None,locked=None,cycle=False,snapshot=None):
    start=time.perf_counter()
    n=np.atleast_2d(n)
    s,N=n.shape
    assert s==(1 if cycle else 7) and np.isfinite(n).all() and (p>0).all() and len(p)==N
    rev=base is not None
    eq,A=matrix(N,eta,s,rev)
    b=np.zeros(N); b[0]=E0
    rhs=np.r_[np.zeros(2*N),-np.repeat(n,2,axis=0).ravel()]
    if rev:rhs=np.r_[rhs,-.5*base,.5*base]
    L=A.shape[1]
    cost=np.zeros(L);cost[2*N-1]=-v
    c0=6000*v
    cost[4*N:(4+s)*N]=np.tile(5*p/s,s)
    if rev:cost[-N:]=p
    else:cost[2*N:3*N]=p
    lo=np.zeros(L);hi=np.full(L,np.inf)
    lo[:N]=-H/eta;hi[:N]=H*eta
    lo[N:2*N]=1200;hi[N:2*N]=10800
    if locked is not None:lo[2*N:3*N]=hi[2*N:3*N]=locked
    if cycle:
        hi[4*N:5*N]=0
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
    return pd.DataFrame(dict(question=f'Q{q}',mode='main',policy=pol,plan_date=date.strftime('%Y-%m-%d'),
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

VARIANTS={'E0':'','E2':'2','K12':'12','K23':'23','K123':'123','K1235':'1235','K12356':'12356'}
def effective(q,pol,v):
    return ''.join(m for m in VARIANTS[v] if (m!='3' or pol!='A') and (m!='6' or q==4))
def canonical(q,pol,v):
    return next(i for i in VARIANTS if effective(q,pol,i)==effective(q,pol,v))
def select(z,pol,v):
    z.variant=canonical(z.q,pol,v)
    z.mods=effective(z.q,pol,v)
GROUP=np.minimum(np.arange(1,145)//36,3)
def tick(k,end):
    return max(0,36*k-int(not end))

def blend(z,d,W,k,price,end):
    t=tick(k,end)
    x=z.p[z.members(d,W)].mean(0) if price else z.forecast(d,k,end)
    data=z.p if price else z.P
    y=data[d-W-1:d-1,t:].mean(0)
    samples=list(range(max(15,d-8),d-1))
    weight=np.ones(len(x))
    if len(samples)>=3:
        obs=data[samples,t:]
        raw=np.array([z.p[z.members(j,W)].mean(0) if price else z.forecast(j,k,end) for j in samples])
        hist=np.array([data[j-W-1:j-1,t:].mean(0) for j in samples])
        for b in range(k,4):
            ix=GROUP[t:]==b
            dx=np.abs(raw[:,ix]-obs[:,ix]).mean()
            dy=np.abs(hist[:,ix]-obs[:,ix]).mean()
            if dx+dy>0:weight[ix]=dy/(dx+dy)
    return x,y,weight

def prediction(z,d,pol,W,k,end,mods,shift=0):
    t=tick(k,end)
    load,hist,_=z.history(d,W)
    if pol=='A':return load,hist,np.full(144,-1.)
    if '3' in mods:x,y,alpha=blend(z,d,W,k,False,end)
    else:x,y,alpha=z.forecast(d,k,end),hist[t:],np.ones(144-t)
    return load[t:],alpha*x*(1+shift/100)+(1-alpha)*y,alpha

def issue(z,d,pol,W,k,case):
    end=case=='end';t=tick(k,end)
    mods=z.mods
    shift=({'low':-10,'high':10}.get(case,getattr(z,'shift',0)) if k else 0)
    l,pv,alpha=prediction(z,d,pol,W,k,end,mods,shift)
    point=(l-pv)*(1.001 if case=='micro' else 1.)/6
    errors=[]
    if not hasattr(z,'past'):z.past={}
    for j in range(d-8,d-1):
        key=(pol,W,j,k,end,mods)
        if key not in z.past:
            h,f,_=prediction(z,j,pol,W,k,end,mods)
            z.past[key]=(z.L[j,t:]-z.P[j,t:]-h+f)/6
        errors.append(z.past[key])
    errors=np.array(errors)
    scale=np.ones(len(pv))
    if '5' in mods:
        for b in range(k,4):
            ix=GROUP[t:]==b
            x=np.abs(errors[:,ix]);den=x.mean()
            if den:scale[ix]=np.clip(x[-3:].mean()/den,.8,1.2)
    paths=point+errors*scale*{'shrink':.8,'expand':1.2}.get(case,1.)
    if case=='perfect':paths=np.tile((z.L[d,t:]-z.P[d,t:])/6,(7,1))
    return pv,point,paths,alpha,scale

def price_prediction(z,d,W,case):
    if case=='oracle':return z.p[d],np.full(144,-1.)
    if z.q!=4 or case=='fixed':return z.fix,np.full(144,-1.)
    if '6' in z.mods:
        x,y,w=blend(z,d,W,0,True,case=='end')
        return w*x+(1-w)*y,w
    return z.history(d,W)[2],np.ones(144)

def controller(E,target,m,eta,mods):
    if '2' not in mods:return track(E,target,m,eta)
    c=min(H,max(0.,m),max(0.,10800-E)/eta)
    b=min(H,max(0.,-m),eta*max(0.,E-1200))
    return min(10800.,max(1200.,E+eta*c-b/eta)),c,b,max(0.,c-b-m),max(0.,m-c+b)

def day(inp,d,pol,W,initial,log,run,case='normal',audit=False):
    eta=np.sqrt(.9) if case=='eff' else .9
    endlabel=case=='end'
    q=inp.q
    actual,pred=initial
    mods=inp.mods
    ph,ap=price_prediction(inp,d,W,case)
    v=0. if case=='nov' else eta*np.quantile(ph,.1)
    pv,nh,paths,al,scale=issue(inp,d,pol,W,0,case)
    base_pv=pv.copy()
    logtag=(run,pol,d,case)
    trace=[];inp.revisions=[]
    _,g,T=lp(paths,ph,pred,v,log,(*logtag,0,'plan'),eta)
    a=g.copy();init_target=T.copy()
    if audit or getattr(inp,"trace_all",False):trace.append((0,paths.copy(),T.copy(),a.copy()))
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
                pv[t:],nh[t:],paths[:,t:],al[t:],scale[t:]=issue(inp,d,pol,W,k//36,case)
            ref=a[t:].copy() if case=='step' else g[t:]
            keep,_,K=lp(paths[:,t:],ph[t:],E[t],v,log,(*logtag,k//6,'keep'),eta,ref,a[t:])
            free,A,M=lp(paths[:,t:],ph[t:],E[t],v,log,(*logtag,k//6,'free'),eta,ref)
            accept=bool(keep-free>1e-5)
            old=a[t:].copy()
            if accept:
                a[t:]=A;T[t:]=M
                if case=='step':delta[t:]+=bill(old,A,p[t:])-old*p[t:]
            else:T[t:]=K
            if audit or getattr(inp,"trace_all",False):trace.append((t,paths[:,t:].copy(),T[t:].copy(),a[t:].copy()))
            issues[t:]=k//6
            if audit or getattr(inp,"trace_all",False):versions.append((t,old,a[t:].copy(),keep,free,accept,k//36))
        m=a[t]-(L[t]-P[t])/6
        E[t+1],c[t],b[t],e[t],w[t]=controller(E[t],T[t],m,eta,mods)
    charge=g*p+delta if case=='step' else bill(g,a,p)
    total=(charge+5*e*p).sum()
    ahead=controller(E[-2],T[-1],a[-1]-nh[-1],eta,mods)[0] if '1' in mods else T[-1]
    nxt=(E[-1],ahead)
    inp.last=(al,ap,scale,trace)
    inp.revisions=versions;inp.result=(charge,e,w,c,b,p,pv,E,g,a,nh,T)
    assert np.max(np.abs(a+e+(P-L)/6+b-c-w))<1e-6
    assert np.max(np.abs(np.diff(E)-eta*c+b/eta))<1e-6 and np.max(c*b)<1e-7
    assert min(E)>=1200-1e-6 and max(E)<=10800+1e-6 and max(max(c),max(b))<=H+1e-6
    if not audit:return total,nxt,(g,init_target,a,T,E,(5*e*p).sum(),e.sum(),np.maximum(paths[:,0:144]+np.maximum(np.diff(np.r_[pred,init_target])/eta,np.diff(np.r_[pred,init_target])*eta)-g,0).mean(axis=0).sum())
    vintages='NA' if pol=='A' else DATES[d]+pd.to_timedelta(issues if pol=='D' else np.zeros(144),unit='h')
    f=frame(q,pol,d,L,P,p,ph,nh,g,a,T,E,c,b,e,w,issues,vintages,endlabel)
    f['pv_hat_kw']=pv; f['pv_midnight_kw']=base_pv
    f['initial_target_kwh']=init_target
    f['pred_start_kwh']=pred
    f['window_days']=W
    assert abs(f.total_yuan.sum()-total)<1e-5
    return f,nxt,versions
