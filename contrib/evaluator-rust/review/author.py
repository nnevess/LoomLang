"""Programs of the author's generator (compare/generate.py, with the grants of random_programs.make)."""
import sys
import harness
sys.path.insert(0, harness.CRATE + "/compare")  # its generate.py now comes before the one here
import random_programs
def make(seed, profile):
    return random_programs.make(seed, profile), "author", "author"
