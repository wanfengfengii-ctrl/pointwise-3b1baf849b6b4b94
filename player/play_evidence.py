import json
import sqlite3
from dataclasses import dataclass

from player.play_log import Performance, read_performance


@dataclass(frozen=True)
class PlaybackEvidence:
    performance: Performance
    order_ids: tuple[str, ...]


def create_evidence_tables(db: sqlite3.Connection) -> None:
    db.execute('''CREATE TABLE IF NOT EXISTS listening_coverage (
        room_id TEXT NOT NULL,
        order_id TEXT NOT NULL,
        play_id INTEGER NOT NULL,
        covered_from INTEGER NOT NULL CHECK (covered_from >= 0),
        PRIMARY KEY (room_id, order_id, play_id),
        FOREIGN KEY (room_id, order_id) REFERENCES listening_orders(room_id, order_id),
        FOREIGN KEY (room_id, play_id) REFERENCES performances(room_id, play_id)
    )''')
    db.execute('''CREATE TABLE IF NOT EXISTS playback_evidence (
        room_id TEXT NOT NULL,
        play_id INTEGER NOT NULL,
        order_ids TEXT NOT NULL,
        PRIMARY KEY (room_id, play_id),
        FOREIGN KEY (room_id, play_id) REFERENCES performances(room_id, play_id)
    )''')


def record_connection_coverage(db, room_id: str, order_id: str, play: Performance | None) -> None:
    """Remember the position at which an order started listening to the active playback."""
    if play is None:
        return
    db.execute('''INSERT OR IGNORE INTO listening_coverage VALUES (?, ?, ?, ?)''',
               (room_id, order_id, play.play_id, play.position))


def record_play_start_coverage(db, play: Performance, connections) -> None:
    """Orders already connected when a playback starts hear it from the first sample."""
    db.executemany('''INSERT OR IGNORE INTO listening_coverage VALUES (?, ?, ?, 0)''',
                   [(play.room_id, connection.order_id, play.play_id) for connection in connections])


def commit_finished_evidence(db, play: Performance, connections) -> None:
    """At finish, keep only orders that were continuously connected from the first sample."""
    still_connected = {connection.order_id for connection in connections}
    rows = db.execute('''SELECT order_id FROM listening_coverage
        WHERE room_id = ? AND play_id = ? AND covered_from = 0''', (play.room_id, play.play_id))
    order_ids = sorted(row['order_id'] for row in rows if row['order_id'] in still_connected)
    db.execute('INSERT INTO playback_evidence VALUES (?, ?, ?)',
               (play.room_id, play.play_id, json.dumps(order_ids)))


def read_playback_evidence(db, room_id: str, play_id: int) -> PlaybackEvidence | None:
    play = read_performance(db, room_id, play_id)
    if play is None or not play.finished:
        return None
    row = db.execute('SELECT order_ids FROM playback_evidence WHERE room_id = ? AND play_id = ?',
                     (room_id, play_id)).fetchone()
    if row is None:
        return None
    return PlaybackEvidence(play, tuple(json.loads(row['order_ids'])))
