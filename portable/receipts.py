"""Optional cross-product evidence handoff; there is no execution/merge API.

Consumer-owned challenge and pinned Ed25519 key. The issuer rechecks an
owner-local source (native replay or live review preflight) before signing.
A consumed observation is not an authorization or a proof of external effects.
"""
from __future__ import annotations
import argparse,base64,contextlib,hashlib,json,os,pathlib,re,secrets,sqlite3,stat,subprocess,sys,tempfile,time
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"workdetails"),str(ROOT/"review"),str(ROOT/"sdk/governance")]
# Keep the verifier literally single-file: issuer-only source modules
# are imported lazily. Consumer needs only Python stdlib and OpenSSL.
def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)
def digest(value):return hashlib.sha256(canonical(value).encode("ascii")).hexdigest()
def strict_json(data):
    def pairs(items):
        d={}
        for k,v in items:
            if k in d:raise ValueError("duplicate JSON key")
            d[k]=v
        return d
    def nonfinite(_):raise ValueError("non-finite JSON")
    return json.loads(data,object_pairs_hook=pairs,parse_constant=nonfinite)

MAX=64*1024
MAX_TTL=900
HEX=re.compile(r"[0-9a-f]{64}")
ID=re.compile(r"[0-9a-f]{32}")
OID=re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
NAME=re.compile(r"[A-Za-z0-9_.:/@-]{1,128}")
SPKI_PREFIX=bytes.fromhex("302a300506032b6570032100") # RFC 8410 Ed25519 SPKI
DOMAIN=b"OMINUS\x00portable-observation\x00v1\x00"
OPENSSL=pathlib.Path("/usr/bin/openssl") # explicit operator-trusted executable; Linux reference profile

class Refused(ValueError):pass
def now():return int(time.time())
def matching(pattern,value):return isinstance(value,str) and pattern.fullmatch(value) is not None
def obj(value,keys):
    if not isinstance(value,dict) or set(value)!=set(keys.split()):raise Refused("unexpected object fields")
def number(x,minimum=0,maximum=2**53-1):
    if type(x) is not int or not minimum<=x<=maximum:raise Refused("invalid bounded integer")
    return x
def read(path,limit=MAX):
    with open(path,"rb") as f:b=f.read(limit+1)
    if len(b)>limit:raise Refused("input bound exceeded")
    return strict_json(b)
def write_new(path,data,mode=0o600):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,mode)
    with os.fdopen(fd,"wb") as f:f.write(data);f.flush();os.fsync(f.fileno())
def outside_git(path):
    p=pathlib.Path(path).resolve()
    for parent in (p,*p.parents):
        marker=parent/".git"
        # An empty sandbox placeholder is not a checkout; a .git worktree
        # pointer or actual HEAD is. Reject before any private file creation.
        if marker.is_file() or (marker/"HEAD").is_file():
            raise Refused("keep keys and consumer state outside Git repositories")
    return p
def private_dir(path):
    p=pathlib.Path(path).absolute();s=p.lstat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077:raise Refused("private owner directory required (0700)")
    # A signing/consumer store inside a Git checkout could be published by
    # accident. Do not create or read key stores there.
    outside_git(p);return p
def create_private(path):
    p=pathlib.Path(path).absolute()
    outside_git(p);p.mkdir(mode=0o700);return private_dir(p)
def private_file(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        s=os.fstat(fd)
        if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077 or s.st_nlink!=1:raise Refused("private owner file required (0600)")
        with os.fdopen(os.dup(fd),"rb") as f:b=f.read(MAX+1)
        if len(b)>MAX:raise Refused("private file exceeds bound")
        return b
    finally:os.close(fd)
def ssl(args,allow_failure=False):
    if not OPENSSL.is_file():raise Refused("trusted OpenSSL executable missing")
    r=subprocess.run([str(OPENSSL),*args],stdin=subprocess.DEVNULL,capture_output=True,timeout=10,
                     env={"PATH":"/usr/bin:/bin","LC_ALL":"C","OPENSSL_CONF":"/dev/null"})
    if r.returncode and not allow_failure:raise Refused("OpenSSL operation failed")
    return r
def ed_public(raw):
    if len(raw)!=44 or not raw.startswith(SPKI_PREFIX):raise Refused("Ed25519 DER SubjectPublicKeyInfo required")
    return raw
def key_id(raw):return hashlib.sha256(ed_public(raw)).hexdigest()
def keygen(directory):
    root=create_private(directory)
    key=ssl(["genpkey","-algorithm","ED25519"]).stdout
    write_new(root/"private.pem",key)
    der=ed_public(ssl(["pkey","-in",str(root/"private.pem"),"-pubout","-outform","DER"]).stdout)
    write_new(root/"public.der",der,0o644)
    return key_id(der)
def signer_key(directory):
    root=private_dir(directory);secret=private_file(root/"private.pem")
    with tempfile.TemporaryDirectory(prefix="ominus-key-") as d:
        p=pathlib.Path(d)/"key.pem";write_new(p,secret)
        der=ed_public(ssl(["pkey","-in",str(p),"-pubout","-outform","DER"]).stdout)
    return secret,der
def sign_bytes(secret,payload):
    b=DOMAIN+canonical(payload).encode("ascii")
    with tempfile.TemporaryDirectory(prefix="ominus-sign-") as d:
        p=pathlib.Path(d);write_new(p/"key",secret);write_new(p/"msg",b)
        sig=ssl(["pkeyutl","-sign","-rawin","-inkey",str(p/"key"),"-in",str(p/"msg")]).stdout
    if len(sig)!=64:raise Refused("invalid Ed25519 signature length")
    return base64.b64encode(sig).decode("ascii")
def verify_bytes(der,payload,signature):
    try:sig=base64.b64decode(signature,validate=True)
    except (ValueError,TypeError):raise Refused("invalid signature encoding")
    if len(sig)!=64 or base64.b64encode(sig).decode()!=signature:raise Refused("invalid Ed25519 signature encoding")
    with tempfile.TemporaryDirectory(prefix="ominus-verify-") as d:
        p=pathlib.Path(d);write_new(p/"key",ed_public(der));write_new(p/"msg",DOMAIN+canonical(payload).encode("ascii"));write_new(p/"sig",sig)
        r=ssl(["pkeyutl","-verify","-rawin","-pubin","-keyform","DER","-inkey",str(p/"key"),"-in",str(p/"msg"),"-sigfile",str(p/"sig")],allow_failure=True)
    if r.returncode:raise Refused("signature verification failed")
def validate_binding(b):
    if not isinstance(b,dict):raise Refused("binding object required")
    if b.get("kind")=="session":
        obj(b,"kind session_id checkpoint_head gateway_head git_head review_snapshot review_report engine_sha256 operation_id principal state")
        digests=("checkpoint_head","gateway_head","review_snapshot","review_report","engine_sha256")
        if not matching(ID,b["session_id"]) or not matching(ID,b["operation_id"]):raise Refused("session and operation IDs required")
        if b["state"] not in ("committed","denied","approval_required","owner_approved","admitted","needs_reconciliation","uncertain","failed","ready","blocked_input"):raise Refused("unrecognized observed state")
    elif b.get("kind")=="review":
        obj(b,"kind snapshot_id report_digest reviewed_snapshot reviewed_report git_head request_digest policy_digest engine_sha256 principal state")
        digests=("snapshot_id","report_digest","reviewed_snapshot","reviewed_report","request_digest","policy_digest","engine_sha256")
        if b["state"] not in ("approved_at_observation","approval_required","checks_blocked","coverage_incomplete","stale_review","denied"):raise Refused("unrecognized review observation")
    else:raise Refused("unsupported observation kind")
    if not matching(OID,b["git_head"]) or not matching(NAME,b["principal"]) or any(not matching(HEX,b[k]) for k in digests):raise Refused("exact scope digests required")
    return b
def session_binding(r,opid):
    op=next((o for o in r["operations"] if o["id"]==opid),None)
    if op is None:raise Refused("operation not observed in this session interval")
    cp=r["checkpoints"][-1]
    return validate_binding(dict(kind="session",session_id=r["session_id"],checkpoint_head=r["checkpoint_head"],gateway_head=r["gateway_head"],git_head=r["head"],review_snapshot=cp["review"]["snapshot_id"],review_report=cp["review"]["report_digest"],engine_sha256=r["engine_sha256"],operation_id=opid,principal=op["principal"],state=op["state"]))
def review_binding(r):
    return validate_binding(dict(kind="review",snapshot_id=r["current_snapshot"],report_digest=r["current_report"],reviewed_snapshot=r["reviewed_snapshot"],reviewed_report=r["reviewed_report"],git_head=r["current_head"],request_digest=r["request_digest"],policy_digest=r["policy_digest"],engine_sha256=r["engine_sha256"],principal=r["principal"],state=r["state"]))
def validate_challenge(c):
    obj(c,"format nonce issuer audience key_id binding issued_at expires_at max_observation_age")
    if c["format"]!="ominus.evidence-challenge.v1" or not matching(HEX,c["nonce"]) or not matching(HEX,c["key_id"]) or not matching(NAME,c["issuer"]) or not matching(NAME,c["audience"]):raise Refused("invalid challenge scope")
    a=number(c["issued_at"]);b=number(c["expires_at"]);number(b-a,1,MAX_TTL);number(c["max_observation_age"],1,MAX_TTL)
    validate_binding(c["binding"]);return c
def validate_time(c,observed,issued,expires,clock):
    for v in (observed,issued,expires,clock):number(v)
    if not c["issued_at"]<=issued<=clock<expires<=c["expires_at"]:raise Refused("challenge or observation expired/not yet valid")
    if not observed<=issued or clock-observed>c["max_observation_age"]:raise Refused("source observation stale or future-dated")
def issue(directory,c,source,*,issuer,audience,report=None,binary=ROOT/"bin/ominus"):
    """Explicit trusted owner call. Never accepts caller-supplied receipt data."""
    validate_challenge(c)
    if issuer!=c["issuer"] or audience!=c["audience"]:raise Refused("issuer/audience not approved by owner")
    secret,der=signer_key(directory)
    if c["key_id"]!=key_id(der):raise Refused("consumer expects a different key")
    if not c["issued_at"]<=now()<c["expires_at"]:raise Refused("challenge expired/not yet valid")
    expected=c["binding"];limit=c["expires_at"]
    if expected["kind"]=="session":
        # Checkpoint observation is historical. Do not replace observation
        # time with signing time. Replaying retained evidence is not a live HEAD check.
        from session import Session,project
        s=Session(source,binary).export();r=project(s,binary,expected["checkpoint_head"])
        binding=session_binding(r,expected["operation_id"])
        # 0.14's projection omits completed_at; read exact retained checkpoint.
        observed=s["checkpoints"][-1]["completed_at"]
        source_digest=s["digest"]
    else:
        if report is None:raise Refused("review report is required")
        from governance import Store,read_json
        r,_=Store(source,binary).assess(read_json(report))
        binding=review_binding(r);observed=r["observed_at"];source_digest=r["receipt_digest"]
        if r["state"]=="approved_at_observation":
            if not r["approval"]:raise Refused("approved observation is missing approval")
            limit=min(limit,r["approval"]["expires"])
    if binding!=expected:raise Refused("actual source does not match consumer expectation")
    issued=now();expires=min(limit,observed+c["max_observation_age"]+1)
    validate_time(c,observed,issued,expires,issued)
    payload=dict(format="ominus.signed-observation.v1",authority="observation_only",algorithm="Ed25519",challenge_digest=digest(c),nonce=c["nonce"],issuer=issuer,audience=audience,key_id=key_id(der),binding=binding,source_digest=source_digest,observed_at=observed,issued_at=issued,expires_at=expires)
    return dict(payload=payload,signature=sign_bytes(secret,payload))
class Consumer:
    def __init__(self,directory):
        self.root=private_dir(directory);self.db=self.root/"consumer.sqlite"
        self._check_db()
    def _check_db(self):
        s=self.db.lstat()
        if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077 or s.st_nlink!=1:raise Refused("private consumer database required")
    @classmethod
    def initialize(cls,directory,public,issuer,audience):
        if not matching(NAME,issuer) or not matching(NAME,audience):raise Refused("invalid configured issuer/audience")
        with open(public,"rb") as f:der=ed_public(f.read(45))
        root=create_private(directory);db=root/"consumer.sqlite";write_new(db,b"")
        with sqlite3.connect(db) as conn:
            conn.executescript("CREATE TABLE config(issuer TEXT NOT NULL,audience TEXT NOT NULL,public BLOB NOT NULL); CREATE TABLE challenges(nonce TEXT PRIMARY KEY,body TEXT NOT NULL,accepted TEXT);")
            conn.execute("INSERT INTO config VALUES(?,?,?)",(issuer,audience,der))
        return cls(root)
    @contextlib.contextmanager
    def locked(self):
        self._check_db()
        db=sqlite3.connect(self.db,timeout=20)
        try:
            db.execute("PRAGMA synchronous=FULL");db.execute("BEGIN IMMEDIATE");yield db;db.commit()
        except BaseException:db.rollback();raise
        finally:db.close()
    def _config(self,db):return db.execute("SELECT issuer,audience,public FROM config").fetchone()
    def challenge(self,binding,ttl=300,max_age=300):
        validate_binding(binding);number(ttl,1,MAX_TTL);number(max_age,1,MAX_TTL)
        with self.locked() as db:
            issuer,audience,der=self._config(db);t=now()
            c=dict(format="ominus.evidence-challenge.v1",nonce=secrets.token_hex(32),issuer=issuer,audience=audience,key_id=key_id(der),binding=binding,issued_at=t,expires_at=t+ttl,max_observation_age=max_age)
            db.execute("INSERT INTO challenges VALUES(?,?,NULL)",(c["nonce"],canonical(c)));return c
    def consume(self,envelope):
        obj(envelope,"payload signature");p=envelope["payload"]
        obj(p,"format authority algorithm challenge_digest nonce issuer audience key_id binding source_digest observed_at issued_at expires_at")
        if p["format"]!="ominus.signed-observation.v1" or p["authority"]!="observation_only" or p["algorithm"]!="Ed25519" or not matching(HEX,p["nonce"]) or not matching(HEX,p["source_digest"]):raise Refused("unsupported signed observation")
        validate_binding(p["binding"])
        with self.locked() as db:
            issuer,audience,der=self._config(db)
            row=db.execute("SELECT body,accepted FROM challenges WHERE nonce=?",(p["nonce"],)).fetchone()
            if not row:raise Refused("unknown consumer challenge")
            if row[1] is not None:raise Refused("challenge already consumed")
            c=validate_challenge(strict_json(row[0]))
            if (p["issuer"],p["audience"],p["key_id"])!=(issuer,audience,key_id(der)) or p["challenge_digest"]!=digest(c) or p["binding"]!=c["binding"]:raise Refused("pinned key, audience or binding mismatch")
            validate_time(c,p["observed_at"],p["issued_at"],p["expires_at"],now())
            verify_bytes(der,p,envelope["signature"])
            t=now();validate_time(c,p["observed_at"],p["issued_at"],p["expires_at"],t)
            result=dict(format="ominus.accepted-observation.v1",authority="observation_only",status="signature_and_expected_scope_verified",verified_at=t,nonce=c["nonce"],key_id=p["key_id"],issuer=issuer,audience=audience,binding=p["binding"],source_digest=p["source_digest"],observed_at=p["observed_at"],expires_at=p["expires_at"],envelope_digest=digest(envelope))
            db.execute("UPDATE challenges SET accepted=? WHERE nonce=?",(canonical(result),c["nonce"]))
            return result
    def accepted(self,nonce):
        if not matching(HEX,nonce):raise Refused("invalid nonce")
        with self.locked() as db:
            row=db.execute("SELECT accepted FROM challenges WHERE nonce=?",(nonce,)).fetchone()
            if not row or not row[0]:raise Refused("no accepted observation")
            return strict_json(row[0])

def main():
    a=argparse.ArgumentParser(description=__doc__);sub=a.add_subparsers(dest="cmd",required=True)
    g=sub.add_parser("keygen");g.add_argument("--keys",required=True)
    g=sub.add_parser("init");g.add_argument("--consumer",required=True);g.add_argument("--public",required=True);g.add_argument("--issuer",required=True);g.add_argument("--audience",required=True)
    g=sub.add_parser("challenge");g.add_argument("--consumer",required=True);g.add_argument("--binding",required=True);g.add_argument("--ttl",type=int,default=300);g.add_argument("--max-age",type=int,default=300);g.add_argument("--out",required=True)
    g=sub.add_parser("issue");g.add_argument("--keys",required=True);g.add_argument("--challenge",required=True);g.add_argument("--source",required=True);g.add_argument("--report");g.add_argument("--issuer",required=True);g.add_argument("--audience",required=True);g.add_argument("--binary",default=str(ROOT/"bin/ominus"));g.add_argument("--out",required=True)
    g=sub.add_parser("consume");g.add_argument("--consumer",required=True);g.add_argument("--envelope",required=True);g.add_argument("--out",required=True)
    g=sub.add_parser("accepted");g.add_argument("--consumer",required=True);g.add_argument("--nonce",required=True);g.add_argument("--out",required=True)
    g=sub.add_parser("render-session");g.add_argument("--consumer",required=True);g.add_argument("--nonce",required=True);g.add_argument("--source",required=True);g.add_argument("--binary",default=str(ROOT/"bin/ominus"));g.add_argument("--out",required=True)
    x=a.parse_args()
    try:
        if x.cmd=="keygen":print(keygen(x.keys));return 0
        if x.cmd=="init":Consumer.initialize(x.consumer,x.public,x.issuer,x.audience);return 0
        if pathlib.Path(x.out).exists():raise Refused("choose a new output path")
        if x.cmd=="challenge":result=Consumer(x.consumer).challenge(read(x.binding),x.ttl,x.max_age)
        elif x.cmd=="issue":result=issue(x.keys,read(x.challenge),x.source,issuer=x.issuer,audience=x.audience,report=x.report,binary=x.binary)
        elif x.cmd=="consume":result=Consumer(x.consumer).consume(read(x.envelope))
        elif x.cmd=="render-session":
            from session import Session,project
            from render_work import render
            accepted=Consumer(x.consumer).accepted(x.nonce);b=accepted["binding"]
            if b["kind"]!="session":raise Refused("session observation required")
            s=Session(x.source,x.binary).export()
            if s["digest"]!=accepted["source_digest"]:raise Refused("accepted record belongs to a different session export")
            projection=project(s,x.binary,b["checkpoint_head"])
            write_new(x.out,render(projection,accepted).encode("utf-8"));print("Recorded consumer verification rendered");return 0
        else:result=Consumer(x.consumer).accepted(x.nonce)
        write_new(x.out,canonical(result).encode("ascii"));print(result.get("status",result.get("format","signed observation")));return 0
    except (ValueError,TypeError,KeyError,OSError,sqlite3.Error,subprocess.SubprocessError,RuntimeError) as e:print("Portable evidence refused: "+str(e),file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
