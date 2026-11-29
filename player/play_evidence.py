import json
import sqlite3
from dataclasses import dataclass

from player.play_log import Performance, read_performance


@dataclass(frozen=True)
class PlaybackEvidence:
    performance: Performance
    seat_ids: tuple[str, ...]


def create_evidence_tables(db: sqlite3.Connection) -> None:
    db.execute('''CREATE TABLE IF NOT EXISTS playback_summaries (
        room_id TEXT NOT NULL,
        play_id INTEGER NOT NULL,
        seats_json TEXT NOT NULL,
        PRIMARY KEY (room_id, play_id),
        FOREIGN KEY (room_id, play_id) REFERENCES performances(room_id, play_id)
    )''')


def commit_finished_evidence(db, play: Performance, connections) -> None:
    seats = [connection.seat_id for connection in connections]
    db.execute('INSERT INTO playback_summaries VALUES (?, ?, ?)',
               (play.room_id, play.play_id, json.dumps(seats)))


def read_playback_evidence(db, room_id: str, play_id: int) -> PlaybackEvidence | None:
    play = read_performance(db, room_id, play_id)
    if play is None or not play.finished:
        return None
    row = db.execute('SELECT seats_json FROM playback_summaries WHERE room_id = ? AND play_id = ?',
                     (room_id, play_id)).fetchone()
    if row is None:
        return None
    return PlaybackEvidence(play, tuple(json.loads(row['seats_json'])))
