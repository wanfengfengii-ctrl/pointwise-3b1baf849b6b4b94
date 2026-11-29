from room.opening import Conflict


def close_room(db, room_id: str) -> None:
    result = db.execute("UPDATE rooms SET status = 'closed' WHERE room_id = ? AND status = 'open'", (room_id,))
    if result.rowcount != 1:
        raise Conflict('room_closed')
