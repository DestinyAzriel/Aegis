"""
Persistent SQLite WAL index store for filesystem trees and forensic timelines.
Enforces streaming batched inserts, covering indexes, and FTS5 full-text name search.
"""

import json
import os
import sqlite3
from typing import List, Optional, Dict, Any, Iterator
from pathlib import Path

from src.core.filesystems.model import (
    FsNode,
    FsTimestamps,
    DataRun,
    NodeKind,
    NodeState,
    Recoverability,
    TimelineEvent,
)


def _fast_timestamps_json(ts: FsTimestamps) -> str:
    """Fast JSON serialization of timestamps without Pydantic reflection overhead."""
    c = ts.created or ""
    m = ts.modified or ""
    a = ts.accessed or ""
    ch = ts.changed or ""
    sa = ts.source_attribute or ""
    return f'{{"created":"{c}","modified":"{m}","accessed":"{a}","changed":"{ch}","source_attribute":"{sa}"}}'


def _fast_runs_json(runs: List[DataRun]) -> str:
    """Fast JSON serialization of DataRun list without Pydantic reflection overhead."""
    if not runs:
        return "[]"
    parts = [
        f'{{"start_byte":{r.start_byte},"length_bytes":{r.length_bytes},"is_sparse":{"true" if r.is_sparse else "false"}}}'
        for r in runs
    ]
    return f"[{','.join(parts)}]"


class FileSystemIndex:
    """
    Forensic database index supporting 10M+ node hierarchies with lazy paging.
    """

    def __init__(self, db_path: str):
        self.db_path = str(Path(db_path).resolve())
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        """Initialize tables, pragmas, covering indexes, and FTS5 table."""
        cur = self._conn.cursor()
        cur.execute("PRAGMA journal_mode = WAL;")
        cur.execute("PRAGMA synchronous = NORMAL;")
        cur.execute("PRAGMA foreign_keys = ON;")

        cur.execute("""
            CREATE TABLE IF NOT EXISTS nodes (
                rowid INTEGER PRIMARY KEY AUTOINCREMENT,
                node_id TEXT UNIQUE NOT NULL,
                parent_id TEXT,
                name TEXT NOT NULL,
                full_path TEXT NOT NULL,
                kind TEXT NOT NULL,
                state TEXT NOT NULL,
                size_bytes INTEGER NOT NULL,
                timestamps_json TEXT NOT NULL,
                data_runs_json TEXT NOT NULL,
                attributes_json TEXT NOT NULL,
                fs_type TEXT NOT NULL,
                source_record_id INTEGER NOT NULL,
                recoverability TEXT NOT NULL,
                notes_json TEXT NOT NULL,
                resident_data BLOB
            );
        """)

        cur.execute("CREATE INDEX IF NOT EXISTS idx_nodes_parent_name ON nodes(parent_id, name);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_nodes_state ON nodes(state);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_nodes_recoverability ON nodes(recoverability);")

        cur.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS nodes_fts USING fts5(
                name,
                full_path,
                content='nodes',
                content_rowid='rowid'
            );
        """)

        # Triggers to keep FTS index synced
        cur.execute("""
            CREATE TRIGGER IF NOT EXISTS nodes_ai AFTER INSERT ON nodes BEGIN
                INSERT INTO nodes_fts(rowid, name, full_path) VALUES (new.rowid, new.name, new.full_path);
            END;
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS timeline (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                event_type TEXT NOT NULL,
                node_id TEXT NOT NULL,
                path TEXT NOT NULL,
                reason TEXT NOT NULL,
                details_json TEXT NOT NULL
            );
        """)
        cur.execute("CREATE INDEX IF NOT EXISTS idx_timeline_ts ON timeline(timestamp);")

        self._conn.commit()

    def begin_bulk_load(self) -> None:
        """Prepare database for high-throughput bulk ingestion by dropping secondary indexes and triggers."""
        cur = self._conn.cursor()
        cur.execute("PRAGMA synchronous = OFF;")
        cur.execute("PRAGMA cache_size = -64000;")
        cur.execute("PRAGMA temp_store = MEMORY;")
        cur.execute("DROP TRIGGER IF EXISTS nodes_ai;")
        cur.execute("DROP INDEX IF EXISTS idx_nodes_parent_name;")
        cur.execute("DROP INDEX IF EXISTS idx_nodes_state;")
        cur.execute("DROP INDEX IF EXISTS idx_nodes_recoverability;")
        self._conn.commit()

    def end_bulk_load(self) -> None:
        """Rebuild secondary indexes and sync FTS5 virtual table after bulk ingestion."""
        cur = self._conn.cursor()
        cur.execute("CREATE INDEX IF NOT EXISTS idx_nodes_parent_name ON nodes(parent_id, name);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_nodes_state ON nodes(state);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_nodes_recoverability ON nodes(recoverability);")
        cur.execute("""
            CREATE TRIGGER IF NOT EXISTS nodes_ai AFTER INSERT ON nodes BEGIN
                INSERT INTO nodes_fts(rowid, name, full_path) VALUES (new.rowid, new.name, new.full_path);
            END;
        """)
        # Populate FTS index from nodes table in one fast bulk query
        cur.execute("""
            INSERT INTO nodes_fts(rowid, name, full_path)
            SELECT rowid, name, full_path FROM nodes
            WHERE rowid NOT IN (SELECT rowid FROM nodes_fts);
        """)
        self._conn.commit()
        cur.execute("PRAGMA synchronous = NORMAL;")

    def insert_node(self, node: FsNode) -> None:
        """Insert a single node."""
        self.insert_nodes_batch([node])

    def insert_raw_batch(self, rows: List[tuple]) -> None:
        """Direct bulk insertion of pre-serialized node tuples for streaming parsers."""
        if not rows:
            return
        cur = self._conn.cursor()
        cur.execute("BEGIN TRANSACTION;")
        query = """
            INSERT INTO nodes (
                node_id, parent_id, name, full_path, kind, state, size_bytes,
                timestamps_json, data_runs_json, attributes_json, fs_type,
                source_record_id, recoverability, notes_json, resident_data
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        cur.executemany(query, rows)
        self._conn.commit()

    def insert_nodes_batch(self, nodes: List[FsNode], fast_bulk: bool = False) -> None:
        """Batch insert nodes inside a single transaction."""
        if not nodes:
            return

        cur = self._conn.cursor()
        cur.execute("BEGIN TRANSACTION;")
        if fast_bulk:
            query = """
                INSERT INTO nodes (
                    node_id, parent_id, name, full_path, kind, state, size_bytes,
                    timestamps_json, data_runs_json, attributes_json, fs_type,
                    source_record_id, recoverability, notes_json, resident_data
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """
        else:
            query = """
                INSERT OR REPLACE INTO nodes (
                    node_id, parent_id, name, full_path, kind, state, size_bytes,
                    timestamps_json, data_runs_json, attributes_json, fs_type,
                    source_record_id, recoverability, notes_json, resident_data
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """
        rows = [
            (
                n.node_id,
                n.parent_id,
                n.name,
                n.full_path,
                n.kind.value,
                n.state.value,
                n.size_bytes,
                _fast_timestamps_json(n.timestamps),
                _fast_runs_json(n.data_runs),
                json.dumps(n.attributes) if n.attributes else "{}",
                n.fs_type,
                n.source_record_id,
                n.recoverability.value,
                json.dumps(n.notes) if n.notes else "[]",
                n.resident_data,
            )
            for n in nodes
        ]
        cur.executemany(query, rows)
        self._conn.commit()

    def insert_timeline_events(self, events: List[TimelineEvent]) -> None:
        """Batch insert timeline events."""
        if not events:
            return
        cur = self._conn.cursor()
        cur.execute("BEGIN TRANSACTION;")
        query = """
            INSERT INTO timeline (timestamp, event_type, node_id, path, reason, details_json)
            VALUES (?, ?, ?, ?, ?, ?);
        """
        rows = [
            (e.timestamp, e.event_type, e.node_id, e.path, e.reason, json.dumps(e.details))
            for e in events
        ]
        cur.executemany(query, rows)
        self._conn.commit()

    def _row_to_node(self, row: sqlite3.Row) -> FsNode:
        """Convert a database row back into an FsNode."""
        ts_dict = json.loads(row["timestamps_json"])
        runs_list = json.loads(row["data_runs_json"])
        attrs_dict = json.loads(row["attributes_json"])
        notes_list = json.loads(row["notes_json"])

        res_data = row["resident_data"] if "resident_data" in row.keys() else None

        return FsNode(
            node_id=row["node_id"],
            parent_id=row["parent_id"],
            name=row["name"],
            full_path=row["full_path"],
            kind=NodeKind(row["kind"]),
            state=NodeState(row["state"]),
            size_bytes=row["size_bytes"],
            timestamps=FsTimestamps(**ts_dict),
            data_runs=[DataRun(**r) for r in runs_list],
            resident_data=res_data,
            attributes=attrs_dict,
            fs_type=row["fs_type"],
            source_record_id=row["source_record_id"],
            recoverability=Recoverability(row["recoverability"]),
            notes=notes_list,
        )

    def get_node(self, node_id: str) -> Optional[FsNode]:
        """Fetch node by node_id."""
        cur = self._conn.cursor()
        cur.execute("SELECT * FROM nodes WHERE node_id = ? LIMIT 1;", (node_id,))
        row = cur.fetchone()
        return self._row_to_node(row) if row else None

    def get_children(
        self,
        parent_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
        state: Optional[str] = None,
        search_query: Optional[str] = None,
    ) -> List[FsNode]:
        """Fetch child nodes with lazy pagination, state filtering, and search."""
        cur = self._conn.cursor()
        clauses = []
        params = []

        if search_query:
            clauses.append("rowid IN (SELECT rowid FROM nodes_fts WHERE nodes_fts MATCH ?)")
            params.append(f"{search_query}*")
        else:
            if parent_id is None:
                clauses.append("parent_id IS NULL")
            else:
                clauses.append("parent_id = ?")
                params.append(parent_id)

        if state:
            clauses.append("state = ?")
            params.append(state)

        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        sql = f"SELECT * FROM nodes {where_sql} ORDER BY kind ASC, name ASC LIMIT ? OFFSET ?;"  # nosec B608
        params.extend([limit, offset])

        cur.execute(sql, params)
        return [self._row_to_node(row) for row in cur.fetchall()]

    def count_nodes(self, state: Optional[str] = None) -> int:
        """Count total nodes, optionally filtered by state."""
        cur = self._conn.cursor()
        if state:
            cur.execute("SELECT COUNT(*) FROM nodes WHERE state = ?;", (state,))
        else:
            cur.execute("SELECT COUNT(*) FROM nodes;")
        return cur.fetchone()[0]

    def get_timeline(
        self,
        from_ts: Optional[str] = None,
        to_ts: Optional[str] = None,
        event_type: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[TimelineEvent]:
        """Query chronological timeline events."""
        cur = self._conn.cursor()
        clauses = []
        params = []

        if from_ts:
            clauses.append("timestamp >= ?")
            params.append(from_ts)
        if to_ts:
            clauses.append("timestamp <= ?")
            params.append(to_ts)
        if event_type:
            clauses.append("event_type = ?")
            params.append(event_type)

        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        sql = f"SELECT * FROM timeline {where_sql} ORDER BY timestamp ASC LIMIT ? OFFSET ?;"  # nosec B608
        params.extend([limit, offset])

        cur.execute(sql, params)
        events = []
        for row in cur.fetchall():
            events.append(TimelineEvent(
                timestamp=row["timestamp"],
                event_type=row["event_type"],
                node_id=row["node_id"],
                path=row["path"],
                reason=row["reason"],
                details=json.loads(row["details_json"]),
            ))
        return events

    def close(self) -> None:
        """Close SQLite database handle."""
        self._conn.close()

    def __enter__(self) -> "FileSystemIndex":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Convenience aliases used by tests and service layer
    # ------------------------------------------------------------------

    def insert_nodes(self, nodes: List[FsNode]) -> None:
        """Alias for insert_nodes_batch for simpler call sites."""
        self.insert_nodes_batch(nodes)

    def get_children(
        self,
        parent_id: Optional[str],
        limit: int = 100,
        cursor: int = 0,
        state: Optional[str] = None,
        search_query: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Paginated children list. ``cursor`` is a row offset.
        Returns plain dicts (suitable for JSON serialisation).
        """
        nodes = self._get_children_nodes(
            parent_id=parent_id,
            limit=limit,
            offset=cursor,
            state=state,
            search_query=search_query,
        )
        return [self._node_to_dict(n) for n in nodes]

    def _get_children_nodes(
        self,
        parent_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
        state: Optional[str] = None,
        search_query: Optional[str] = None,
    ) -> List[FsNode]:
        """Internal: return FsNode list for children."""
        cur = self._conn.cursor()
        clauses = []
        params: List[Any] = []

        if search_query:
            clauses.append("rowid IN (SELECT rowid FROM nodes_fts WHERE nodes_fts MATCH ?)")
            params.append(f"{search_query}*")
        else:
            if parent_id is None:
                clauses.append("parent_id IS NULL")
            else:
                clauses.append("parent_id = ?")
                params.append(parent_id)

        if state:
            clauses.append("state = ?")
            params.append(state)

        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        sql = f"SELECT * FROM nodes {where_sql} ORDER BY kind ASC, name ASC LIMIT ? OFFSET ?;"  # nosec B608
        params.extend([limit, offset])

        cur.execute(sql, params)
        return [self._row_to_node(row) for row in cur.fetchall()]

    def _node_to_dict(self, node: FsNode) -> Dict[str, Any]:
        """Convert FsNode to a plain dict."""
        d = node.model_dump()
        if d.get("resident_data") is not None:
            d["resident_data_len"] = len(d["resident_data"])
            del d["resident_data"]
        return d

    def search_nodes(self, query: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Full-text search across node names and paths. Returns plain dicts."""
        cur = self._conn.cursor()
        try:
            cur.execute(
                "SELECT * FROM nodes WHERE rowid IN "
                "(SELECT rowid FROM nodes_fts WHERE nodes_fts MATCH ?) "
                "LIMIT ?;",
                (f"{query}*", limit),
            )
            return [self._node_to_dict(self._row_to_node(row)) for row in cur.fetchall()]
        except sqlite3.OperationalError:
            return []

    def get_node(self, node_id: str) -> Optional[Dict[str, Any]]:
        """Fetch node by node_id. Returns a plain dict or None."""
        cur = self._conn.cursor()
        cur.execute("SELECT * FROM nodes WHERE node_id = ? LIMIT 1;", (node_id,))
        row = cur.fetchone()
        if row is None:
            return None
        return self._node_to_dict(self._row_to_node(row))

    def get_timeline_events(
        self,
        from_ts: Optional[str] = None,
        to_ts: Optional[str] = None,
        event_type: Optional[str] = None,
        limit: int = 500,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """Query timeline events; returns plain dicts."""
        events = self.get_timeline(
            from_ts=from_ts,
            to_ts=to_ts,
            event_type=event_type,
            limit=limit,
            offset=offset,
        )
        return [e.model_dump() for e in events]

