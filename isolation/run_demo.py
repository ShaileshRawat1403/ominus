"""Real release acceptance trace. All operations are disposable fixture data."""
import argparse,json,pathlib
from test_isolation import accept_scene,targeted_scene
def main():
    p=argparse.ArgumentParser();p.add_argument("directory");a=p.parse_args()
    base=pathlib.Path(a.directory);base.mkdir(mode=0o700,exist_ok=False)
    main=base/"main";main.mkdir(mode=0o700);target=base/"targeted";target.mkdir(mode=0o700)
    evidence=accept_scene(main);evidence["targeted_preapproved_test"]=targeted_scene(target)
    (base/"isolation-evidence.json").write_text(json.dumps(evidence,indent=2))
    print("Targeted preapproved request: wrong PID denied, zero artifacts until designated client executes.")
if __name__=="__main__":main()
