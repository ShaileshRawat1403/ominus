"""Run a project's unit tests inside a throwaway copy and report what ran.

Started by project_host.py with a cleared environment. The code under test
shares this process, so a hostile change could still forge this report.
"""
import json,os,resource,sys,unittest
def main():
    root=sys.argv[1];sys.dont_write_bytecode=True
    resource.setrlimit(resource.RLIMIT_FSIZE,(1024*1024,1024*1024))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    report=os.dup(1);os.dup2(2,1)
    os.chdir(root);sys.path.insert(0,root)
    suite=unittest.defaultTestLoader.discover(os.path.join(root,"tests"))
    r=unittest.TextTestRunner(stream=sys.stderr,verbosity=2).run(suite)
    sys.stdout.flush();sys.stderr.flush()
    bad=len(r.failures)+len(r.errors)+len(r.unexpectedSuccesses)+len(r.expectedFailures)+len(r.skipped)
    os.write(report,json.dumps({"ran":r.testsRun,"failed":bad}).encode()+b"\n")
    os._exit(0)
if __name__=="__main__":main()
