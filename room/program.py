import sqlite3
from dataclasses import dataclass

from edition.catalog import PublishedClip, read_frozen_clip


@dataclass(frozen=True)
class RoomProgram:
    room_id: str
    clip: PublishedClip


def create_program_table(db: sqlite3.Connection) -> None:
    db.execute('''CREATE TABLE IF NOT EXISTS room_programs (
        room_id TEXT PRIMARY KEY REFERENCES rooms(room_id),
        clip_id INTEGER NOT NULL REFERENCES clips(clip_id)
    )''')


def bind_program(db, room_id: str, clip_id: int) -> RoomProgram:
    clip = read_frozen_clip(db, clip_id)
    db.execute('INSERT INTO room_programs VALUES (?, ?)', (room_id, clip.clip_id))
    return RoomProgram(room_id, clip)


def read_program(db, room_id: str) -> RoomProgram:
    row = db.execute('SELECT clip_id FROM room_programs WHERE room_id = ?', (room_id,)).fetchone()
    if row is None:
        raise KeyError('unknown_room')
    return RoomProgram(room_id, read_frozen_clip(db, row['clip_id']))
