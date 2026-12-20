import unittest
from conversor_temperatura import *
class TestConversor(unittest.TestCase):
    def test_f_k(self): self.assertAlmostEqual(fahrenheit_para_kelvin(-40),191.15)
    def test_k_f(self): self.assertAlmostEqual(kelvin_para_fahrenheit(191.15),-40)
if __name__ == '__main__': unittest.main()
