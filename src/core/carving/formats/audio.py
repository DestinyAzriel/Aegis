"""
Audio format structural validators (MP3 frame synchronization).
Validates consecutive MPEG Audio frames to eliminate false-positive header triggers.
"""

from typing import Optional, Dict, Any, Tuple
from src.core.carving.model import ValidationResult
from src.core.media.base import ReadOnlyMedia

# Bitrate tables (kbps) for MPEG-1 and MPEG-2 Layer III
BITRATES_MPEG1_L3 = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0]
BITRATES_MPEG2_L3 = [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0]
SAMPLERATES_MPEG1 = [44100, 48000, 32000, 0]
SAMPLERATES_MPEG2 = [22050, 24000, 16000, 0]


def _parse_mp3_frame_header(h: bytes) -> Optional[Tuple[int, int, int]]:
    """Parse a 4-byte MP3 frame header. Returns (frame_length, bitrate_kbps, samplerate_hz) or None."""
    if len(h) < 4:
        return None
    b0, b1, b2, b3 = h[0], h[1], h[2], h[3]
    # Check 11-bit sync word (0xFFE or 0xFFF)
    if b0 != 0xFF or (b1 & 0xE0) != 0xE0:
        return None

    version_id = (b1 >> 3) & 0x03   # 3=MPEG-1, 2=MPEG-2, 0=MPEG-2.5
    layer = (b1 >> 1) & 0x03        # 1=Layer III, 2=Layer II, 3=Layer I
    if layer != 1:  # Require Layer III for standard MP3
        return None

    bitrate_idx = (b2 >> 4) & 0x0F
    samplerate_idx = (b2 >> 2) & 0x03
    padding = (b2 >> 1) & 0x01

    if bitrate_idx in (0, 15) or samplerate_idx == 3:
        return None

    if version_id == 3:  # MPEG-1
        bitrate = BITRATES_MPEG1_L3[bitrate_idx]
        samplerate = SAMPLERATES_MPEG1[samplerate_idx]
        frame_len = (144 * bitrate * 1000) // samplerate + padding
    elif version_id in (0, 2):  # MPEG-2 / 2.5
        bitrate = BITRATES_MPEG2_L3[bitrate_idx]
        samplerate = SAMPLERATES_MPEG2[samplerate_idx]
        frame_len = (72 * bitrate * 1000) // samplerate + padding
    else:
        return None

    return (frame_len, bitrate, samplerate)


def validate_mp3(
    header_data: bytes,
    media: Optional[ReadOnlyMedia] = None,
    media_offset: int = 0,
    max_size: int = 50 * 1024 * 1024,
) -> ValidationResult:
    """Validate MP3 audio by verifying consecutive synchronized frames."""
    # Handle ID3v2 tag prefix if present
    pos = 0
    buf = bytearray(header_data)
    chunk_size = 65536

    if buf.startswith(b"ID3") and len(buf) >= 10:
        # ID3v2 tag size is encoded in 4 synchsafe 7-bit integers
        tag_size = (
            ((buf[6] & 0x7F) << 21)
            | ((buf[7] & 0x7F) << 14)
            | ((buf[8] & 0x7F) << 7)
            | (buf[9] & 0x7F)
        )
        pos = 10 + tag_size

    # Ensure buffer covers search region
    if pos + 4096 > len(buf):
        if media:
            extra = media.read_at(media_offset + len(buf), (pos + 4096) - len(buf))
            buf.extend(extra)

    consecutive_frames = 0
    first_frame_info = None

    # Search for first valid frame sync
    while pos + 4 <= len(buf):
        parsed = _parse_mp3_frame_header(buf[pos : pos + 4])
        if parsed:
            frame_len, br, sr = parsed
            if not first_frame_info:
                first_frame_info = parsed
            consecutive_frames += 1
            pos += frame_len
            if consecutive_frames >= 4:
                break
        else:
            if consecutive_frames > 0:
                break
            pos += 1

    metadata: Dict[str, Any] = {
        "consecutive_frames": consecutive_frames,
        "sample_rate": first_frame_info[2] if first_frame_info else None,
        "bitrate_kbps": first_frame_info[1] if first_frame_info else None,
    }

    if consecutive_frames >= 3:
        return ValidationResult(
            score=0.92,
            complete=True,
            truncated=False,
            reason=f"Valid MP3 stream ({consecutive_frames}+ verified sync frames at {first_frame_info[1]}kbps)",
            detected_length=pos,
            metadata=metadata,
        )
    else:
        return ValidationResult(
            score=0.1,
            complete=False,
            truncated=False,
            reason="Corrupted MP3: Insufficient consecutive synchronized audio frames (< 3)",
            metadata=metadata,
        )

