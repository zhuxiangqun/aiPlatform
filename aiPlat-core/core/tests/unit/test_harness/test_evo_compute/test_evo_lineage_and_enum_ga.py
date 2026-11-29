"""EV06 lineage + EV09 enum 离散 GA。"""
from __future__ import annotations

from core.harness.evo_compute.ais import default_ais_event_fixture, detect_anomalies
from core.harness.evo_compute.ais_journal import (
    _clear_ais_journal_for_tests,
    ais_ops_summary,
)
from core.harness.evo_compute.ga import discrete_gene_specs, run_ga_offline
from core.harness.evo_compute.genome_registry import clear_registry_for_tests, register_genome
from core.harness.evo_compute.lineage_store import (
    _clear_lineage_for_tests,
    list_lineage,
    lineage_ops_summary,
)


def test_enum_ga_and_lineage_persist(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    clear_registry_for_tests()
    _clear_lineage_for_tests()
    genome = {
        "genome_id": "timeout.retry.discrete.test",
        "domain_id": "D.exec",
        "target": "execution.resilience",
        "representation": "discrete",
        "fields": [
            {"name": "timeout_ms", "type": "enum", "values": [500, 1000, 2000]},
            {"name": "max_retries", "type": "enum", "values": [0, 1, 2]},
        ],
        "owner": "platform-oncall",
        "evaluation_profile": "resilience_replay_v1",
        "rollback": "versioned_config",
        "mutable": True,
        "risk_class": "low",
    }
    assert register_genome(genome, persist=False)["ok"] is True
    specs = discrete_gene_specs(genome["fields"])
    assert len(specs) == 2
    assert all(s[1] == "enum" for s in specs)

    out = run_ga_offline(
        genome_id="timeout.retry.discrete.test",
        population_size=4,
        generations=2,
        seed=7,
        allow_unmanaged_search=True,
    )
    assert out["ok"] is True
    assert out["discrete_kinds"]["timeout_ms"] == "enum"
    assert out["lineage_persist"]["ok"] is True
    assert out["lineage_persist"]["written"] >= 1
    edges = list_lineage(genome_id="timeout.retry.discrete.test", limit=50)
    assert len(edges) >= 1
    summary = lineage_ops_summary()
    assert summary["count"] >= 1


def test_ais_journal_persist(monkeypatch, tmp_path):
    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    _clear_ais_journal_for_tests()
    det = detect_anomalies(default_ais_event_fixture(), persist=True)
    assert det["ok"] is True
    assert det["n_hits"] >= 1
    assert det["journal"]["ok"] is True
    ops = ais_ops_summary()
    assert ops["count"] >= 1
    assert ops["auto_remediate"] is False
