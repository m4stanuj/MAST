import hashlib
import unittest
from knowledge import Atlas, replay, counterfactual
from civilization import simulate, visible_facts, timeline_ok, interact, choose_cue
from production import asset_report, provenance_record, budget_plan
from command_center import snapshot
from demo import demo


class LabTests(unittest.TestCase):
    def test_replay_isolation(self):
        initial = {"wood":1}
        use = {"op":"consume","resource":"wood","amount":2}
        r = counterfactual(initial,[use],{"recover":[{"op":"add","resource":"wood","amount":1},use]})
        self.assertEqual(r["baseline"]["failure"],1)
        self.assertIsNone(r["alternatives"]["recover"]["failure"])
        self.assertEqual(initial,{"wood":1})

    def test_replay_invalid(self):
        self.assertEqual(replay({"a":1},[{"op":"shell"}])["reason"],"invalid_event")

    def test_atlas(self):
        a=Atlas()
        root=a.add("a","1","fixture")
        leaf=a.add("b","1","fixture",[root])
        self.assertEqual(a.closure(leaf),[root,leaf])
        with self.assertRaises(ValueError):
            a.add("c","1","fixture",["unknown"])
        with self.assertRaises(ValueError):
            a.add("a","1","other")

    def test_atlas_export(self):
        a=Atlas()
        key=a.add("a","1","fixture")
        a.export()[key]["source"]="changed"
        self.assertEqual(a.export()[key]["source"],"fixture")

    def test_genesis(self):
        a=simulate(5,["a","b","c"],25)
        self.assertEqual(a,simulate(5,["c","a","b"],25))
        for counts in a["state"]["routines"].values():
            self.assertEqual(sum(counts.values()),25)

    def test_genesis_limits(self):
        with self.assertRaises(ValueError):
            simulate(5,["a","a"],25)
        with self.assertRaises(ValueError):
            simulate(5,["a"],10001)

    def test_canon(self):
        facts={"a":{"unlock":0,"value":1},"b":{"unlock":10,"value":2},"c":{"unlock":0,"value":3}}
        self.assertEqual(visible_facts(facts,{"a","b"},5),{"a":1})
        self.assertTrue(timeline_ok(["M1","M2"],["M1"]))
        self.assertFalse(timeline_ok(["M1","M2"],["M2"]))

    def test_embodiment(self):
        obj={"id":"chair","roles":["worker"],"affordances":["sit"],"occupied":False}
        self.assertTrue(interact({"role":"worker"},obj,"sit",1)["accepted"])
        self.assertFalse(interact({"role":"visitor"},obj,"sit",1)["accepted"])
        self.assertFalse(interact({"role":"worker"},obj,"sit",2)["accepted"])
        obj["occupied"]=True
        self.assertFalse(interact({"role":"worker"},obj,"sit",1)["accepted"])

    def test_director(self):
        c={"id":"cue","presentation_only":True,"requires":["F1"],"target":.3,"cooldown":5}
        self.assertIsNone(choose_cue([c],[],10,.3,{}))
        self.assertIsNone(choose_cue([c],["F1"],10,.3,{"cue":8}))
        self.assertEqual(choose_cue([c],["F1"],10,.3,{}),"cue")
        c["presentation_only"]=False
        self.assertIsNone(choose_cue([c],["F1"],10,.3,{}))

    def test_forge(self):
        m={"id":"asset","format":"glb","triangles":10,"texture_bytes":20,"bones":0,
           "animated":False,"validator_passed":True}
        limits={"triangles":10,"texture_bytes":20,"bones":1}
        self.assertTrue(asset_report(m,limits)["passed"])
        m["triangles"]=11
        m["validator_passed"]=False
        self.assertEqual(asset_report(m,limits)["failures"],["triangles","external_validator"])

    def test_forge_rig(self):
        m={"id":"asset","format":"glb","triangles":1,"texture_bytes":2,"bones":0,
           "animated":True,"validator_passed":True}
        self.assertIn("rig",asset_report(m,{"triangles":10,"texture_bytes":20,"bones":1})["failures"])

    def test_provenance(self):
        data=b"fixture"
        sha=hashlib.sha256(data).hexdigest()
        args=("a",data,sha,"fixture","MIT",True,{"MIT"})
        self.assertTrue(provenance_record(*args)["approved"])
        self.assertFalse(provenance_record("a",b"altered",sha,"fixture","MIT",True,{"MIT"})["approved"])
        self.assertFalse(provenance_record("a",data,sha,"fixture","unknown",True,{"MIT"})["approved"])

    def test_edge(self):
        jobs=[{"id":"a","priority":2,"cpu_ms":4,"vram_mb":8},{"id":"b","priority":1,"cpu_ms":4,"vram_mb":8}]
        p=budget_plan(jobs,cpu_ms=5,vram_mb=10,inference_available=True)
        self.assertEqual([r["mode"] for r in p["decisions"]],["inference_candidate","authored_fallback"])
        self.assertEqual(p["reserved_vram_mb"],8)
        p=budget_plan(jobs,cpu_ms=5,vram_mb=10,inference_available=False)
        self.assertEqual(p["reserved_vram_mb"],0)

    def test_dashboard(self):
        d=snapshot([{"id":"a","state":"done","token":"private"},{"id":"b","state":"running"}],{"a"})
        self.assertEqual(d["tasks"],[{"id":"a","state":"done"}])
        self.assertEqual(d["counts"],{"done":1})

    def test_demo(self):
        d=demo()
        self.assertEqual(d,demo())
        self.assertEqual(len(d),10)
        self.assertTrue(d["forge"]["passed"])
        self.assertTrue(d["provenance"]["approved"])
        self.assertEqual(d["canon"]["visible"],{"F1":"public clue"})


if __name__ == "__main__":
    unittest.main()
