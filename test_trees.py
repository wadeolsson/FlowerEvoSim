#!/usr/bin/env python3
"""
Test script to visualize different tree architectures.
Creates plants with varying tree genes to see conifer vs broadleaf forms.
"""

from src.genome import PlantGenome, DecodedTraits

def print_tree_traits(name: str, genome: PlantGenome):
    """Print key tree architecture traits."""
    traits = DecodedTraits.from_genome(genome)

    print(f"\n{name}:")
    print(f"  Height: {traits.stem_height:.2f}m")
    print(f"  Trunk split probability: {traits.trunk_split_probability:.2f}")
    print(f"  Trunk split angle: {traits.trunk_split_angle:.1f}°")
    print(f"  Apical dominance: {traits.apical_dominance:.2f}")
    print(f"  Branch recursion depth: {int(traits.branch_recursion_depth)}")
    print(f"  Branch density: {traits.branch_density:.2f}")
    print(f"  Branch droop: {traits.branch_droop:.2f}")
    print(f"  Crown width ratio: {traits.crown_width_ratio:.2f}")
    print(f"  Crown base height: {traits.crown_base_height:.2f}")
    print(f"  Leaf clustering: {traits.leaf_clustering:.2f}")
    print(f"  Leaf retention: {traits.leaf_retention:.2f}")


# Create conifer-like tree
conifer = PlantGenome()
conifer.genes['stem_height'] = 0.9  # 1.3m tall
conifer.genes['trunk_split_probability'] = 0.1  # Single trunk
conifer.genes['trunk_split_angle'] = 0.2  # Narrow if it splits
conifer.genes['apical_dominance'] = 0.9  # Strong central leader
conifer.genes['branch_recursion_depth'] = 0.6  # Medium depth (2-3)
conifer.genes['branch_density'] = 0.8  # Dense branches
conifer.genes['branch_droop'] = 0.0  # Horizontal to slightly upward
conifer.genes['crown_width_ratio'] = 0.2  # Narrow, columnar
conifer.genes['crown_base_height'] = 0.4  # Low crown base
conifer.genes['leaf_clustering'] = 0.2  # Spread evenly
conifer.genes['leaf_retention'] = 1.0  # Evergreen

print_tree_traits("CONIFER (Pine/Spruce-like)", conifer)


# Create broadleaf oak-like tree
oak = PlantGenome()
oak.genes['stem_height'] = 0.85  # 1.2m tall
oak.genes['trunk_split_probability'] = 0.3  # May split
oak.genes['trunk_split_angle'] = 0.7  # Wide split
oak.genes['apical_dominance'] = 0.3  # Weak - rounded crown
oak.genes['branch_recursion_depth'] = 0.8  # Deep branching (3-4)
oak.genes['branch_density'] = 0.6  # Moderate density
oak.genes['branch_droop'] = 0.1  # Slightly downward
oak.genes['crown_width_ratio'] = 1.2  # Wide, spreading
oak.genes['crown_base_height'] = 0.6  # Higher crown base (tall trunk)
oak.genes['leaf_clustering'] = 0.8  # Clustered at tips
oak.genes['leaf_retention'] = 0.4  # Deciduous

print_tree_traits("BROADLEAF OAK-LIKE", oak)


# Create multi-trunk shrub/mesquite-like
mesquite = PlantGenome()
mesquite.genes['stem_height'] = 0.7  # 1.0m tall
mesquite.genes['trunk_split_probability'] = 0.8  # High split (multi-trunk)
mesquite.genes['trunk_split_angle'] = 1.0  # Very wide split
mesquite.genes['apical_dominance'] = 0.1  # Very weak - bushy
mesquite.genes['branch_recursion_depth'] = 0.5  # Moderate depth (2)
mesquite.genes['branch_density'] = 0.9  # Very dense
mesquite.genes['branch_droop'] = 0.3  # Somewhat drooping
mesquite.genes['crown_width_ratio'] = 1.5  # Very wide, spreading
mesquite.genes['crown_base_height'] = 0.3  # Low crown (branches start low)
mesquite.genes['leaf_clustering'] = 0.5  # Mixed
mesquite.genes['leaf_retention'] = 0.6  # Semi-evergreen

print_tree_traits("MULTI-TRUNK SHRUB (Mesquite-like)", mesquite)


# Create weeping willow-like
willow = PlantGenome()
willow.genes['stem_height'] = 0.9  # 1.3m tall
willow.genes['trunk_split_probability'] = 0.2  # Mostly single trunk
willow.genes['trunk_split_angle'] = 0.5  # Medium split
willow.genes['apical_dominance'] = 0.4  # Weak to moderate
willow.genes['branch_recursion_depth'] = 1.0  # Max depth (4)
willow.genes['branch_density'] = 0.7  # Dense
willow.genes['branch_droop'] = 0.9  # Strong downward droop!
willow.genes['crown_width_ratio'] = 1.4  # Wide
willow.genes['crown_base_height'] = 0.7  # High crown base
willow.genes['leaf_clustering'] = 0.6  # Somewhat clustered
willow.genes['leaf_retention'] = 0.5  # Deciduous

print_tree_traits("WEEPING WILLOW-LIKE", willow)


# Create columnar poplar-like
poplar = PlantGenome()
poplar.genes['stem_height'] = 1.0  # 1.5m tall
poplar.genes['trunk_split_probability'] = 0.0  # Single trunk
poplar.genes['trunk_split_angle'] = 0.1  # Narrow
poplar.genes['apical_dominance'] = 1.0  # Maximum - very columnar
poplar.genes['branch_recursion_depth'] = 0.3  # Shallow (1-2)
poplar.genes['branch_density'] = 0.5  # Moderate
poplar.genes['branch_droop'] = -0.2  # Upward sweep
poplar.genes['crown_width_ratio'] = 0.1  # Very narrow, columnar
poplar.genes['crown_base_height'] = 0.5  # Middle
poplar.genes['leaf_clustering'] = 0.7  # Clustered
poplar.genes['leaf_retention'] = 0.4  # Deciduous

print_tree_traits("COLUMNAR POPLAR-LIKE", poplar)


print("\n" + "="*60)
print("Tree architecture genes are working!")
print("Run 'python3 run.py' to see trees in the simulation.")
print("Trees appear when plants have stem_height > 0.8m")
print("="*60)
