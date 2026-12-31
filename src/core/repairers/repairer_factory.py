"""
Factory for creating appropriate repairers based on file type
"""

from typing import Optional
from .jpeg_repairer import repair_jpeg
from .png_repairer import repair_png
from .docx_repairer import repair_docx
from .sqlite_repairer import repair_sqlite
from .pdf_repairer import repair_pdf
from .zip_repairer import repair_zip

def get_repairer(file_type: str):
    """
    Get appropriate repairer function for file type.
    
    Args:
        file_type: MIME type or file extension
        
    Returns:
        Repair function or None if no repairer available
    """
    repairers = {
        'jpeg': repair_jpeg,
        'jpg': repair_jpeg,
        'image/jpeg': repair_jpeg,
        'png': repair_png,
        'image/png': repair_png,
        'docx': repair_docx,
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document': repair_docx,
        'sqlite': repair_sqlite,
        'application/x-sqlite3': repair_sqlite,
        'pdf': repair_pdf,
        'application/pdf': repair_pdf,
        'zip': repair_zip,
        'application/zip': repair_zip,
    }
    
    # Normalize file type
    file_type = file_type.lower().strip()
    
    # Try exact match
    if file_type in repairers:
        return repairers[file_type]
    
    # Try partial match
    for key, repairer in repairers.items():
        if key in file_type:
            return repairer
    
    return None

def repair_file(data: bytes, file_type: str) -> Optional[bytes]:
    """
    Repair file data based on file type.
    
    Args:
        data: File data
        file_type: MIME type or file extension
        
    Returns:
        Repaired data or None if no repairer available
    """
    repairer = get_repairer(file_type)
    if repairer:
        return repairer(data)
    return None