import unittest

import pollinators as pol


class DummyBiome:
    def __init__(self):
        self.name = "Test"

    def random_point(self):
        return (0.5, 0.5)

    def jitter_point(self, position, spread=0.03):
        return position


class DummyFlower:
    def __init__(self, biome, color="blue", openness="open", nectar="high", species_id="S1", position=(0.6, 0.6)):
        self.biome = biome
        self.traits = {
            "color": color,
            "openness": openness,
            "nectar": nectar,
        }
        self.alive = True
        self.species_id = species_id
        self.position = position


class TestPollinatorGenome(unittest.TestCase):
    def test_random_genome_valid(self):
        genome = pol.make_random_pollinator_genome()
        self.assertTrue(pol.pollinator_validate_genome(genome))
        traits = pol.decode_pollinator_genome(genome)
        self.assertIn("color_focus", traits)
        self.assertGreater(traits["color_bonus"], 1.0)

    def test_visit_accumulates_nectar(self):
        species = pol.create_default_pollinator_species()[0]
        biome = DummyBiome()
        pollinator = pol.Pollinator(species, biome)
        initial_store = pollinator.nectar_store
        flowers = [DummyFlower(biome, species_id="S1"), DummyFlower(biome, species_id="S1")]
        visit = pollinator.visit(flowers)
        self.assertIsNotNone(visit)
        self.assertGreaterEqual(pollinator.nectar_store, initial_store)

    def test_reproduction_consumes_nectar(self):
        species = pol.create_default_pollinator_species()[0]
        biome = DummyBiome()
        pollinator = pol.Pollinator(species, biome)
        threshold = pollinator.traits["reproduction_threshold"]
        pollinator.nectar_store = threshold * 2.2
        offspring = pollinator.spawn_offspring()
        self.assertGreaterEqual(len(offspring), 1)
        self.assertLess(pollinator.nectar_store, threshold)
        for child in offspring:
            self.assertTrue(pol.pollinator_validate_genome(child.genome))


if __name__ == "__main__":
    unittest.main()
