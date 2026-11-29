from dataclasses import dataclass

from listening.pending import read_pending_requests
from listening.replay import find_replay_orders
from room.opening import read_room


@dataclass(frozen=True)
class SealReadiness:
    allowed: bool
    reason: str | None = None


def check_seal_readiness(db, room_id: str) -> SealReadiness:
    if read_room(db, room_id).status != 'open':
        return SealReadiness(False, 'room_closed')
    if read_pending_requests(db, room_id):
        return SealReadiness(False, 'listening_pending')
    if find_replay_orders(db, room_id):
        return SealReadiness(False, 'listening_outstanding')
    return SealReadiness(True)
