import unittest
from simulation import Replay, Atlas, Genesis, Canon, digest


class Tests(unittest.TestCase):
    def test_replay(self):
        r = Replay({"n":0},lambda s,e:{"n":s["n"]+e["delta"]})
        r.append({"delta":2})
        r.append({"delta":3})
        self.assertTrue(r.verify())
        r.state["n"]=7
        self.assertFalse(r.verify())

    def test_replay_input_copy(self):
        initial={"n":0}
        r=Replay(initial,lambda s,e:e)
        event={"n":1}
        r.append(event)
        event["n"]=9
        initial["n"]=9
        self.assertTrue(r.verify())

    def test_graph_cycle(self):
        a=Atlas()
        for n in "ABC": a.add(n)
        a.link("A","uses","B","E1")
        a.link("B","uses","C","E2")
        a.link("C","uses","A","E3")
        self.assertEqual(a.reachable("A","uses"),["B","C"])

    def test_graph_invalid(self):
        a=Atlas()
        a.add("A")
        with self.assertRaises(ValueError): a.link("A","uses","B","E1")

    def test_population(self):
        g=Genesis([str(i) for i in range(56)])
        for _ in range(168): g.tick()
        self.assertEqual(len(g.residents),56)
        self.assertTrue(all(0<=r.energy<=100 for r in g.residents))

    def test_determinism(self):
        a,b=Genesis(["a","b"]),Genesis(["b","a"])
        for _ in range(48): self.assertEqual(digest(a.tick()),digest(b.tick()))

    def test_duplicate(self):
        with self.assertRaises(ValueError): Genesis(["a","a"])

    def test_canon(self):
        c=Canon({"F":3})
        self.assertFalse(c.discover("A","F",2))
        self.assertTrue(c.discover("A","F",3))
        self.assertTrue(c.may_reference("A","F",3))
        self.assertFalse(c.may_reference("B","F",3))
        self.assertFalse(c.may_reference("A","F",2))

    def test_unknown(self):
        self.assertFalse(Canon({}).discover("A","F",3))
