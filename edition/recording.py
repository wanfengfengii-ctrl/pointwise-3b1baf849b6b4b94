import json
import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class Recording:
    recording_id: str
    samples: tuple[int, ...]


def create_recording_table(db: sqlite3.Connection) -> None:
    db.execute('''CREATE TABLE IF NOT EXISTS recordings (
        recording_id TEXT PRIMARY KEY,
        pcm TEXT NOT NULL
    )''')


def register_recording(db: sqlite3.Connection, recording_id: str, samples: list) -> Recording:
    if not isinstance(recording_id, str) or not recording_id.strip():
        raise ValueError('invalid_recording_id')
    if not isinstance(samples, list) or not samples or any(type(sample) is not int for sample in samples):
        raise ValueError('invalid_pcm')
    cursor = db.execute(
        'INSERT INTO recordings VALUES (?, ?) ON CONFLICT(recording_id) DO NOTHING',
        (recording_id, json.dumps(samples)),
    )
    if cursor.rowcount != 1:
        raise ValueError('recording_exists')
    return Recording(recording_id, tuple(samples))


def read_recording(db: sqlite3.Connection, recording_id: str) -> Recording:
    row = db.execute('SELECT pcm FROM recordings WHERE recording_id = ?', (recording_id,)).fetchone()
    if row is None:
        raise KeyError('unknown_recording')
    return Recording(recording_id, tuple(json.loads(row['pcm'])))
