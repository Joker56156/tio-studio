"""Job runner for the PC. Drop a .bat into jobs/inbox and it runs, one at a time, in name order, with no window.

  python pc/runner.py              lane 1, for graphics-card jobs
  python pc/runner.py --lane 2     lane 2, for quick jobs that don't use the card

Log: jobs/logs/<job>.log, which ends with a line starting EXIT. Finished jobs move to jobs/done.
Heartbeat: jobs/heartbeat<lane>.txt every 5 seconds. Stop after the current job: create jobs/STOP<lane>.
"""
import argparse, datetime, glob, os, shutil, subprocess, time
import _path  # noqa: F401
import studio_config as cfg

ap = argparse.ArgumentParser()
ap.add_argument("--lane", type=int, default=1, choices=[1, 2])
lane = ap.parse_args().lane
J = cfg.folder("jobs")
tag = "" if lane == 1 else "2"
INBOX, RUNNING, DONE, LOGS = (cfg.folder("jobs", d) for d in ("inbox" + tag, "running" + tag, "done", "logs"))
BEAT, STOP = os.path.join(J, f"heartbeat{tag}.txt"), os.path.join(J, "STOP" + tag)
now = lambda: datetime.datetime.now().isoformat(timespec="seconds")

if os.path.exists(BEAT) and time.time() - os.path.getmtime(BEAT) < 30:
    raise SystemExit("a runner for this lane is already going")


def beat():
    with open(BEAT, "w") as f:
        f.write(f"{now()} pid {os.getpid()}")


while True:
    beat()
    if os.path.exists(STOP):
        os.remove(STOP)
        break
    jobs = sorted(glob.glob(os.path.join(INBOX, "*.bat")))
    if not jobs:
        time.sleep(5)
        continue
    name = os.path.basename(jobs[0])
    run = os.path.join(RUNNING, name)
    shutil.move(jobs[0], run)
    t = time.time()
    with open(os.path.join(LOGS, name + ".log"), "w", encoding="utf-8", errors="replace") as log:
        log.write(f"START {now()}\n")
        log.flush()
        try:
            p = subprocess.Popen(["cmd", "/c", run], cwd=RUNNING, stdout=log, stderr=subprocess.STDOUT,
                                 stdin=subprocess.DEVNULL, creationflags=0x08000000)
            while p.poll() is None:
                beat()
                time.sleep(5)
            rc = p.returncode
        except Exception as e:
            log.write(f"RUNNER ERROR {e}\n")
            rc = -1
        log.write(f"\nEXIT {rc} {time.time() - t:.0f}s {now()}\n")
    out = os.path.join(DONE, name)
    if os.path.exists(out):
        out = os.path.join(DONE, time.strftime("%y%m%d_%H%M%S_") + name)
    shutil.move(run, out)
