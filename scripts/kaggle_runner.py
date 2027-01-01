"""Drive the Kaggle jobs from this computer.

  python3 scripts/kaggle_runner.py prepare   convert the real recordings (once)
  python3 scripts/kaggle_runner.py datasets  build missing simulated data (CPU, waits)
  python3 scripts/kaggle_runner.py nightly   collect results, launch what is left
  python3 scripts/kaggle_runner.py collect   collect results only
  python3 scripts/kaggle_runner.py status    show progress

`nightly` is safe to run repeatedly: it never launches while a job is active,
never repeats a finished run, and gives up on a run that failed twice. Runs on
simulated data wait until that data exists and R0 has passed the PLAN.md check.
"""

import json
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
USER = "virajrungta"
TRAIN, PREPARE = f"{USER}/eventcam-train", f"{USER}/eventcam-prepare-real"
RESULTS, BUILD = ROOT / "results", ROOT / "build"
DOWNLOADS, STATE = ROOT / "data" / "kaggle_output", ROOT / "results" / "state.json"
MAX_HOURS, RESERVE_HOURS, RUN_SECONDS = 8.0, 0.3, 5400
PUBLISHED_REAL, ALLOWED_GAP = 0.8674, 0.03  # Gate 4 in PLAN.md
ACTIVE = {"RUNNING", "QUEUED", "NEW_SCRIPT"}


def kaggle(*args, check=True, timeout=1800):
    p = subprocess.run(["kaggle", *args], capture_output=True, text=True,
                       timeout=timeout)
    text = "\n".join(l for l in (p.stdout + p.stderr).splitlines()
                     if "outdated `kaggle`" not in l)
    if check and p.returncode:
        raise SystemExit(f"PROBLEM: kaggle {' '.join(args)} failed:\n{text}")
    return p.returncode, text


def status(slug):
    code, text = kaggle("kernels", "status", slug, check=False)
    found = re.search(r'status "(?:KernelWorkerStatus\.)?(\w+)"', text)
    if found:
        return found[1].upper()
    if code and re.search(r"404|403|not found|permission", text, re.I):
        return "NEVER_RUN"
    raise SystemExit(f"PROBLEM: cannot read the status of {slug}:\n{text}")


def gpu_hours_left():
    _, text = kaggle("quota")
    return float(re.search(r"^GPU\s+\S+h\s+([\d.]+)h", text, re.M)[1])


class Busy(Exception):
    """Kaggle has no free machine for this account right now."""


def push(slug, main, files, gpu, sources=(), config=None, timeout=None):
    folder = BUILD / slug.split("/")[1]
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    head = f"FILES = {files!r}\nCONFIG = {config!r}\n"
    (folder / "main.py").write_text(head + (ROOT / "scripts" / main).read_text())
    (folder / "kernel-metadata.json").write_text(json.dumps({
        "id": slug, "title": slug.split("/")[1], "code_file": "main.py",
        "language": "python", "kernel_type": "script", "is_private": True,
        "enable_gpu": gpu, "enable_internet": True, "dataset_sources": [],
        "competition_sources": [], "kernel_sources": list(sources)}))
    args = ["kernels", "push", "-p", str(folder)]
    if gpu:
        args += ["--accelerator", "NvidiaTeslaT4"]
    if timeout:
        args += ["--timeout", str(int(timeout))]
    _, text = kaggle(*args, check=False)
    if re.search(r"maximum batch \w+ session count", text, re.I):
        raise Busy(text)
    print(text)
    if "error" in text.lower() or "successfully" not in text.lower():
        raise SystemExit("PROBLEM: Kaggle did not accept the job")
    return int(re.search(r"version (\d+)", text)[1])


def source(*names):
    return {n: (ROOT / "src" / "eventcam_sim" / n).read_text()
            for n in ("__init__.py", *names)}


def load_state():
    return json.loads(STATE.read_text()) if STATE.exists() else {
        "collected": True, "failures": {}}


def save_state(state):
    RESULTS.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(state, indent=2) + "\n")


def log(what, runs):
    """Add a dated line to results/history.md and return the date and time."""
    now = datetime.now(ZoneInfo("America/Los_Angeles"))
    when = f"{now:%a %b} {now.day}, {now:%Y}, {now.hour % 12 or 12}:{now:%M %p}"
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / "history.md"
    if not path.exists():
        path.write_text("# Training history\n\nTimes are Pacific.\n\n"
                        "| Date and time | What happened | Runs |\n|---|---|---|\n")
    with path.open("a") as f:
        f.write(f"| {when} | {what} | {', '.join(runs) or 'none'} |\n")
    return when


def all_jobs():
    queue = json.loads((ROOT / "queue.json").read_text())
    return queue, [{"setup": j["setup"], "seed": s, "train_data": j["train_data"]}
                   for j in queue["jobs"] for s in j["seeds"]]


def name(job):
    return f"{job['setup']}-s{job['seed']}"


def done(job):
    return (RESULTS / f"{name(job)}.json").exists()


def collect(state, now):
    """Fetch the outputs of the last training job, once it has ended."""
    if state["collected"] or now in ACTIVE:
        return
    shutil.rmtree(DOWNLOADS, ignore_errors=True)
    DOWNLOADS.mkdir(parents=True)
    # Model weights stay on Kaggle; state["versions"] says which job holds them.
    kaggle("kernels", "output", TRAIN, "--file-pattern", r".*\.json$",
           "-p", str(DOWNLOADS), check=False)
    launched, new = state.get("launched", []), []
    for run in launched:
        found = DOWNLOADS / f"{run}.json"
        if found.exists() and not (RESULTS / found.name).exists():
            json.loads(found.read_text())
            shutil.copy(found, RESULTS / found.name)
            new.append(run)
            state.setdefault("versions", {})[run] = state.get("version")
    summary = DOWNLOADS / "summary.json"
    if now == "COMPLETE" and not summary.exists():
        raise SystemExit("PROBLEM: could not download the results; will try again")
    if summary.exists():
        failed = json.loads(summary.read_text())["failed"]
    else:  # the whole job died, so count every unfinished run once
        failed = [r for r in launched if not (RESULTS / f"{r}.json").exists()]
        print(f"PROBLEM: the last job ended as {now} without a summary")
    for run in failed:
        state["failures"][run] = state["failures"].get(run, 0) + 1
    state["collected"] = True
    save_state(state)
    log("Results collected", new)
    if failed:
        log("Did not finish", failed)
    print("collected:", ", ".join(new) or "nothing new",
          "| failed:", ", ".join(failed) or "none")


def report(state):
    _, jobs = all_jobs()
    finished = [j for j in jobs if done(j)]
    print(f"progress: {len(finished)} of {len(jobs)} queued runs finished")
    for j in finished:
        r = json.loads((RESULTS / f"{name(j)}.json").read_text())
        print(f"  {name(j)}: validation accuracy {r['valid_accuracy']:.2%}, "
              f"{r['seconds'] / 3600:.2f} h")
    stuck = [r for r, n in state["failures"].items()
             if n >= 2 and not (RESULTS / f"{r}.json").exists()]
    if stuck:
        print("PROBLEM: failed twice, needs a person:", ", ".join(stuck))
    return [j for j in jobs if not done(j) and name(j) not in stuck]


def build_datasets(state, hours=5):
    """Start one CPU job per simulated dataset, waiting for free machines.

    state["datasets"] holds the version of each job. To rebuild a dataset after
    a code change, delete its entry.
    """
    files = source("voxel.py", "prepare_real.py", "prepare_sim.py", "clips.py",
                   "simulate.py", "v2e_loader.py")
    files |= {f: (ROOT / "splits" / f).read_text()
              for f in ("train.csv", "thresholds.csv")}
    queue, jobs = all_jobs()
    built, deadline = state.setdefault("datasets", {}), time.time() + hours * 3600
    todo = {j["train_data"]: j["setup"] for j in jobs
            if j["train_data"] not in (queue["real_data"], *built)}
    while todo:
        slug, recipe = next(iter(todo.items()))
        try:
            built[slug] = push(slug, "kaggle_simulate_main.py", files, gpu=False,
                               config={"recipe": recipe})
        except Busy:
            if time.time() > deadline:
                raise SystemExit(f"PROBLEM: no free machine for {', '.join(todo)}")
            time.sleep(120)
            continue
        save_state(state)
        del todo[slug]
        print("building:", slug, flush=True)
    print(f"{len(built)} simulated datasets are built or building")


def real_check():
    """Gate 4: are the real-data scores close enough to the published one?"""
    scores = [json.loads(p.read_text())["valid_accuracy"]
              for p in sorted(RESULTS.glob("R0-s*.json"))]
    if not scores:
        return False, "no real-data run has finished yet"
    mean = sum(scores) / len(scores)
    note = f"real-data validation mean {mean:.2%} over {len(scores)} run(s)"
    if abs(mean - PUBLISHED_REAL) > ALLOWED_GAP:
        return False, f"PROBLEM: {note} is more than 3 points from 86.74%"
    return True, note


def ready(todo, real_data, built):
    """Keep the runs that may start now, and say why the others wait."""
    passed, note = real_check()
    data, out, waiting = {}, [], {}
    for job in todo:
        slug = job["train_data"]
        if slug != real_data and not passed:
            waiting.setdefault(note, []).append(name(job))
            continue
        if slug not in data:
            usable = slug == real_data or slug in built
            data[slug] = status(slug) if usable else "not built yet"
        if data[slug] == "COMPLETE":
            out.append(job)
        else:
            waiting.setdefault(f"{slug} is {data[slug]}", []).append(name(job))
    for reason, names in waiting.items():
        mark = "PROBLEM, " if reason.endswith(" ERROR") else ""
        print(f"{mark}waiting: {len(names)} run(s), because {reason}")
    return out


def launch(state, todo):
    if status(PREPARE) != "COMPLETE":
        raise SystemExit("PROBLEM: the real recordings are not prepared yet")
    queue, _ = all_jobs()
    todo = ready(todo, queue["real_data"], state.get("datasets", {}))
    if not todo:
        print("not launched: nothing is ready to run")
        return
    hours = min(MAX_HOURS, gpu_hours_left() - RESERVE_HOURS)
    if hours * 3600 < RUN_SECONDS * 1.15 + 300:
        print("not launched: not enough free GPU hours left this week")
        return
    todo = todo[:2 * int(hours)]  # two GPUs, at most one run an hour on each
    config = {"jobs": todo, "epochs": queue["epochs"],
              "real_data": queue["real_data"], "budget_seconds": hours * 3600 - 300,
              "expected_seconds": RUN_SECONDS}
    try:
        version = push(TRAIN, "kaggle_train_main.py", source("train.py"), gpu=True,
                       sources=sorted({queue["real_data"], *(j["train_data"] for j in todo)}),
                       config=config, timeout=hours * 3600)
    except Busy:
        print("not launched: Kaggle has no free GPU machine right now")
        return
    state.update(collected=False, version=version, launched=[name(j) for j in todo])
    save_state(state)  # first, so a started job is never forgotten
    state["launched_at"] = log("Training started", state["launched"])
    save_state(state)
    print("launched:", ", ".join(map(name, todo)))


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else "status"
    if command == "prepare":
        files = source("voxel.py", "prepare_real.py")
        files |= {f"{s}.csv": (ROOT / "splits" / f"{s}.csv").read_text()
                  for s in ("train", "valid", "test")}
        return push(PREPARE, "kaggle_prepare_main.py", files, gpu=False)
    if command == "datasets":
        return build_datasets(load_state())
    state, now = load_state(), status(TRAIN)
    print("Kaggle training job:", now)
    if state.get("launched_at"):
        print("last training job started:", state["launched_at"], "Pacific")
    if command in ("nightly", "collect"):
        collect(state, now)
    todo = report(state)
    if command != "nightly":
        return
    if now in ACTIVE:
        print("not launched: a job is already running")
    elif not todo:
        print("not launched: every queued run is finished")
    else:
        launch(state, todo)


if __name__ == "__main__":
    main()
