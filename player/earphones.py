import sqlite3
from dataclasses import asdict, dataclass

from player.play_log import read_current_performance
from room.opening import Conflict


@dataclass(frozen=True)
class Connection:
    room_id: str
    seat_id: str
    order_id: str


@dataclass(frozen=True)
class Disconnection:
    room_id: str
    request_id: str
    seat_id: str
    order_id: str
    play_id: int | None
    position: int | None


def create_connection_tables(db: sqlite3.Connection) -> None:
    db.execute('''CREATE TABLE IF NOT EXISTS connections (
        room_id TEXT NOT NULL,
        seat_id TEXT NOT NULL,
        order_id TEXT NOT NULL,
        PRIMARY KEY (room_id, seat_id),
        FOREIGN KEY (room_id, seat_id) REFERENCES room_seats(room_id, seat_id),
        FOREIGN KEY (room_id, order_id) REFERENCES listening_orders(room_id, order_id)
    )''')
    db.execute('''CREATE TABLE IF NOT EXISTS detach_requests (
        room_id TEXT NOT NULL REFERENCES rooms(room_id),
        request_id TEXT NOT NULL,
        seat_id TEXT NOT NULL,
        order_id TEXT NOT NULL,
        play_id INTEGER,
        position INTEGER,
        PRIMARY KEY (room_id, request_id),
        FOREIGN KEY (room_id, order_id) REFERENCES listening_orders(room_id, order_id)
    )''')


def attach_earphone(db, room_id: str, seat_id: str, order_id: str) -> Connection:
    cursor = db.execute('INSERT INTO connections VALUES (?, ?, ?) ON CONFLICT(room_id, seat_id) DO NOTHING',
                        (room_id, seat_id, order_id))
    if cursor.rowcount != 1:
        raise Conflict('seat_connected')
    return Connection(room_id, seat_id, order_id)


def detach_earphone(db, room_id: str, seat_id: str, order_id: str, request_id: str) -> tuple[dict, bool]:
    original = db.execute('SELECT * FROM detach_requests WHERE room_id = ? AND request_id = ?',
                          (room_id, request_id)).fetchone()
    if original is not None:
        if (original['seat_id'], original['order_id']) != (seat_id, order_id):
            raise Conflict('request_mismatch')
        return dict(original), False
    play = read_current_performance(db, room_id)
    cursor = db.execute('DELETE FROM connections WHERE room_id = ? AND seat_id = ? AND order_id = ?',
                        (room_id, seat_id, order_id))
    if cursor.rowcount != 1:
        raise Conflict('connection_mismatch')
    result = Disconnection(room_id, request_id, seat_id, order_id,
                           play.play_id if play else None, play.position if play else None)
    values = asdict(result)
    db.execute('''INSERT INTO detach_requests VALUES
        (:room_id, :request_id, :seat_id, :order_id, :play_id, :position)''', values)
    return values, True


def read_connections(db, room_id: str) -> tuple[Connection, ...]:
    rows = db.execute('SELECT * FROM connections WHERE room_id = ? ORDER BY seat_id', (room_id,))
    return tuple(Connection(**dict(row)) for row in rows)
