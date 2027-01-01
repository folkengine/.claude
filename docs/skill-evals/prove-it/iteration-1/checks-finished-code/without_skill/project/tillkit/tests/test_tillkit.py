import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import tillkit


class TipTest(unittest.TestCase):
    def test_tip(self):
        self.assertEqual(tillkit.tip(1000, 10), 100)
        self.assertEqual(tillkit.tip(2000, 15), 300)


class SplitTest(unittest.TestCase):
    def test_even(self):
        self.assertEqual(tillkit.split(900, 3), [300, 300, 300])

    def test_uneven(self):
        self.assertEqual(tillkit.split(100, 3), [33, 33, 34])

    def test_always_adds_up(self):
        for total in range(1, 500):
            for people in range(1, 9):
                self.assertTrue([sum(tillkit.split(total, people)) == total])


if __name__ == "__main__":
    unittest.main()
