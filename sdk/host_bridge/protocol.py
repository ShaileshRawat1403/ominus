"""Bounded stdio application-host transport, separate from runtime authority.

A locally configured, trusted application adapter is invoked with a literal
argv; no shell or workflow-controlled program, flags, paths or environment.
"""
import json,os,pathlib,selectors,subprocess,time
VERSION="ominus-host-v1"
LIMIT=65536
MAX_SECONDS=120
KEYS=("provider","revision","service","verb","effect","contract_id")
def binding_key(obj):
    if not isinstance(obj,dict):raise ValueError("binding must be an object")
    values=tuple(obj.get(k) for k in KEYS)
    if any(not isinstance(v,str) or not v or len(v)>256 for v in values[:5]) or (values[5] is not None and (not isinstance(values[5],str) or not values[5] or len(values[5])>256)):
        raise ValueError("invalid binding identity")
    return values
def binding_dict(key):return dict(zip(KEYS,key))
def encode(message):
    b=json.dumps(message,separators=(",",":"),ensure_ascii=True).encode()+b"\n"
    if len(b)>LIMIT:raise ValueError("host frame too large")
    return b
def parse(data):
    if len(data)>LIMIT or not data.endswith(b"\n") or data.count(b"\n")!=1:raise ValueError("one bounded host frame required")
    obj=json.loads(data)
    if not isinstance(obj,dict):raise ValueError("invalid host frame")
    return obj
def validate_argv(argv):
    if not isinstance(argv,list) or not 1<=len(argv)<=16 or any(not isinstance(a,str) or not a or len(a)>4096 or "\0" in a for a in argv) or not pathlib.Path(argv[0]).is_absolute():raise ValueError("fixed absolute adapter argv required")
    return tuple(argv)
def validate_seconds(seconds):
    if type(seconds) is not int or not 1<=seconds<=MAX_SECONDS:raise ValueError("bounded host deadline required")
    return seconds
def call(argv,instance,op,req=None,seconds=3):
    msg=dict(version=VERSION,instance=instance,op=op)
    if req is not None:msg["request"]=req
    payload=encode(msg);deadline=time.monotonic()+validate_seconds(seconds)
    p=subprocess.Popen(validate_argv(argv),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,shell=False)
    output=bytearray();offset=0
    try:
        with selectors.DefaultSelector() as sel:
            os.set_blocking(p.stdin.fileno(),False);os.set_blocking(p.stdout.fileno(),False)
            sel.register(p.stdin,selectors.EVENT_WRITE);sel.register(p.stdout,selectors.EVENT_READ)
            while sel.get_map():
                remaining=deadline-time.monotonic()
                if remaining<=0:raise TimeoutError("host response deadline")
                for key,_ in sel.select(remaining):
                    if key.fileobj is p.stdin:
                        offset+=os.write(p.stdin.fileno(),payload[offset:])
                        if offset==len(payload):sel.unregister(p.stdin);p.stdin.close()
                    else:
                        chunk=os.read(p.stdout.fileno(),min(4096,LIMIT+1-len(output)))
                        if not chunk:sel.unregister(p.stdout);p.stdout.close()
                        else:
                            output.extend(chunk)
                            if len(output)>LIMIT:raise ValueError("host frame too large")
        if p.wait(timeout=max(.001,deadline-time.monotonic()))!=0:raise ValueError("host process failed")
        response=parse(bytes(output))
        if response.get("version")!=VERSION or response.get("instance")!=instance:raise ValueError("host instance mismatch")
        return response
    finally:
        if p.poll() is None:p.kill();p.wait()
        if not p.stdin.closed:p.stdin.close()
        if not p.stdout.closed:p.stdout.close()
