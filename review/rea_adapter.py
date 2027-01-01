"""Owner-selected REA static JavaScript adapter, no model or project execution.

Only exact changed target Git blobs are materialized into a disposable source
scope; returned node path AND SHA-256 must agree before relationships can
enter the review graph. Observations are static inferences, never verdicts
about runtime behavior or vulnerabilities.
"""
import hashlib,json,pathlib,subprocess,tempfile
def sha(b):return hashlib.sha256(b).hexdigest()
def analyze(executable,blobs):
    exe=pathlib.Path(executable).resolve(strict=True)
    if not exe.is_file() or len(blobs)>48 or sum(map(len,blobs.values()))>2*1024*1024:raise ValueError("REA review scope exceeds bounds")
    manifest=[dict(path=p,sha256=sha(b)) for p,b in sorted(blobs.items())]
    hashes={x["path"]:x["sha256"] for x in manifest}
    with tempfile.TemporaryDirectory(prefix="ominus-review-rea-") as tmp:
        root=pathlib.Path(tmp)
        for p,b in blobs.items():
            rel=pathlib.PurePosixPath(p)
            if rel.is_absolute() or ".." in rel.parts:raise ValueError("invalid source path")
            path=root.joinpath(*rel.parts);path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b)
        r=subprocess.run([str(exe),"analyze-javascript-application",str(root),"--semantic-analysis","structure-only","--detail","complete","--analysis-timeout-ms","15000","--max-heap-mb","256","--no-retain","--json"],capture_output=True,timeout=90)
        if r.returncode or len(r.stdout)>8*1024*1024:raise ValueError("REA static inspection failed or exceeded bound")
        result=json.loads(r.stdout)
    n=result.get("normalized_result",{});g=n.get("graph",{});nodes={};parsed=set();unknown=set(hashes)
    for node in g.get("nodes",[]):
        if node.get("kind")!="javascript-asset":continue
        h=node.get("identity",{}).get("sha256");matches=[]
        for obs in node.get("observations",[]):
            prop=obs.get("properties",{});p=prop.get("path")
            if p not in hashes or h!=hashes[p] or prop.get("file_occurrence",{}).get("sha256")!=h:continue
            matches.append(p)
            cov=prop.get("analysis_coverage",{}).get("syntax",{})
            if prop.get("parse_status")=="complete" and cov.get("status")=="complete" and cov.get("error_count")==0:
                parsed.add(p);unknown.discard(p)
        if len(set(matches))==1:nodes[node["node_id"]]=matches[0]
    relations=[]
    for e in g.get("edges",[]):
        if e.get("relation")!="imports" or e.get("properties",{}).get("resolution_status")!="resolved":continue
        source=nodes.get(e.get("source_node_id"));target=nodes.get(e.get("target_node_id"))
        if not source or not target or source==target:continue
        ev=e.get("evidence",{});art=ev.get("artifact",{});loc=ev.get("location",{}).get("value",{})
        if art.get("sha256")!=hashes[source] or loc.get("source")!=source or loc.get("kind")!="source-range":continue
        line=loc.get("start",{}).get("line")
        if type(line) is not int or line<1:continue
        relations.append(dict(source=source,target=target,line=line,module=e["properties"].get("specifier",""),authority="REA static relationship inference",edge_id=e.get("edge_id")))
    return dict(adapter="REA static JavaScript",executable_sha256=sha(exe.read_bytes()),scope=manifest,artifact_sha256=n.get("root_artifact_sha256"),graph_id=g.get("graph_id"),
        statistics=n.get("statistics",{}),parsed=sorted(parsed),unknown=sorted(unknown),relations=sorted(relations,key=lambda x:(x["source"],x["target"],x["line"])),
        limitation="Only changed target JavaScript blobs; static relationships do not establish execution or vulnerability.")
