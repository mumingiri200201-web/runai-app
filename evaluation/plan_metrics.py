import os
import sys, json
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','backend')); sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from datetime import date,timedelta
from app.services import training_engine as v2
import te_v1 as v1
start=date(2026,11,16)
def metrics(te):
    m={"plans":0,"weeks":0,"long_not_longest":0,"wk1_over_110":0,"jump10":0,"jump30":0,"q_gt2":0,"b2b_hard":0,"race_last":0,"wk1_ratio_max":0}
    for exp in ["beginner","intermediate","advanced"]:
     for dist in ["5K","10K","HM","M","Ultra"]:
      for days in [[1,3,6],[1,3,5,6],[0,1,3,5,6]]:
       for wk in [10,30,50]:
        p=te.generate_plan({"experience":exp,"weekly_km":wk,"training_days":days},{"type":"race","distance":dist,"race_date":start+timedelta(days=104)},start)
        m["plans"]+=1; m["weeks"]+=len(p["weeks"]); m["race_last"]+= p["workouts"][-1]["type"]=="race"
        tk=[w["target_km"] for w in p["weeks"] if w["phase"]!="race week"]
        r=tk[0]/max(8,wk); m["wk1_ratio_max"]=max(m["wk1_ratio_max"],round(r,2)); m["wk1_over_110"]+= r>1.10
        for i in range(1,len(tk)):
            pm=max(tk[:i]); m["jump10"]+= tk[i]>pm*1.10+0.05; m["jump30"]+= tk[i]>pm*1.30
        byw={}
        for w in p["workouts"]: byw.setdefault(w["week_index"],[]).append(w)
        for i,ws in byw.items():
            if p["weeks"][i]["phase"]=="race week": continue
            lg=[w for w in ws if w["type"]=="long"]
            if lg and any(w["distance_km"]>lg[0]["distance_km"]+0.05 for w in ws): m["long_not_longest"]+=1
            q=[w for w in ws if w["type"] in te.QUALITY]; m["q_gt2"]+= len(q)>2
            hd=sorted(w["date"] for w in q+lg)
            m["b2b_hard"]+= any((hd[j+1]-hd[j]).days==1 for j in range(len(hd)-1))
    return m
res={"v1":metrics(v1),"v2":metrics(v2)}
print(json.dumps(res,indent=1)); json.dump(res,open('plan_metrics.json','w'),indent=1)
