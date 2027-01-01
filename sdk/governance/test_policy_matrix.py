"""Independent finite admission decision oracle, native CLI only (no effects)."""
import copy,itertools,json,pathlib,tempfile
from demo import initialize
from gateway import Gateway
def main():
    with tempfile.TemporaryDirectory() as tmp:
        root=initialize(pathlib.Path(tmp)/"private");g=Gateway(root)
        op=g.propose("agent","matrix","artifact@1","publish",{"value":"bounded test"})["id"]
        with g._locked() as db:
            row=g._row(db,op);gate,_=g._decision(row,g._policy(),False)
        rule=next(r for r in gate["rules"] if r["principal"]=="agent")
        sample=dict(principal=gate["principal"],request_digest=gate["request_digest"],policy_digest=gate["policy_digest"],expires=gate["now"]+1)
        count=0
        for mode,proof,valid in itertools.product(("absent","allow","deny","approval","duplicate","invalid"),("none","valid","wrong_principal","wrong_request","wrong_policy","expired"),(True,False)):
            case=copy.deepcopy(gate)
            if mode=="absent":case["rules"]=[]
            elif mode=="duplicate":case["rules"]=[dict(rule,mode="allow"),dict(rule,mode="deny")]
            else:case["rules"]=[dict(rule,mode=mode)]
            if not valid:case["workflow"]["tasks"][0]["payload"]='{"value":1}'
            if proof!="none":
                case["approval"]=copy.deepcopy(sample)
                if proof=="wrong_principal":case["approval"]["principal"]="application"
                elif proof=="wrong_request":case["approval"]["request_digest"]="0"*64
                elif proof=="wrong_policy":case["approval"]["policy_digest"]="0"*64
                elif proof=="expired":case["approval"]["expires"]=case["now"]
            expected="denied" if not valid or mode in ("absent","deny","duplicate","invalid") else ("admitted" if mode=="allow" or proof=="valid" else "approval_required")
            actual=g.runtime._call(["gate"],case)
            assert actual["status"]==expected,(mode,proof,valid,actual)
            assert (actual["request"] is not None)==(expected=="admitted")
            count+=1
        print(f"Native decision matrix PASS: {count} independent oracle cases (rule, approval binding, malformed input).")
if __name__=="__main__":main()
