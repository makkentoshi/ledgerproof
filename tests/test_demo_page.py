"""The browser demo may only show what the engine really does."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_demo  # noqa: E402

PAGE = ROOT / "site" / "public" / "try"


def test_published_data_is_the_current_engine_output():
    assert json.loads((PAGE / "data.json").read_text(encoding="utf-8")) == json.loads(build_demo.dumps(build_demo.build())), \
        "run: python scripts/build_demo.py"


def test_claims_on_the_page_hold():
    d = build_demo.build()
    assert len(d["attacks"]) == 5 and d["balance"] == {"real": ["verified", "0.00"], "fooled": ["verified", "0.00"]}
    attacked = {a["tx"] for a in d["attacks"]}
    for t in d["transactions"]:
        assert t["status"] == t["fooled_status"]                         # the compromised verifier changed nothing
        assert t["id"] not in attacked or t["status"] != "matched"
    u = d["usage"]
    assert (u["total_txs"], u["deterministic_txs"], u["agent_txs"], u["review_txs"]) == (12, 5, 1, 6)     # numbers in the text


def test_document_text_is_never_inserted_as_html():
    js = (PAGE / "try.js").read_text(encoding="utf-8")
    assert not any(x in js for x in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("))
