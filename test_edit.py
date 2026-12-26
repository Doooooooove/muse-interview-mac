import unittest

import numpy as np

from edit import RATE, two_track_mix


class MixTiming(unittest.TestCase):
    def test_example(self):
        intro = np.ones(8 * RATE)
        main = np.zeros(20 * RATE)
        main[round(9.5 * RATE)] = 1
        mix = two_track_mix(intro, main, 22, 9.5)
        self.assertEqual(len(mix), 30 * RATE)
        for second in [1, 7.6, 10]:
            self.assertAlmostEqual(mix[round(second * RATE)], 0.88)
        self.assertAlmostEqual(mix[round(15.2 * RATE)], 0)
        self.assertEqual(np.argmax(mix[16 * RATE:]) + 16 * RATE, 22 * RATE)

    def test_short_music(self):
        with self.assertRaises(ValueError):
            two_track_mix(np.zeros(8 * RATE), np.zeros(17 * RATE), 22, 9.5)
