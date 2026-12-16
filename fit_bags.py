"""Optional offline calibration: run from project root with SciPy installed."""
import json
import numpy as np
from scipy.optimize import least_squares
from bag_model import BagParameters, corrected_test, response

def fit(i):
    x,y=corrected_test(*np.loadtxt(f'data/test_{i}.csv',delimiter=',',skiprows=1).T)
    peak=x[y.argmax()]/254
    bins=np.minimum(199,(200*x/x.max()).astype(int))
    X,Y=np.array([(x[m].mean()/254,y[m].mean()/1000) for b in range(200)
                  if np.any(m:=(bins==b)&(y>=0))]).T
    def error(v):
        E,cap,n,d,r,s=v
        p=BagParameters(soil_E=E*1e6,soil_cap=cap*1000,peak_strain=peak,
                        exponent=n,seating=d/254,residual_ratio=r/100,soil_softening=s/100)
        return np.r_[response(p,X)['force_N']/1000-Y,
                     4*(response(p,[peak])['force_N'][0]-y.max())/1000]
    result=min((least_squares(error,[8,1500,n,d,80,2],x_scale='jac',
        bounds=([.1,400,1,0,0,.05],[50,10000,6,15,100,30])) for n,d in [(1.1,5),(3,0),(2,10)]),key=lambda z:z.cost)
    v=result.x
    base=response(BagParameters(),X)['force_N']/1000-Y
    return {k:round(float(val),6) for k,val in zip(
        ['E','cap','n','seat','res','soft','ep','before','after','peak_kN','travel_mm'],
        [*v,100*peak,np.mean(base**2)**.5,np.mean(result.fun[:-1]**2)**.5,y.max()/1000,peak*254])}

if __name__=='__main__':
    rows=[fit(i) for i in range(1,6)]
    with open('data/fits.json','w') as f:json.dump(rows,f,indent=2)
    print(*rows,sep='\n')
