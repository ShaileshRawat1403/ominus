"""Minimal independent Python client: python3 examples/client.py examples/local.json"""
import json,pathlib,subprocess,sys
binary=pathlib.Path(__file__).resolve().parents[1]/"bin/ominus"
target=json.loads(pathlib.Path(sys.argv[1]).read_text())
p=subprocess.run([binary,"request"],input=json.dumps(dict(version=1,id="python-example",op="compose",target=target,previous=None)),capture_output=True,text=True,check=True)
reply=json.loads(p.stdout)
print(json.dumps(reply,indent=2))
sys.exit(0 if reply["ok"] else 1)
