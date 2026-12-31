"""
ZIP repairer module
"""

def repair_zip(data: bytes) -> bytes:
    """
    Repair a ZIP file with enhanced capabilities.
    
    Args:
        data: ZIP file data
        
    Returns:
        Repaired ZIP data
    """
    # ZIP files start with "PK" signature
    pk_signature = b'PK'
    
    # Check if data starts with ZIP signature
    if not data.startswith(pk_signature):
        # Add ZIP signature if missing
        data = pk_signature + data
    
    # Enhanced repair: Check for basic ZIP structure
    # This is a simplified version - a full implementation would be much more complex
    repaired_data = bytearray(data)
    
    # Look for end of central directory record (signature: PK\x05\x06)
    eocd_signature = b'PK\x05\x06'
    eocd_pos = -1
    
    # Search for EOCD signature from the end of the file
    for i in range(len(repaired_data) - 22, max(-1, len(repaired_data) - 65557), -1):
        if i >= 0 and repaired_data[i:i+4] == eocd_signature:
            eocd_pos = i
            break
    
    # If no EOCD found, add a basic one (simplified approach)
    if eocd_pos == -1 and len(repaired_data) >= 22:
        # Add a minimal EOCD record
        eocd_record = bytearray()
        eocd_record.extend(eocd_signature)  # Signature
        eocd_record.extend([0, 0])  # Number of this disk
        eocd_record.extend([0, 0])  # Number of the disk with the start of the central directory
        eocd_record.extend([0, 0])  # Total number of entries in the central directory on this disk
        eocd_record.extend([0, 0])  # Total number of entries in the central directory
        eocd_record.extend([0, 0, 0, 0])  # Size of the central directory
        eocd_record.extend([0, 0, 0, 0])  # Offset of start of central directory with respect to the starting disk number
        eocd_record.extend([0, 0])  # ZIP file comment length
        
        repaired_data.extend(eocd_record)
    
    return bytes(repaired_data)