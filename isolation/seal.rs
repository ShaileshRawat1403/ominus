// OMINUS sealed-compute-v1, Linux x86_64. Trusted single-threaded preloader
// calls this AFTER opening the explicitly allowed IPC channel and BEFORE
// executing workload code. No filesystem opens, socket creation, exec,
// process creation, signals to others, descriptor duplication, or io_uring.
// Only intentionally inherited pipe or /dev/null stdio + one IPC socket.
// Not a general Linux agent sandbox.
#[cfg(not(all(target_os="linux",target_arch="x86_64")))]
compile_error!("sealed-compute-v1 requires Linux x86_64");
use std::{fs,os::unix::fs::{FileTypeExt,MetadataExt}};
#[repr(C)] #[derive(Clone,Copy)]
struct Filter { code:u16,jt:u8,jf:u8,k:u32 }
#[repr(C)]
struct Prog { len:u16,filter:*const Filter }
extern "C" { fn syscall(n:i64,...)->i64; fn prctl(option:i32,...)->i32; fn close(fd:i32)->i32; fn getsockopt(fd:i32,level:i32,name:i32,val:*mut i32,len:*mut u32)->i32; }
const LD:u16=0x20;const EQ:u16=0x15;const JSET:u16=0x45;const RET:u16=0x06;
const ALLOW:u32=0x7fff0000;const DENY:u32=0x00050001;const KILL:u32=0x80000000;
fn stmt(code:u16,k:u32)->Filter{Filter{code,jt:0,jf:0,k}}
fn j(code:u16,k:u32,jt:u8,jf:u8)->Filter{Filter{code,jt,jf,k}}
fn only_fd(v:&mut Vec<Filter>,nr:u32,allowed:&[i32]){
    v.push(j(EQ,nr,0,(allowed.len()*2+2) as u8));
    v.push(stmt(LD,16)); // args[0], low 32 bits, Linux file descriptor
    for &fd in allowed{v.push(j(EQ,fd as u32,0,1));v.push(stmt(RET,ALLOW));}
    v.push(stmt(RET,DENY));
}
fn errno()->i32{std::io::Error::last_os_error().raw_os_error().unwrap_or(1)}
#[no_mangle]
pub extern "C" fn ominus_seal(ipc:i32)->i32{
    if ipc<3{return 22}
    // Verify a single-thread trusted preloader; no untrusted code may execute
    // before this function returns successfully. Do not leave open file FDs.
    let tasks=match fs::read_dir("/proc/self/task"){Ok(r)=>r.count(),Err(_)=>return 95};
    if tasks!=1{return 95}
    let mut typ=0;let mut len=4u32;let rc=unsafe{getsockopt(ipc,1,3,&mut typ,&mut len)};
    if rc!=0||typ!=5{return 22} // SOCK_SEQPACKET
    let mut domain=0;len=4;
    if unsafe{getsockopt(ipc,1,39,&mut domain,&mut len)}!=0||domain!=1{return 22} // AF_UNIX
    let null=match fs::metadata("/dev/null"){Ok(m)=>m.rdev(),Err(_)=>return 22};
    for n in 0..=2 {
        let m=match fs::metadata(format!("/proc/self/fd/{n}")){Ok(m)=>m,Err(_)=>return 22};
        let ft=m.file_type();
        // Only pipes or /dev/null. Do not inherit a regular file, network
        // socket, terminal escape channel, or arbitrary writable device.
        if !(ft.is_fifo()||(ft.is_char_device()&&m.rdev()==null)){return 22}
    }
    let entries=match fs::read_dir("/proc/self/fd").and_then(|r|r.collect::<Result<Vec<_>,_>>()){Ok(r)=>r,Err(_)=>return 95};
    let mut fds=Vec::new();
    for e in entries{match e.file_name().to_str().and_then(|x|x.parse::<i32>().ok()){Some(n)=>fds.push(n),None=>return 95}}
    for f in fds{if f>2&&f!=ipc&&unsafe{close(f)}!=0{let e=errno();if e!=9&&e!=4{return e}}}
    // seccomp_data.arch must be x86_64; x32 syscall numbers absent from list.
    let mut v=vec![stmt(LD,4),j(EQ,0xc000003e,1,0),stmt(RET,KILL),stmt(LD,0)];
    only_fd(&mut v,0,&[0,ipc]); // read
    only_fd(&mut v,1,&[1,2,ipc]); // write
    only_fd(&mut v,3,&[0,1,2,ipc]); // close
    only_fd(&mut v,5,&[0,1,2,ipc]); // fstat
    // mmap only when MAP_ANONYMOUS is set (file mappings forbidden).
    v.push(j(EQ,9,0,4));v.push(stmt(LD,40));v.push(j(JSET,0x20,0,1));v.push(stmt(RET,ALLOW));v.push(stmt(RET,DENY));
    for nr in [10,11,12,13,14,15,24,25,28,35,39,60,96,102,104,107,108,131,158,186,202,219,228,230,231,318] {
        v.push(j(EQ,nr,0,1));v.push(stmt(RET,ALLOW));
    }
    v.push(stmt(RET,DENY));
    let prog=Prog{len:v.len() as u16,filter:v.as_ptr()};
    if unsafe{prctl(38,1i64,0i64,0i64,0i64)}!=0{return errno()}
    // TSYNC: fail if kernel cannot apply to all threads. Caller also requires
    // a single thread before applying; no fallback to weaker policy.
    let r=unsafe{syscall(317,1u32,1u32,&prog as *const Prog)};
    if r!=0{return if r<0{errno()}else{95}}
    0
}
