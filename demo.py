import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tests.http_fixture import Workday


def require(actual, expected):
    if actual != expected:
        raise AssertionError(f'expected {expected!r}, got {actual!r}')


def run_workday(workday: Workday) -> dict:
    post = workday.post
    require(post('/publish', status=400, recording_id='r1', start=1, stop=4), {'error': 'invalid_sample_range'})
    preview = post('/preview', recording_id='r1', start=1, stop=3)
    clip = post('/publish', status=201, recording_id='r1', start=1, stop=3)
    require(clip, {**preview, 'clip_id': 1})
    room_id, clip_id = 'morning', clip['clip_id']
    post('/open', status=201, room_id=room_id, clip_id=clip_id, seats=['甲', '乙'])
    opening = {'room_id': room_id, 'seat_id': '甲', 'clip_id': clip_id, 'request_id': 'a1'}
    first_join = post('/join', **opening)
    require(post('/join', **opening), first_join)
    head = post('/advance', room_id=room_id, request_id='x1', steps=1)
    post('/join', room_id=room_id, seat_id='乙', clip_id=clip_id, request_id='b1')
    tail_request = {'room_id': room_id, 'request_id': 'x2', 'steps': 1}
    require(post('/advance', status=202, cut='after_playback_commit', **tail_request),
            {'request_id': 'x2', 'status': 'pending'})
    workday.restart()
    recovered = [post('/query', room_id=room_id, order_id=order) for order in ('a1', 'b1')]
    tail = post('/advance', **tail_request)
    require(post('/advance', **tail_request), tail)
    require(post('/seal', status=409, room_id=room_id, request_id='shift'), {'error': 'listening_outstanding'})
    replay = post('/advance', room_id=room_id, request_id='x3', steps=2)
    require(post('/advance', room_id=room_id, request_id='idle', steps=1)['status'], 'idle')
    archive = post('/seal', room_id=room_id, request_id='shift')
    post('/publish', status=201, recording_id='r1', start=0, stop=1)
    workday.restart()
    archived = post('/read_seal', seal_id=archive['seal_id'])
    require(archived, archive)
    require(post('/seal', room_id=room_id, request_id='shift'), archive)

    expected = {'preview': [7, 9], 'first_output': [7], 'last_output': [9], 'last_position': 2,
                'before_replay': [['a1', 'completed', 10], ['b1', 'owed', None]],
                'replay_id': 11, 'replay_samples': [7, 9]}
    actual = {'preview': preview['samples'], 'first_output': head['samples'], 'last_output': tail['samples'],
              'last_position': tail['position'],
              'before_replay': [[order['order_id'], order['status'],
                                 order['receipt']['play_id'] if order['receipt'] else None] for order in recovered],
              'replay_id': replay['play_id'], 'replay_samples': replay['samples']}
    downstream_expected = [
        {'seat_id': '甲', 'order_id': 'a1', 'play_id': 10, 'clip_id': 1, 'recording_id': 'r1', 'source_range': [1, 3]},
        {'seat_id': '乙', 'order_id': 'b1', 'play_id': 11, 'clip_id': 1, 'recording_id': 'r1', 'source_range': [1, 3]},
    ]
    require(actual, expected)
    require(archived['entries'], downstream_expected)
    return {'case_id': 'v5.mixed_seats',
            'input': {'recording': 'r1', 'source_pcm': [5, 7, 9], 'range': [1, 3],
                      'events': ['a1接通', 'x1出样一拍', 'b1接通', 'x2出样一拍后失答', '重开查单', 'x3补播', '封册重开']},
            'expected': expected, 'actual': actual, 'downstream_expected': downstream_expected,
            'downstream_actual': archived['entries'],
            'code_paths': ['edition/trim.py', 'player/transport.py', 'player/play_evidence.py',
                           'listening/coverage.py', 'listening/replay.py', 'handover/entries.py', 'handover/archive.py'],
            'oracle': '手算 r1 的下标 1 和 2 为 7 和 9。a1 覆盖实播 10 的两个样本，b1 当遍只收到 9，故 b1 用下一完整实播 11 入册。'}


def main() -> None:
    with TemporaryDirectory(prefix='yq-demo-') as directory:
        with Workday(Path(directory) / 'workday.sqlite3') as workday:
            scenario = run_workday(workday)
    print('POINTWISE_SCENARIO ' + json.dumps(scenario, ensure_ascii=False, separators=(',', ':')))


if __name__ == '__main__':
    main()
