import os
import sys, json, math, random, statistics as st
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','backend'))
from datetime import date, timedelta
from app.services import training_engine as te
from app.services.run_processing import process_points, haversine_m
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import run_processing_v1 as v1
random.seed(42)
out={}
# ---------- 1. GPS accuracy under noise ----------
def loop_track(total_m, pace, step=1.0, noise=0.0, R=400, rho=0.0):
    # loop route; Gaussian position noise, optionally autocorrelated (AR(1), rho per fix)
    v=1000/pace; pts=[]; t=0; d=0; ex=ey=0.0
    lat0,lng0=37.52,127.12; kx=111194.93*math.cos(math.radians(lat0))
    while d<=total_m:
        th=d/R; x=R*math.cos(th); y=R*math.sin(th)
        if noise:
            ex=rho*ex+math.sqrt(1-rho*rho)*random.gauss(0,noise); ey=rho*ey+math.sqrt(1-rho*rho)*random.gauss(0,noise)
        pts.append({"lat":lat0+(y+ey)/111194.93,"lng":lng0+(x+ex)/kx,"alt":30.0,"t":t,"acc":max(3,noise*1.5),"seg":0})
        t+=step; d+=v*step
    return pts
gps=[]
for model,rho in [("independent",0.0),("correlated",0.95)]:
    for noise in [0,2,4,6,8,10]:
        e1=[];e2=[]
        for rep in range(20):
            pts=loop_track(5000,330,1.0,noise,rho=rho)
            true=(len(pts)-1)*(1000/330)
            e1.append((v1.process_points(pts,70)["distance_km"]*1000-true)/true*100)
            e2.append((process_points(pts,70)["distance_km"]*1000-true)/true*100)
        gps.append({"model":model,"noise_m":noise,"v1_err_pct":round(st.mean(e1),2),"v1_sd":round(st.pstdev(e1),2),"v2_err_pct":round(st.mean(e2),2),"v2_sd":round(st.pstdev(e2),2)})
out["gps"]=gps
# split accuracy: constant pace 300 s/km, no noise
pts=loop_track(10000,300,1.0,0)
m=process_points(pts,70)
full=[s for s in m["splits"] if s["km"]==1]
out["splits"]={"n":len(full),"max_abs_err_s":max(abs(s["sec"]-300) for s in full)}
# spike handling: inject 10 spikes of 200 m
pts=loop_track(5000,330,1.0,3)
true=(len(pts)-1)*(1000/330)
clean=process_points(pts,70)["distance_km"]; clean_v1=v1.process_points(pts,70)["distance_km"]
sp=[dict(p) for p in pts]
for i in random.sample(range(10,len(sp)-10),10):
    sp[i]["lat"]+=200/111194.93
spiked=process_points(sp,70)["distance_km"]
naive=sum(haversine_m(sp[i-1]["lat"],sp[i-1]["lng"],sp[i]["lat"],sp[i]["lng"]) for i in range(1,len(sp)))/1000
out["spikes"]={"true_km":round(true/1000,3),"clean_km":clean,"clean_v1_km":clean_v1,"spiked_v1_km":v1.process_points(sp,70)["distance_km"],"spiked_filtered_km":spiked,"spiked_naive_km":round(naive,3)}
# pause handling
a=loop_track(2000,330,1.0,0); b=[dict(p,seg=1,t=p["t"]+a[-1]["t"]+1) for p in loop_track(2000,330,1.0,0)]
for p in b: p["lat"]+=0.01  # resumed 1.1 km away
out["pause"]={"with_seg_km":process_points(a+b,70)["distance_km"],"expected_km":round(2*(len(a)-1)*1000/330/1000,3)}
# ---------- 2. Plan rule validation ----------
start=date(2026,11,16)
viol={"volume_jump":0,"long_not_longest":0,"too_many_quality":0,"back_to_back_quality":0,"long_over_cap":0,"race_not_last":0}
plans=0; weeks_total=0; vols=[]
rows=[]
for exp in ["beginner","intermediate","advanced"]:
    for dist in ["5K","10K","HM","M","Ultra"]:
        for days in [[1,3,6],[1,3,5,6],[0,1,3,5,6]]:
            for wk_km in [10,30,50]:
                prof={"experience":exp,"weekly_km":wk_km,"pb_5k_sec":None,"training_days":days}
                goal={"type":"race","distance":dist,"race_date":start+timedelta(days=7*14+6),"target_time_sec":None}
                p=te.generate_plan(prof,goal,start); plans+=1; weeks_total+=len(p["weeks"])
                ws=p["workouts"]
                if ws[-1]["type"]!="race": viol["race_not_last"]+=1
                tk=[w["target_km"] for w in p["weeks"] if w["phase"]!="race week"]
                for i in range(1,len(tk)):
                    if tk[i]>max(tk[:i])*1.10+0.6: viol["volume_jump"]+=1
                byw={}
                for w in ws: byw.setdefault(w["week_index"],[]).append(w)
                for i,wk in byw.items():
                    if p["weeks"][i]["phase"]=="race week": continue
                    runs=[w for w in wk if w["type"] not in("rest",)]
                    lg=[w for w in runs if w["type"]=="long"]
                    if lg and any(w["distance_km"]>lg[0]["distance_km"]+0.05 for w in runs): viol["long_not_longest"]+=1
                    if lg and lg[0]["distance_km"]>te.LONG_CAP[dist]+0.5: viol["long_over_cap"]+=1
                    q=[w for w in runs if w["type"] in te.QUALITY]
                    if len(q)>2: viol["too_many_quality"]+=1
                    qd=sorted(w["date"] for w in q+lg)
                    if any((qd[j+1]-qd[j]).days==1 for j in range(len(qd)-1)): viol["back_to_back_quality"]+=1
                if days==[1,3,5,6] and wk_km==30: rows.append({"exp":exp,"dist":dist,"start_km":tk[0],"peak_km":max(tk),"long_max":max(w["distance_km"] for w in ws if w["type"]=="long"),"weeks":len(p["weeks"])})
out["plans"]={"n_plans":plans,"n_weeks":weeks_total,"violations":viol,"table":rows}
# timing
import time
t0=time.perf_counter()
for _ in range(200): te.generate_plan({"experience":"intermediate","weekly_km":30,"training_days":[1,3,5,6]},{"type":"race","distance":"M","race_date":start+timedelta(days=7*20),"target_time_sec":None},start)
out["plan_gen_ms"]=round((time.perf_counter()-t0)/200*1000,2)
t0=time.perf_counter()
P=loop_track(10000,330,1.0,4)
for _ in range(20): process_points(P,70)
out["process_3300pts_ms"]=round((time.perf_counter()-t0)/20*1000,2); out["process_npts"]=len(P)
# classification spot checks
z=te.zones_from(1500,{"distance":"10K"})
easy=te.build_workout("easy",8,"base",{"distance":"10K"})
cases=[(8.0,mid:=(z['easy'][0]+z['easy'][1])/2),(8.2,z['easy'][0]*0.94),(6.6,mid),(4.0,mid),(8.0,z['easy'][0]*0.85)]
out["classify"]=[{"km":k,"pace":te.fmt_pace(p),"target":te.zone_text(z,'easy'),"cls":te.classify(k,p,easy,z)[0]} for k,p in cases]
json.dump(out,open('results/engine.json','w'),indent=1,default=str)
print(json.dumps(out,indent=1,default=str)[:4000])
