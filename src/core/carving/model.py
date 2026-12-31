"""
Data models for the AegisRecover carving engine.
Includes structural validation results, carved artifact representations,
and integrity classifications.
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List


@dataclass
class ValidationResult:
    """Outcome of structural validation for a candidate carved file."""
    score: float                      # 0.0 to 1.0 confidence score
    complete: bool                    # True if end-of-file / trailer found intact
    truncated: bool                   # True if file terminates prematurely
    reason: str                       # Plain-language explanation
    detected_length: Optional[int] = None  # Exact resolved byte length if known
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CarvedArtifact:
    """A verified recovered file artifact carved from raw media."""
    offset: int                       # Absolute byte offset on source media
    size: int                         # Total recovered size in bytes
    file_type: str                    # e.g., 'JPEG', 'PDF', 'ZIP', 'DOCX'
    extension: str                    # Normalized file extension e.g., 'jpg', 'pdf'
    mime: str                         # Standard MIME type e.g., 'image/jpeg'
    confidence: float                 # Calculated confidence (0.0 - 1.0)
    sha256: str                       # SHA-256 cryptographic digest
    is_complete: bool = True          # Trailer / structure intact
    is_corrupted: bool = False        # Marked corrupted if structural errors detected
    corruption_reason: Optional[str] = None
    linked_node_id: Optional[str] = None  # Populated if deduplicated against filesystem node
    is_ambiguous: bool = False        # True for short-header formats (e.g. BMP, ICO)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize artifact for API responses and audit chains."""
        return {
            "offset": self.offset,
            "size": self.size,
            "file_type": self.file_type,
            "extension": self.extension,
            "mime": self.mime,
            "confidence": round(self.confidence, 4),
            "sha256": self.sha256,
            "is_complete": self.is_complete,
            "is_corrupted": self.is_corrupted,
            "corruption_reason": self.corruption_reason,
            "linked_node_id": self.linked_node_id,
            "is_ambiguous": self.is_ambiguous,
            "metadata": self.metadata,
        }

