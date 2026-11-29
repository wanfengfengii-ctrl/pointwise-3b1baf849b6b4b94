import sqlite3
from dataclasses import dataclass

from room.program import bind_program, read_program
from room.seats import list_seats, register_seats


class Conflict(Exception):
    pass


@dataclass(frozen=True)
class RoomSession:
    room_id: str
    clip_id: int
    seats: tuple[str, ...]
    status: str


def create_room_table(db: sqlite3.Connection) -> None:
    db.execute('''CREATE TABLE IF NOT EXISTS rooms (
        room_id TEXT PRIMARY KEY,
        status TEXT NOT NULL CHECK (status IN ('open', 'closed'))
    )''')


def open_room(db, room_id: str, clip_id: int, seats: list[str]) -> RoomSession:
    with db:
        db.execute('BEGIN IMMEDIATE')
        inserted = db.execute("INSERT INTO rooms VALUES (?, 'open') ON CONFLICT(room_id) DO NOTHING", (room_id,))
        if inserted.rowcount != 1:
            raise Conflict('room_exists')
        program = bind_program(db, room_id, clip_id)
        register_seats(db, room_id, seats)
        return RoomSession(room_id, program.clip.clip_id, list_seats(db, room_id), 'open')


def read_room(db, room_id: str) -> RoomSession:
    row = db.execute('SELECT status FROM rooms WHERE room_id = ?', (room_id,)).fetchone()
    if row is None:
        raise KeyError('unknown_room')
    program = read_program(db, room_id)
    return RoomSession(room_id, program.clip.clip_id, list_seats(db, room_id), row['status'])


def require_open_room(db, room_id: str) -> RoomSession:
    room = read_room(db, room_id)
    if room.status != 'open':
        raise Conflict('room_closed')
    return room
