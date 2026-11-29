import json
import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class SealedRoom:
    seal_id: int
    room_id: str
    request_id: str
    entries: list[dict]


def create_archive_tables(db: sqlite3.Connection) -> None:
    db.execute('''CREATE TABLE IF NOT EXISTS sealed_rooms (
        seal_id INTEGER PRIMARY KEY,
        room_id TEXT NOT NULL UNIQUE REFERENCES rooms(room_id),
        request_id TEXT NOT NULL,
        entries TEXT NOT NULL
    )''')


def store_sealed_room(db, room_id: str, request_id: str, entries: list[dict]) -> SealedRoom:
    inserted = db.execute('INSERT INTO sealed_rooms(room_id, request_id, entries) VALUES (?, ?, ?)',
                          (room_id, request_id, json.dumps(entries, ensure_ascii=False)))
    return read_seal(db, inserted.lastrowid)


def _sealed_room(row) -> SealedRoom:
    return SealedRoom(row['seal_id'], row['room_id'], row['request_id'], json.loads(row['entries']))


def read_original_seal(db, room_id: str, request_id: str) -> SealedRoom | None:
    row = db.execute('SELECT * FROM sealed_rooms WHERE room_id = ? AND request_id = ?',
                     (room_id, request_id)).fetchone()
    return _sealed_room(row) if row is not None else None


def read_seal(db, seal_id: int) -> SealedRoom:
    row = db.execute('SELECT * FROM sealed_rooms WHERE seal_id = ?', (seal_id,)).fetchone()
    if row is None:
        raise KeyError('unknown_seal')
    return _sealed_room(row)
