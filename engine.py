"""Transparent numerical core for V60 Golden Window. All times in minutes."""
import math
import numpy as np
import pandas as pd


def validate_observations(df):
    required = ['time_min','temp_c']
    for col in required:
        if col not in df: raise ValueError(f'Kolom {col} belum tersedia.')
    d = df.copy()
    for col in ['time_min','temp_c']:
        d[col] = pd.to_numeric(d[col], errors='coerce')
    d = d.dropna(subset=required).sort_values('time_min').reset_index(drop=True)
    if len(d) < 4: raise ValueError('Minimal 4 titik waktu dan suhu yang valid.')
    if d.time_min.duplicated().any(): raise ValueError('Waktu pengamatan tidak boleh duplikat.')
    if (d.time_min < 0).any() or (d.time_min.diff().dropna() <= 0).any(): raise ValueError('Waktu harus meningkat dan tidak negatif.')
    if not (-10 <= d.temp_c.min() <= d.temp_c.max() <= 110): raise ValueError('Suhu di luar batas pemeriksaan -10 sampai 110°C.')
    return d


def fit_k(df, ambient):
    d = validate_observations(df)
    if not np.isfinite(ambient): raise ValueError('Suhu ruangan tidak valid.')
    if (d.temp_c <= ambient).any(): raise ValueError('Untuk regresi logaritmik, seluruh suhu kopi harus lebih tinggi daripada suhu ruangan.')
    x = d.time_min.to_numpy(dtype=float)
    y = np.log(d.temp_c.to_numpy(dtype=float)-ambient)
    n = len(x); sx = x.sum(); sy = y.sum(); sxx = np.dot(x,x); sxy = np.dot(x,y)
    den = n*sxx-sx*sx
    if den <= 1e-12: raise ValueError('Variasi waktu tidak cukup untuk regresi.')
    slope = (n*sxy-sx*sy)/den
    intercept = (sy-slope*sx)/n
    k = -float(slope)
    if not (0 < k < 2): raise ValueError('Estimasi k tidak positif atau tidak realistis. Periksa data.')
    initial_fit = float(ambient+np.exp(intercept))
    pred = ambient+np.exp(intercept-k*x)
    resid = d.temp_c.to_numpy()-pred
    ss_res = float(np.sum(resid**2)); ss_tot = float(np.sum((d.temp_c.to_numpy()-d.temp_c.mean())**2))
    return dict(k=k, t0_fit=initial_fit, t0_measured=float(d.iloc[0].temp_c), ambient=float(ambient), mae=float(np.mean(abs(resid))), rmse=float(np.sqrt(np.mean(resid**2))), r2=1-ss_res/ss_tot if ss_tot>0 else float('nan'), regression={'n':n,'sum_t':float(sx),'sum_y':float(sy),'sum_t2':float(sxx),'sum_ty':float(sxy),'denominator':float(den),'slope':float(slope),'intercept':float(intercept)}, fitted=pd.DataFrame({'time_min':x,'observed_c':d.temp_c.to_numpy(),'predicted_c':pred,'residual_c':resid}))


def cooling(t,t0,ambient,k):
    return ambient+(t0-ambient)*np.exp(-k*np.asarray(t,dtype=float))


def integrate(t0,ambient,k,step,end):
    if step <= 0 or end <= 0: raise ValueError('Langkah dan durasi harus positif.')
    if end/step > 20000: raise ValueError('Terlalu banyak langkah numerik.')
    rows=[]; t=0.; e=float(t0); r=float(t0)
    while t < end-1e-12:
        h=min(step,end-t)
        f=lambda v:-k*(v-ambient)
        ek=f(e)
        k1=f(r); k2=f(r+h*k1/2); k3=f(r+h*k2/2); k4=f(r+h*k3)
        en=e+h*ek; rn=r+h*(k1+2*k2+2*k3+k4)/6
        tn=t+h
        exact=float(cooling(tn,t0,ambient,k))
        rows.append({'step':len(rows)+1,'t_start':t,'t_end':tn,'h':h,'euler_before':e,'euler_slope':ek,'euler_after':en,'rk4_before':r,'K1':k1,'K2':k2,'K3':k3,'K4':k4,'rk4_after':rn,'analytical':exact,'euler_abs_error':abs(en-exact),'rk4_abs_error':abs(rn-exact)})
        t=tn;e=en;r=rn
    return pd.DataFrame(rows)


def newton_target(t0,ambient,k,target,tol=1e-8,max_iter=60):
    if not (t0>ambient and k>0): raise ValueError('Model harus memiliki T0 > suhu ruang dan k > 0.')
    if target>=t0: return 0.,pd.DataFrame(), 'already'
    if target<=ambient: return None,pd.DataFrame(),'unreachable'
    # Starting point is deliberately independent of the analytical root.
    t=max(0.,(t0-target)/(k*(t0-ambient)))
    rows=[]
    for i in range(max_iter):
        temp=float(cooling(t,t0,ambient,k)); f=temp-target; derivative=-k*(temp-ambient)
        if abs(derivative)<1e-13: raise ValueError('Turunan terlalu kecil untuk Newton-Raphson.')
        next_t=t-f/derivative
        if next_t<0: next_t=t/2
        rows.append({'iteration':i+1,'t_n':t,'T_t':temp,'f_t':f,'f_prime':derivative,'t_next':next_t,'step_error':abs(next_t-t)})
        if abs(next_t-t)<=tol and abs(f)<=max(tol,1e-7): return float(next_t),pd.DataFrame(rows),'converged'
        t=next_t
    return float(t),pd.DataFrame(rows),'max_iter'


def window(t0,ambient,k,lower,upper):
    if lower>=upper: raise ValueError('Batas bawah harus lebih kecil daripada batas atas.')
    if t0<lower: return {'state':'below','start':None,'end':None,'duration':0.,'start_steps':pd.DataFrame(),'end_steps':pd.DataFrame()}
    start,srows,sstate=newton_target(t0,ambient,k,upper)
    end,erows,estate=newton_target(t0,ambient,k,lower)
    if end is None: return {'state':'never_end','start':start,'end':None,'duration':None,'start_steps':srows,'end_steps':erows}
    return {'state':'ok','start':start,'end':end,'duration':max(0.,end-(start or 0.)),'start_steps':srows,'end_steps':erows,'start_status':sstate,'end_status':estate}


def estimate_volume(coffee_g,ratio,retention_g_per_g=2.0):
    water=coffee_g*ratio
    return max(0.,water-coffee_g*retention_g_per_g),water


def fit_volume_model(records):
    """Log-log k(V) fit. Only fit if >=2 distinct volume levels."""
    d=pd.DataFrame(records)
    if len(d)<2 or d.volume_ml.nunique()<2: return None
    d=d[(d.volume_ml>0)&(d.k>0)].copy()
    if d.volume_ml.nunique()<2: return None
    x=np.log(d.volume_ml.to_numpy(dtype=float)/200.)
    y=np.log(d.k.to_numpy(dtype=float))
    slope,intercept=np.polyfit(x,y,1)
    predicted=np.exp(intercept+slope*x)
    return {'k_ref':float(np.exp(intercept)),'v_ref':200.,'alpha':float(-slope),'min_v':float(d.volume_ml.min()),'max_v':float(d.volume_ml.max()),'n':len(d),'fit_rmse_k':float(np.sqrt(np.mean((predicted-d.k.to_numpy())**2)))}


def k_at_volume(model,volume):
    if model['kind']=='single': return float(model['k'])
    return float(model['k_ref']*(model['v_ref']/volume)**model['alpha'])
