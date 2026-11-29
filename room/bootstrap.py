import json
import sqlite3
from contextlib import closing
from pathlib import Path

from edition.catalog import create_clip_table
from edition.recording import create_recording_table, read_recording, register_recording
from handover.archive import create_archive_tables
from listening.orders import create_order_table
from listening.pending import create_pending_table
from listening.receipts import create_receipt_table
from player.advance_requests import create_advance_request_table
from player.earphones import create_connection_tables
from player.play_evidence import create_evidence_tables
from player.play_log import create_performance_tables
from room.opening import create_room_table
from room.program import create_program_table
from room.seats import create_seat_table


def open_store(database) -> sqlite3.Connection:
    connection = sqlite3.connect(database)
    connection.row_factory = sqlite3.Row
    connection.execute('PRAGMA foreign_keys = ON')
    return connection


def initialize_workday_store(database, demo_path=None) -> None:
    with closing(open_store(database)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        create_recording_table(db)
        create_clip_table(db)
        create_room_table(db)
        create_program_table(db)
        create_seat_table(db)
        create_order_table(db)
        create_performance_tables(db)
        create_connection_tables(db)
        create_evidence_tables(db)
        create_advance_request_table(db)
        create_pending_table(db)
        create_receipt_table(db)
        create_archive_tables(db)
        db.execute('''CREATE TABLE IF NOT EXISTS demo_recording (
            marker TEXT PRIMARY KEY,
            recording_id TEXT NOT NULL REFERENCES recordings(recording_id)
        )''')
        if demo_path is not None:
            install_demo_recording(db, demo_path)


def install_demo_recording(db, demo_path) -> None:
    marker = 'workday-v1'
    if db.execute('SELECT 1 FROM demo_recording WHERE marker = ?', (marker,)).fetchone():
        return
    sample = json.loads(Path(demo_path).read_text(encoding='utf-8'))
    if not isinstance(sample, dict) or set(sample) != {'recording_id', 'samples'}:
        raise ValueError('invalid_demo_recording')
    recording_id, samples = sample['recording_id'], sample['samples']
    if not isinstance(recording_id, str) or not recording_id.strip():
        raise ValueError('invalid_recording_id')
    if not isinstance(samples, list) or not samples or any(type(value) is not int for value in samples):
        raise ValueError('invalid_pcm')
    try:
        existing = read_recording(db, recording_id)
    except KeyError:
        register_recording(db, recording_id, samples)
    else:
        if existing.samples != tuple(samples):
            raise ValueError('demo_recording_conflict')
    db.execute('INSERT INTO demo_recording VALUES (?, ?)', (marker, recording_id))
