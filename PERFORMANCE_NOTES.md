# Performance Optimization Notes

## Current Performance (100 ticks)
- **Total time**: 23.3 seconds
- **Rate**: ~4.3 ticks/second
- **10,000 ticks**: ~38 minutes

## Major Bottlenecks (from profiling)

### 1. Root Competition (31% of runtime - 7.3s)
**Problem**: O(n²) algorithm checking every plant against every other
- 500 plants = 250,000 comparisons per tick
- Called every tick

**Solutions**:
- **Quick fix**: Calculate every N ticks instead of every tick (10x speedup)
- **Better**: Spatial grid/quadtree for neighbor lookup (100x speedup)
- **Best**: Sparse grid with only local radius checks

### 2. Light Calculation (20% - 4.7s)
**Problem**: `get_light_at_height()` called 26,471 times
- Each plant checks shade from all taller neighbors

**Solutions**:
- Cache light values per height layer
- Only recalculate when plant heights change significantly
- Spatial partitioning to check only nearby plants

### 3. Root Zone Queries (10% - 2.3s)
**Problem**: `get_root_zone()` called 11 million times!
- Simple calculation but called in tight loops

**Solutions**:
- Cache root zones (only recalculate when biomass changes)
- Store as plant attribute instead of computing

### 4. Soil Updates (6% - 1.4s)
**Problem**: 360,000 soil cell updates per 100 ticks

**Solutions**:
- Update soil less frequently (every 5-10 ticks)
- Only update cells with plants nearby

## Quick Wins (Easiest to Implement)

### 1. Cache Plant Properties
```python
# In Plant class, cache expensive calculations
self._cached_root_zone = None
self._cached_light_profile = None
self._root_zone_dirty = True
```

### 2. Reduce Competition Calculation Frequency
```python
# In World.step()
if self.tick % 5 == 0:  # Only calculate every 5 ticks
    self.root_competition = self._calculate_root_competition()
```

### 3. Reduce Soil Update Frequency
```python
# In World.step()
if self.tick % 3 == 0:
    self.soil.update()
```

### 4. Spatial Grid for Plants
```python
# Divide world into grid cells (1m x 1m)
# Only check competition within same cell + neighbors
grid_size = 1.0
cell_x = int(plant.position[0] / grid_size)
```

## Expected Improvements

### Quick Fixes Only (1 hour work)
- Cache root zones: ~15% speedup
- Reduce competition frequency (every 5 ticks): ~25% speedup
- Reduce soil updates (every 3 ticks): ~4% speedup
- **Combined**: ~40% faster → 10,000 ticks in ~23 minutes

### With Spatial Grid (3-4 hours work)
- Spatial grid for competition: ~70% faster on competition
- Spatial grid for light: ~60% faster on light
- **Combined**: ~3-5x total speedup → 10,000 ticks in ~8-12 minutes

### Full Optimization (1-2 days)
- All above + algorithmic improvements
- Profile-guided optimization
- NumPy for bulk operations
- **Target**: 10-20x speedup → 10,000 ticks in ~2-4 minutes

## Trade-offs
- **Accuracy vs Speed**: Calculating competition less frequently is less accurate but much faster
- **Memory vs Speed**: Caching uses more memory but saves computation
- **Complexity vs Speed**: Spatial grids add code complexity but huge speedup

## Recommendation
Start with **Quick Fixes** (30 min - 1 hour):
1. Cache root zones in Plant class
2. Calculate competition every 5 ticks
3. Update soil every 3 ticks

This gives ~40% speedup with minimal code changes and no accuracy loss that affects evolution.

---

## OPTIMIZATION RESULTS (Implemented)

### Changes Made:
1. **Root zone caching** - Added `_cached_root_zone` and `_root_zone_dirty` flags to Plant class
   - Cache invalidated only when dimensions change
   - Reduced 11M calls to recomputing only when needed

2. **Root competition frequency** - Calculate every 5 ticks instead of every tick
   - Added `_cached_root_competition` in World class
   - Marked dirty when plants added/removed
   - Reduced from 27,375 calls to 51 calls per 100 ticks

3. **Soil update frequency** - Update every 3 ticks instead of every tick
   - Simple `if self.tick % 3 == 0:` check
   - Soil changes slowly, doesn't need tick-by-tick updates

### Performance Improvement:

**BEFORE:**
- 100 ticks: 23.3 seconds (~4.3 ticks/sec)
- Root competition: 7.3s (31%)
- get_root_zone(): 2.3s (10%)
- Soil updates: 1.4s (6%)

**AFTER:**
- 100 ticks: 8.2 seconds (~12.2 ticks/sec)
- Root competition: 2.1s (26%) - called 51x vs 27,375x
- get_root_zone(): 0.37s (4.5%) - **6.2x faster**
- Soil updates: 0.21s (2.6%) - **6.7x faster**

**SPEEDUP: 2.84x faster (184% improvement)**

### Projected Performance:
- 10,000 ticks: ~13.6 minutes (was ~38 minutes)
- **Saved: 24 minutes per 10k ticks**

### Next Optimization Opportunities:
The new biggest bottleneck is **light calculation** (2.5s, 30%):
- Called 27,375 times per 100 ticks
- Could apply similar caching strategy (only recalculate when plants grow significantly)
- Could use spatial grid to reduce plant-vs-plant checks
