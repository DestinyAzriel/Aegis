"""
AegisRecover Carving Engine Package.
Forensic carving with deep structural validation, unallocated space mapping,
deduplication, bifragment reassembly, and checkpointing.
"""

from src.core.carving.model import CarvedArtifact, ValidationResult
from src.core.carving.signatures import (
    FileSignature,
    SIGNATURE_REGISTRY,
    get_all_signatures,
    get_signature_by_name,
)
from src.core.carving.matcher import MultiPatternMatcher
from src.core.carving.deduplication import CarvingDeduplicator
from src.core.carving.unallocated_map import (
    CarvingMode,
    CarvingRange,
    compute_carving_ranges,
)
from src.core.carving.bifragment import BifragmentCarver
from src.core.carving.engine import CarvingEngine
from src.core.carving.parallel import ParallelCarvingEngine

__all__ = [
    "CarvedArtifact",
    "ValidationResult",
    "FileSignature",
    "SIGNATURE_REGISTRY",
    "get_all_signatures",
    "get_signature_by_name",
    "MultiPatternMatcher",
    "CarvingDeduplicator",
    "CarvingMode",
    "CarvingRange",
    "compute_carving_ranges",
    "BifragmentCarver",
    "CarvingEngine",
    "ParallelCarvingEngine",
]
