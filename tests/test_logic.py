import sys, types
# stub the genlayer runtime so plain python can import the contract file
g = types.ModuleType("genlayer")
class C: pass
g.gl = types.SimpleNamespace(Contract=C, vm=types.SimpleNamespace(UserError=Exception),
    public=types.SimpleNamespace(view=lambda f: f, write=lambda f: f),
    message=types.SimpleNamespace(sender_address=None))
g.TreeMap = dict; g.DynArray = list; g.u256 = int; g.Address = str
g.allow_storage = lambda c: c
sys.modules["genlayer"] = g
sys.modules["genlayer.gl"] = types.ModuleType("genlayer.gl")
sys.modules["genlayer.gl.vm"] = types.ModuleType("genlayer.gl.vm")
sys.path.insert(0, "contracts")
from localeproof import derive_verdict, clamp_bucket

assert derive_verdict(5, 5, 5) == "pass"
assert derive_verdict(4, 3, 3) == "pass"
assert derive_verdict(4, 2, 4) == "review"
assert derive_verdict(3, 3, 3) == "review"
assert derive_verdict(2, 5, 5) == "fail"
assert derive_verdict(5, 1, 5) == "fail"
assert clamp_bucket(7) == 5 and clamp_bucket(-2) == 0 and clamp_bucket("3") == 3
print("ok")
