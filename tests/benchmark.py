"""Cold CLI latency includes process launch and JSON transfer, not plugin I/O."""
import json,pathlib,subprocess,time,statistics,platform,resource
root=pathlib.Path(__file__).resolve().parents[1]; b=root/"bin/ominus"
def spec(n):
    p=[]
    for i in range(n):
        p.append(dict(id=f"p{i:03d}",revision="1",provides=[f"s{i}@1"],dependencies=[f"s{i-1}@1"] if i else [],effects=["disk"] if not i else [],ceiling=["disk"]))
    return json.dumps(dict(version=1,id="bench",op="compose",target=dict(schema=1,grants=["disk"],plugins=p),previous=None))
out={"system":platform.platform(),"binary_bytes":b.stat().st_size,"cases":[]}
for n in [0,8,32,128]:
    data=spec(n); times=[]
    for i in range(25):
        t=time.perf_counter_ns()
        p=subprocess.run([b,"request"],input=data,text=True,capture_output=True,check=True)
        elapsed=(time.perf_counter_ns()-t)/1e6
        assert json.loads(p.stdout)["ok"]
        times.append(elapsed)
    times.sort()
    out["cases"].append(dict(plugins=n,kind="chain",trials=25,p50_ms=round(statistics.median(times),3),p95_ms=round(times[23],3),max_ms=round(max(times),3)))
out["child_max_rss_kib"]=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
print(json.dumps(out,indent=2))
