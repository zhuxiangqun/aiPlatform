#!/usr/bin/env python3
"""Validate evolution-system v1.0 schema package + example instances (≠ implementation cert)."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
REQUIRED_DEFS = {
    "honesty_locks",
    "genome",
    "genes",
    "fitness",
    "candidate",
    "candidate_status",
    "host_ports",
    "approval_record",
    "system_evolution_domain",
    "evolution_experiment",
    "domain_id",
    "gene_value",
}

EXAMPLE_DEF = {
    "genome.routing.weights.v1.example.json": "genome",
    "candidate.human_gate.example.json": "candidate",
    "experiment.example.json": "evolution_experiment",
}


def _require_jsonschema():
    try:
        from jsonschema import Draft202012Validator  # noqa: F401
    except ImportError:
        print(
            "FAIL missing dependency: jsonschema\n"
            "  Install: python3 -m pip install 'jsonschema>=4.18'\n"
            "  See: docs/standards/evolution-system/v1.0/schemas/README.md"
        )
        raise SystemExit(1)
    from jsonschema import Draft202012Validator

    return Draft202012Validator


def _validator_for(bundle: dict[str, Any], def_name: str):
    Draft202012Validator = _require_jsonschema()
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$ref": f"#/$defs/{def_name}",
        "$defs": bundle["$defs"],
    }
    return Draft202012Validator(schema)


def _root_validator(bundle: dict[str, Any]):
    Draft202012Validator = _require_jsonschema()
    return Draft202012Validator(bundle)


def main() -> int:
    bundle = json.loads((ROOT / "evolution-system.v1.0.schema.json").read_text(encoding="utf-8"))
    manifest = json.loads((ROOT / "manifest-v1.0.json").read_text(encoding="utf-8"))
    pending = json.loads(
        (ROOT / "conformance" / "approval-record-v1.0.pending.json").read_text(encoding="utf-8")
    )

    if bundle.get("type") != "object" or "schema_kind" not in (bundle.get("properties") or {}):
        print("FAIL root schema must be object with schema_kind discriminator")
        return 1
    if "allOf" not in bundle:
        print("FAIL root schema missing allOf/$ref branches")
        return 1

    defs = set((bundle.get("$defs") or {}).keys())
    missing = REQUIRED_DEFS - defs
    if missing:
        print("FAIL missing $defs:", sorted(missing))
        return 1

    honesty_props = (bundle["$defs"]["honesty_locks"].get("properties") or {})
    if "schema_kind" not in honesty_props:
        print("FAIL honesty_locks must declare schema_kind for root validation")
        return 1

    honesty_req = set((bundle["$defs"]["honesty_locks"].get("required") or []))
    if honesty_req != {
        "e5_claimed",
        "certified",
        "production_write",
        "feeds_production_routing",
        "claim_eligible",
    }:
        print("FAIL honesty_locks must require all 5 appendix O fields")
        return 1

    if manifest.get("status") not in ("draft", "approved"):
        print("FAIL manifest status")
        return 1
    if pending.get("status") != "pending":
        print("FAIL pending approval record must remain status=pending for audit trail")
        return 1
    if not pending.get("author"):
        print("FAIL approval pending record missing author")
        return 1

    try:
        _validator_for(bundle, "approval_record").validate(pending)
    except Exception as exc:  # noqa: BLE001
        print("FAIL pending approval_record schema:", exc)
        return 1

    approved_path = ROOT / "conformance" / "approval-record-v1.0.approved.json"
    if manifest.get("status") == "approved":
        if not approved_path.is_file():
            print("FAIL approved manifest requires approval-record-v1.0.approved.json")
            return 1
        approved = json.loads(approved_path.read_text(encoding="utf-8"))
        if approved.get("status") != "approved":
            print("FAIL approved record status must be approved")
            return 1
        try:
            _validator_for(bundle, "approval_record").validate(approved)
        except Exception as exc:  # noqa: BLE001
            print("FAIL approved approval_record schema:", exc)
            return 1
        if not (approved.get("evidence_pack_refs") or []):
            print("FAIL approved record must include evidence_pack_refs")
            return 1
    elif approved_path.is_file():
        print("FAIL draft manifest must not have approved record without status=approved")
        return 1

    checklist = (ROOT / "conformance-checklist.yaml").read_text(encoding="utf-8")
    for eid in ("EV01", "EV06", "EV07", "EV10", "EV14", "EV15", "EV16", "EV19"):
        if eid not in checklist:
            print("FAIL checklist missing", eid)
            return 1
    if "measurement_2026_11_28: pending" in checklist:
        print("FAIL checklist still has blanket pending measurements; align with N.1")
        return 1
    if "N.2.1" not in checklist and "Neg-HG" not in checklist:
        # yaml references N.2.1 in core_ready_rule
        if "N.2.1" not in checklist:
            print("FAIL checklist core_ready_rule must reference N.2.1")
            return 1

    repo = ROOT.parents[4]
    examples = repo / "reports" / "products" / "evolution-system" / "v1.0" / "examples"
    if not examples.is_dir():
        print("FAIL examples directory missing")
        return 1
    for name, def_name in EXAMPLE_DEF.items():
        path = examples / name
        if not path.is_file():
            print("FAIL missing example:", name)
            return 1
        payload = json.loads(path.read_text(encoding="utf-8"))
        try:
            _validator_for(bundle, def_name).validate(payload)
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL example {name} vs $defs/{def_name}:", exc)
            return 1
        if def_name == "evolution_experiment" and payload.get("e5_claimed") is not False:
            print("FAIL experiment example e5_claimed must be false")
            return 1

    root = _root_validator(bundle)
    # Root smoke: all 9 schema_kind values must accept a minimal valid instance
    root_fixtures: dict[str, dict[str, Any]] = {
        "honesty_locks": {
            "schema_kind": "honesty_locks",
            "e5_claimed": False,
            "certified": False,
            "production_write": False,
            "feeds_production_routing": False,
            "claim_eligible": False,
        },
        "genome": json.loads((examples / "genome.routing.weights.v1.example.json").read_text(encoding="utf-8")),
        "genes": {"schema_kind": "genes", "values": {"a": 1}},
        "fitness": {"schema_kind": "fitness", "safety_violations": 0, "policy_violations": 0},
        "candidate": json.loads(
            (examples / "candidate.human_gate.example.json").read_text(encoding="utf-8")
        ),
        "host_ports": {
            "schema_kind": "host_ports",
            "genome_port": True,
            "evaluate_port": True,
            "apply_port": True,
        },
        "system_evolution_domain": {
            "schema_kind": "system_evolution_domain",
            "domain_id": "D.exec",
            "title": "执行域",
            "mutability": "open",
        },
        "evolution_experiment": json.loads(
            (examples / "experiment.example.json").read_text(encoding="utf-8")
        ),
        "approval_record": (
            json.loads(approved_path.read_text(encoding="utf-8"))
            if manifest.get("status") == "approved" and approved_path.is_file()
            else pending
        ),
    }
    for kind, fixture in root_fixtures.items():
        errors = list(root.iter_errors(fixture))
        if errors:
            print(f"FAIL root validation schema_kind={kind}:", errors[0].message)
            return 1

    bad = {
        "genome_id": "x",
        "target": "t",
        "representation": "continuous_vector",
        "fields": [{"name": "a", "type": "float"}],
        "owner": "o",
        "evaluation_profile": "p",
        "rollback": "r",
        "mutable": True,
        "domain_id": "D.exce",
    }
    if not list(_validator_for(bundle, "genome").iter_errors(bad)):
        print("FAIL expected D.exce to be rejected by domain_id enum")
        return 1

    if not (ROOT.parent / "DOC_COMPLETE.md").is_file():
        print("FAIL missing DOC_COMPLETE.md")
        return 1

    print(
        "OK evolution-system v1.0 schemas package "
        "(status=%s; examples + 9 root kinds validated)" % manifest.get("status")
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
