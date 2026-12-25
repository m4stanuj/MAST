import unittest
from arena import Trial, compare
from nexus import Agent, select
from sentinel import Policy, decide


def trial(agent, task="T1", passed=True, seconds=10, cost=None, attempt=1, env="E1"):
    return Trial("S1", env, task, attempt, agent, passed, seconds, "a"*64, cost)


class ArenaTests(unittest.TestCase):
    def test_comparison(self):
        result = compare([trial("A", cost=1), trial("B", passed=False, seconds=2, cost=1)])
        self.assertEqual(result[0]["agent"], "A")
        self.assertEqual(result[0]["cost_per_success"], 1)
        self.assertIsNone(result[1]["cost_per_success"])

    def test_unknown_cost(self):
        self.assertIsNone(compare([trial("A")])[0]["cost_per_success"])

    def test_mismatch(self):
        for rows in ([trial("A"), trial("B", task="T2")],
                     [trial("A"), trial("B", env="E2")],
                     [trial("A"), trial("A")]):
            with self.assertRaises(ValueError):
                compare(rows)

    def test_invalid_trial(self):
        with self.assertRaises(ValueError):
            trial("A", seconds=float("nan"))


class NexusTests(unittest.TestCase):
    def test_filters(self):
        caps = frozenset({"code"})
        rows = [Agent("A",caps,True,True,70,8,10),
                Agent("B",caps,False,True,100,10,10),
                Agent("C",caps,True,True,None),
                Agent("D",caps,True,True,0),
                Agent("E",caps,True,False,90),
                Agent("F",frozenset({"docs"}),True,True,90)]
        result = select(rows, caps)
        self.assertEqual(result["selected"], "A")
        self.assertEqual(set(result["excluded"]), {"B","C","D","E","F"})

    def test_ranking_and_blocked(self):
        caps = frozenset({"code"})
        a = Agent("A",caps,True,True,90,1,1)
        b = Agent("B",caps,True,True,90,9,10)
        self.assertEqual(select([a,b],caps)["selected"],"B")
        self.assertEqual(select([],caps)["state"],"blocked")

    def test_duplicates(self):
        a = Agent("A",frozenset({"code"}),True,True,90)
        with self.assertRaises(ValueError):
            select([a,a],{"code"})


class SentinelTests(unittest.TestCase):
    def setUp(self):
        self.policy = Policy(("src","tests"),frozenset({"read","test"}))

    def test_scope_and_permissions(self):
        self.assertEqual(decide(self.policy,"read","src/a.py")["decision"],"allow")
        self.assertEqual(decide(self.policy,"write","src/a.py")["decision"],"deny")
        self.assertEqual(decide(self.policy,"read","src2/a.py")["decision"],"deny")

    def test_sensitive_and_paths(self):
        for p in ("src/../secret","src/.env.local","src/id_rsa","src/NUL.txt",
                  "src/a.key","src/.git/config","src/a.","src\\a"):
            self.assertEqual(decide(self.policy,"read",p)["decision"],"deny")

    def test_approval_and_unknown(self):
        for action in ("delete","purchase","publish"):
            self.assertEqual(decide(self.policy,action,"src/a.py")["decision"],"approval_required")
        for action in ("credential","permission","shell"):
            self.assertEqual(decide(self.policy,action,"src/a.py")["decision"],"deny")


if __name__ == "__main__":
    unittest.main()
