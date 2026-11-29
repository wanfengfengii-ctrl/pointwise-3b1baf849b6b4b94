import json
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory

from room.http_api import serve_workday


DEMO_RECORDING = Path(__file__).resolve().parents[1] / 'examples' / 'workday.json'


class Workday:
    def __init__(self, database: Path):
        self.database = database
        self.server = None
        self.thread = None

    def start(self):
        self.server = serve_workday(self.database, demo_path=DEMO_RECORDING, test_cuts=True)
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={'poll_interval': 0.02}, daemon=True)
        self.thread.start()
        return self

    def stop(self):
        if self.server is None:
            return
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        if self.thread.is_alive():
            raise RuntimeError('workday server did not stop')
        self.server = None
        self.thread = None

    def restart(self):
        self.stop()
        self.start()

    def post(self, path, *, status=200, cut=None, **payload):
        connection = HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        headers = {'Content-Type': 'application/json'}
        if cut is not None:
            headers['X-Workday-Cut'] = cut
        try:
            connection.request('POST', path, json.dumps(payload), headers)
            response = connection.getresponse()
            result = json.loads(response.read())
            if response.status != status:
                raise AssertionError(f'{path}: expected HTTP {status}, got {response.status}: {result!r}')
            return result
        finally:
            connection.close()

    def __enter__(self):
        return self.start()

    def __exit__(self, *_exc):
        self.stop()


class WorkdayCase(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory(prefix='yq-workday-'))
        self.workday = self.enterContext(Workday(Path(directory) / 'workday.sqlite3'))
        self.post = self.workday.post

    def open_sample(self, room_id='room', seats=None):
        clip = self.post('/publish', status=201, recording_id='r1', start=1, stop=3)
        self.post('/open', status=201, room_id=room_id, clip_id=clip['clip_id'],
                  seats=['甲', '乙'] if seats is None else seats)
        return clip['clip_id']

    def join(self, seat_id, request_id, clip_id, *, room_id='room', status=200):
        return self.post('/join', status=status, room_id=room_id, seat_id=seat_id, clip_id=clip_id, request_id=request_id)

    def leave(self, seat_id, order_id, request_id, *, room_id='room', status=200):
        return self.post('/leave', status=status, room_id=room_id, seat_id=seat_id, order_id=order_id, request_id=request_id)

    def advance(self, request_id, steps, *, room_id='room', status=200, cut=None):
        return self.post('/advance', status=status, cut=cut, room_id=room_id, request_id=request_id, steps=steps)

    def query(self, order_id, *, room_id='room', status=200):
        return self.post('/query', status=status, room_id=room_id, order_id=order_id)

    def assert_order(self, order_id, business_status, *, play_id=None, room_id='room'):
        order = self.query(order_id, room_id=room_id)
        self.assertEqual((order['order_id'], order['status']), (order_id, business_status))
        if play_id is None:
            self.assertIsNone(order['receipt'])
        else:
            self.assertEqual(order['receipt']['order_id'], order_id)
            self.assertEqual(order['receipt']['play_id'], play_id)
        return order
