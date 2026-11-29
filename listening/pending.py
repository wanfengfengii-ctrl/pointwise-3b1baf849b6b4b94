import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class PendingListening:
    room_id: str
    request_id: str
    order_id: str


def create_pending_table(db: sqlite3.Connection) -> None:
    db.execute('''CREATE TABLE IF NOT EXISTS pending_advances (
        room_id TEXT NOT NULL,
        request_id TEXT NOT NULL,
        PRIMARY KEY (room_id, request_id),
        FOREIGN KEY (room_id, request_id) REFERENCES advance_requests(room_id, request_id)
    )''')
    db.execute('''CREATE TABLE IF NOT EXISTS pending_listening (
        room_id TEXT NOT NULL,
        request_id TEXT NOT NULL,
        order_id TEXT NOT NULL,
        PRIMARY KEY (room_id, request_id, order_id),
        FOREIGN KEY (room_id, request_id) REFERENCES pending_advances(room_id, request_id) ON DELETE CASCADE,
        FOREIGN KEY (room_id, order_id) REFERENCES listening_orders(room_id, order_id)
    )''')


def mark_pending(db, room_id: str, request_id: str, order_ids: set[str]) -> None:
    db.execute('INSERT OR IGNORE INTO pending_advances VALUES (?, ?)', (room_id, request_id))
    db.executemany('INSERT OR IGNORE INTO pending_listening VALUES (?, ?, ?)',
                   [(room_id, request_id, order_id) for order_id in sorted(order_ids)])


def read_pending_orders(db, room_id: str) -> tuple[PendingListening, ...]:
    rows = db.execute('SELECT * FROM pending_listening WHERE room_id = ? ORDER BY request_id, order_id', (room_id,))
    return tuple(PendingListening(**dict(row)) for row in rows)


def read_pending_requests(db, room_id: str) -> tuple[str, ...]:
    rows = db.execute('SELECT request_id FROM pending_advances WHERE room_id = ? ORDER BY rowid', (room_id,))
    return tuple(row['request_id'] for row in rows)


def resolve_pending(db, room_id: str, request_id: str) -> None:
    db.execute('DELETE FROM pending_advances WHERE room_id = ? AND request_id = ?', (room_id, request_id))
