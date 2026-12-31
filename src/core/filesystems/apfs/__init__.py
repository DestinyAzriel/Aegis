"""
APFS filesystem driver stub for AegisRecover.
Raises NotSupportedYet until full APFS support is scheduled.
"""

from typing import Iterator, List, Optional
from src.core.filesystems.base import FileSystem
from src.core.filesystems.model import FsNode
from src.core.media.errors import NotSupportedYet


class APFSFileSystem(FileSystem):
    def probe(self) -> float:
        raise NotSupportedYet("Apple APFS filesystem parser")

    def mount(self) -> None:
        raise NotSupportedYet("Apple APFS filesystem parser")

    def walk(self) -> Iterator[FsNode]:
        raise NotSupportedYet("Apple APFS filesystem parser")

    def get_node(self, node_id: str) -> Optional[FsNode]:
        raise NotSupportedYet("Apple APFS filesystem parser")

    def children(self, parent_id: Optional[str] = None) -> List[FsNode]:
        raise NotSupportedYet("Apple APFS filesystem parser")

    def allocation_bitmap(self) -> Optional[bytes]:
        raise NotSupportedYet("Apple APFS filesystem parser")

