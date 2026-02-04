import math
import random
import unittest

import FlowerGenetics as fg


class TestGenomeSchema(unittest.TestCase):
    def setUp(self):
        random.seed(12345)

    def test_random_genome_valid(self):
        for _ in range(5):
            genome = fg.make_random_genome()
            self.assertEqual(len(genome), fg.GENOME_LENGTH)
            self.assertTrue(fg.validate_genome(genome))

    def test_invalid_genome_detection(self):
        genome = fg.make_random_genome()
        genome_list = list(genome)
        genome_list[0] = "!"
        mutated = "".join(genome_list)
        self.assertFalse(fg.validate_genome(mutated))

    def test_mutation_stays_in_alphabet(self):
        random.seed(42)
        self.assertIn(fg.mutate_allele("H", "H"), fg.LOCUS_ALPHABETS["H"])

    def test_crossover_produces_valid_child(self):
        mom = fg.make_random_genome()
        dad = fg.make_random_genome()
        child = fg.crossover(mom, dad)
        self.assertIsNotNone(child)
        self.assertTrue(fg.validate_genome(child))

    def test_flower_traits(self):
        flower = fg.Flower(genome=fg.make_random_genome())
        self.assertTrue(flower.alive)
        traits = flower.traits
        self.assertIn(traits["color"], {"blue", "violet", "red/purple", "orange", "yellow", "white"})
        self.assertGreaterEqual(traits["height"], 10)
        self.assertLessEqual(traits["height"], 22)
        self.assertIn("seed_dispersal_range", traits)
        self.assertGreater(traits["seed_dispersal_range"], 0.0)
        self.assertIn(traits["root_depth"], {"deep", "moderate", "shallow"})
        self.assertGreater(traits["energy_storage_capacity"], 0.0)
        self.assertGreater(traits["maintenance_cost"], 0.0)
        self.assertGreater(traits["dormancy_ticks"], 0)
        self.assertIn("orientation_factor", traits)
        self.assertIn("storage_partition", traits)
        self.assertIn("repro_priority", traits)

    def test_seed_dispersal_limits_offspring_distance(self):
        random.seed(123)
        registry = fg.SpeciesRegistry()
        biome = fg.default_biomes()[0]
        world = fg.World(
            initial_population=0,
            target_population=0,
            registry=registry,
            biomes=[biome],
            pollinator_species=[],
        )

        genome_chars = list(fg.make_random_genome())
        r_slice = fg.locus_slice("R")
        genome_chars[r_slice] = list("R" * fg.LOCUS_LENGTHS["R"])
        genome = "".join(genome_chars)

        mom = fg.Flower(genome=genome, registry=registry, position=(0.2, 0.5), biome=biome)
        dad = fg.Flower(genome=genome, registry=registry, position=(0.25, 0.45), biome=biome)

        max_range = mom.traits["seed_dispersal_range"]
        random.seed(999)
        child_position = world.resolve_child_position(biome, mom, dad)

        dx = child_position[0] - mom.position[0]
        dy = child_position[1] - mom.position[1]
        distance = math.hypot(dx, dy)
        self.assertLessEqual(distance, max_range + 1e-6)

    def test_flower_energy_state_defaults(self):
        flower = fg.Flower(genome=fg.make_random_genome())
        self.assertEqual(flower.energy, 0.0)
        self.assertGreaterEqual(flower.short_reserve, 0.0)
        self.assertGreaterEqual(flower.long_reserve, 0.0)
        self.assertAlmostEqual(flower.energy_reserve, flower.short_reserve + flower.long_reserve, places=6)
        self.assertGreater(flower.max_reserve, 0.0)
        self.assertGreaterEqual(flower.repro_energy, 0.0)
        self.assertGreaterEqual(flower.stress, 0.0)
        self.assertIsInstance(flower.pending_seeds, list)
        self.assertEqual(flower.life_stage, "seed")
        self.assertEqual(flower.seed_age, 0)

    def test_flower_nectar_cycle(self):
        flower = fg.Flower(genome=fg.make_random_genome(), life_stage="adult")
        start = flower.nectar_store
        provided = flower.provide_nectar(start / 2)
        self.assertAlmostEqual(flower.nectar_store, start - provided, places=6)
        flower.energy = 20.0
        flower.refill_nectar()
        self.assertGreaterEqual(flower.nectar_store, start - provided)


if __name__ == "__main__":
    unittest.main()
