import sqlite3
from dataclasses import asdict, dataclass

from listening.orders import ListeningOrder, find_order
from listening.pending import read_pending_orders


@dataclass(frozen=True)
class ListeningReceipt:
    room_id: str
    order_id: str
    seat_id: str
    clip_id: int
    play_id: int


def create_receipt_table(db: sqlite3.Connection) -> None:
    db.execute('''CREATE TABLE IF NOT EXISTS receipts (
        room_id TEXT NOT NULL,
        order_id TEXT NOT NULL,
        seat_id TEXT NOT NULL,
        clip_id INTEGER NOT NULL REFERENCES clips(clip_id),
        play_id INTEGER NOT NULL,
        PRIMARY KEY (room_id, order_id),
        FOREIGN KEY (room_id, order_id) REFERENCES listening_orders(room_id, order_id),
        FOREIGN KEY (room_id, play_id) REFERENCES performances(room_id, play_id)
    )''')


def issue_first_receipt(db, order: ListeningOrder, play_id: int) -> None:
    db.execute('INSERT INTO receipts VALUES (?, ?, ?, ?, ?) ON CONFLICT(room_id, order_id) DO NOTHING',
               (order.room_id, order.order_id, order.seat_id, order.clip_id, play_id))


def read_first_receipt(db, room_id: str, order_id: str) -> ListeningReceipt | None:
    row = db.execute('SELECT * FROM receipts WHERE room_id = ? AND order_id = ?', (room_id, order_id)).fetchone()
    return ListeningReceipt(**dict(row)) if row is not None else None


def query_listening(db, room_id: str, order_id: str) -> dict:
    order = find_order(db, room_id, order_id)
    receipt = read_first_receipt(db, room_id, order_id)
    if receipt is not None:
        status = 'completed'
    elif any(item.order_id == order_id for item in read_pending_orders(db, room_id)):
        status = 'pending'
    elif order.interrupted:
        status = 'interrupted'
    else:
        status = 'owed'
    return {'room_id': room_id, 'order_id': order_id, 'seat_id': order.seat_id, 'clip_id': order.clip_id,
            'status': status, 'receipt': asdict(receipt) if receipt is not None else None}


def list_completed_receipts(db, room_id: str) -> tuple[ListeningReceipt, ...]:
    rows = db.execute('SELECT * FROM receipts WHERE room_id = ?', (room_id,))
    return tuple(ListeningReceipt(**dict(row)) for row in rows)
