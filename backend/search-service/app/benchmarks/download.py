"""Descarga (una vez) los archivos de los benchmarks a data/raw/benchmarks/ y verifica su sha256."""

import hashlib
from pathlib import Path

import httpx

HF = "https://huggingface.co/datasets/jamendolyrics/jamendolyrics/resolve/main"
MSD = "http://millionsongdataset.com/sites/default/files"
FILES = {  # destino relativo a data/raw/benchmarks: (url, sha256)
    "jamendo/metadata.jsonl": (f"{HF}/metadata.jsonl",
                               "a214dbc7ca88fee4e41effa559502777365f5798e28ef585812e8413330be73b"),
    "jamendo/LICENSE": (f"{HF}/LICENSE", "813dce6d4ec5987ec6aa8ff9548f18a6b6f43b1c7c362cbb4252e757123faa89"),
    "msd/mxm_dataset_test.txt.zip": (f"{MSD}/AdditionalFiles/mxm_dataset_test.txt.zip",
                                     "bfc4616eda68ad864838b180f137e7282206627b81af14c76f4f6189bcf26021"),
    "msd/mxm_779k_matches.txt.zip": (f"{MSD}/AdditionalFiles/mxm_779k_matches.txt.zip",
                                     "92ead7bd35cd93ba6667beeb71f81a65ed3f1c2a5c853942c20108304bf5dfa8"),
    "msd/lastfm_test.zip": (f"{MSD}/lastfm/lastfm_test.zip",
                            "3bc68950f7ccdb38206335fab2f93d257be4d630fbe0a2eec149f74ba8aa2fe2"),
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download_all(root: Path, log=print) -> None:
    for rel, (url, expected) in FILES.items():
        path = root / rel
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            log(f"descargando {url}")
            with httpx.stream("GET", url, follow_redirects=True, timeout=120) as r, open(path, "wb") as f:
                r.raise_for_status()
                for chunk in r.iter_bytes(1 << 20):
                    f.write(chunk)
        actual = sha256(path)
        if actual != expected:
            raise ValueError(f"{rel}: sha256 {actual} ≠ esperado {expected}")
        log(f"ok  {rel}  sha256={actual[:16]}…")
