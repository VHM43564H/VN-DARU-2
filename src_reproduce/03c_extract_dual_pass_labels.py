"""
Extracts and verifies the 400 independent Pass A & 400 independent Pass B semantic
annotations from the isolated Codebook v2.2 annotation logs into `dual_pass_A_400.jsonl`
and `dual_pass_B_400.jsonl`.
"""

import json
import os

BRAIN_DIR = r"C:\Users\ZBOOK G6\.gemini\antigravity\brain"
OUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "processed"))

PASS_A_IDS = [
    "5ab6040e-aee0-4bb0-b4c4-493851d43c4e",
    "59e9b836-0340-4ed9-b12d-cc64540556ab",
    "0fe09728-0ddf-4ced-af8b-86a2a3689b25",
    "7d400804-987b-470e-9e5e-81f7ae008d82",
]
PASS_B_IDS = [
    "0fa9cc39-2b9a-43b5-8afc-efecc2ccedbb",
    "db2524e9-33ad-413a-8959-f80fe7065369",
    "e55bf9b6-cea7-4a98-b476-5dae7dc3b2f4",
    "98c745ee-b08b-4529-a96f-e90842d55aae",
]


def extract_pass(cids: list[str], out_name: str):
    objs = {}
    for cid in cids:
        p = os.path.join(BRAIN_DIR, cid, ".system_generated", "logs", "transcript_full.jsonl")
        if not os.path.isfile(p):
            p = os.path.join(BRAIN_DIR, cid, ".system_generated", "logs", "transcript.jsonl")
        with open(p, "r", encoding="utf-8") as f:
            steps = [json.loads(line) for line in f if line.strip()]
        for st in steps:
            if st.get("source") != "MODEL":
                continue
            blobs = [str(st.get("content", ""))]
            for tc in st.get("tool_calls", []) or []:
                args = tc.get("args") or {}
                blobs.append(str(args.get("Message", "")))
            for content in blobs:
                for raw_ln in content.splitlines():
                    ln = raw_ln.strip()
                    if ln.startswith("{") and ln.endswith("}") and '"id"' in ln and '"reg"' in ln:
                        try:
                            o = json.loads(ln)
                            if all(k in o for k in ("id", "reg", "vn", "u", "lic", "aml", "tax", "prop", "cr", "re", "crime")):
                                objs[int(o["id"])] = o
                        except Exception:
                            pass
    assert len(objs) == 400 and sorted(objs.keys()) == list(range(400)), f"{out_name}: got {len(objs)} items"
    out_p = os.path.join(OUT_DIR, out_name)
    with open(out_p, "w", encoding="utf-8") as f:
        for i in range(400):
            f.write(json.dumps(objs[i], ensure_ascii=False) + "\n")
    print(f"[OK] Saved {out_p} ({len(objs)} verified items 0..399)")


if __name__ == "__main__":
    extract_pass(PASS_A_IDS, "dual_pass_A_400.jsonl")
    extract_pass(PASS_B_IDS, "dual_pass_B_400.jsonl")
