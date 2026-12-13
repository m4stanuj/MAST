"""Synthetic end-to-end laboratory demonstration; no personal or game canon data."""
import hashlib
import json
from knowledge import Atlas, counterfactual
from civilization import simulate, visible_facts, timeline_ok, interact, choose_cue
from production import asset_report, provenance_record, budget_plan
from command_center import snapshot


def demo():
    atlas = Atlas()
    base = atlas.add("base","v1","synthetic")
    asset = atlas.add("asset","v1","synthetic",[base])
    consume = {"op":"consume","resource":"wood","amount":2}
    recover = counterfactual({"wood":1},[consume],{"gather":[{"op":"add","resource":"wood","amount":1},consume]})
    world = simulate(7,["resident-a","resident-b","resident-c"],20)
    facts = visible_facts({"F1":{"unlock":0,"value":"public clue"},"F2":{"unlock":10,"value":"later clue"}},{"F1","F2"},3)
    canonical = timeline_ok(["M1","M2"],["M1"])
    action = interact({"role":"worker"},{"id":"bench","roles":["worker"],"affordances":["sit"],"occupied":False},"sit",1)
    cue = choose_cue([{"id":"calm","presentation_only":True,"requires":["F1"],"target":.2,"cooldown":2}],facts,3,.2,{})
    data = b"synthetic asset"
    rights = provenance_record("asset",data,hashlib.sha256(data).hexdigest(),"synthetic fixture","demo-license",True,{"demo-license"})
    report = asset_report({"id":"asset","format":"glb","triangles":10,"texture_bytes":50,"bones":0,"animated":False,"validator_passed":True},
                          {"triangles":100,"texture_bytes":100,"bones":10})
    budget = budget_plan([{"id":"resident-a","priority":1,"cpu_ms":1,"vram_mb":5}],cpu_ms=10,vram_mb=100,inference_available=False)
    dashboard = snapshot([{"id":"demo","state":"done","secret":"not exported"}],{"demo"})
    return {"atlas":atlas.closure(asset),"replay":recover,"genesis":world,"canon":{"visible":facts,"timeline_ok":canonical},
            "embodiment":action,"director":cue,"forge":report,"provenance":rights,"edge":budget,"command_center":dashboard}


if __name__ == "__main__":
    print(json.dumps(demo(),indent=2,sort_keys=True))
