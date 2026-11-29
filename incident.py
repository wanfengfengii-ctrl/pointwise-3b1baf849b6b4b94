import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tests.http_fixture import Workday


CASES = {
    'late': {'a1': ['completed', 10], 'b1': ['owed', None]},
    'mid_swap': {'a1': ['completed', 10], 'b1': ['interrupted', None], 'b2': ['owed', None]},
    'after_swap': {'a1': ['completed', 10], 'b1': ['completed', 10], 'b2': ['owed', None]},
}


def require(actual, expected):
    if actual != expected:
        raise AssertionError(f'expected {expected!r}, got {actual!r}')


def run_case(workday, name):
    post = workday.post
    clip = post('/publish', status=201, recording_id='r1', start=1, stop=3)
    room = {'room_id': 'reading'}
    post('/open', status=201, **room, clip_id=clip['clip_id'], seats=['A', 'B'])

    def join(seat, order):
        post('/join', **room, seat_id=seat, clip_id=clip['clip_id'], request_id=order)

    def swap_seat():
        detach = post('/leave', **room, seat_id='B', order_id='b1', request_id='off-b1')
        join('B', 'b2')
        return detach['play_id'], detach['position']

    join('A', 'a1')
    if name != 'late':
        join('B', 'b1')
    head = post('/advance', **room, request_id='x1', steps=1)
    require((head['play_id'], head['samples'], head['finished']), (10, [7], False))
    if name == 'late':
        join('B', 'b1')

    pending = {'request_id': 'x2', 'status': 'pending'}
    if name == 'mid_swap':
        require(post('/advance', **room, request_id='x2', steps=1, status=202,
                     cut='before_playback_commit'), pending)
        workday.restart()
        check = post('/query', **room, order_id='a1')
        require((check['status'], check['receipt']), ('pending', None))
        require(swap_seat(), (10, 1))
    require(post('/advance', **room, request_id='x2', steps=1, status=202,
                 cut='after_playback_commit'), pending)
    if name == 'after_swap':
        require(swap_seat(), (None, None))
    workday.restart()

    before = {}
    for order in CASES[name]:
        answer = post('/query', **room, order_id=order)
        receipt = answer['receipt']
        if receipt is not None:
            require(receipt['order_id'], order)
        before[order] = [answer['status'], receipt['play_id'] if receipt is not None else None]
    require(post('/advance', **room, request_id='x2', steps=2, status=409), {'error': 'request_mismatch'})
    tail = {'request_id': 'x2', 'status': 'played', 'play_id': 10, 'start': 1, 'position': 2,
            'finished': True, 'samples': [9]}
    for _ in range(2):
        require(post('/advance', **room, request_id='x2', steps=1), tail)
    playback = post('/advance', **room, request_id='x3', steps=2)
    archive = post('/seal', **room, request_id='shift')
    workday.restart()
    require(post('/read_seal', seal_id=archive['seal_id']), archive)
    require(post('/seal', **room, request_id='shift'), archive)
    expected_entries = []
    for order, (status, play_id) in CASES[name].items():
        if status == 'interrupted':
            continue
        expected_entries.append({'order_id': order, 'seat_id': 'A' if order == 'a1' else 'B',
                                 'play_id': play_id if status == 'completed' else 11,
                                 'recording_id': 'r1', 'clip_id': clip['clip_id'], 'source_range': [1, 3]})
    return ({'before': before, 'replay': [playback['status'], playback['play_id'], playback['samples']],
             'entries': archive['entries']},
            {'before': CASES[name], 'replay': ['played', 11, [7, 9]], 'entries': expected_entries})


def main() -> int:
    observed = {}
    matches = []
    for name in CASES:
        with TemporaryDirectory(prefix='yq-incident-') as directory:
            with Workday(Path(directory) / 'workday.sqlite3') as workday:
                actual, expected = run_case(workday, name)
        observed[name] = actual
        matches.append(actual == expected)
        print(json.dumps({'case': name, 'expected': expected, 'actual': actual}, ensure_ascii=False))

    if (observed['late']['before']['b1'] == ['completed', 10]
            and observed['mid_swap']['before']['b2'] == ['completed', 10]
            and observed['after_swap']['before']['b1'] == ['interrupted', None]
            and observed['after_swap']['before']['b2'] == ['completed', 10]
            and all(case['replay'] == ['idle', None, []] for case in observed.values())):
        print('WORKDAY_FALSE_LISTENING_RECEIPT')
    return 0 if all(matches) else 1


if __name__ == '__main__':
    raise SystemExit(main())
