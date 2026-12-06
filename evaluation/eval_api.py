import os
import sys, time, json, statistics as st, httpx, random
from datetime import datetime, timedelta, timezone
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','backend'))
from tests.conftest import gps_track
random.seed(1)
B="http://localhost:8000"
c=httpx.Client(base_url=B,timeout=60)
tok=c.post("/api/auth/register",json={"email":"perf@x.com","password":"password123"}).json()["access_token"]; h={"Authorization":"Bearer "+tok}
c.put("/api/profile",headers=h,json={"name":"Perf","age":24,"height_cm":174,"weight_kg":67,"experience":"intermediate","weekly_km":30,"runs_per_week":4,"pb_5k_sec":1420,"training_days":[1,3,5,6]})
now=datetime.now(timezone.utc)
c.post("/api/goals",headers=h,json={"type":"race","distance":"HM","race_date":(now+timedelta(days=84)).date().isoformat(),"target_time_sec":6480})
def timed(fn,n):
    ts=[]
    for _ in range(n):
        t=time.perf_counter(); r=fn(); ts.append((time.perf_counter()-t)*1000); assert r.status_code<300, r.text
    ts.sort(); return {"n":n,"median_ms":round(st.median(ts),1),"p95_ms":round(ts[int(0.95*(n-1))],1)}
res={}
up=[]
for i in range(30):
    km=random.choice([5,6,8,10]); pace=random.uniform(320,380)
    pts=gps_track(km,pace,step_s=1.0)
    st_=now-timedelta(days=42-i*1.4)
    t=time.perf_counter()
    r=c.post("/api/runs",headers=h,json={"workout_id":None,"started_at":st_.isoformat(),"source":"sim","points":pts,"feedback":{"rpe":5,"condition":"Good","notes":""}})
    up.append(((time.perf_counter()-t)*1000,len(pts))); assert r.status_code==201,r.text
ms=sorted(u[0] for u in up)
res["POST /api/runs"]={"n":30,"median_ms":round(st.median(ms),1),"p95_ms":round(ms[int(0.95*29)],1),"points_range":[min(u[1] for u in up),max(u[1] for u in up)]}
res["POST /api/auth/login"]=timed(lambda:c.post("/api/auth/login",data={"username":"perf@x.com","password":"password123"}),20)
for path in ["/api/dashboard","/api/plan","/api/analytics","/api/runs"]:
    res["GET "+path]=timed(lambda:c.get(path,headers=h),50)
rid=c.get("/api/runs",headers=h).json()[0]["id"]
res["GET /api/runs/{id}"]=timed(lambda:c.get(f"/api/runs/{rid}",headers=h),50)
res["POST /api/coach/messages (fallback)"]=timed(lambda:c.post("/api/coach/messages",headers=h,json={"content":"Can I run tomorrow?"}),20)
res["payload_10km_bytes"]=len(json.dumps(gps_track(10,330)))
json.dump(res,open('results/api.json','w'),indent=1); print(json.dumps(res,indent=1))
