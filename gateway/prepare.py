"""Derive APIM import specs without duplicating /erp and /plm path prefixes."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for name in ("erp","plm","human"):
    spec = json.loads((ROOT / "mock-api" / "specs" / f"{name}.json").read_text(encoding="utf-8"))
    prefix = "/review" if name == "human" else "/"+name
    assert all(p.startswith(prefix+"/") for p in spec["paths"])
    spec["paths"] = {p[len(prefix):]:v for p,v in spec["paths"].items()}
    (ROOT / "gateway" / (name+".json")).write_text(json.dumps(spec,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
