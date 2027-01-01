import pandas as pd, numpy as np
import datetime as dt
from flow import S
def normalize(folder):
    out=S/'data/shared'
    out.mkdir(parents=True,exist_ok=True)
    def get(i,sheet=0):
        t=pd.read_excel(folder/f'附件{i}.xlsx',sheet_name=sheet)
        print(i,sheet,t.shape,t.columns[:4].tolist(),t.columns[-1])
        return t
    dates=pd.date_range('2025-01-01',periods=365)
    def clock(x):
        if isinstance(x,dt.time): return 60*x.hour+x.minute
        if x=='0:00+1':return 1440
        hh,mm=map(int,x.split(':')[:2])
        return hh*60+mm
    def check(times):assert [clock(x) for x in times]==list(range(10,1441,10))
    def grid(df):
        check(df.columns[1:])
        assert np.array_equal(df.iloc[:,0],dates)
        x=df.iloc[:,1:].to_numpy(float)
        assert x.shape==(365,144) and np.isfinite(x).all() and x.min()>=0
        return x.flatten()
    fixed=get(1)
    assert list(fixed)==['时间','电价','小区负载','光伏发电预测功率']
    check(fixed['时间'])
    fixed=fixed.iloc[:,1:].to_numpy(float)
    assert np.isfinite(fixed).all() and fixed.min()>=0 and fixed[:,0].min()>0
    load,pv,price=grid(get(2,'小区负载')),grid(get(2,'光伏发电实际功率')),grid(get(4))
    assert price.min()>0
    slots=np.tile(np.arange(1,145),366)
    d=dates[:1].append(dates).repeat(144)
    start=d+pd.to_timedelta(slots*10,unit='min')
    table=pd.DataFrame(dict(source=np.repeat(['fixed','actual'],[144,52560]),plan_date=d.strftime('%Y-%m-%d'),slot=slots,
            start=start,end=start+pd.Timedelta(minutes=10),civil_date=start.strftime('%Y-%m-%d'),
            price=np.r_[fixed[:,0],price],load_kw=np.r_[fixed[:,1],load],pv_kw=np.r_[fixed[:,2],pv],
            available_at=start+pd.Timedelta(minutes=10)))
    table.loc[:143,'available_at']=dates[0]
    assert not table.duplicated(['source','start']).any()
    table.to_csv(out/'T0_1_timeline.csv',index=False)
    f=get(3)
    assert list(f)==['日期','预报时刻']+[f'预报{i}小时' for i in range(1,25)]
    days=pd.to_datetime(f['日期'].ffill())
    assert np.array_equal(days,dates.repeat(4))
    issue=days+pd.to_timedelta(f['预报时刻'].map(clock),unit='min')
    assert np.array_equal(issue,pd.date_range(dates[0],periods=1460,freq='6h'))
    steps=np.tile(np.arange(1,25),1460)
    t=pd.DatetimeIndex(issue).repeat(24)
    x=f.iloc[:,2:].to_numpy(float).flatten()
    assert len(x)==35040 and x.min()>=0 and np.isfinite(x).all()
    batches=pd.DataFrame(dict(issue_time=t,lead_h=steps,target=t+pd.to_timedelta(steps,unit='h'),pv_hat_kw=x))
    assert not batches.duplicated(['issue_time','target']).any()
    batches.to_csv(out/'T0_2_vintages.csv',index=False)
