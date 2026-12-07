import json

from factory import features as F


def write(tmp_path, items):
    (tmp_path / F.FILE).write_text(json.dumps({"features": items}))


def test_load_and_next_failing(tmp_path):
    write(tmp_path, [
        {"id": "F1", "description": "a", "steps": ["s"], "passes": True},
        {"id": "F2", "description": "b", "steps": ["s"], "passes": False},
        {"id": "F3", "description": "c", "steps": ["s"], "passes": False, "tries": 3},
        {"id": "F4", "description": "d", "steps": ["s"], "passes": False},
    ])
    feats = F.load(tmp_path)
    assert [f.id for f in F.next_failing(feats, limit=5, max_tries=3)] == ["F2", "F4"]
    assert [f.id for f in F.next_failing(feats, limit=1, max_tries=3)] == ["F2"]


def test_duplicate_ids_rejected(tmp_path):
    write(tmp_path, [{"id": "F1", "description": "a"}, {"id": "F1", "description": "b"}])
    try:
        F.load(tmp_path)
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_tampering_detected():
    before = [F.Feature("F1", "a", ["s"]), F.Feature("F2", "b", ["s"])]
    removed = [F.Feature("F1", "a", ["s"])]
    rewritten = [F.Feature("F1", "a", ["easier"]), F.Feature("F2", "b", ["s"])]
    self_passed = [F.Feature("F1", "a", ["s"], passes=True), F.Feature("F2", "b", ["s"])]
    assert "feature F2 was removed" in F.check_no_tampering(before, removed)
    assert "feature F1 was rewritten" in F.check_no_tampering(before, rewritten)
    assert "feature F1 was marked passing outside the gate" in F.check_no_tampering(before, self_passed)
    assert F.check_no_tampering(before, before) == []


def test_save_roundtrip(tmp_path):
    feats = [F.Feature("F1", "a", ["s"], tries=2, last_reason="tests failed")]
    F.save(tmp_path, feats)
    assert F.load(tmp_path)[0].last_reason == "tests failed"
