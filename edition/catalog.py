import json
import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class PublishedClip:
    clip_id: int
    recording_id: str
    start: int
    stop: int
    samples: tuple[int, ...]


def create_clip_table(db: sqlite3.Connection) -> None:
    db.execute('''CREATE TABLE IF NOT EXISTS clips (
        clip_id INTEGER PRIMARY KEY,
        recording_id TEXT NOT NULL REFERENCES recordings(recording_id),
        sample_start INTEGER NOT NULL,
        sample_stop INTEGER NOT NULL,
        pcm TEXT NOT NULL,
        CHECK (sample_start >= 0 AND sample_stop > sample_start)
    )''')


def store_frozen_clip(db, recording_id, start, stop, samples) -> PublishedClip:
    cursor = db.execute(
        'INSERT INTO clips(recording_id, sample_start, sample_stop, pcm) VALUES (?, ?, ?, ?)',
        (recording_id, start, stop, json.dumps(samples)),
    )
    return PublishedClip(cursor.lastrowid, recording_id, start, stop, samples)


def read_frozen_clip(db, clip_id: int) -> PublishedClip:
    row = db.execute('SELECT * FROM clips WHERE clip_id = ?', (clip_id,)).fetchone()
    if row is None:
        raise KeyError('unknown_clip')
    return PublishedClip(clip_id, row['recording_id'], row['sample_start'], row['sample_stop'],
                         tuple(json.loads(row['pcm'])))
