# RunAI — An Intelligent GPS-Based Running Coach

RunAI is a running app that brings GPS run tracking, personalised training plans, performance analytics and an AI coach together in one place.

**Stack:** React + TypeScript (Vite) · Python FastAPI · PostgreSQL · Claude API (an LLM) · Leaflet/OpenStreetMap · Recharts

```
Plan → Run → Data → Analysis → Coaching → Adaptation → New Plan
```

## Architecture (proposal §31, §33)

```
 React app (frontend/)                 FastAPI (backend/app)                         PostgreSQL
 ─────────────────────                 ─────────────────────                         ──────────
 Login / Onboarding                    routers/      HTTP API (JWT auth)             users, runner_profiles,
 Today dashboard        ──REST/JSON──▶ services/                                     goals, training_plans,
 Plan calendar                           training_engine.py  deterministic rules ──▶ workouts, runs,
 Live GPS tracker  ── raw GPS points ──▶ run_processing.py   distance/splits/pace    user_feedback,
 Run detail + map                        adaptive.py         plan adaptation         ai_analyses,
 Progress charts                         analytics.py        load, PRs, predictions  plan_adjustments,
 AI coach chat                           ai_coach.py ──────▶ Claude API (LLM)         notifications,
                                                             explains + personalises chat_messages
```

**AI design principle (§33).** The AI doesn't control the training system. A rules-based engine (`training_engine.py`, `adaptive.py`) makes every training calculation and plan change, so behaviour is consistent and testable. The LLM receives a structured snapshot of the runner's real data and turns it into explanations and advice. When the coach decides a plan change is needed, it calls the `adapt_plan` tool, and that tool runs the same rules engine.

## Where each proposal section lives

| Proposal | Implementation |
|---|---|
| §6 Registration & auth | `routers/auth.py`, `security.py` (bcrypt password hashing, JWT) |
| §7 Runner profile, §8 Goals | `routers/profile.py`, `pages/Onboarding.tsx`, `pages/Profile.tsx` |
| §9 Plan generator | `services/training_engine.py` → `generate_plan()` (base/build/peak/taper phases, +8%/week with cutback weeks, a 10% safety cap, quality days spaced away from the long run, 11 workout types, pace zones) |
| §10 Training calendar | `pages/Plan.tsx` (whole-plan heatmap, week list, workout detail sheet) |
| §11 GPS tracking | `hooks/useRunTracker.ts` (start/pause/resume/end, moving-time clock, wake lock, simulated GPS for indoor demos) |
| §12–13 Automatic data & summary | `services/run_processing.py` (accuracy filter, spike removal, ±5 s positional smoothing, pause-aware distance, km splits, max speed, smoothed elevation gain, calories marked as an estimate) |
| §14 Planned vs actual | `training_engine.classify()` — 5 classifications with an explanation |
| §15–16 Analytics & training load | `services/analytics.py`, `pages/Progress.tsx` (weekly volume, easy-pace trend, acute:chronic load ratio) |
| §17–19 AI coach, feedback, chat | `services/ai_coach.py`, `pages/Coach.tsx`, `pages/RunDetail.tsx` |
| §20 Adaptive training | `services/adaptive.py` (missed sessions, fatigue/RPE, load spikes, busy weeks — every change has a stored reason) |
| §21 Race prediction | `analytics.predictions()` (Riegel model, marathon shown as a range, labelled as an estimate) |
| §22 PRs, §27 Notifications | `analytics.personal_records()`, `notifications` table |
| §23–25 History, map, splits | `pages/Progress.tsx` (filters), `components/ui.tsx` (`RouteMap`, `Splits`) |
| §26 RPE & condition | post-run form in `pages/Run.tsx` → `user_feedback` table |
| §28 Dashboard, §29 Recommendations | `GET /api/dashboard`, `analytics.recommendations()` |
| §30 Data architecture | `models.py` |
| §34–35 Safety & privacy | AI prompt rules (no diagnoses, estimates not guarantees); per-user data isolation; GPS is collected only during an active run; routes are never public |

## Fastest start on Windows

Double-click **start-runai.bat** in this folder. It builds the app, sets up Python, creates `backend/.env`, starts the server at http://localhost:8000 and opens a Cloudflare tunnel window with an `https://` address for your phone.

## Testing on a phone

See **[PHONE_SETUP.md](PHONE_SETUP.md)**. It covers installing RunAI on an iPhone home screen, getting an HTTPS address (Cloudflare Tunnel or Render), offline use and exporting your run data.

## Quick start (Docker)

```bash
cp backend/.env.example .env      # optional: add ANTHROPIC_API_KEY for the AI coach
docker compose up --build
```

Open http://localhost:8000. The API docs are at http://localhost:8000/docs.

## Local development

**Backend**
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env              # set DATABASE_URL, JWT_SECRET, ANTHROPIC_API_KEY
uvicorn app.main:app --reload     # tables are created on startup
pytest                            # 21 tests, run on SQLite; no Postgres needed
```

**Frontend**
```bash
cd frontend
npm install
npm run dev                       # http://localhost:5173 — /api is proxied to :8000
```

## The AI coach

Set `ANTHROPIC_API_KEY` (and optionally `ANTHROPIC_MODEL`, default `claude-sonnet-5-5`) in the backend environment. Without a key, the app still works: post-run feedback and chat fall back to the rules-based recommendation engine and say so in the UI.

The coach's context includes the profile (age, height, weight, experience, volume, PBs), goal and days to race, pace zones, training load, six weeks of planned vs actual volume, this week's and next week's workouts, the last 10 runs (with RPE, condition and notes), race estimates, PRs, recent plan adaptations and the engine's recommendations.

## Testing GPS on a phone

Browsers only give location to pages served over **HTTPS** (or `localhost`). To try real GPS on a phone, deploy behind HTTPS or use a tunnel such as `ngrok http 8000`. Keep the screen on during a run: the app requests a screen wake lock where the browser supports it. **Simulated GPS** mode lets you demo a full run indoors or on a laptop, at up to 60× speed.

## API overview

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/auth/register`, `/api/auth/login` | Create account / get JWT |
| GET, DELETE | `/api/auth/me` | Current user / delete account and all data |
| GET, PUT | `/api/profile` | Runner profile |
| POST | `/api/goals` | Set goal → (re)generate plan from today, keeping completed runs |
| GET | `/api/plan`, `/api/workouts/{id}` | Plan, weeks, workouts, zones, adjustments |
| POST | `/api/plan/adapt` | Manual adaptation (`busy`, `fatigue`, `load`) |
| POST | `/api/runs` | Upload raw GPS points + RPE → metrics, classification, PRs, adaptation, AI feedback |
| GET | `/api/runs`, `/api/runs/{id}` | History (filters) / full run detail |
| POST | `/api/runs/{id}/analysis` | Regenerate AI analysis |
| GET | `/api/dashboard`, `/api/analytics` | Today screen / progress analytics |
| GET, POST, DELETE | `/api/coach/messages` | AI coach conversation |

## Evaluation

The scripts in `evaluation/` reproduce the measurements reported in the thesis (GPS accuracy, plan safety across 135 profiles, the adaptation scenario and API latency).

## Known limitations and next steps

- Schema changes use `create_all`. Add Alembic migrations before you change models on a live database.
- Notifications are in-app only. Push notifications would need a service worker plus Web Push, or a native wrapper such as Capacitor.
- Not yet built: refresh tokens, rate limiting on the AI endpoints, and streaming AI responses.
- RunAI gives training guidance, not medical advice (§34).
