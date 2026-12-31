"""
Reconstruction orchestration module
"""

from typing import List, Dict, Tuple, Optional
from .fragmenter import Fragment
from .signature_db import SignatureDB
from .repairers.repairer_factory import repair_file
import heapq

class ArtifactMetadata:
    """Metadata for a reconstructed artifact."""
    
    def __init__(
        self,
        path: str,
        file_hash: str,
        confidence: float,
        file_type: Optional[str] = None,
        size: Optional[int] = None
    ):
        self.path = path
        self.file_hash = file_hash
        self.confidence = confidence
        self.file_type = file_type
        self.size = size

class Reconstructor:
    """Orchestrates the reconstruction process."""
    
    def __init__(self, signature_db: SignatureDB):
        self.signature_db = signature_db
    
    def reconstruct(
        self,
        fragments: List[Fragment],
        source_path: str
    ) -> List[ArtifactMetadata]:
        """
        Reconstruct artifacts from fragments.
        
        Args:
            fragments: List of fragments to reconstruct
            source_path: Path to the source image or device
            
        Returns:
            List of reconstructed artifacts
        """
        # Group fragments by potential adjacency
        fragment_groups = self._group_adjacent_fragments(fragments)
        
        # Score and rank fragment groups
        scored_groups = self._score_fragment_groups(fragment_groups)
        
        # Reconstruct artifacts from top-scoring groups
        artifacts = []
        from .reader import read_chunk
        
        for score, group in scored_groups:
            if score > 0.4:  # Lowered threshold slightly for better recall
                artifact = self._reconstruct_artifact(group, source_path)
                if artifact:
                    artifacts.append(artifact)
        
        return artifacts

    def _group_adjacent_fragments(
        self,
        fragments: List[Fragment]
    ) -> List[List[Fragment]]:
        """Group adjacent fragments together."""
        if not fragments:
            return []
        
        # Sort fragments by offset
        sorted_fragments = sorted(fragments, key=lambda f: f.offset)
        
        groups = []
        current_group = [sorted_fragments[0]]
        
        for i in range(1, len(sorted_fragments)):
            current_fragment = sorted_fragments[i]
            previous_fragment = sorted_fragments[i-1]
            
            # Check if fragments are adjacent (within a reasonable gap)
            gap = current_fragment.offset - (previous_fragment.offset + previous_fragment.size)
            if gap <= 4096:  # Allow up to 4KB gap for filesystem metadata
                current_group.append(current_fragment)
            else:
                # Start new group
                groups.append(current_group)
                current_group = [current_fragment]
        
        # Add last group
        if current_group:
            groups.append(current_group)
        
        return groups

    def _score_fragment_groups(
        self,
        groups: List[List[Fragment]]
    ) -> List[Tuple[float, List[Fragment]]]:
        """Score fragment groups based on likelihood of containing valid artifacts."""
        scored_groups = []
        
        for group in groups:
            # Calculate average entropy
            entropies = [f.entropy for f in group if f.entropy is not None]
            avg_entropy = sum(entropies) / len(entropies) if entropies else 0.5
            
            # Calculate histogram consistency
            histogram_score = self._calculate_histogram_consistency(group)
            
            # Bonus for having a magic signature in the first fragment
            magic_bonus = 0.3 if group[0].magic_signature else 0.0
            
            # Combine scores (weighted average)
            combined_score = (0.3 * avg_entropy) + (0.4 * histogram_score) + magic_bonus
            
            scored_groups.append((min(1.0, combined_score), group))
        
        # Sort by score (descending)
        return sorted(scored_groups, key=lambda x: x[0], reverse=True)

    def _calculate_histogram_consistency(
        self,
        group: List[Fragment]
    ) -> float:
        """Calculate consistency of byte histograms across fragments."""
        if not group or len(group) < 2:
            return 1.0
        
        histograms = [f.byte_histogram for f in group if f.byte_histogram is not None]
        if not histograms:
            return 0.5
        
        # Calculate average histogram
        avg_histogram = [0.0] * 256
        for histogram in histograms:
            for i in range(256):
                avg_histogram[i] += histogram[i]
        
        for i in range(256):
            avg_histogram[i] /= len(histograms)
        
        # Calculate cosine similarity or simple variance
        total_variance = 0.0
        for histogram in histograms:
            for i in range(256):
                total_variance += (avg_histogram[i] - histogram[i]) ** 2
        
        # Normalize variance
        max_var = len(histograms) * 100000 # Heuristic max
        consistency = 1.0 - (total_variance / max_var)
        
        return max(0.0, min(1.0, consistency))

    def _reconstruct_artifact(
        self,
        group: List[Fragment],
        source_path: str
    ) -> Optional[ArtifactMetadata]:
        """Reconstruct a single artifact from a group of fragments using real bytes."""
        if not group:
            return None
        
        from .reader import read_chunk
        
        # Determine the full range to carve
        start_offset = min(f.offset for f in group)
        end_offset = max(f.offset + f.size for f in group)
        total_size = end_offset - start_offset
        
        try:
            # Read ACTUAL data from source
            combined_data = read_chunk(source_path, start_offset, total_size)
            
            # Identify file type using signature database on the ACTUAL data
            file_type, confidence = self.signature_db.match_signature(combined_data)
            
            # If no signature matches, but we have high entropy, it might be an encrypted file or raw data
            if not file_type and group[0].entropy and group[0].entropy > 0.9:
                file_type = "bin"
                confidence = 0.5
            
            if not file_type:
                return None

            # Attempt to repair the file if it's a known format
            repaired_data = repair_file(combined_data, file_type)
            if repaired_data:
                combined_data = repaired_data
            
            # Create artifact metadata
            import hashlib
            file_hash = hashlib.sha256(combined_data).hexdigest()
            
            return ArtifactMetadata(
                path=f"recovered_{file_hash[:8]}.{file_type}",
                file_hash=file_hash,
                confidence=confidence,
                file_type=file_type,
                size=len(combined_data)
            )
        except Exception as e:
            print(f"Extraction failed at {start_offset}: {e}")
            return None