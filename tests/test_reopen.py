from tests.http_fixture import WorkdayCase


class ReopenTests(WorkdayCase):
    def test_lost_finish_can_be_read_after_restart(self):
        clip = self.open_sample()
        self.join('甲', 'a1', clip)
        self.assertEqual(self.advance('finish', 2, cut='after_playback_commit', status=202),
                         {'request_id': 'finish', 'status': 'pending'})
        self.workday.restart()
        self.assert_order('a1', 'completed', play_id=10)
        original = self.advance('finish', 2)
        self.assertEqual((original['play_id'], original['position'], original['samples']), (10, 2, [7, 9]))
        self.assertEqual(self.advance('finish', 2), original)
        self.assertEqual(self.advance('fresh', 1)['status'], 'idle')

    def test_before_commit_keeps_original_advance_pending(self):
        clip = self.open_sample()
        self.join('甲', 'a1', clip)
        self.advance('head', 1)
        self.assertEqual(self.advance('finish', 1, cut='before_playback_commit', status=202),
                         {'request_id': 'finish', 'status': 'pending'})
        self.workday.restart()
        self.assert_order('a1', 'pending')
        self.assertEqual(self.advance('finish', 2, status=409), {'error': 'request_mismatch'})
        self.assertEqual(self.advance('fresh', 1, status=409), {'error': 'advance_pending'})
        self.post('/open', status=201, room_id='other', clip_id=clip, seats=['甲'])
        self.join('甲', 'a1', clip, room_id='other')
        self.assertEqual(self.advance('fresh', 2, room_id='other')['samples'], [7, 9])
        self.assert_order('a1', 'completed', room_id='other', play_id=10)
        self.join('乙', 'b1', clip)
        result = self.advance('finish', 1)
        self.assertEqual((result['play_id'], result['start'], result['position'], result['samples']), (10, 1, 2, [9]))
        self.assertEqual(self.advance('finish', 1), result)
        self.assert_order('a1', 'completed', play_id=10)
        self.assert_order('b1', 'owed')
        self.assertEqual(self.advance('fresh', 2)['play_id'], 11)
        self.assert_order('b1', 'completed', play_id=11)

    def test_mixed_seats_and_advance_original_id(self):
        clip = self.open_sample()
        self.join('甲', 'a1', clip)
        self.advance('x1', 1)
        self.join('乙', 'b1', clip)
        self.advance('x2', 1, cut='after_playback_commit', status=202)
        self.workday.restart()
        first = self.assert_order('a1', 'completed', play_id=10)
        self.assert_order('b1', 'owed')
        self.assertEqual(self.advance('x2', 2, status=409), {'error': 'request_mismatch'})
        self.assertEqual(self.advance('x2', 1), {'request_id': 'x2', 'status': 'played', 'play_id': 10,
                                                  'start': 1, 'position': 2, 'finished': True, 'samples': [9]})
        second = self.advance('x3', 2)
        self.assertEqual((second['play_id'], second['start'], second['samples']), (11, 0, [7, 9]))
        self.assert_order('b1', 'completed', play_id=11)
        self.assertEqual(self.query('a1'), first)
        archive = self.post('/seal', room_id='room', request_id='shift')
        self.assertEqual([(row['order_id'], row['play_id']) for row in archive['entries']], [('a1', 10), ('b1', 11)])
