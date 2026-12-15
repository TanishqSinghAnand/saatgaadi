"""Assemble a folder to push to a free Hugging Face Space (Gradio SDK: Docker Spaces are paid).
The Gradio SDK just runs app.py, and app.py serves our FastAPI app on port 7860.

    python deploy/make_space.py   ->  deploy/_space/
First upload the models once (see deploy/README.md). Then: cd deploy/_space && git init && git lfs install && git lfs track "*.bin" "*.safetensors" && git add . && git commit -m demo
      git remote add space https://huggingface.co/spaces/<you>/saathgaadi && git push space HEAD:main
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).with_name("_space")
OUT.mkdir(exist_ok=True)
for p in OUT.iterdir():  # keep .git so re-running only updates the files
    if p.name != ".git":
        shutil.rmtree(p, onexc=lambda f, q, e: (Path(q).chmod(0o700), f(q))) if p.is_dir() else p.unlink()
API = ROOT / "services" / "saathgaadi-api"
shutil.copytree(API / "saathgaadi", OUT / "saathgaadi", ignore=shutil.ignore_patterns("__pycache__"))
shutil.copytree(ROOT / "apps" / "saathgaadi-web", OUT / "web")
(OUT / ".gitattributes").write_text("*.woff2 filter=lfs diff=lfs merge=lfs -text\n")  # the Hub rejects plain binary files
(OUT / "README.md").write_text("---\ntitle: SaathGaadi\nsdk: gradio\nsdk_version: 5.9.1\napp_file: app.py\npinned: false\n---\nVoice-first pooled rural freight demo API (demo data only).\n")
(OUT / "requirements.txt").write_text("fastapi\nuvicorn[standard]\nortools>=9.10\npydantic>=2.6\npython-multipart\nfaster-whisper>=1.1\nav>=12\nnumpy\n")
(OUT / "app.py").write_text('''import os
os.environ.update(SAATHGAADI_PUBLIC="1", SAATHGAADI_DB="/tmp/saathgaadi.db", SAATHGAADI_WEB=os.path.join(os.path.dirname(__file__), "web"))
import gradio as gr
import uvicorn
from huggingface_hub import snapshot_download

# the free Space has only 1 GB of storage, so the speech models live in a model repo and download at startup
snapshot_download(os.environ.get("SAATHGAADI_MODELS_REPO", "tanishq0504/saathgaadi-asr"), local_dir="/tmp/models")
os.environ["SAATHGAADI_MODELS"] = "/tmp/models"
from saathgaadi.api import app as api

try:  # free tier = ZeroGPU, which stops a Space with no GPU function wired into Gradio; ours never uses the GPU
    import spaces

    @spaces.GPU
    def ping(x):
        return x
except ImportError:
    def ping(x):
        return x
demo = gr.Interface(ping, "text", "text", api_name="ping")
app = gr.mount_gradio_app(api, demo, path="/ui")
uvicorn.run(app, host="0.0.0.0", port=7860)
''')
print("ready:", OUT, f"{sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file()) / 1e9:.2f} GB")
