import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class Performance:
    room_id: str
    play_id: int
    clip_id: int
    length: int
    position: int
    finished: bool


def create_performance_tables(db: sqlite3.Connection) -> None:
    db.execute('''CREATE TABLE IF NOT EXISTS performances (
        room_id TEXT NOT NULL REFERENCES rooms(room_id),
        play_id INTEGER NOT NULL,
        clip_id INTEGER NOT NULL REFERENCES clips(clip_id),
        length INTEGER NOT NULL CHECK (length > 0),
        position INTEGER NOT NULL CHECK (position >= 0 AND position <= length),
        finished INTEGER NOT NULL CHECK (finished IN (0, 1)),
        PRIMARY KEY (room_id, play_id),
        CHECK (finished = 0 OR position = length)
    )''')
    db.execute('''CREATE UNIQUE INDEX IF NOT EXISTS one_active_play_per_room
                ON performances(room_id) WHERE finished = 0''')
    db.execute('''CREATE TABLE IF NOT EXISTS output_spans (
        room_id TEXT NOT NULL,
        play_id INTEGER NOT NULL,
        sample_start INTEGER NOT NULL,
        sample_stop INTEGER NOT NULL CHECK (sample_stop > sample_start),
        PRIMARY KEY (room_id, play_id, sample_start),
        FOREIGN KEY (room_id, play_id) REFERENCES performances(room_id, play_id)
    )''')


def allocate_performance(db, room_id: str, clip_id: int, length: int) -> Performance:
    play_id = db.execute('SELECT COALESCE(MAX(play_id) + 1, 10) FROM performances WHERE room_id = ?',
                         (room_id,)).fetchone()[0]
    db.execute('INSERT INTO performances VALUES (?, ?, ?, ?, 0, 0)', (room_id, play_id, clip_id, length))
    return Performance(room_id, play_id, clip_id, length, 0, False)


def _performance(row) -> Performance | None:
    if row is None:
        return None
    return Performance(row['room_id'], row['play_id'], row['clip_id'], row['length'],
                       row['position'], bool(row['finished']))


def read_current_performance(db, room_id: str) -> Performance | None:
    row = db.execute('SELECT * FROM performances WHERE room_id = ? AND finished = 0', (room_id,)).fetchone()
    return _performance(row)


def read_performance(db, room_id: str, play_id: int) -> Performance | None:
    row = db.execute('SELECT * FROM performances WHERE room_id = ? AND play_id = ?', (room_id, play_id)).fetchone()
    return _performance(row)


def write_output_span(db, play: Performance, start: int, stop: int) -> None:
    if play.finished or not 0 <= start == play.position < stop <= play.length:
        raise ValueError('invalid_output_span')
    db.execute('INSERT INTO output_spans VALUES (?, ?, ?, ?)', (play.room_id, play.play_id, start, stop))
    db.execute('UPDATE performances SET position = ? WHERE room_id = ? AND play_id = ?',
               (stop, play.room_id, play.play_id))


def finish_performance(db, play: Performance) -> None:
    cursor = db.execute('''UPDATE performances SET finished = 1
        WHERE room_id = ? AND play_id = ? AND position = length AND finished = 0''', (play.room_id, play.play_id))
    if cursor.rowcount != 1:
        raise ValueError('unfinished_playback')
