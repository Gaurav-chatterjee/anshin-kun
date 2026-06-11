"""Download all Anshin-kun model weights from HuggingFace Hub.

Usage:
    python download_model.py          # downloads all three models
    python download_model.py text     # text instruct model only
    python download_model.py en       # English audio model only
    python download_model.py ja       # Japanese audio model only
"""

import sys
from huggingface_hub import snapshot_download

MODELS = {
    "text": {
        "repo_id": "LiquidAI/LFM2.5-1.2B-Instruct",
        "local_dir": "./models/LFM2.5-1.2B-Instruct",
    },
    "en": {
        "repo_id": "LiquidAI/LFM2.5-Audio-1.5B",
        "local_dir": "./models/LFM2.5-Audio-1.5B",
    },
    "ja": {
        "repo_id": "LiquidAI/LFM2.5-Audio-1.5B-JP",
        "local_dir": "./models/LFM2.5-Audio-1.5B-JP",
    },
}

targets = sys.argv[1:] if len(sys.argv) > 1 else list(MODELS)

for key in targets:
    if key not in MODELS:
        print(f"Unknown model {key!r}. Choose from: {list(MODELS)}")
        sys.exit(1)
    cfg = MODELS[key]
    print(f"Downloading {cfg['repo_id']} → {cfg['local_dir']} …")
    snapshot_download(
        repo_id=cfg["repo_id"],
        local_dir=cfg["local_dir"],
        local_dir_use_symlinks=False,
    )
    print(f"Done: {cfg['local_dir']}")
