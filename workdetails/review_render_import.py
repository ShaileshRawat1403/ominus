"""Resolved import of the existing Explain renderer (not a new review engine)."""
import importlib.util,pathlib
path=pathlib.Path(__file__).resolve().parents[1]/"review/render.py"
spec=importlib.util.spec_from_file_location("_ominus_explain_render",path)
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
render_explain=module.render
