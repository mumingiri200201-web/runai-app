import os, sys, json, tempfile
os.environ["DATABASE_URL"]="sqlite:///"+os.path.join(tempfile.mkdtemp(),"s.db"); os.environ["ANTHROPIC_API_KEY"]=""
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','backend'))
from datetime import date, datetime, timedelta, timezone
from fastapi.testclient import TestClient
from app.main import app
from app.database import Base, engine
from app import clock
from tests.conftest import gps_track
Base.metadata.create_all(engine)
c=TestClient(app)
tok=c.post("/api/auth/register",json={"email":"s@x.com","password":"password123"}).json()["access_token"]; h={"Authorization":"Bearer "+tok}
c.put("/api/profile",headers=h,json={"name":"Test","age":24,"height_cm":174,"weight_kg":67,"experience":"intermediate","weekly_km":30,"runs_per_week":4,"pb_5k_sec":1420,"training_days":[1,3,5,6]})
real=clock.today()
c.post("/api/goals",headers=h,json={"type":"race","distance":"HM","race_date":(real+timedelta(days=84)).isoformat(),"target_time_sec":6480})
plan=c.get("/api/plan",headers=h).json()
# find a week (after the first) whose Tuesday is interval
tue=next(w for w in plan["workouts"] if w["type"]=="interval" and date.fromisoformat(w["date"]).weekday()==1)
ws=date.fromisoformat(tue["date"])-timedelta(days=1)
before=[(w["date"],w["title"],w["status"]) for w in plan["workouts"] if ws<=date.fromisoformat(w["date"])<=ws+timedelta(days=6)]
wed=ws+timedelta(days=2)
clock.today=lambda: wed
c.get("/api/plan",headers=h)
st=datetime(wed.year,wed.month,wed.day,7,0,tzinfo=timezone.utc)
r=c.post("/api/runs",headers=h,json={"workout_id":None,"started_at":st.isoformat(),"source":"sim","points":gps_track(5,360),"feedback":{"rpe":8,"condition":"Very tired","notes":"legs heavy"}}).json()
plan=c.get("/api/plan",headers=h).json()
after=[(w["date"],w["title"],w["status"],w["mod_note"]) for w in plan["workouts"] if ws<=date.fromisoformat(w["date"])<=ws+timedelta(days=6)]
adj=[{k:a[k] for k in ("trigger","reason","changes")} for a in plan["adjustments"]]
ctx_size=None
from app.services import ai_coach
from app.database import SessionLocal
from app.services.plans import active_plan,user_runs
from app.models import User
db=SessionLocal(); u=db.query(User).first(); p=active_plan(db,u); rs=user_runs(db,u)
ctx=json.dumps(ai_coach.build_context(db,u,p,rs),default=str)
out={"week_start":ws.isoformat(),"before":before,"after":after,"adjustments":adj,"run_analysis":r["analysis"]["text"],"run_class":r["classification_label"],"context_chars":len(ctx),"context_keys":list(json.loads(ctx).keys()),"context_sample":json.loads(ctx)}
json.dump(out,open('results/scenario.json','w'),indent=1,default=str)
print(json.dumps({k:out[k] for k in ("before","after","adjustments","run_analysis","context_chars","context_keys")},indent=1,default=str))
