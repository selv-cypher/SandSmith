import os, sys, subprocess, json, time, pathlib
import typer
from pathlib import Path

app = typer.Typer(help="SandSmith CLI")
HOME = Path.home() / ".sandsmith"
HOME.mkdir(exist_ok=True)
PID = HOME / "backend.pid"
CONFIG = HOME / "config.json"

def _cfg():
    if CONFIG.exists():
        return json.loads(CONFIG.read_text())
    return {"api_url": "http://localhost:8000", "api_key": os.getenv("SANDSMITH_API_KEY")}

@app.command()
def start(port: int = 8000):
    """Start backend daemon."""
    if not CONFIG.exists():
        CONFIG.write_text(json.dumps({"api_url": f"http://localhost:{port}", "api_key": os.getenv("SANDSMITH_API_KEY"), "pricing": {}}, indent=2))
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend:app", "--port", str(port)],
                            cwd=str(Path(__file__).parent), stdout=open(HOME/"backend.log","w"), stderr=subprocess.STDOUT)
    PID.write_text(str(proc.pid))
    time.sleep(2)
    typer.echo(f"Started backend pid {proc.pid} on port {port}")

@app.command()
def stop():
    """Stop backend daemon."""
    if not PID.exists():
        typer.echo("Not running"); return
    pid = int(PID.read_text())
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], check=False)
        else:
            os.kill(pid, 15)
    except Exception as e:
        typer.echo(f"error: {e}")
    PID.unlink(missing_ok=True)
    typer.echo("Stopped")

@app.command()
def status():
    """Show status."""
    typer.echo("running" if PID.exists() else "stopped")
    cfg = _cfg()
    try:
        import requests
        r = requests.get(cfg["api_url"] + "/traces", timeout=2, headers={"x-api-key": cfg.get("api_key","")} if cfg.get("api_key") else {})
        typer.echo(f"traces: {len(r.json())}")
    except Exception as e:
        typer.echo(f"backend unreachable: {e}")

@app.command()
def run(script: str, port: int = 8000):
    """Run a python script with auto-tracing enabled."""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).parent) + os.pathsep + env.get("PYTHONPATH","")
    env["PYTHONSTARTUP"] = str(Path(__file__).parent / "bootstrap.py")
    env["SANDSMITH_API_URL"] = f"http://localhost:{port}"
    # ensure backend up
    if not PID.exists():
        start(port)
    subprocess.run([sys.executable, script], env=env)

@app.command()
def dashboard():
    """Open dashboard in browser."""
    import webbrowser
    p = Path(__file__).parent / "frontend" / "index.html"
    webbrowser.open(p.as_uri())

@app.command()
def clear():
    import requests
    cfg = _cfg()
    r = requests.delete(cfg["api_url"] + "/traces", headers={"x-api-key": cfg.get("api_key","")} if cfg.get("api_key") else {})
    typer.echo(r.json())

@app.command()
def watch(path: str = ".", interval: float = 2.0):
    """Watch .py files and re-run with tracing on change (polling)."""
    import hashlib, time
    root = Path(path)
    def snapshot():
        out = {}
        for f in root.rglob("*.py"):
            out[str(f)] = f.stat().st_mtime
        return out
    prev = snapshot()
    typer.echo(f"Watching {root} for changes...")
    while True:
        time.sleep(interval)
        cur = snapshot()
        changed = [f for f in cur if f not in prev or cur[f] != prev.get(f)]
        if changed:
            typer.echo(f"Changed: {changed}")
            for f in changed:
                run(f)
        prev = cur

if __name__ == "__main__":
    app()

