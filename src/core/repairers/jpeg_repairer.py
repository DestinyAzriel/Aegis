"""
JPEG repairer module
"""

def repair_jpeg(data: bytes) -> bytes:
    """
    Repair a JPEG file with enhanced capabilities.
    
    Args:
        data: JPEG file data
        
    Returns:
        Repaired JPEG data
    """
    # Check if data starts with JPEG signature
    jpeg_signature = b'\xFF\xD8\xFF'
    if not data.startswith(jpeg_signature):
        # Add JPEG signature if missing
        data = jpeg_signature + data
    
    # Ensure data ends with JPEG end marker
    if not data.endswith(b'\xFF\xD9'):
        # Add JPEG end marker if missing
        data = data + b'\xFF\xD9'
    
    # Enhanced repair: Check for common JPEG segment markers and fix if needed
    # This is a simplified version - a full implementation would be much more complex
    repaired_data = bytearray(data)
    
    # Look for common segment markers and ensure they're properly formatted
    i = 2  # Start after the initial FF D8 FF
    while i < len(repaired_data) - 1:
        # Check for segment markers (0xFF followed by another byte)
        if repaired_data[i] == 0xFF and i + 1 < len(repaired_data):
            marker = repaired_data[i + 1]
            # Skip markers that don't have length fields
            if marker not in [0x00, 0x01, 0xD0, 0xD1, 0xD2, 0xD3, 0xD4, 0xD5, 0xD6, 0xD7, 0xD8, 0xD9]:
                # This marker should have a length field
                if i + 3 < len(repaired_data):
                    # Check if length field looks reasonable
                    length = (repaired_data[i + 2] << 8) | repaired_data[i + 3]
                    if length < 2 or length > 65535:  # Unreasonable length
                        # Fix length to a reasonable value (simplified approach)
                        repaired_data[i + 2] = 0x00
                        repaired_data[i + 3] = 0x10  # 16 bytes length
        i += 1
    
    return bytes(repaired_data)