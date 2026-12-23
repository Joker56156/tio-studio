"""Runs ComfyUI graphs from Python. Starts a private ComfyUI on its own port and stops only that one.

  python pc/comfy.py workflow.json out_folder key=value ...     {{key}} in the workflow becomes value
"""
import json, os, shutil, subprocess, sys, time
import urllib.error, urllib.request as U
import _path  # noqa: F401
import studio_config as cfg

C = cfg.load()
R = C["comfy"]
URL = f"http://127.0.0.1:{C['comfy_port']}"
IN, OUT = os.path.join(R, "ComfyUI", "input"), os.path.join(R, "ComfyUI", "output")


def node(kind, **inputs):
    return {"class_type": kind, "inputs": inputs}


class Comfy:
    def __enter__(self):
        self.log = open(os.path.join(cfg.folder("logs"), "comfy.log"), "w")
        self.p = subprocess.Popen([os.path.join(R, "python_embeded", "python.exe"), "-s", os.path.join(R, "ComfyUI", "main.py"),
                                   "--windows-standalone-build", "--port", str(C["comfy_port"]), "--disable-auto-launch"],
                                  cwd=R, stdout=self.log, stderr=self.log)
        for _ in range(150):
            if self.p.poll() is not None:
                raise SystemExit("ComfyUI stopped while starting. Read logs/comfy.log in the work folder.")
            try:
                U.urlopen(URL + "/system_stats", timeout=2)
                return self
            except OSError:
                time.sleep(2)
        self.p.kill()
        raise SystemExit("ComfyUI did not start in 5 minutes")

    def __exit__(self, *a):
        self.p.terminate()
        self.log.close()

    def info(self, kind):
        return json.load(U.urlopen(f"{URL}/object_info/{kind}"))[kind]

    def upload(self, path, name=None):
        name = name or "studio_" + os.path.basename(path)
        shutil.copy(path, os.path.join(IN, name))
        return name

    def run(self, graph, name="job", timeout=7200):
        """Queue a graph and wait. Returns the outputs, or None if it failed."""
        t = time.time()
        body = json.dumps({"prompt": graph}).encode()
        try:
            r = json.load(U.urlopen(U.Request(URL + "/prompt", body, {"Content-Type": "application/json"})))
        except urllib.error.HTTPError as e:
            print("REJECTED", name, e.read().decode()[:3000], flush=True)
            return None
        while time.time() - t < timeout:
            time.sleep(2)
            if self.p.poll() is not None:
                raise SystemExit("ComfyUI stopped during " + name)
            h = json.load(U.urlopen(f"{URL}/history/{r['prompt_id']}"))
            if h:
                h = h[r["prompt_id"]]
                state = h["status"]["status_str"]
                print(name, state, f"{time.time() - t:.0f} s", flush=True)
                if state != "success":
                    print(json.dumps(h["status"])[-3000:], flush=True)
                    return None
                return h["outputs"]
        print("TIMEOUT", name, flush=True)
        return None


def files(outputs):
    """Paths of every file a graph saved."""
    found = []
    for n in (outputs or {}).values():
        for items in n.values():
            for f in items if isinstance(items, list) else []:
                if isinstance(f, dict) and "filename" in f and f.get("type") != "temp":
                    found.append(os.path.join(OUT, f.get("subfolder", ""), f["filename"]))
    return found


def fill(text, values):
    """Put values into {{key}} slots. Quotes and backslashes in the value are escaped for JSON."""
    for k, v in values.items():
        text = text.replace("{{%s}}" % k, json.dumps(str(v))[1:-1])
    return text


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    wf, out = sys.argv[1:3]
    graph = json.loads(fill(open(wf, encoding="utf-8").read(), dict(a.split("=", 1) for a in sys.argv[3:])))
    os.makedirs(out, exist_ok=True)
    with Comfy() as c:
        done = c.run(graph, os.path.basename(wf))
    if done is None:
        sys.exit(1)
    for f in files(done):
        print("saved", shutil.copy(f, out))
