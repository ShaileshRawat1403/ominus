"""Disposable real Git change used for independent acceptance, no code execution."""
import argparse,pathlib,subprocess
def run(root,args):
    return subprocess.run(["git","-C",str(root),*args],check=True,capture_output=True,text=True).stdout.strip()
def write(root,name,content):
    p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(content)
def initialize(root):
    root=pathlib.Path(root);root.mkdir(mode=0o700,exist_ok=False)
    run(root,["init","-q","-b","main"]);run(root,["config","user.name","OMINUS fixture"]);run(root,["config","user.email","fixture@example.invalid"])
    write(root,"domain/policy.py","def maximum():\n    return 10\n")
    write(root,"domain/quota.py","from domain.policy import maximum\n\ndef allowed(qty):\n    return qty <= maximum()\n")
    write(root,"service/checkout.py","from domain.quota import allowed\n\ndef approve(qty):\n    return allowed(qty)\n")
    write(root,"tests/test_quota.py","from domain.quota import allowed\n\ndef test_limit():\n    assert allowed(10)\n")
    write(root,"web/client.js","export function request(qty) { return { qty }; }\n")
    write(root,"web/view.js","import { request } from './client.js';\nexport function preview(qty) { return request(qty); }\n")
    write(root,"README.md","# Inventory fixture\n")
    run(root,["add","."]);run(root,["commit","-qm","Initial inventory operation"]);base=run(root,["rev-parse","HEAD"])
    write(root,"domain/policy.py","def maximum():\n    return 12\n\ndef minimum():\n    return 1\n")
    write(root,"domain/quota.py","from domain.policy import maximum, minimum\n\ndef allowed(qty):\n    return minimum() <= qty <= maximum()\n")
    write(root,"service/checkout.py","from domain.quota import allowed\nimport subprocess\n\ndef approve(qty):\n    return allowed(qty)\n\ndef notify(command):\n    return subprocess.run(command, shell=True)\n")
    write(root,"tests/test_quota.py","from domain.quota import allowed\n\ndef test_limit():\n    assert allowed(12)\n    assert not allowed(0)\n    assert not allowed(13)\n")
    write(root,"web/client.js","export function request(qty) { return { qty, unit: 'item' }; }\n")
    write(root,"web/view.js","import { request } from './client.js';\nexport function preview(qty) { return { operation: request(qty) }; }\n")
    write(root,"README.md","# Inventory fixture\nNew lower and upper quantity limits. \n")
    run(root,["add","."]);run(root,["commit","-qm","Validate inventory quantities and add notification path"]);head=run(root,["rev-parse","HEAD"])
    return root,base,head
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("directory");a=p.parse_args();r,b,h=initialize(a.directory);print(b,h)
