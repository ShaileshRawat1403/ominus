"""Owner-side view of a small project folder. Links are never followed."""
import contextlib,hashlib,json,os,secrets,stat
MAX_FILES=512
MAX_BYTES=1024*1024
class TreeError(ValueError):pass

def label(name):return os.fsencode(name).decode("utf-8","backslashreplace")
def parts(path):
    p=path.split("/")
    if not path or "\0" in path or "\\" in path or any(x in ("",".","..") for x in p):raise TreeError("path must stay inside the project")
    return p
@contextlib.contextmanager
def folder(root,names):
    """Open each folder relative to the last, refusing links at every level."""
    flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC
    fd=os.open(root,flags)
    try:
        for n in names:
            try:child=os.open(n,flags,dir_fd=fd)
            except OSError as e:raise TreeError("not a plain project folder") from e
            os.close(fd);fd=child
        yield fd
    finally:os.close(fd)
def read_at(fd,name):
    try:f=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC,dir_fd=fd)
    except OSError as e:raise TreeError("not a plain project file") from e
    with os.fdopen(f,"rb") as h:
        s=os.fstat(h.fileno())
        # A second hard link would be a name outside the project for this file.
        if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1:raise TreeError("not a plain project file")
        data=h.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES:raise TreeError("project file too large")
    return data
def read_file(root,path):
    *d,name=parts(path)
    with folder(root,d) as fd:return read_at(fd,name)
def write_file(root,path,data):
    *d,name=parts(path)
    with folder(root,d) as fd:
        try:os.stat(name,dir_fd=fd,follow_symlinks=False)
        except FileNotFoundError:pass
        else:read_at(fd,name)
        tmp=".ominus-"+secrets.token_hex(8)
        f=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o644,dir_fd=fd)
        try:
            with os.fdopen(f,"wb") as h:h.write(data);h.flush();os.fsync(h.fileno())
            os.replace(tmp,name,src_dir_fd=fd,dst_dir_fd=fd);tmp=None
            os.fsync(fd)
        finally:
            if tmp:os.unlink(tmp,dir_fd=fd)
def snapshot(root,keep=False):
    """Every entry by path. Anything that is not a plain file is named as such."""
    found={};count=0
    def walk(fd,prefix):
        nonlocal count
        for name in sorted(os.listdir(fd)):
            count+=1
            if count>MAX_FILES:raise TreeError("project has too many entries")
            s=os.stat(name,dir_fd=fd,follow_symlinks=False);path=prefix+label(name)
            if stat.S_ISDIR(s.st_mode):
                sub=os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC,dir_fd=fd)
                try:walk(sub,path+"/")
                finally:os.close(sub)
            elif stat.S_ISREG(s.st_mode) and s.st_nlink==1:
                data=read_at(fd,name);found[path]=data if keep else hashlib.sha256(data).hexdigest()
            else:found[path]=None if keep else "not-a-plain-file"
    with folder(root,[]) as fd:walk(fd,"")
    return found
def tree_digest(files):return hashlib.sha256(json.dumps(files,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def changes(a,b):return sorted(k for k in a.keys()|b.keys() if a.get(k)!=b.get(k))
