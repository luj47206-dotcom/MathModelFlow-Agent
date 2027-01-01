from concurrent.futures import ProcessPoolExecutor
import main_dispatch as model
from flow import S
import pandas as pd

def replay(row):
    q, p, v, w, shift = row
    x = model.Inputs(q)
    model.select(x, p, v)
    case = "normal"
    if q == 2:
        case = {-20:"shrink", 0:"normal", 20:"expand"}[shift]
    else:
        x.shift = shift
    state = (6000., 6000.)
    bills = []
    for d in range(31,365):
        bill, state, _ = model.day(x,d,p,w,state,[],1,case=case)
        bills.append(bill)
    ref = "main2A" if q == 2 else "main"+str(q)+"C"
    base = pd.read_csv(S/(ref+".csv")).total_yuan.sum()
    return sum(bills), base-sum(bills), sum(sorted(bills)[-17:])/17

if __name__ == "__main__":
    ref = S.parent/"checks"/"TS_23_stress_annual.csv"
    df = pd.read_csv(ref)
    cols = ["question","policy","variant","window","shift_pct"]
    with ProcessPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(replay,df[cols].itertuples(index=False,name=None)))
    keys = ["total_yuan","ctrl_saving","tail_mean_yuan"]
    actual = pd.DataFrame(results,columns=keys)
    pd.concat([df[cols],actual],axis=1).to_csv(S/"stress.csv",index=False)
    error = (actual-df[keys]).abs().max()
    print(len(df),error)
    assert error.max() < 1e-5
