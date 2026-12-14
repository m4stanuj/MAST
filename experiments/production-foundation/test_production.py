import unittest
import hashlib
from production import forge, embodiment, Cue, director, edge, provenance, command_center


class Tests(unittest.TestCase):
    def test_forge(self):
        limits=dict(vertices=100,triangles=100,texture_bytes=200)
        self.assertTrue(forge(100,90,200,limits)["accepted"])
        self.assertEqual(forge(101,90,201,limits)["violations"],["vertices","texture_bytes"])
        with self.assertRaises(ValueError): forge(-1,0,0,limits)

    def test_embodiment(self):
        self.assertEqual(embodiment("sit",4,{"sit","walk"},{"sit","walk"}),"walk")
        self.assertEqual(embodiment("sit",1,{"walk"},{"sit"}),"idle")
        self.assertEqual(embodiment("sit",1,{"sit"},{"sit"}),"sit")

    def test_director(self):
        cues=[Cue("a",10,3,5),Cue("b",1,0,0)]
        self.assertEqual(director(cues,0,0,{}),"b")
        self.assertEqual(director(cues,3,10,{"a":8}),"b")
        self.assertEqual(director(cues,3,15,{"a":8}),"a")
        self.assertIsNone(director(cues,3,15,{},blocked=True))

    def test_edge(self):
        self.assertEqual(edge([("a",2,4),("b",1,3),("c",0,1)],5),{"selected":["a","c"],"remaining":0})
        with self.assertRaises(ValueError): edge([("a",1,-1)],5)

    def test_edge_generator(self):
        jobs = [("a",2,4),("b",1,1)]
        self.assertEqual(edge(iter(jobs),5), edge(jobs,5))
        with self.assertRaises(ValueError):
            edge(iter([("a",1,1),("a",1,1)]),5)

    def test_provenance(self):
        data=b"demo"
        sha=hashlib.sha256(data).hexdigest()
        self.assertTrue(provenance(data,sha,"demo-license",True)["eligible"])
        self.assertFalse(provenance(data,sha,"demo-license",False)["eligible"])
        self.assertFalse(provenance(b"changed",sha,"demo-license",True)["eligible"])

    def test_dashboard(self):
        result=command_center([("A","prototype"),("B","blocked")])
        self.assertEqual(result["total"],2)
        self.assertEqual(result["counts"]["verified"],0)
        with self.assertRaises(ValueError): command_center([("A","verified"),("A","planned")])
