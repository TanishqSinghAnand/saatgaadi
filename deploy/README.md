# Three ways the demo runs
1. Laptop server: `scripts/run_public.ps1` starts the API (SAATHGAADI_PUBLIC=1) and a tunnel.
2. Cloud server (free Hugging Face Space, Gradio SDK): run `python deploy/make_space.py`, then push deploy/_space to a Space repo.
3. Offline preview: the web app falls back to its built-in planner when neither server answers.
The web app (`apps/saathgaadi-web`) tries them in that order; put the two URLs in `apps/saathgaadi-web/config.js`.

## Speech models for the cloud server
The Space has 1 GB of storage, so upload the converted models to a model repo once (PowerShell, after `hf auth login`):
    hf repo create saathgaadi-asr --repo-type model
    hf upload tanishq0504/saathgaadi-asr ..\services\saathgaadi-api\models . --include "*ct2-int8/*"
