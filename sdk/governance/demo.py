"""Create private, disposable example configuration. Does not execute effects."""
import argparse,json,pathlib,sys,uuid
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[1]
def initialize(root,drop=False):
    root=pathlib.Path(root).resolve();root.mkdir(mode=0o700,parents=False,exist_ok=False)
    artifacts=root/"artifacts";artifacts.mkdir(mode=0o700);instance=uuid.uuid4().hex
    (artifacts/"instance-id").write_text(instance)
    pack=json.loads((ROOT/"examples/dataflow-workflow-pack.json").read_text())
    profile=pack["profile"];host=next(x for x in profile["plugins"] if x["id"]=="artifact-notebook")
    service="artifact@1";effect="artifact.write"
    actors={"agent":"approval","application":"allow","blocked":"deny"}
    profile=dict(schema=1,grants=[effect],plugins=[host]+[dict(id=a,revision="1",provides=[],dependencies=[service],effects=[],ceiling=[effect]) for a in actors])
    contracts=dict(schema=1,id=pack["contracts"]["id"],methods=[x for x in pack["contracts"]["methods"] if x["service"]==service])
    route=dict(binding=dict(provider=host["id"],revision=host["revision"],service=service,verb="publish",effect=effect,contract_id=contracts["id"]),argv=[sys.executable,str(ROOT/"sdk/host_bridge/artifact_host.py"),"--data",str(artifacts)],instance=instance)
    if drop:route["argv"].append("--test-drop-ticket-one")
    policy=dict(schema=1,revision="1",profile=profile,contracts=contracts,rules=[dict(principal=a,service=service,verb="publish",effect=effect,mode=m) for a,m in actors.items()],routes=[route])
    (root/"policy.json").write_text(json.dumps(policy,indent=2))
    return root
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("directory");a=p.parse_args();print(initialize(a.directory))
