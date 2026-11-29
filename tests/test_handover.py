from contextlib import closing

from room.bootstrap import open_store
from tests.http_fixture import WorkdayCase


class HandoverTests(WorkdayCase):
    def test_outstanding_listening_blocks_seal(self):
        clip = self.open_sample()
        self.join('甲', 'a1', clip)
        self.assertEqual(self.post('/seal', status=409, room_id='room', request_id='shift'),
                         {'error': 'listening_outstanding'})
        self.assertEqual(self.post('/room', room_id='room')['status'], 'open')
        self.post('/read_seal', status=404, seal_id=1)
        self.advance('complete', 2)
        archive = self.post('/seal', room_id='room', request_id='shift')
        self.assertEqual(archive['entries'][0]['order_id'], 'a1')

    def test_pending_without_connections_blocks_seal(self):
        clip = self.open_sample()
        self.join('甲', 'a1', clip)
        self.advance('finish', 2, cut='after_playback_commit', status=202)
        self.leave('甲', 'a1', 'off')
        self.assertEqual(self.join('甲', 'a1', clip)['status'], 'pending')
        self.assertEqual(self.post('/seal', status=409, room_id='room', request_id='shift'),
                         {'error': 'listening_pending'})
        self.assertEqual(self.post('/room', room_id='room')['status'], 'open')
        self.post('/read_seal', status=404, seal_id=1)
        self.assert_order('a1', 'completed', play_id=10)
        result = self.post('/seal', room_id='room', request_id='shift')
        self.assertEqual([(entry['order_id'], entry['play_id']) for entry in result['entries']], [('a1', 10)])

    def test_closed_room_archive_survives_restart(self):
        clip = self.open_sample(seats=['B', 'A'])
        self.join('B', 'b1', clip)
        self.join('A', 'a1', clip)
        self.advance('play-one', 2)
        self.leave('A', 'a1', 'off')
        self.join('A', 'a2', clip)
        self.advance('play-two', 2)
        seal = self.post('/seal', room_id='room', request_id='shift')
        expected = [
            {'seat_id': 'A', 'order_id': 'a1', 'play_id': 10, 'clip_id': clip, 'recording_id': 'r1', 'source_range': [1, 3]},
            {'seat_id': 'B', 'order_id': 'b1', 'play_id': 10, 'clip_id': clip, 'recording_id': 'r1', 'source_range': [1, 3]},
            {'seat_id': 'A', 'order_id': 'a2', 'play_id': 11, 'clip_id': clip, 'recording_id': 'r1', 'source_range': [1, 3]},
        ]
        self.assertEqual(seal['entries'], expected)
        self.assertEqual(self.post('/room', room_id='room')['status'], 'closed')
        self.assertEqual(self.join('B', 'b2', clip, status=409), {'error': 'room_closed'})
        new = self.post('/publish', status=201, recording_id='r1', start=0, stop=1)
        self.assertNotEqual(new['clip_id'], clip)
        self.assertEqual(new['samples'], [5])
        self.workday.restart()
        self.assertEqual(self.post('/read_seal', seal_id=seal['seal_id']), seal)
        self.assertEqual(self.post('/seal', room_id='room', request_id='shift'), seal)
        self.assertEqual(self.post('/read_seal', status=404, seal_id=999), {'error': 'unknown_seal'})
        self.assertEqual(self.post('/seal', status=409, room_id='room', request_id='another'), {'error': 'room_closed'})

    def test_seal_atomicity(self):
        clip = self.open_sample()
        self.join('甲', 'a1', clip)
        self.advance('play', 2)
        with closing(open_store(self.workday.database)) as db, db:
            db.execute('''CREATE TRIGGER unavailable_archive BEFORE INSERT ON sealed_rooms
                BEGIN SELECT RAISE(ABORT, 'archive write failure'); END''')
        self.assertEqual(self.post('/seal', status=500, room_id='room', request_id='shift'), {'error': 'storage_error'})
        self.assertEqual(self.post('/room', room_id='room')['status'], 'open')
        self.post('/read_seal', status=404, seal_id=1)
        self.assert_order('a1', 'completed', play_id=10)
        with closing(open_store(self.workday.database)) as db, db:
            db.execute('DROP TRIGGER unavailable_archive')
        result = self.post('/seal', room_id='room', request_id='shift')
        self.assertEqual((result['seal_id'], result['entries'][0]['play_id']), (1, 10))
        self.assertEqual(self.post('/room', room_id='room')['status'], 'closed')
