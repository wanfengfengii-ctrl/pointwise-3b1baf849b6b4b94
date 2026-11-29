from dataclasses import asdict, dataclass

from player.advance_requests import AdvanceRequest, read_advance_result, store_advance_result
from player.earphones import read_connections
from player.play_evidence import commit_finished_evidence, record_play_start_coverage
from player.play_log import allocate_performance, finish_performance, read_current_performance, write_output_span
from player.sample_clock import step_samples
from room.opening import require_open_room
from room.program import read_program


class PlaybackReplyLost(Exception):
    pass


@dataclass(frozen=True)
class AdvanceResult:
    request_id: str
    status: str
    play_id: int | None
    start: int | None
    position: int | None
    finished: bool
    samples: list[int]


def advance_playback(db, request: AdvanceRequest, start_orders: set[str], cut: str | None = None) -> AdvanceResult:
    room_id = request.room_id
    with db:
        db.execute('BEGIN IMMEDIATE')
        original = read_advance_result(db, room_id, request.request_id)
        if original is not None:
            return AdvanceResult(**original)
        require_open_room(db, room_id)
        clip = read_program(db, room_id).clip
        play = read_current_performance(db, room_id)
        connections = read_connections(db, room_id)
        if play is None and any(connection.order_id in start_orders for connection in connections):
            play = allocate_performance(db, room_id, clip.clip_id, len(clip.samples))
            record_play_start_coverage(db, play, connections)
        if play is None:
            result = AdvanceResult(request.request_id, 'idle', None, None, None, False, [])
        else:
            step = step_samples(play.position, play.length, request.steps)
            write_output_span(db, play, step.start, step.stop)
            if step.finished:
                finish_performance(db, play)
                commit_finished_evidence(db, play, connections)
            result = AdvanceResult(request.request_id, 'played', play.play_id, step.start, step.stop,
                                   step.finished, list(clip.samples[step.start:step.stop]))
        store_advance_result(db, request, asdict(result))
        if cut == 'before_playback_commit':
            raise PlaybackReplyLost
    if cut == 'after_playback_commit':
        raise PlaybackReplyLost
    return result
