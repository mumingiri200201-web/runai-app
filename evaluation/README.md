# RunAI evaluation scripts (thesis Chapter 5)

Run from this folder with the backend dependencies installed:

    python eval_engine.py     # GPS accuracy (Version 1 vs final), splits, spikes, pauses, classification
    python plan_metrics.py    # plan safety checks over 135 profiles (Version 1 vs final)
    python eval_scenario.py   # proposal section 20 adaptation scenario + AI context size
    python eval_api.py        # HTTP latency; needs the API running on http://localhost:8000

`te_v1.py` and `run_processing_v1.py` are the first-version algorithms kept as baselines.
Results are written to `results/`.
