from dataclasses import dataclass

from listening.receipts import list_completed_receipts
from room.program import read_program


@dataclass(frozen=True)
class HandoverEntry:
    seat_id: str
    order_id: str
    play_id: int
    clip_id: int
    recording_id: str
    source_range: tuple[int, int]


def build_handover_entries(db, room_id: str) -> tuple[HandoverEntry, ...]:
    clip = read_program(db, room_id).clip
    receipts = sorted(list_completed_receipts(db, room_id),
                      key=lambda receipt: (receipt.play_id, receipt.seat_id))
    return tuple(HandoverEntry(receipt.seat_id, receipt.order_id, receipt.play_id, receipt.clip_id,
                               clip.recording_id, (clip.start, clip.stop)) for receipt in receipts)
