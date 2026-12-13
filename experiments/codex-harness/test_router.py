import unittest
from router import route

class RouterTests(unittest.TestCase):
    def test_routine(self):
        self.assertEqual(route()["effort"], "medium")
    def test_engineering(self):
        self.assertEqual(route(2, 2, 1)["effort"], "high")
    def test_architecture(self):
        self.assertEqual(route(3, 2, 2)["effort"], "xhigh")
    def test_critical(self):
        self.assertEqual(route(3, 3, 3, 2)["effort"], "max")
    def test_retry(self):
        self.assertEqual(route(failures=2)["effort"], "high")
    def test_impact_floor(self):
        self.assertEqual(route(impact=3)["effort"], "xhigh")
    def test_unknown_quota(self):
        self.assertEqual(route(independent=True)["max_subagents"], 1)
    def test_parallel(self):
        self.assertEqual(route(quota=70, independent=True)["max_subagents"], 2)
    def test_zero_quota(self):
        self.assertEqual(route(quota=0)["state"], "defer")
    def test_low_quota(self):
        self.assertEqual(route(impact=3, quota=10)["state"], "defer")
    def test_approval(self):
        self.assertEqual(route(approval_required=True, quota=90)["max_subagents"], 0)
    def test_invalid(self):
        for kwargs in ({"quota":101}, {"impact":4}, {"failures":-1}, {"quota":True}):
            with self.assertRaises(ValueError):
                route(**kwargs)

if __name__ == "__main__":
    unittest.main()
