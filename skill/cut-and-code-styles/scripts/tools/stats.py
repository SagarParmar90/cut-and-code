import json,sys,numpy as np,cv2,glob,os
for d in sorted(glob.glob('/work/out/*/data.json')):
    n=os.path.basename(os.path.dirname(d)); D=json.load(open(d)); c=D['cuts']+[D['dur']]; sh=np.diff(c)
    ev=D['events']; 
    # classify events: low centroid <1500 = thump/impact/voice, high hf>0.6 = whoosh/ding sparkle
    hi=[e for e in ev if e[3]>0.6]; 
    sp=sum(b-a for a,b in D['loud'])
    print(n,'dur %.1f'%D['dur'],'cuts',len(D['cuts']),'cuts/10s %.1f'%(len(D['cuts'])/D['dur']*10),'median %.2f p10 %.2f p90 %.2f'%(np.median(sh),np.percentile(sh,10),np.percentile(sh,90)),'hf-events',len(hi),'sound-active %.0f%%'%(100*sp/D['dur']))
    print('  hf events t:',[e[0] for e in hi][:25])
    # palette
    cap=cv2.VideoCapture(f'/work/src/cut-and-code-styles/assets/originals/{n}.mp4'); px=[]
    for t in np.linspace(0.5,D['dur']-0.5,24):
        cap.set(cv2.CAP_PROP_POS_MSEC,t*1000); ok,f=cap.read()
        if ok: px.append(cv2.resize(f,(32,32)).reshape(-1,3))
    px=np.concatenate(px).astype(np.float32)
    _,lab,cen=cv2.kmeans(px,6,None,(cv2.TERM_CRITERIA_EPS+cv2.TERM_CRITERIA_MAX_ITER,20,1),3,cv2.KMEANS_PP_CENTERS)
    cnt=np.bincount(lab.flatten()); o=np.argsort(-cnt)
    print('  palette',['#%02x%02x%02x(%d%%)'%(int(cen[i][2]),int(cen[i][1]),int(cen[i][0]),100*cnt[i]//cnt.sum()) for i in o])
