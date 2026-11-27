"""Lance tous les ouvriers workers/worker_*.py (en parallèle), valide leur sortie, écrit data/status/run_report.json.

Ne fait JAMAIS échouer le pipeline : le Gardien (manager) s'occupe d'alerter.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from common.base import now_iso, write_json_atomic
from common.schema import validate_payload
from config import settings as S


def run_one(path) -> dict:
    name = path.stem
    out = S.RAW_DIR / f"{name}.json"
    out.unlink(missing_ok=True)  # évite de réutiliser des données périmées
    t0 = time.time()
    res = {"worker": name, "script": f"workers/{name}.py", "status": "ok", "returncode": 0,
           "n_items": 0, "errors": [], "stderr_tail": ""}
    try:
        proc = subprocess.run([sys.executable, "-m", f"workers.{name}"], cwd=S.ROOT,
                              capture_output=True, text=True, timeout=S.WORKER_TIMEOUT_S,
                              env={**os.environ, "PYTHONPATH": str(S.ROOT)})
        res["returncode"] = proc.returncode
        res["stderr_tail"] = (proc.stderr or "")[-900:]
        print(proc.stdout.strip())
    except subprocess.TimeoutExpired:
        res.update(status="timeout", returncode=-1, errors=[f"Timeout > {S.WORKER_TIMEOUT_S}s"])
    res["duration_s"] = round(time.time() - t0, 1)
    if res["status"] == "timeout":
        return res

    if not out.exists():
        res.update(status="crashed", errors=["Aucun fichier de sortie produit (crash au démarrage ?)"])
        return res
    try:
        payload = json.loads(out.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        res.update(status="invalid_output", errors=[f"JSON illisible: {exc}"])
        return res
    problems = validate_payload(payload)
    if problems:
        res.update(status="invalid_output", errors=problems[:5])
        return res
    res["n_items"] = len(payload["items"])
    res["errors"] = payload.get("errors", [])
    res["status"] = payload["status"] if res["returncode"] == 0 else "error"
    return res


def main() -> int:
    S.RAW_DIR.mkdir(parents=True, exist_ok=True)
    S.STATUS_DIR.mkdir(parents=True, exist_ok=True)
    scripts = sorted((S.ROOT / "workers").glob("worker_*.py"))
    print(f"[runner] {len(scripts)} ouvrier(s) détecté(s): {[s.stem for s in scripts]}")
    started = now_iso()
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(run_one, scripts))
    write_json_atomic(S.RUN_REPORT_FILE, {"started_at": started, "finished_at": now_iso(), "results": results})
    for r in results:
        print(f"[runner] {r['worker']}: {r['status']} ({r['n_items']} items, {r['duration_s']}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
