// Linux x86_64, dependency-free owner-supervised local IPC broker.
// Anonymous SOCK_SEQPACKET socketpair, SO_PASSCRED validates actual sender
// PID/UID/GID on EACH packet. No listening socket, path, or principal supplied
// by the caller. This authenticates the channel; the sealed profile is separate.
#[cfg(not(all(target_os="linux",target_arch="x86_64")))]
compile_error!("OMINUS Linux broker requires x86_64");
use std::{env,fs::{self,File},io::{self,BufRead,BufReader,Read,Write},os::{fd::{AsRawFd,FromRawFd},raw::c_void,unix::fs::{MetadataExt,PermissionsExt}},path::Path,process::{Child,Command,Stdio},thread,time::{Duration,Instant}};

const MAX:usize=65536;
#[repr(C)]#[derive(Debug,PartialEq,Eq)]
struct Cred{pid:i32,uid:u32,gid:u32}
#[repr(C)]struct Iov{base:*mut c_void,len:usize}
#[repr(C)]struct Msg{name:*mut c_void,namelen:u32,iov:*mut Iov,iovlen:usize,control:*mut c_void,controllen:usize,flags:i32}
#[repr(C)]struct Cmsg{len:usize,level:i32,kind:i32}
extern "C"{
 fn socketpair(domain:i32,typ:i32,protocol:i32,fd:*mut i32)->i32;
 fn setsockopt(fd:i32,level:i32,opt:i32,val:*const i32,len:u32)->i32;
 fn recvmsg(fd:i32,msg:*mut Msg,flags:i32)->isize;
 fn fcntl(fd:i32,cmd:i32,...)->i32;fn close(fd:i32)->i32;fn shutdown(fd:i32,how:i32)->i32;
 fn getuid()->u32;fn getgid()->u32;
}
fn invalid(msg:&str)->io::Error{io::Error::new(io::ErrorKind::InvalidInput,msg)}
fn pair()->io::Result<(File,File)>{
 let mut fds=[-1i32;2];
 if unsafe{socketpair(1,5|0x80000,0,fds.as_mut_ptr())}!=0{return Err(io::Error::last_os_error())}
 let a=unsafe{File::from_raw_fd(fds[0])};let b=unsafe{File::from_raw_fd(fds[1])};
 let one=1i32;
 if unsafe{setsockopt(a.as_raw_fd(),1,16,&one,4)}!=0{return Err(io::Error::last_os_error())}
 // Only the designated child endpoint is inherited, and only while spawning
 // the configured child. The trusted handler never inherits it.
 if unsafe{fcntl(b.as_raw_fd(),2,0i32)}!=0{return Err(io::Error::last_os_error())}
 Ok((a,b))
}
fn align(n:usize)->usize{(n+7)&!7}
fn packet(a:&File)->io::Result<Option<(Vec<u8>,Option<Cred>)>>{
 let mut data=vec![0u8;MAX+1];let mut ancillary=[0usize;64];
 let mut iov=Iov{base:data.as_mut_ptr().cast(),len:data.len()};
 let mut msg=Msg{name:std::ptr::null_mut(),namelen:0,iov:&mut iov,iovlen:1,control:ancillary.as_mut_ptr().cast(),controllen:std::mem::size_of_val(&ancillary),flags:0};
 let n=unsafe{recvmsg(a.as_raw_fd(),&mut msg,0x40000000)}; // MSG_CMSG_CLOEXEC
 if n<0{return Err(io::Error::last_os_error())} if n==0{return Ok(None)}
 let mut pos=0;let mut credential=None;let mut valid=true;
 // Close all received SCM_RIGHTS even when rejecting ancillary data. A sealed
 // worker cannot sendmsg, but a deliberately misbehaving peer may be unsealed.
 while pos+16<=msg.controllen{
    let c=unsafe{&*(ancillary.as_ptr().cast::<u8>().add(pos).cast::<Cmsg>())};
    if c.len<16||pos+c.len>msg.controllen{valid=false;break}
    let payload=unsafe{ancillary.as_ptr().cast::<u8>().add(pos+16)};
    if c.level==1&&c.kind==2&&c.len==28&&credential.is_none(){
      let x=unsafe{&*payload.cast::<Cred>()};credential=Some(Cred{pid:x.pid,uid:x.uid,gid:x.gid});
    }else{
      valid=false;
      if c.level==1&&c.kind==1{for k in 0..(c.len-16)/4{let fd=unsafe{*payload.cast::<i32>().add(k)};unsafe{close(fd);}}}
    }
    pos+=align(c.len);
 }
 if msg.flags&(0x20|0x8)!=0||n as usize>MAX||!valid{return Err(invalid("truncated/invalid ancillary data or oversized packet"))}
 data.truncate(n as usize);
 if data.last()!=Some(&b'\n')||data[..data.len()-1].contains(&b'\n'){return Err(invalid("exactly one bounded newline frame per packet required"))}
 Ok(Some((data,credential)))
}
struct Managed(Child);
impl Drop for Managed{fn drop(&mut self){if matches!(self.0.try_wait(),Ok(None)){let _=self.0.kill();let _=self.0.wait();}}}
fn stop_io(f:&File,how:i32){unsafe{shutdown(f.as_raw_fd(),how);}}
fn send(mut f:&File,body:&[u8])->io::Result<()>{let n=f.write(body)?;if n!=body.len(){return Err(invalid("partial packet write"))}Ok(())}
fn rogue(fd:i32,op:Option<&str>)->io::Result<()>{
 // Test-only second real process deliberately given the endpoint. Its
 // valid-looking initialize frame MUST be rejected by per-message credentials.
 let f=unsafe{File::from_raw_fd(fd)};
 send(&f,b"{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"initialize\",\"params\":{}}\n")?;
 if let Some(op)=op{
     if op.len()!=32||!op.bytes().all(|c|c.is_ascii_hexdigit()){return Err(invalid("invalid test operation"))}
     let frame=format!("{{\"jsonrpc\":\"2.0\",\"id\":2,\"method\":\"tools/call\",\"params\":{{\"name\":\"ominus_execute\",\"arguments\":{{\"operation\":\"{op}\"}}}}}}\n");
     send(&f,frame.as_bytes())?
 }
 Ok(())
}
fn run(args:Vec<String>)->io::Result<()>{
 if (args.len()==2||args.len()==3)&&args[0]=="--probe-fd"{return rogue(args[1].parse().map_err(|_|invalid("invalid test fd"))?,args.get(2).map(String::as_str))}
 let test=args.first().map(|x|x=="--test-rogue"||x=="--test-rogue-operation").unwrap_or(false);
 let op_test=if args.first().map(|x|x=="--test-rogue-operation").unwrap_or(false){Some(args.get(1).ok_or(invalid("test operation required"))?)}else{None};
 let a=if op_test.is_some(){&args[2..]}else if test{&args[1..]}else{&args[..]};
 if a.len()<8||a[5]!="--"{return Err(invalid("usage: ominus-broker [--test-rogue] PRIVATE_RUN_DIR PYTHON GATEWAY DATA PRINCIPAL -- CLIENT [ARGS...]"))}
 let uid=unsafe{getuid()};let gid=unsafe{getgid()};let dir=Path::new(&a[0]);let meta=fs::symlink_metadata(dir)?;
 if !meta.is_dir()||meta.uid()!=uid||meta.permissions().mode()&0o077!=0{return Err(invalid("owner-private run directory required"))}
 let dir=dir.canonicalize()?;
 for n in [1usize,2,3,6]{if !Path::new(&a[n]).is_absolute(){return Err(invalid("owner executable/data paths must be absolute"))}}
 let (server,endpoint)=pair()?;
 let mut client=Managed(Command::new(&a[6]).args(&a[7..]).env_clear()
     .env("OMINUS_SOCKET_FD",endpoint.as_raw_fd().to_string()).env("OMINUS_BROKER_PID",std::process::id().to_string())
     .env("PYTHONDONTWRITEBYTECODE","1").current_dir(&dir).spawn()?);
 let wanted=Cred{pid:client.0.id() as i32,uid,gid};
 eprintln!("{{\"event\":\"channel_ready\",\"expected_pid\":{},\"uid\":{},\"gid\":{}}}",wanted.pid,uid,gid);
 if test{
    let mut probe=Command::new(env::current_exe()?);
    probe.arg("--probe-fd").arg(endpoint.as_raw_fd().to_string());
    if let Some(op)=op_test{probe.arg(op);}
    let status=probe.stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::null()).status()?;
    if !status.success(){return Err(invalid("rogue test process failed"))}
 }
 drop(endpoint); // only the designated client retains the capability
 let mut handler=Managed(Command::new(&a[1]).arg(&a[2]).arg("--data").arg(&a[3]).arg("--principal").arg(&a[4])
     .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null()).spawn()?);
 let mut sin=handler.0.stdin.take().ok_or(invalid("no handler stdin"))?;
 let sout=handler.0.stdout.take().ok_or(invalid("no handler stdout"))?;
 let s1=server.try_clone()?;let s2=server.try_clone()?;let ctl=server.try_clone()?;let ctl2=server.try_clone()?;
 let input=thread::spawn(move||{
    let mut accepted=false;let mut refused=0;
    let r=(||->io::Result<()>{while let Some((body,cred))=packet(&s1)?{
       if cred.as_ref()!=Some(&wanted){
         refused+=1;let (pid,uid,gid)=cred.map(|x|(x.pid,x.uid,x.gid)).unwrap_or((0,0,0));
         eprintln!("{{\"event\":\"peer_denied\",\"pid\":{pid},\"uid\":{uid},\"gid\":{gid},\"expected_pid\":{}}}",wanted.pid);
         if refused>=16{return Err(invalid("peer failure limit"))}continue
       }
       if !accepted{eprintln!("{{\"event\":\"peer_accepted\",\"pid\":{},\"uid\":{},\"gid\":{}}}",wanted.pid,wanted.uid,wanted.gid);accepted=true;}
       sin.write_all(&body)?;sin.flush()?;
    } Ok(())})();
    if r.is_err(){stop_io(&ctl,2)} r
 });
 let output=thread::spawn(move||{
    let mut r=BufReader::new(sout);let result=(||->io::Result<()>{loop{
       let mut frame=Vec::new();let n=(&mut r).take((MAX+1)as u64).read_until(b'\n',&mut frame)?;
       if n==0{return Ok(())}if n>MAX||frame.last()!=Some(&b'\n'){return Err(invalid("bounded response frame required"))}
       send(&s2,&frame)?;
    }})();stop_io(&ctl2,if result.is_ok(){1}else{2});result
 });
 let deadline=Instant::now()+Duration::from_secs(180);
 // Do NOT reap the designated client early: its PID remains pinned against
 // reuse for the entire channel lifetime. Close/timeout ends the session.
 while !input.is_finished()||!output.is_finished(){
    if Instant::now()>deadline{stop_io(&server,2);return Err(invalid("session deadline"))}
    thread::sleep(Duration::from_millis(10));
 }
 input.join().map_err(|_|invalid("request pump panic"))??;output.join().map_err(|_|invalid("response pump panic"))??;
 loop{
    let hs=handler.0.try_wait()?;let cs=client.0.try_wait()?;
    if let (Some(h),Some(c))=(hs,cs){if h.success()&&c.success(){return Ok(())}return Err(invalid("client or handler did not exit cleanly"))}
    if Instant::now()>deadline{return Err(invalid("child exit deadline"))}
    thread::sleep(Duration::from_millis(10));
 }
}
fn main(){if let Err(e)=run(env::args().skip(1).collect()){eprintln!("broker refused: {e}");std::process::exit(1)}}
