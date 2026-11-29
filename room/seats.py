import sqlite3


def create_seat_table(db: sqlite3.Connection) -> None:
    db.execute('''CREATE TABLE IF NOT EXISTS room_seats (
        room_id TEXT NOT NULL REFERENCES rooms(room_id),
        seat_id TEXT NOT NULL,
        PRIMARY KEY (room_id, seat_id)
    )''')


def register_seats(db, room_id: str, seats: list[str]) -> None:
    if not isinstance(seats, list) or not seats:
        raise ValueError('invalid_seats')
    if any(not isinstance(seat, str) or not seat.strip() for seat in seats):
        raise ValueError('invalid_seats')
    if len(set(seats)) != len(seats):
        raise ValueError('duplicate_seat')
    db.executemany('INSERT INTO room_seats VALUES (?, ?)', [(room_id, seat) for seat in seats])


def require_seat(db, room_id: str, seat_id: str) -> None:
    row = db.execute('SELECT 1 FROM room_seats WHERE room_id = ? AND seat_id = ?',
                     (room_id, seat_id)).fetchone()
    if row is None:
        raise KeyError('unknown_seat')


def list_seats(db, room_id: str) -> tuple[str, ...]:
    rows = db.execute('SELECT seat_id FROM room_seats WHERE room_id = ? ORDER BY seat_id', (room_id,))
    return tuple(row['seat_id'] for row in rows)
