import json
import tempfile
import unittest
from pathlib import Path

import FlowerGenetics as fg
from FlowerGenetics import SpeciesRegistry


class DummyFlower:
    def __init__(self, genome):
        self.genome = genome
        self.species_id = None
        self.alive = True


class TestSpeciesRegistry(unittest.TestCase):
    def test_extinct_species_not_reused(self):
        registry = SpeciesRegistry()

        genome = fg.make_random_genome()
        first = DummyFlower(genome)
        registry.register(first)
        original_species = registry.species[0]

        original_species.is_extinct = True
        original_species.members = []

        registry.current_tick = 5
        successor = DummyFlower(genome)
        registry.register(successor)

        self.assertEqual(len(registry.species), 2)
        new_species = registry.species[1]
        self.assertEqual(new_species.parent_id, original_species.id)
        self.assertEqual(successor.species_id, new_species.id)
        self.assertNotEqual(original_species.id, new_species.id)

    def test_to_newick_contains_metadata(self):
        registry = SpeciesRegistry()
        registry.current_tick = 42

        root_flower = DummyFlower(fg.make_random_genome())
        registry.register(root_flower)
        root_species = registry.species[0]

        child_flower = DummyFlower(fg.make_random_genome())
        registry._create_species(child_flower.genome, parent_species=root_species, flower=child_flower)

        newick = registry.to_newick(include_extinct=True, annotate=True)
        self.assertTrue(newick.strip().endswith(";"))
        self.assertIn("[&&NHX:", newick)
        root_label = root_species.name or root_species.id
        sanitized = ''.join('_' if ch in " []():;," or ch.isspace() else ch for ch in root_label)
        self.assertIn(sanitized, newick)

    def test_export_tree_snapshot_writes_files(self):
        registry = SpeciesRegistry()
        registry.current_tick = 7

        flower_a = DummyFlower(fg.make_random_genome())
        registry.register(flower_a)
        flower_b = DummyFlower(fg.make_random_genome())
        registry._create_species(flower_b.genome, parent_species=registry.species[0], flower=flower_b)

        with tempfile.TemporaryDirectory() as tmpdir:
            result = registry.export_tree_snapshot(directory=tmpdir, basename="unittest")
            newick_path = Path(result["newick"])
            metadata_path = Path(result["metadata"])

            self.assertTrue(newick_path.exists())
            self.assertTrue(metadata_path.exists())

            newick_content = newick_path.read_text().strip()
            self.assertTrue(newick_content.endswith(";"))

            metadata = json.loads(metadata_path.read_text())
            self.assertEqual(metadata.get("tick"), registry.current_tick)
            self.assertGreaterEqual(metadata.get("node_count", 0), 1)


if __name__ == "__main__":
    unittest.main()
