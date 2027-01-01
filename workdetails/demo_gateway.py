"""Use the existing public disposable gateway fixture through explicit imports."""
import importlib.util,sys,pathlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
def load(name,file):
    spec=importlib.util.spec_from_file_location(name,file)
    module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module);return module
# test_gateway imports 'demo'; make sure that points to the gateway fixture,
# not the Work Details demo or review fixture.
sys.modules["demo"]=load("_ominus_gateway_demo",ROOT/"sdk/governance/demo.py")
initialize_gateway=sys.modules["demo"].initialize
Client=load("_ominus_gateway_test",ROOT/"sdk/governance/test_gateway.py").MCP
