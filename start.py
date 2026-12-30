import os,subprocess,venv
from pathlib import Path
root=Path(__file__).resolve().parent;os.chdir(root)
env=root/".venv";py=env/("Scripts/python.exe" if os.name=="nt" else "bin/python")
if not py.exists():venv.EnvBuilder(with_pip=True).create(env)
subprocess.check_call([str(py),"-m","pip","install","-r","requirements.txt"])
print("EvalForge: http://127.0.0.1:8003 (Ctrl+C to stop)",flush=True)
subprocess.call([str(py),"-m","uvicorn","app:app","--host","127.0.0.1","--port","8003"])
