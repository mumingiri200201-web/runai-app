"""General running knowledge for the AI coach.

The coach answers two kinds of questions:
- personal ones ("can I still hit my goal?"), answered from the runner's own data, and
- general ones ("how do I fix shin splints?", "what should I eat before a long run?").

This module holds concise, conservative coaching guidance on common running topics. It is used in two ways:
1. With an AI model connected, the most relevant notes are added to the prompt so answers stay accurate
   and consistent with the app's safety rules.
2. Without an AI model (or offline on the server), the coach answers directly from these notes, so it
   still solves most everyday running problems.

The guidance reflects widely accepted coaching practice; it is not medical advice.
"""
from __future__ import annotations

import re

# Each topic: keywords (phrases count double), a title and the answer text.
TOPICS: list[dict] = [
    {"id": "beginner", "title": "Starting to run",
     "kw": ["beginner", "start running", "new to running", "first run", "couch to 5k", "c25k", "never run", "how to start", "get started", "walk run"],
     "text": "Start with run–walk intervals rather than continuous running: for example 1 minute easy running and 2 minutes walking, repeated for 20–30 minutes, three times a week on non-consecutive days. Each week, lengthen the running parts a little. Run slowly enough to talk in full sentences; being out of breath means you are going too fast, not that you are unfit. Most beginners can run 20–30 minutes continuously after 6–10 weeks. Consistency matters far more than speed."},
    {"id": "easy_pace", "title": "Easy pace and why most runs should be slow",
     "kw": ["easy pace", "easy run", "too slow", "slow running", "zone 2", "conversational", "talk test", "how slow", "aerobic base", "why so slow", "easy runs"],
     "text": "About 75–80% of your weekly running should be genuinely easy: a pace where you can hold a conversation (roughly 60–75% of maximum heart rate, RPE 3–4 out of 10). Easy running builds the heart, blood vessels, muscles and tendons with little injury risk, and it lets you recover for the harder sessions that make you faster. A common mistake is running every run at a medium-hard effort, which leads to fatigue and stalled progress. If easy runs feel too slow, that is normal; slow down further on hot, hilly or tired days."},
    {"id": "frequency", "title": "How often to run and rest days",
     "kw": ["how often", "rest day", "rest days", "run every day", "days a week", "times a week", "consecutive days", "back to back", "day off", "need rest"],
     "text": "Beginners do well on 3 runs a week with a rest day between them; experienced runners often run 4–6 days. Take at least one full rest day each week, and avoid two hard sessions (intervals, tempo or long run) on consecutive days. Rest is when your body adapts to training, so planned rest days make you fitter, not lazier. Extra rest is wise if you feel unusually tired, sleep badly, or have niggles that are getting worse."},
    {"id": "mileage", "title": "Increasing distance safely",
     "kw": ["increase mileage", "increase distance", "10% rule", "ten percent", "more miles", "more km", "build mileage", "weekly mileage", "weekly distance", "how fast increase", "add distance"],
     "text": "Increase your weekly distance gradually: a common guide is no more than about 10% per week, with every third or fourth week a lighter 'cutback' week of 20–30% less. Research on novice runners found that increasing weekly distance by more than 30% over two weeks raised the risk of some injuries. Increase either distance or intensity at one time, not both. Your long run should usually be no more than 30–40% of your weekly total."},
    {"id": "long_run", "title": "The long run",
     "kw": ["long run", "long runs", "longest run", "how long should my long", "sunday run", "endurance"],
     "text": "The long run builds endurance and teaches your body to use fat as fuel. Run it at easy, conversational pace, typically 60–90 seconds per km slower than 10K race pace. Increase it by about 1–2 km per week, with an easier week every 3–4 weeks. For runs over about 75–90 minutes, carry water and some carbohydrate. Take the day after a long run easy or rest."},
    {"id": "workouts", "title": "Intervals, tempo runs and getting faster",
     "kw": ["interval", "intervals", "tempo", "threshold", "speed work", "speedwork", "get faster", "faster", "fartlek", "track workout", "vo2", "strides", "hill repeats", "hills"],
     "text": "Faster running comes from a mix of sessions: intervals (for example 6 × 400 m or 5 × 1000 m fast, with easy jogging between) improve top-end aerobic fitness; tempo or threshold runs (20–40 minutes at a 'comfortably hard' effort you could hold for about an hour) raise the pace you can sustain; strides (4–6 × 20 seconds quick and relaxed) improve form and speed with little fatigue. One or two quality sessions a week is enough; the rest should be easy. Always warm up for 10–15 minutes before hard efforts."},
    {"id": "warmup", "title": "Warming up, cooling down and stretching",
     "kw": ["warm up", "warmup", "warm-up", "cool down", "cooldown", "stretch", "stretching", "mobility", "before running", "dynamic stretch"],
     "text": "Before a run, warm up with 5–10 minutes of easy jogging or brisk walking plus a few dynamic movements (leg swings, walking lunges, high knees). Before hard workouts or races, add 3–4 short strides. Long static stretches before running are not needed and do not prevent injury. After running, slow down gradually for a few minutes; gentle static stretching or mobility work afterwards is fine if it helps you feel looser."},
    {"id": "strength", "title": "Strength training for runners",
     "kw": ["strength", "gym", "weights", "squat", "core", "lifting", "cross training", "cross-training", "cycling", "swimming", "plyometric"],
     "text": "Two short strength sessions a week (20–30 minutes) reduce injury risk and improve running economy. Focus on squats, lunges or split squats, deadlifts or hip hinges, calf raises (including single-leg), glute bridges and planks. Start with body weight, then add load gradually. Do strength work on easy-run days or after a hard session, not the day before one. Cycling, swimming and elliptical training are good low-impact ways to add fitness or keep it while injured."},
    {"id": "pain", "title": "Pain and when to stop", "weight": 0.6,
     "kw": ["pain", "painful", "hurt", "hurts", "hurting", "injury", "injured", "sore", "ache", "aching", "sharp pain", "swelling", "limp", "niggle", "physio", "doctor"],
     "text": "Mild, general muscle soreness that eases as you warm up is normal. Stop running and rest if you have sharp, localised or worsening pain, pain that changes how you run, swelling, or pain that continues at rest or at night. A simple rule: if pain is above 3 out of 10 or gets worse during the run, stop. Replace runs with pain-free cross-training for a few days. If pain lasts more than about a week, keeps returning, or followed a fall, see a doctor or physiotherapist. Chest pain, fainting or unusual shortness of breath need urgent medical attention."},
    {"id": "shin", "title": "Shin splints",
     "kw": ["shin", "shins", "shin splints", "front of leg", "lower leg pain", "tibia"],
     "text": "Shin pain usually comes from doing too much too soon. Reduce running volume and intensity for a while, run on softer surfaces, and keep runs easy. Calf raises and tibialis (toe-raise) exercises help the lower leg tolerate load, and slightly shorter, quicker steps reduce impact. Check that your shoes are not worn out. Pain in one small spot that hurts when you press it, or pain while walking or at night, can signal a stress fracture: stop running and see a doctor."},
    {"id": "knee", "title": "Knee pain (runner's knee and IT band)",
     "kw": ["knee", "knees", "runner's knee", "it band", "itb", "kneecap", "outside of knee"],
     "text": "Pain around or behind the kneecap (runner's knee) or on the outside of the knee (iliotibial band) is common and usually linked to load and hip and thigh strength. Cut back volume, avoid steep downhills for a while, and add strength work for the hips and thighs: side-lying leg raises, clamshells, glute bridges, step-downs and squats. Slightly shorter steps also reduce knee load. If the knee swells, locks or gives way, see a professional."},
    {"id": "foot", "title": "Heel and Achilles pain",
     "kw": ["heel", "plantar", "fasciitis", "arch", "achilles", "foot pain", "feet hurt", "calf pain", "calf"],
     "text": "Heel pain that is worst with the first steps in the morning often comes from the plantar fascia; pain at the back of the heel or above it is usually the Achilles tendon. Both respond to reduced running load (not complete inactivity), avoiding hills and speedwork for a while, and slow, heavy calf raises: straight-knee and bent-knee, 3 × 15, building up over weeks. Supportive shoes help. If pain lasts several weeks, see a physiotherapist. Sudden sharp pain at the back of the ankle with weakness needs urgent assessment."},
    {"id": "stitch", "title": "Side stitches",
     "kw": ["stitch", "side stitch", "side pain", "cramp in side", "pain in side"],
     "text": "A side stitch is common and harmless. Slow down, breathe deeply and steadily, and press gently into the painful spot while exhaling; bending forward slightly can help. Prevent them by avoiding large meals and lots of fizzy or sugary drinks in the 2 hours before running, warming up gradually and building your fitness. They become less frequent as you get fitter."},
    {"id": "shoes", "title": "Running shoes",
     "kw": ["shoe", "shoes", "trainers", "sneakers", "footwear", "carbon plate", "super shoe", "replace shoes", "barefoot", "orthotic"],
     "text": "Choose shoes that feel comfortable as soon as you put them on; comfort is a better guide than labels like 'stability'. Try them on later in the day with your running socks and jog in them if possible. Most shoes last roughly 500–800 km; replace them when the cushioning feels flat or you start getting new aches. Carbon-plated racing shoes can make you slightly faster in races, but they are not necessary for training. Change shoe types gradually."},
    {"id": "pre_run_food", "title": "Eating before running",
     "kw": ["eat before", "before a run", "breakfast", "pre run", "pre-run", "empty stomach", "fasted", "what to eat", "meal before"],
     "text": "For easy runs under an hour, eating is optional; some people like a small snack such as a banana or toast. Before longer or harder runs, eat a carbohydrate-based meal 2–3 hours before (for example oats, rice, bread, fruit) or a small snack 30–60 minutes before. Keep fat, fibre and spicy food low beforehand if your stomach is sensitive. Always practise race-morning food in training first."},
    {"id": "fueling", "title": "Fuel and hydration during long runs and races",
     "kw": ["gel", "gels", "fuel", "fueling", "fuelling", "carbs during", "hitting the wall", "the wall", "bonk", "energy during", "electrolyte", "salt"],
     "text": "For runs or races longer than about 75–90 minutes, take carbohydrate during the run: roughly 30–60 g per hour (one typical gel has 20–30 g), starting after 30–45 minutes and continuing every 20–30 minutes. Practise this on long training runs so your gut gets used to it. In hot weather or if you sweat heavily, use a sports drink or electrolyte tablets. Running out of carbohydrate is what causes 'hitting the wall' in marathons."},
    {"id": "hydration", "title": "Hydration",
     "kw": ["water", "hydration", "hydrate", "drink", "dehydrated", "thirst", "how much water"],
     "text": "Drink regularly through the day so your urine is pale yellow. For runs under an hour in mild weather, water beforehand is usually enough. On longer or hot runs, drink to thirst, roughly 400–800 ml per hour, and include electrolytes. Do not force large amounts of plain water: drinking far more than you sweat can be dangerous. Weighing yourself before and after a long run shows how much you lose (1 kg is about 1 litre)."},
    {"id": "recovery", "title": "Recovery and sleep",
     "kw": ["recovery", "recover", "sleep", "tired", "fatigue", "fatigued", "exhausted", "heavy legs", "doms", "soreness", "overtraining", "burnout", "foam roll", "massage"],
     "text": "Most fitness gains happen during recovery. Aim for 7–9 hours of sleep, eat enough (including protein and carbohydrate after hard or long runs), and keep easy days truly easy. Muscle soreness for 1–3 days after a hard or new session is normal; light movement helps. Warning signs of overtraining include persistent fatigue, a raised resting heart rate, poor sleep, irritability, frequent illness and performances getting worse. If several of these appear, take a few easy or rest days and reduce training for a week."},
    {"id": "heat", "title": "Running in hot weather",
     "kw": ["hot", "heat", "humid", "humidity", "summer", "sun", "heatstroke", "overheating", "temperature"],
     "text": "Heat makes the same pace much harder, so slow down by 20–60 seconds per km and run by effort rather than pace. Run early in the morning or in the evening, choose shaded routes, wear light clothing, and drink with electrolytes on longer runs. It takes about 10–14 days to adapt to heat. Stop and cool down immediately if you feel dizzy, confused, stop sweating, or get chills or nausea; these can be signs of heat illness."},
    {"id": "cold", "title": "Running in cold, rain and dark",
     "kw": ["cold", "winter", "snow", "ice", "icy", "rain", "raining", "wind", "dark", "night run", "running at night", "safety"],
     "text": "In cold weather dress in layers as if it were about 10 °C warmer than it is; you should feel slightly cold at the start. Protect hands, ears and head, and warm up indoors if very cold. On ice, shorten your stride and slow down, or move the run indoors. In the dark, wear bright or reflective clothing and a light, run facing traffic, and tell someone your route. Wet clothing loses heat quickly, so change soon after rainy runs."},
    {"id": "race_prep", "title": "Race preparation and tapering",
     "kw": ["race day", "race week", "taper", "tapering", "before the race", "night before", "race morning", "carb load", "carbo loading", "nervous", "nerves"],
     "text": "In the final 1–3 weeks before a race (longer for a marathon), reduce volume by about 30–50% but keep a little faster running so your legs stay sharp. Avoid anything new on race day: shoes, clothing, food and gels should all have been tested in training. For a half marathon or marathon, eat more carbohydrate in the 1–2 days before. On race morning, eat a familiar breakfast 2–3 hours before the start, warm up gently, and start conservatively."},
    {"id": "pacing", "title": "Race pacing strategy",
     "kw": ["pacing", "pace strategy", "negative split", "start too fast", "went out too fast", "race pace", "even pace", "goal pace", "how fast should i run"],
     "text": "The most reliable strategy is even pacing or a slight negative split (second half slightly faster). Most runners start too fast because they feel fresh; holding back by a few seconds per km in the first third usually leads to a faster finish. Use your recent training and race results to set a realistic target, check your pace at each kilometre, and adjust for heat, wind and hills by running to effort."},
    {"id": "breathing", "title": "Breathing",
     "kw": ["breathing", "breathe", "breath", "out of breath", "breathless", "nose breathing", "mouth breathing", "can't breathe"],
     "text": "Breathe through your mouth and nose together; there is no need to breathe only through your nose. If you are gasping on easy runs, you are going too fast, so slow down or add walk breaks. Many runners find a relaxed rhythm such as breathing in for 2–3 steps and out for 2–3 steps helpful. Breathlessness improves quickly with consistent easy running. Wheezing, chest tightness or breathlessness out of proportion to the effort should be checked by a doctor."},
    {"id": "form", "title": "Running form and cadence",
     "kw": ["form", "technique", "cadence", "stride", "overstriding", "heel strike", "forefoot", "posture", "arm swing", "steps per minute"],
     "text": "Good form is relaxed: tall posture, slight forward lean from the ankles, relaxed shoulders and arms swinging forward and back. Avoid overstriding, meaning landing with your foot far in front of your body. A slightly quicker cadence (about 5–10% more steps per minute than now) is a simple way to reduce overstriding and impact. Whether you land on your heel or forefoot matters less than where your foot lands relative to your body. Change form gradually."},
    {"id": "heart_rate", "title": "Heart-rate training",
     "kw": ["heart rate", "hr", "bpm", "max heart rate", "heart rate zone", "zones", "resting heart rate", "watch says"],
     "text": "Heart rate is a useful guide to effort, especially for easy runs. Formulas such as 220 minus age are only rough estimates, and individual maximums vary widely; a hard race or a supervised test gives a better figure. Easy runs are typically about 60–75% of maximum heart rate. Heart rate rises with heat, dehydration, stress, poor sleep and caffeine, so on such days slow down rather than chasing a pace. Wrist-based sensors can be inaccurate during intervals."},
    {"id": "weight", "title": "Running for weight loss",
     "kw": ["weight loss", "lose weight", "burn fat", "calories", "diet", "fat loss", "slim"],
     "text": "Running helps weight management, but diet has the larger effect: running 5 km burns roughly 1 kcal per kg of body weight per km, so about 300–400 kcal for most people. Combine regular easy running and strength training with a modest calorie deficit, plenty of protein, vegetables and enough carbohydrate to fuel your runs. Avoid large deficits, which harm recovery and increase injury risk. Weigh yourself weekly rather than daily, and focus on consistency."},
    {"id": "sick", "title": "Running when ill",
     "kw": ["sick", "ill", "with a cold", "have a cold", "got a cold", "cold and flu", "flu", "fever", "covid", "sore throat", "runny nose", "virus", "chest cold"],
     "text": "A common guide is the 'neck check': with symptoms only above the neck (runny nose, mild sore throat), an easy short run is usually fine if you feel up to it. With symptoms below the neck (chest congestion, cough, body aches), fever or stomach illness, rest until you have recovered. After a fever or flu, return gradually over several days, starting with short easy runs. Seek medical advice for chest pain or breathlessness after an illness."},
    {"id": "missed", "title": "Missed workouts and breaks",
     "kw": ["missed", "skip", "skipped", "miss a run", "missed my", "break from running", "time off", "lost fitness", "come back", "returning", "after a break", "haven't run"],
     "text": "Missing one or two runs makes no measurable difference to fitness, so do not try to cram them in later; just continue with the plan. After about a week off, start back with a few easy runs before any hard sessions. After two weeks or more, reduce your weekly distance by roughly a third to a half and build back over a couple of weeks. Fitness returns much faster than it took to build."},
    {"id": "motivation", "title": "Motivation and consistency",
     "kw": ["motivation", "motivated", "lazy", "boring", "bored", "consistency", "habit", "don't feel like", "give up", "discipline"],
     "text": "Make running easy to start: put your kit out the night before, schedule runs like appointments, and keep most runs short and easy. Set a goal with a date, such as a local race, and track progress. Running with a friend or club, trying new routes and adding variety helps. On low-motivation days, agree to run just 10 minutes; most of the time you will continue, and if not, you have still kept the habit."},
    {"id": "treadmill", "title": "Treadmill running",
     "kw": ["treadmill", "indoor", "gym run", "incline"],
     "text": "Treadmill running is a good substitute in bad weather or for controlled workouts. Setting a 1% incline roughly matches the effort of running outdoors on flat ground. Treadmill distances and outdoor GPS distances often differ slightly, so compare effort rather than exact pace. Keep a little outdoor running in your week if you are training for a road race, because it trains balance and the varied terrain."},
    {"id": "age", "title": "Older runners and young runners",
     "kw": ["older runner", "over 40", "over 50", "masters", "age", "aging", "teenager", "young runner"],
     "text": "Runners of almost any age can train well. Older runners usually need a little more recovery between hard sessions, benefit greatly from strength training, and should build volume more gradually. Young runners should focus on enjoyment, variety and good technique rather than high mileage. Anyone with heart conditions, high blood pressure or other health concerns should check with a doctor before starting hard training."},
    {"id": "distances", "title": "Training for 5K, 10K, half marathon and marathon",
     "kw": ["5k", "10k", "half marathon", "marathon", "train for a", "training plan", "first marathon", "first half", "first 5k", "how long to train"],
     "text": "Typical preparation times from a regular running base: 5K 6–8 weeks, 10K 8–10 weeks, half marathon 10–14 weeks, marathon 16–20 weeks. Shorter races need more speed work (intervals); longer races need more easy volume and longer long runs, with marathon training peaking at long runs of about 28–32 km for most runners. Build gradually, include a cutback week every 3–4 weeks, and taper before the race. RunAI's plan follows these principles for your goal."},
    {"id": "cramps", "title": "Muscle cramps",
     "kw": ["cramp", "cramps", "cramping", "muscle cramp"],
     "text": "Exercise cramps are most often caused by muscle fatigue, especially when racing faster or longer than you have trained for. Stretch the cramping muscle gently and slow down or walk until it eases. Prevention: train specifically for the race distance and pace, start conservatively, and on long or hot runs take carbohydrate and electrolytes. Frequent cramps at rest should be discussed with a doctor."},
    {"id": "chafing", "title": "Blisters and chafing",
     "kw": ["blister", "blisters", "chafing", "chafe", "black toenail", "toenail", "rubbing"],
     "text": "Blisters and chafing come from friction and moisture. Wear well-fitting shoes with a thumb's width of space at the toes, use moisture-wicking (non-cotton) socks and clothing, and apply anti-chafe balm or tape to problem areas before long runs. Keep toenails trimmed. Small intact blisters are best left alone and covered; seek care if a blister looks infected."},
]

_WORD = re.compile(r"[a-z0-9']+")


def _score(q: str, words: set[str], topic: dict) -> float:
    s = 0.0
    for k in topic["kw"]:
        if " " in k or "-" in k:
            if k in q:
                s += 2.0
        elif k in words or (len(k) > 4 and any(w.startswith(k) for w in words)):
            s += 1.0
    return s * topic.get("weight", 1.0)


def search(question: str, limit: int = 2) -> list[dict]:
    """Return the most relevant topics for a question (best first)."""
    q = " " + question.lower().replace("’", "'") + " "
    words = set(_WORD.findall(q))
    scored = sorted(((_score(q, words, t), i, t) for i, t in enumerate(TOPICS)), key=lambda x: (-x[0], x[1]))
    return [t for s, _, t in scored[:limit] if s >= 0.6]
