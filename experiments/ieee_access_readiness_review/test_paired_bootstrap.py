import unittest
from experiments.ieee_access_readiness_review.exploratory_paired_bootstrap_cordeau import bootstrap_median_interval

class PairedBootstrapTests(unittest.TestCase):
    def test_constant_and_reproducible(self):
        self.assertEqual(bootstrap_median_interval([3]*30,42,100),(3,3))
        self.assertEqual(bootstrap_median_interval([0,1,2,3],42,100),bootstrap_median_interval([0,1,2,3],42,100))
    def test_invalid_input(self):
        with self.assertRaises(ValueError):bootstrap_median_interval([],1,100)
        with self.assertRaises(ValueError):bootstrap_median_interval([1],1,0)

if __name__=='__main__':unittest.main()
