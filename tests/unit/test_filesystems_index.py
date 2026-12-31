"""
Unit tests for the FileSystemIndex (SQLite WAL store with FTS5).

Tests cover:
- Node insertion and retrieval
- Paginated get_children()
- FTS5 search by name fragment
- Timeline event insert and date-range query
"""

from __future__ import annotations

import os
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.core.filesystems.index import FileSystemIndex
from src.core.filesystems.model import (
    FsNode,
    FsTimestamps,
    NodeKind,
    NodeState,
    Recoverability,
    TimelineEvent,
)


def _make_node(
    node_id: str,
    name: str,
    parent_id: str | None = None,
    state: NodeState = NodeState.ALLOCATED,
) -> FsNode:
    return FsNode(
        node_id=node_id,
        parent_id=parent_id,
        name=name,
        full_path=f"/{name}",
        kind=NodeKind.FILE,
        state=state,
        fs_type="FAT32",
        source_record_id=0,
    )


@pytest.fixture()
def index_path(tmp_path):
    return str(tmp_path / "test.db")


@pytest.fixture()
def idx(index_path):
    with FileSystemIndex(index_path) as db:
        yield db


class TestNodeInsertAndRetrieve:
    def test_insert_and_get_node(self, idx):
        node = _make_node("n1", "hello.txt")
        idx.insert_nodes([node])
        result = idx.get_node("n1")
        assert result is not None
        assert result["name"] == "hello.txt"

    def test_missing_node_returns_none(self, idx):
        assert idx.get_node("does_not_exist") is None

    def test_batch_insert_1000_nodes(self, idx):
        nodes = [_make_node(f"n{i}", f"file_{i:04d}.txt", parent_id="root") for i in range(1000)]
        idx.insert_nodes(nodes)
        # Verify count
        result = idx.get_children("root", limit=100, cursor=0)
        assert len(result) == 100  # first page

    def test_node_state_preserved(self, idx):
        node = _make_node("del1", "deleted.txt", state=NodeState.DELETED)
        idx.insert_nodes([node])
        result = idx.get_node("del1")
        assert result is not None
        assert result["state"] == "DELETED"


class TestPagination:
    def test_get_children_pagination(self, idx):
        nodes = [_make_node(f"n{i}", f"f{i}.txt", parent_id="dir1") for i in range(50)]
        idx.insert_nodes(nodes)

        page1 = idx.get_children("dir1", limit=20, cursor=0)
        page2 = idx.get_children("dir1", limit=20, cursor=20)
        page3 = idx.get_children("dir1", limit=20, cursor=40)

        assert len(page1) == 20
        assert len(page2) == 20
        assert len(page3) == 10

        all_names = [r["name"] for r in page1 + page2 + page3]
        assert len(set(all_names)) == 50  # no duplicates

    def test_empty_directory_returns_empty(self, idx):
        result = idx.get_children("nonexistent_parent", limit=10, cursor=0)
        assert result == []

    def test_root_children(self, idx):
        nodes = [
            _make_node("a", "alpha.txt", parent_id=None),
            _make_node("b", "beta.txt", parent_id=None),
        ]
        idx.insert_nodes(nodes)
        # get_children with parent_id=None returns root-level nodes
        result = idx.get_children(None, limit=10, cursor=0)
        assert len(result) >= 2


class TestFts5Search:
    def test_search_by_exact_name(self, idx):
        nodes = [
            _make_node("s1", "document.pdf", parent_id="root"),
            _make_node("s2", "photo.jpg", parent_id="root"),
            _make_node("s3", "spreadsheet.xlsx", parent_id="root"),
        ]
        idx.insert_nodes(nodes)
        results = idx.search_nodes("document")
        assert any(r["name"] == "document.pdf" for r in results)

    def test_search_prefix(self, idx):
        nodes = [
            _make_node("p1", "photo2022.jpg"),
            _make_node("p2", "photo2023.jpg"),
            _make_node("p3", "video2022.mp4"),
        ]
        idx.insert_nodes(nodes)
        results = idx.search_nodes("photo")
        names = [r["name"] for r in results]
        assert "photo2022.jpg" in names or "photo2023.jpg" in names

    def test_search_no_match_returns_empty(self, idx):
        nodes = [_make_node("x1", "unrelated.bin")]
        idx.insert_nodes(nodes)
        results = idx.search_nodes("zzzyyyxxx")
        assert results == []


class TestTimelineEvents:
    def test_insert_and_query_timeline(self, idx):
        events = [
            TimelineEvent(
                timestamp="2022-11-01T10:00:00+00:00",
                event_type="CREATE",
                node_id="n1",
                path="/hello.txt",
                reason="File created",
            ),
            TimelineEvent(
                timestamp="2022-11-02T12:00:00+00:00",
                event_type="DELETE",
                node_id="n1",
                path="/hello.txt",
                reason="File deleted",
            ),
        ]
        idx.insert_timeline_events(events)

        results = idx.get_timeline_events(
            from_ts="2022-11-01T00:00:00+00:00",
            to_ts="2022-11-03T00:00:00+00:00",
        )
        assert len(results) == 2

    def test_timeline_date_range_filter(self, idx):
        events = [
            TimelineEvent(
                timestamp="2022-10-01T00:00:00+00:00",
                event_type="CREATE",
                node_id="old",
                path="/old.txt",
                reason="Old event",
            ),
            TimelineEvent(
                timestamp="2023-01-01T00:00:00+00:00",
                event_type="CREATE",
                node_id="new",
                path="/new.txt",
                reason="New event",
            ),
        ]
        idx.insert_timeline_events(events)

        results = idx.get_timeline_events(
            from_ts="2022-11-01T00:00:00+00:00",
            to_ts="2022-12-31T00:00:00+00:00",
        )
        # Neither event falls in this range
        assert len(results) == 0

    def test_timeline_empty_range_returns_empty(self, idx):
        results = idx.get_timeline_events(
            from_ts="2022-01-01T00:00:00+00:00",
            to_ts="2022-01-02T00:00:00+00:00",
        )
        assert results == []

