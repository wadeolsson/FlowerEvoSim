import math
import unittest

from FlowerGenetics import Species, compute_species_layout


class TestSpeciesLayout(unittest.TestCase):
    def setUp(self):
        self.root = Species("Aa", parent_id=None, created_tick=0)
        self.child_a = Species("Bb", parent_id=self.root.id, created_tick=1)
        self.child_b = Species("Cc", parent_id=self.root.id, created_tick=2)
        self.grandchild = Species("Dd", parent_id=self.child_a.id, created_tick=3)

        # Populate members to influence layout sizing
        self.root.members = [object()] * 12
        self.child_a.members = [object()] * 6
        self.child_b.members = [object()] * 4
        self.grandchild.members = [object()] * 3

        self.species = [self.root, self.child_a, self.child_b, self.grandchild]

    def test_radii_increase_with_depth(self):
        layout = compute_species_layout(self.species, 800, 600, current_tick=10)
        root_entry = layout[self.root.id]
        child_entry = layout[self.child_a.id]
        grand_entry = layout[self.grandchild.id]

        self.assertAlmostEqual(root_entry["center"][0], 0.0, places=5)
        self.assertAlmostEqual(root_entry["center"][1], 0.0, places=5)

        root_radius = math.hypot(*root_entry["center"])
        child_radius = math.hypot(*child_entry["center"])
        grand_radius = math.hypot(*grand_entry["center"])

        self.assertGreater(child_radius, root_radius)
        self.assertGreater(grand_radius, child_radius)

    def test_nodes_do_not_overlap(self):
        layout = compute_species_layout(self.species, 800, 600, current_tick=10)
        entries = [entry for entry in layout.values() if "species" in entry]
        for i in range(len(entries)):
            for j in range(i + 1, len(entries)):
                a = entries[i]
                b = entries[j]
                distance = math.hypot(
                    a["center"][0] - b["center"][0],
                    a["center"][1] - b["center"][1],
                )
                min_distance = a["radius"] + b["radius"] - 1e-6
                self.assertGreaterEqual(
                    distance,
                    min_distance,
                    msg=f"Nodes {a['species'].id} and {b['species'].id} overlap",
                )


if __name__ == "__main__":
    unittest.main()
