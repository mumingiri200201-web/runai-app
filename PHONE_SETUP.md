# Testing RunAI on an iPhone

RunAI is now an installable web app: open it in Safari, choose **Add to Home Screen**, and it opens full-screen like a normal app, with its own icon, and works offline.

The iPhone only allows GPS for websites served over **HTTPS**, so the app needs an `https://` address. There are two ways to get one.

---

## Option A: quick test from your laptop (about 10 minutes)

Use this for a single day of testing. The laptop must stay on and connected while you test.

1. **Build the app** (in VS Code, terminal 1):
   ```
   cd frontend
   npm install
   npm run build
   ```
2. **Start the server** (terminal 1):
   ```
   cd ../backend
   .venv\Scripts\activate          (Mac: source .venv/bin/activate)
   uvicorn app.main:app --port 8000
   ```
   Your `backend/.env` from the earlier setup is used (SQLite database).
3. **Install Cloudflare Tunnel** (one time):
   - Windows: `winget install --id Cloudflare.cloudflared`
   - Mac: `brew install cloudflared`
4. **Open the tunnel** (terminal 2):
   ```
   cloudflared tunnel --url http://localhost:8000
   ```
   It prints an address like `https://something-random.trycloudflare.com`.
5. **On the iPhone:** open that address in **Safari**, tap **Share** and then **Add to Home Screen**. Open RunAI from the home screen.

**Important:** the address changes every time you restart `cloudflared`, and the installed app keeps the old address. Leave the tunnel running for the whole testing day. If it does change, delete the app from the home screen and add the new address.

---

## Option B: permanent address on Render (recommended for collecting data over several days)

The app runs in the cloud, so your laptop can be off.

1. Create free accounts on **GitHub** and **Render** (render.com).
2. Put the `runai-app` folder in a new GitHub repository. In VS Code: open the Source Control panel → **Publish to GitHub** → choose private.
3. In Render: **New → Blueprint** → select the repository. Render reads `render.yaml` and creates the app and a database. The first build takes about 5–10 minutes.
4. Open the address Render shows (for example `https://runai.onrender.com`) on the iPhone in Safari → **Share → Add to Home Screen**.
5. Optional: in Render → runai → Environment, add `ANTHROPIC_API_KEY` to turn on the full AI coach.

**Free plan limits:**
- The app sleeps after 15 minutes without use, so the first open after a break takes about a minute.
- The free database is deleted after 30 days. Export your data before then (see below).

---

## Before each test run

- **Location:** when the app asks, tap **Allow While Using App**. If you denied it before, go to Settings → Privacy & Security → Location Services → Safari Websites → While Using.
- **Screen:** set Settings → Display & Brightness → **Auto-Lock → Never** during runs. Like every web app, RunAI stops receiving GPS when the screen locks or you switch to another app. Background tracking needs the native App Store version (see below).
- **GPS signal:** start outdoors and wait until the badge says **GPS good** before you set off. Tall buildings and tree cover reduce accuracy.
- **Auto-pause** (on by default) stops the clock at traffic lights. Turn it off on the start screen if you want total elapsed time instead.
- **Laptops have no GPS chip.** They locate themselves from Wi-Fi to within tens of metres, so the app now shows "No usable GPS" and records no distance instead of inventing it. Use **Simulated GPS** for demos on a laptop.

## Offline use

- **The app itself:** once opened with internet, it opens and works without internet.
- **Runs:** a run finished with no signal is saved on the phone and uploads automatically, with coach feedback, when the connection returns. A banner shows how many runs are waiting.
- **Unfinished runs:** if the app is closed during a run, the run is kept. Next time you open the Run screen, choose **Continue run** or **Finish & save**.
- **Maps:** map backgrounds are downloaded from OpenStreetMap and saved for areas you have already viewed. Without internet, the route is still drawn on a plain grid.

## Collecting your test data

Go to **Profile → Your data** and choose:
- **Export CSV:** one row per run, with distance, time, pace, effort, condition, notes and splits. Opens in Excel.
- **Export JSON:** everything, including routes.

---

## Toward the App Store

The installable web app is right for testing. A public App Store release also needs:

1. A native iOS wrapper around this same app, built with **Capacitor**, so it can track GPS with the screen locked.
2. A **Mac with Xcode** to build the app. A free Apple ID can install it on your own iPhone for 7 days at a time.
3. The **Apple Developer Program** ($99 per year) for TestFlight and App Store release.
4. A **privacy policy page** and App Store privacy answers covering location data, health-related data (effort ratings) and the AI service.
