"""Offline end-to-end check: runner -> resume -> manifest -> analyze -> figures, with a fake client."""

import asyncio
import json

import pytest

import bench.analyze as analyze
import bench.budget as budget
import bench.figures as figures
import bench.runner as runner
from bench.clients.base import Client, ModelSpec, Request, Response
from bench.tasks import t1_turkishmmlu as t1

MODELS = ["alpha", "beta", "gamma"]


class FakeClient(Client):
    """Answers correctly unless the item's hash says otherwise; quality differs by model."""

    def __init__(self, spec, project, answers):
        super().__init__(spec, project)
        self.answers = answers

    async def _call(self, req: Request) -> Response:
        right, wrong = self.answers[req.user]
        ok = (hash((self.spec.key, req.user)) % 10) < {"alpha": 9, "beta": 7, "gamma": 5}[self.spec.key]
        return Response(text=right if ok else wrong, finish_reason="stop", finish_reason_raw="stop",
                        returned_model_id=f"{self.spec.key}-001", input_tokens=100, output_tokens=50,
                        thinking_tokens=0, latency_s=0.1, sent={"max_tokens": 10})


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    runs, results = tmp_path / "runs", tmp_path / "results"
    monkeypatch.setattr(runner, "RUNS", runs)
    monkeypatch.setattr(analyze, "RUNS", runs)
    monkeypatch.setattr(analyze, "RESULTS", results)
    monkeypatch.setattr(figures, "RESULTS", results)
    monkeypatch.setattr(figures, "FIG", results / "figures")
    monkeypatch.setattr(budget, "LEDGER", runs / "ledger.jsonl")
    monkeypatch.setattr(runner, "prereg_sha256", lambda: "prereg-test")
    monkeypatch.setenv("T2_TEST_SEED", "pipeline-test-seed")
    monkeypatch.setenv("BUDGET_USD", "80")
    results.mkdir()
    # Tiny fake TurkishMMLU: 9 subjects x 4 questions.
    data = tmp_path / "t1"
    files = {}
    for split in t1.SPLITS:
        for subject in t1.SUBJECTS:
            recs = [{"question": f"{subject} soru {i}", "choices": [f"s{j}" for j in range(5)],
                     "answer": "ABCDE"[i % 5]} for i in range(4)]
            path = data / t1.remote_path(split, subject)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(recs, ensure_ascii=False))
            files[t1.remote_path(split, subject)] = {"sha256": "x", "bytes": 1}
    (data / "manifest.json").write_text(json.dumps({"files": files}))
    monkeypatch.setattr(t1, "DATA_DIR", data)
    return runs, results


def _answers(task):
    out = {}
    for it in task.items:
        user = task.render(it)
        if task.track == "t1":
            wrong = "ABCDE"[("ABCDE".index(it["answer"]) + 1) % 5]
            out[user] = (f"Düşündüm.\nCevap: {it['answer']}", f"Cevap: {wrong}")
        else:
            bad = dict(it["gold"], sehir="Ankara" if it["gold"]["sehir"] != "Ankara" else "İzmir")
            out[user] = (json.dumps(it["gold"], ensure_ascii=False), json.dumps(bad, ensure_ascii=False))
    return out


def _run_all(monkeypatch, track, variants, repeat=1, models=MODELS, limit=None):
    for variant in variants:
        task = runner.build_task(track, variant)
        answers = _answers(task)
        monkeypatch.setattr(runner, "make_client", lambda spec, project: FakeClient(spec, project, answers))
        for key in models:
            spec = ModelSpec(key=key, provider="maas", model_id=key, price_in_per_mtok=1.0,
                             price_out_per_mtok=2.0, returned_model_id=f"{key}-001")
            asyncio.run(runner.run(task, spec, "proj", repeat, approved=False, estimate_per_item=0.0001,
                                   limit=limit))


def test_end_to_end(sandbox, monkeypatch):
    runs, results = sandbox
    # Partial run, then a half-written line, then resume.
    _run_all(monkeypatch, "t2", ["test"], models=["alpha"], limit=10)
    items_path = runs / "t2_test_alpha" / "items.jsonl"
    with items_path.open("a") as f:
        f.write('{"item_id": "broken')
    _run_all(monkeypatch, "t2", ["test"])
    _run_all(monkeypatch, "t2", ["test"], repeat=2, models=["gamma"])
    _run_all(monkeypatch, "t1", ["canonical", "shuffled"])

    recs = [json.loads(x) for x in items_path.read_text().splitlines()]
    assert len(recs) == 300 and len({r["item_id"] for r in recs}) == 300
    manifest = json.loads((runs / "t2_test_alpha" / "manifest.json").read_text())
    assert len(manifest["sessions"]) == 2 and manifest["returned_model_ids"] == ["alpha-001"]

    analyze.main()
    t2 = {row.split(",")[0] for row in (results / "t2_models.csv").read_text().splitlines()[1:]}
    assert t2 == set(MODELS)
    assert len((results / "t2_family2.csv").read_text().splitlines()) == 1 + 3
    assert (results / "t2_noise_floor.csv").exists()
    assert len((results / "t1_family1.csv").read_text().splitlines()) == 1 + 3
    summary = (results / "summary.md").read_text()
    assert "fark yok" not in summary.replace("saptanabilir fark yok", "")

    figures.main()
    for name in ("1_t1_accuracy", "2_t2_score_vs_cost", "3_t2_field_errors", "4_t2_holm_matrix"):
        assert (results / "figures" / f"{name}.svg").exists()


def test_mixed_settings_are_refused(sandbox, monkeypatch):
    _run_all(monkeypatch, "t2", ["test"], models=["alpha"], limit=2)
    task = runner.build_task("t2", "test")
    spec = ModelSpec(key="alpha", provider="maas", model_id="alpha", max_output_tokens=999,
                     price_in_per_mtok=1.0, price_out_per_mtok=2.0)
    with pytest.raises(RuntimeError, match="settings differ"):
        asyncio.run(runner.run(task, spec, "proj", 1, False, 0.0001))


def test_wrong_returned_model_stops_the_run(sandbox, monkeypatch):
    task = runner.build_task("t2", "test")
    answers = _answers(task)
    monkeypatch.setattr(runner, "make_client", lambda spec, project: FakeClient(spec, project, answers))
    spec = ModelSpec(key="alpha", provider="maas", model_id="alpha", price_in_per_mtok=1.0,
                     price_out_per_mtok=2.0, returned_model_id="something-else")
    with pytest.raises(ExceptionGroup):
        asyncio.run(runner.run(task, spec, "proj", 1, False, 0.0001))


def test_budget_and_approval_gates(sandbox, monkeypatch):
    task = runner.build_task("t2", "test")
    spec = ModelSpec(key="alpha", provider="maas", model_id="alpha", price_in_per_mtok=1.0, price_out_per_mtok=2.0)
    with pytest.raises(RuntimeError, match="needs --approve"):
        asyncio.run(runner.run(task, spec, "proj", 1, False, estimate_per_item=0.05))
    with pytest.raises(RuntimeError, match="exceeds remaining budget"):
        asyncio.run(runner.run(task, spec, "proj", 1, True, estimate_per_item=1.0))
    with pytest.raises(RuntimeError, match="no cost estimate"):
        asyncio.run(runner.run(task, spec, "proj", 1, True, estimate_per_item=None))
