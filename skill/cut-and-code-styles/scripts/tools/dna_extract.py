import sys,subprocess,json,os,numpy as np,cv2
from scipy.io import wavfile
from scipy.signal import stft
v,out=sys.argv[1],sys.argv[2]; os.makedirs(out,exist_ok=True)
cap=cv2.VideoCapture(v); fps=cap.get(5); n=int(cap.get(7)); W=int(cap.get(3)); H=int(cap.get(4))
prev=None;diffs=[];motion=[];i=0
while True:
    ok,f=cap.read()
    if not ok:break
    s=cv2.resize(f,(96,54)); h=cv2.calcHist([cv2.cvtColor(s,cv2.COLOR_BGR2HSV)],[0,1],None,[16,8],[0,180,0,256]); h=cv2.normalize(h,h).flatten()
    g=cv2.cvtColor(s,cv2.COLOR_BGR2GRAY).astype(float)
    if prev is not None:
        diffs.append((cv2.compareHist(prev[0],h,cv2.HISTCMP_BHATTACHARYYA), np.abs(g-prev[1]).mean()))
    else: diffs.append((0,0))
    prev=(h,g);i+=1
d=np.array(diffs); 
cuts=[0.0]
for k in range(1,len(d)):
    if (d[k,0]>0.28 or d[k,1]>22) and k/fps-cuts[-1]>0.15: cuts.append(round(k/fps,3))
# audio
subprocess.run(['ffmpeg','-y','-v','error','-i',v,'-ac','1','-ar','22050',out+'/a.wav'])
sr,a=wavfile.read(out+'/a.wav'); a=a.astype(float)/32768
fr=int(sr*0.02); e=np.array([np.sqrt((a[j:j+fr]**2).mean()) for j in range(0,len(a)-fr,fr)])
db=20*np.log10(e+1e-6)
f,t,Z=stft(a,sr,nperseg=1024); P=np.abs(Z)
cent=(P*f[:,None]).sum(0)/(P.sum(0)+1e-9)
hf=P[f>3000].sum(0)/(P.sum(0)+1e-9)
# onsets: energy jumps >9dB over previous 100ms median, transient events
ev=[]
for j in range(5,len(db)):
    base=np.median(db[j-5:j])
    if db[j]-base>9 and db[j]>-35:
        tt=j*0.02
        if not ev or tt-ev[-1][0]>0.25:
            k=min(int(tt/ (t[1]-t[0])),len(cent)-1)
            ev.append((round(tt,2),round(db[j],1),int(cent[k]),round(float(hf[k]),2)))
# speech activity via 300-3400 band share
sp=(db>-40).astype(int)
segs=[];s0=None
for j,x in enumerate(sp):
    if x and s0 is None:s0=j
    if not x and s0 is not None:
        if (j-s0)*0.02>0.25: segs.append((round(s0*.02,2),round(j*.02,2)))
        s0=None
json.dump(dict(fps=fps,frames=n,w=W,h=H,dur=n/fps,cuts=cuts,events=ev,loud=segs),open(out+'/data.json','w'))
# contact sheets: frame at each cut +0.25s (cap 48), 6 cols
cap=cv2.VideoCapture(v)
tl=[c+min(0.3,0.5) for c in cuts]
if len(tl)>60: tl=list(np.linspace(0,n/fps-0.1,60))
th=[]
for tt in tl:
    cap.set(cv2.CAP_PROP_POS_MSEC,tt*1000); ok,f=cap.read()
    if not ok:continue
    sc=360/max(W,H) if W>H else 360/H
    f=cv2.resize(f,(int(W*sc*(1 if W>H else 1)),int(H*sc)))
    cv2.putText(f,'%.1f'%tt,(4,18),cv2.FONT_HERSHEY_SIMPLEX,0.6,(0,255,255),2)
    th.append(f)
cw=max(t.shape[1] for t in th); ch=max(t.shape[0] for t in th)
cols=4 if W<H else 3; per=12 if W<H else 9
for p in range(0,len(th),per):
    chunk=th[p:p+per]; rows=(len(chunk)+cols-1)//cols
    sheet=np.zeros((rows*ch,cols*cw,3),np.uint8)
    for q,t_ in enumerate(chunk):
        r,c=divmod(q,cols); sheet[r*ch:r*ch+t_.shape[0],c*cw:c*cw+t_.shape[1]]=t_
    cv2.imwrite(f'{out}/sheet{p//per:02d}.jpg',sheet,[cv2.IMWRITE_JPEG_QUALITY,70])
print(os.path.basename(v),'cuts',len(cuts),'median shot',round(float(np.median(np.diff(cuts+[n/fps]))),2),'events',len(ev),'sheets',(len(th)+per-1)//per)
