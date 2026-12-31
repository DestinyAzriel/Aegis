"""
Preview Generator Module
Handles generation of thumbnails and text previews for recovered artifacts.
"""

import os
import base64
import io
from typing import Dict, Any, Optional, Tuple

class PreviewGenerator:
    """Generates previews for various file types."""
    
    def __init__(self):
        self.supported_images = {'.jpg', '.jpeg', '.png', '.bmp', '.gif', '.webp'}
        self.supported_text = {'.txt', '.log', '.md', '.json', '.xml', '.py', '.js', '.html', '.css', '.csv'}
        
    def generate_preview(self, file_path: str, max_size: int = 1024 * 1024) -> Dict[str, Any]:
        """
        Generate preview data for a file.
        
        Args:
            file_path: Path to the file
            max_size: Maximum file size to process for preview
            
        Returns:
            Dictionary containing preview type and data/content
        """
        if not os.path.exists(file_path):
            return {"type": "error", "content": "File not found"}
            
        try:
            file_size = os.path.getsize(file_path)
            ext = os.path.splitext(file_path)[1].lower()
            
            # Image Preview
            if ext in self.supported_images:
                return self._generate_image_preview(file_path)
                
            # Text Preview
            elif ext in self.supported_text:
                return self._generate_text_preview(file_path, max_chars=2000)
                
            # Binary/Other - Hex Preview
            else:
                return self._generate_hex_preview(file_path)
                
        except Exception as e:
            return {"type": "error", "content": str(e)}

    def _generate_image_preview(self, file_path: str) -> Dict[str, Any]:
        """Generate base64 thumbnail for images."""
        try:
            # Try to import PIL, fallback if not available
            try:
                from PIL import Image
                
                with Image.open(file_path) as img:
                    # Convert to RGB if necessary
                    if img.mode in ('RGBA', 'P'):
                        img = img.convert('RGB')
                        
                    # Resize for thumbnail (max 400x400)
                    img.thumbnail((400, 400))
                    
                    # Save to buffer
                    buffer = io.BytesIO()
                    img.save(buffer, format="JPEG", quality=70)
                    img_str = base64.b64encode(buffer.getvalue()).decode('utf-8')
                    
                    return {
                        "type": "image",
                        "mime": "image/jpeg",
                        "content": f"data:image/jpeg;base64,{img_str}"
                    }
            except ImportError:
                return {"type": "info", "content": "Image preview unavailable (Pillow not installed)"}
                
        except Exception as e:
            return {"type": "error", "content": f"Failed to generate image preview: {str(e)}"}

    def _generate_text_preview(self, file_path: str, max_chars: int = 2000) -> Dict[str, Any]:
        """Generate text content preview."""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                content = f.read(max_chars)
                if len(content) == max_chars:
                    content += "\n... (truncated)"
                
                return {
                    "type": "text",
                    "content": content
                }
        except Exception as e:
            return {"type": "error", "content": f"Failed to read text: {str(e)}"}

    def _generate_hex_preview(self, file_path: str, length: int = 512) -> Dict[str, Any]:
        """Generate hex dump preview for binary files."""
        try:
            with open(file_path, 'rb') as f:
                data = f.read(length)
                
            hex_dump = []
            for i in range(0, len(data), 16):
                chunk = data[i:i+16]
                hex_str = ' '.join(f'{b:02X}' for b in chunk)
                ascii_str = ''.join(chr(b) if 32 <= b <= 126 else '.' for b in chunk)
                hex_dump.append(f"{i:04X}  {hex_str:<48}  {ascii_str}")
                
            return {
                "type": "hex",
                "content": '\n'.join(hex_dump)
            }
        except Exception as e:
            return {"type": "error", "content": f"Failed to read binary: {str(e)}"}
