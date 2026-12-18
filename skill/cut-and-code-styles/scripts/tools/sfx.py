import json,glob,os,numpy as np,subprocess
from scipy.io import wavfile
from scipy.signal import butter,sosfilt
for d in sorted(glob.glob('/work/out/*/data.json')):
    n=os.path.basename(os.path.dirname(d)); D=json.load(open(d))
    sr,a=wavfile.read(os.path.dirname(d)+'/a.wav'); a=a.astype(float)/32768
    rms=np.sqrt((a**2).mean()); 
    # band energy: sub (<120), voice(300-3400), air(>5000)
    def band(lo,hi):
        sos=butter(4,[lo,hi],'band',fs=sr,output='sos'); return sosfilt(sos,a)
    hop=int(sr*0.01)
    def env(x): return np.array([np.sqrt((x[i:i+hop]**2).mean()) for i in range(0,len(x)-hop,hop)])
    sub=env(band(30,120)); air=env(band(5000,10500))
    def jumps(e,th):
        db=20*np.log10(e+1e-6); out=[]
        for j in range(10,len(db)):
            if db[j]-np.median(db[j-10:j])>th and db[j]>-50:
                t=j*0.01
                if not out or t-out[-1]>0.3: out.append(round(t,2))
        return out
    sj=jumps(sub,14); aj=jumps(air,14)
    cuts=D['cuts'][1:]
    def al(js): 
        return sum(1 for c in cuts if any(abs(c-j)<0.12 for j in js))
    print(n,'rms %.1f dBFS'%(20*np.log10(rms+1e-9)),'| sub-hits',len(sj),'aligned-to-cuts',al(sj),'| air-swishes',len(aj),'aligned',al(aj),'of',len(cuts),'cuts')
    print('   sub',sj[:14],'\n   air',aj[:14])
