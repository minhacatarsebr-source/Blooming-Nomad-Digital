"""Alerta de tracking: roda a auditoria em modo passivo e compara com as falhas já conhecidas."""

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDIT = ROOT / ".claude/skills/auditing-site-tracking/scripts/audit.js"
LINE = re.compile(r"^(PASS|FAIL|SKIP)\s+([A-Z]\d+[a-z]?)\s+(.*)$")


def parse(output):
    """Saída do audit.js -> {id: (resultado, descrição)}."""
    return {m.group(2): (m.group(1), m.group(3)) for m in map(LINE.match, output.splitlines()) if m}


def compare(results, known_failures):
    """Falha nova = alerta; falha conhecida que passou = boa notícia para atualizar o config."""
    alerts, fixed = [], []
    for check_id, (status, text) in sorted(results.items()):
        if status == "FAIL" and check_id not in known_failures:
            alerts.append({"rule": "tracking_regrediu", "severity": "alta", "message": f"{check_id} {text}"})
        if status == "PASS" and check_id in known_failures:
            fixed.append(check_id)
    return alerts, fixed


def run(config_path, timeout=600):
    cfg = json.loads(Path(config_path).read_text(encoding="utf-8"))
    proc = subprocess.run(["node", str(AUDIT), str(config_path), "--passive"],
                          capture_output=True, text=True, timeout=timeout, cwd=ROOT)
    results = parse(proc.stdout)
    if not results:
        return [{"rule": "auditoria_falhou", "severity": "alta",
                 "message": "A auditoria não rodou: " + (proc.stderr or proc.stdout).strip()[-300:]}], []
    return compare(results, set(cfg.get("knownFailures", [])))
