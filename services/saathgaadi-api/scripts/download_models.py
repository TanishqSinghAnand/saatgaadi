"""Download the speech models into ./models (kept out of git). Run once.

    python scripts/download_models.py
"""
from pathlib import Path

from huggingface_hub import snapshot_download

MODELS = Path(__file__).resolve().parents[1] / "models"
COMMON = ["*.json", "*.txt", "*.model", "merges.txt", "vocab.json", "normalizer.json", "added_tokens.json"]
WANT = {
    # one multilingual model: Hindi, English and Punjabi, including code-mixed speech
    "openai/whisper-large-v3-turbo": COMMON + ["model.safetensors"],
    # fine-tuned on Indian Hindi speech: used when the caller speaks Hindi
    "vasista22/whisper-hindi-medium": COMMON + ["pytorch_model.bin"],
}

for repo, patterns in WANT.items():
    dest = MODELS / repo.replace("/", "__")
    print("downloading", repo, "->", dest, flush=True)
    snapshot_download(repo, local_dir=dest, allow_patterns=patterns)
    size = sum(f.stat().st_size for f in dest.rglob("*") if f.is_file())
    print(f"  done: {size / 1e9:.2f} GB", flush=True)
