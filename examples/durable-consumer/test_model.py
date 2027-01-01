import itertools
import unittest
from model import EXPECTED, observe


class ModelTests(unittest.TestCase):
    def test_all_compensated_vectors(self):
        vectors = [v for v in itertools.product(range(3), repeat=6) if sum(v) == 6]
        self.assertEqual(len(vectors), 141)
        passing = []
        for vector in vectors:
            effects = [('tenant-1', key, 1) for key, count in zip('ABCDEF', vector) for _ in range(count)]
            state = observe(EXPECTED, effects, [(t, o, a) for t, o, _, a in EXPECTED],
                            [(*effect, True) for effect in effects], 2, 12)
            self.assertEqual((state['reservations'], state['remaining'], state['received']), (6, 2, 12))
            if not state['missing_effects'] and not state['unexpected_effects']:
                passing.append(vector)
        self.assertEqual(passing, [(1,) * 6])

    def test_quantity_tenant_and_substituted_key(self):
        for replacement in [('tenant-1', 'X', 1), ('tenant-2', 'A', 1), ('tenant-1', 'A', 2)]:
            effects = [replacement, *[e[:3] for e in EXPECTED[1:]]]
            state = observe(EXPECTED, effects, [], [], 2, 12)
            self.assertEqual((state['missing_effects'], state['unexpected_effects']), (1, 1))
            self.assertEqual(state['reservations'], 6)


if __name__ == '__main__':
    unittest.main()
