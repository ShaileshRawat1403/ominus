"""Independent example Python plugin with real process lifecycle."""
import json, sys
plugin, revision = sys.argv[1:3]
print(json.dumps({"ready":plugin,"revision":revision,"language":"python"}),flush=True)
for line in sys.stdin:
    req=json.loads(line)
    if req["op"]=="ping":
        print(json.dumps({"plugin":plugin,"revision":revision}),flush=True)
    elif req["op"]=="stop":
        print(json.dumps({"stopped":plugin}),flush=True)
        break
