import sqlite3
from dataclasses import dataclass

from room.opening import Conflict, require_open_room
from room.seats import require_seat


@dataclass(frozen=True)
class ListeningOrder:
    room_id: str
    order_id: str
    seat_id: str
    clip_id: int
    interrupted: bool


def create_order_table(db: sqlite3.Connection) -> None:
    db.execute('''CREATE TABLE IF NOT EXISTS listening_orders (
        room_id TEXT NOT NULL,
        order_id TEXT NOT NULL,
        seat_id TEXT NOT NULL,
        clip_id INTEGER NOT NULL REFERENCES clips(clip_id),
        interrupted INTEGER NOT NULL DEFAULT 0 CHECK (interrupted IN (0, 1)),
        PRIMARY KEY (room_id, order_id),
        FOREIGN KEY (room_id, seat_id) REFERENCES room_seats(room_id, seat_id)
    )''')


def join_listening(db, room_id: str, seat_id: str, clip_id: int, request_id: str) -> tuple[ListeningOrder, bool]:
    try:
        order = find_order(db, room_id, request_id)
    except KeyError:
        room = require_open_room(db, room_id)
        require_seat(db, room_id, seat_id)
        if clip_id != room.clip_id:
            raise Conflict('wrong_program')
        db.execute('INSERT INTO listening_orders(room_id, order_id, seat_id, clip_id) VALUES (?, ?, ?, ?)',
                   (room_id, request_id, seat_id, clip_id))
        return ListeningOrder(room_id, request_id, seat_id, clip_id, False), True
    if (order.seat_id, order.clip_id) != (seat_id, clip_id):
        raise Conflict('request_mismatch')
    return order, False


def find_order(db, room_id: str, order_id: str) -> ListeningOrder:
    row = db.execute('SELECT * FROM listening_orders WHERE room_id = ? AND order_id = ?',
                     (room_id, order_id)).fetchone()
    if row is None:
        raise KeyError('unknown_order')
    return ListeningOrder(room_id, order_id, row['seat_id'], row['clip_id'], bool(row['interrupted']))


def interrupt_order(db, room_id: str, order_id: str) -> None:
    db.execute('UPDATE listening_orders SET interrupted = 1 WHERE room_id = ? AND order_id = ?',
               (room_id, order_id))
