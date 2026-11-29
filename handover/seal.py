from dataclasses import asdict

from handover.archive import SealedRoom, read_original_seal, store_sealed_room
from handover.entries import build_handover_entries
from handover.readiness import check_seal_readiness
from room.closing import close_room
from room.opening import Conflict


def seal_room(db, room_id: str, request_id: str) -> SealedRoom:
    with db:
        db.execute('BEGIN IMMEDIATE')
        original = read_original_seal(db, room_id, request_id)
        if original is not None:
            return original
        readiness = check_seal_readiness(db, room_id)
        if not readiness.allowed:
            raise Conflict(readiness.reason)
        entries = [asdict(entry) for entry in build_handover_entries(db, room_id)]
        close_room(db, room_id)
        return store_sealed_room(db, room_id, request_id, entries)
