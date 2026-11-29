import json
import sqlite3
from dataclasses import dataclass

from player.sample_clock import validate_step_count
from room.opening import Conflict


@dataclass(frozen=True)
class AdvanceRequest:
    room_id: str
    request_id: str
    steps: int


def create_advance_request_table(db: sqlite3.Connection) -> None:
    db.execute('''CREATE TABLE IF NOT EXISTS advance_requests (
        room_id TEXT NOT NULL REFERENCES rooms(room_id),
        request_id TEXT NOT NULL,
        steps TEXT NOT NULL,
        result TEXT,
        PRIMARY KEY (room_id, request_id)
    )''')


def bind_advance_request(db, room_id: str, request_id: str, steps: int) -> AdvanceRequest:
    count = str(validate_step_count(steps))
    key = (room_id, request_id)
    row = db.execute('SELECT steps FROM advance_requests WHERE room_id = ? AND request_id = ?', key).fetchone()
    if row is None:
        db.execute('INSERT INTO advance_requests VALUES (?, ?, ?, NULL)', (*key, count))
    elif row['steps'] != count:
        raise Conflict('request_mismatch')
    return AdvanceRequest(room_id, request_id, steps)


def read_advance_result(db, room_id: str, request_id: str) -> dict | None:
    row = db.execute('SELECT result FROM advance_requests WHERE room_id = ? AND request_id = ?',
                     (room_id, request_id)).fetchone()
    if row is None or row['result'] is None:
        return None
    return json.loads(row['result'])


def store_advance_result(db, request: AdvanceRequest, result: dict) -> None:
    cursor = db.execute('''UPDATE advance_requests SET result = ?
        WHERE room_id = ? AND request_id = ? AND result IS NULL''',
                        (json.dumps(result), request.room_id, request.request_id))
    if cursor.rowcount != 1:
        raise Conflict('advance_already_committed')
