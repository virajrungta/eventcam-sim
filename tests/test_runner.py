"""The nightly logic, with Kaggle replaced by a fake."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import kaggle_runner as K  # noqa: E402


class Fake:
    def __init__(self):
        self.train, self.quota, self.pushed, self.outputs = "NEVER_RUN", 30.0, [], {}

    def status(self, slug):
        return "COMPLETE" if slug in (K.PREPARE, "a/b") else self.train

    def push(self, slug, main, files, **kw):
        self.pushed.append([K.name(j) for j in kw["config"]["jobs"]])
        self.train = "RUNNING"
        return len(self.pushed)

    def kaggle(self, *args, **kw):
        assert args[:2] == ("kernels", "output")
        for name, text in self.outputs.items():
            (Path(args[-1]) / name).write_text(text)
        return 0, ""


@pytest.fixture
def fake(tmp_path, monkeypatch):
    f = Fake()
    (tmp_path / "queue.json").write_text(json.dumps({"epochs": 1, "real_data": "a/b",
        "jobs": [{"setup": "R0", "train_data": "a/b", "seeds": [0, 1, 2]}]}))
    for k, v in {"ROOT": tmp_path, "RESULTS": tmp_path / "results",
                 "STATE": tmp_path / "results/state.json",
                 "DOWNLOADS": tmp_path / "dl", "status": f.status, "push": f.push,
                 "kaggle": f.kaggle, "source": lambda *n: {},
                 "gpu_hours_left": lambda: f.quota}.items():
        monkeypatch.setattr(K, k, v)
    monkeypatch.setattr(sys, "argv", ["x", "nightly"])
    return f


def finish(f, good, failed=(), summary=True):
    f.train = "COMPLETE"
    f.outputs = {f"{r}.json": json.dumps({"valid_accuracy": .8, "seconds": 9}) for r in good}
    if summary:
        f.outputs["summary.json"] = json.dumps({"failed": list(failed)})


def test_resumes_and_stops_when_finished(fake):
    K.main()
    K.main()  # still running: must not launch again
    assert fake.pushed == [["R0-s0", "R0-s1", "R0-s2"]]
    finish(fake, ["R0-s0"])
    K.main()
    assert fake.pushed[1] == ["R0-s1", "R0-s2"]
    finish(fake, ["R0-s1", "R0-s2"])
    K.main()
    assert len(fake.pushed) == 2


def test_gives_up_after_two_failures(fake, capsys):
    K.main()
    for _ in range(2):
        finish(fake, ["R0-s0", "R0-s2"], ["R0-s1"])
        K.main()
    assert fake.pushed == [["R0-s0", "R0-s1", "R0-s2"], ["R0-s1"]]
    assert "failed twice" in capsys.readouterr().out


def test_dead_job_and_low_quota(fake):
    K.main()
    finish(fake, [], summary=False)
    fake.train, fake.quota = "ERROR", 1.0
    K.main()
    assert len(fake.pushed) == 1  # too few hours left
    fake.quota = 30
    K.main()
    assert len(fake.pushed) == 2  # retried once hours are back


def test_failed_download_is_not_a_failed_run(fake):
    K.main()
    finish(fake, [], summary=False)
    with pytest.raises(SystemExit):
        K.main()
    finish(fake, ["R0-s0", "R0-s1", "R0-s2"])
    K.main()
    assert K.load_state()["failures"] == {} and len(fake.pushed) == 1


def add_sim(tmp):
    q = json.loads((tmp / "queue.json").read_text())
    q["jobs"].append({"setup": "C0", "train_data": "a/sim", "seeds": [0]})
    (tmp / "queue.json").write_text(json.dumps(q))


@pytest.mark.parametrize("score,sim_status,launches", [
    (0.86, "COMPLETE", True), (0.86, "RUNNING", False), (0.70, "COMPLETE", False)])
def test_simulated_runs_wait_for_data_and_check(fake, tmp_path, monkeypatch, capsys,
                                                score, sim_status, launches):
    add_sim(tmp_path)
    K.save_state({**K.load_state(), "datasets": {"a/sim": 2}})
    old = fake.status
    monkeypatch.setattr(K, "status", lambda s: sim_status if s == "a/sim" else old(s))
    K.main()
    assert fake.pushed == [["R0-s0", "R0-s1", "R0-s2"]]
    finish(fake, ["R0-s0", "R0-s1", "R0-s2"])
    for r in list(fake.outputs):
        if r != "summary.json":
            fake.outputs[r] = json.dumps({"valid_accuracy": score, "seconds": 9})
    K.main()
    assert (fake.pushed[1:] == [["C0-s0"]]) == launches
    assert ("PROBLEM" in capsys.readouterr().out) == (score < 0.8)


def test_datasets_are_built_once_and_old_ones_ignored(fake, tmp_path, monkeypatch, capsys):
    add_sim(tmp_path)
    (tmp_path / "splits").mkdir()
    for f in ("train.csv", "thresholds.csv"):
        (tmp_path / "splits" / f).write_text("")
    # Complete on Kaggle, but not recorded as built by the current code.
    assert K.ready([{"setup": "C0", "seed": 0, "train_data": "a/sim"}], "a/sim2", {}) == []
    tries = []

    def push(slug, main, files, **kw):
        tries.append((slug, kw["config"]))
        if len(tries) == 1:
            raise K.Busy
        return 2
    monkeypatch.setattr(K, "push", push)
    monkeypatch.setattr(K.time, "sleep", lambda s: None)
    monkeypatch.setattr(sys, "argv", ["x", "datasets"])
    K.main()
    K.main()
    assert tries == [("a/sim", {"recipe": "C0"})] * 2
    assert K.load_state()["datasets"] == {"a/sim": 2}


def test_old_dataset_is_not_used(fake, tmp_path, capsys):
    add_sim(tmp_path)
    K.main()
    finish(fake, ["R0-s0", "R0-s1", "R0-s2"])
    for r in list(fake.outputs):
        if r != "summary.json":
            fake.outputs[r] = json.dumps({"valid_accuracy": .86, "seconds": 9})
    K.main()
    assert len(fake.pushed) == 1 and "not built yet" in capsys.readouterr().out


def test_history_has_dates(fake, tmp_path):
    K.main()
    finish(fake, ["R0-s0"], ["R0-s1"])
    K.main()
    rows = (tmp_path / "results/history.md").read_text().splitlines()[6:]
    assert [r.split(" | ")[1] for r in rows] == [
        "Training started", "Results collected", "Did not finish", "Training started"]
    when = K.load_state()["launched_at"]
    assert rows[-1].startswith(f"| {when} |")
    assert K.re.fullmatch(r"\w{3} \w{3} \d+, \d{4}, \d+:\d\d [AP]M", when)
