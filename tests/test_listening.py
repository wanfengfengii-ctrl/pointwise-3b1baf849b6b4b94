from tests.http_fixture import WorkdayCase


class ListeningTests(WorkdayCase):
    def test_two_seats_share_a_play(self):
        clip = self.open_sample()
        self.join('甲', 'a1', clip)
        self.join('乙', 'b1', clip)
        self.assertEqual(self.advance('first', 2), {'status': 'played', 'request_id': 'first', 'play_id': 10,
                                                     'start': 0, 'position': 2, 'finished': True, 'samples': [7, 9]})
        self.assert_order('a1', 'completed', play_id=10)
        self.assert_order('b1', 'completed', play_id=10)
        self.assertEqual(self.advance('next', 2)['status'], 'idle')

    def test_room_identity(self):
        clip = self.open_sample()
        alternative = self.post('/publish', status=201, recording_id='r1', start=0, stop=1)['clip_id']
        self.assertEqual(self.post('/open', status=409, room_id='room', clip_id=alternative, seats=['丙']),
                         {'error': 'room_exists'})
        self.post('/open', status=404, room_id='other', clip_id=100, seats=['丙'])
        self.post('/open', status=400, room_id='other', clip_id=clip, seats=['丙', '丙'])
        self.post('/room', status=404, room_id='other')
        self.assertEqual(self.join('甲', 'check', alternative, status=409), {'error': 'wrong_program'})
        self.assertEqual(self.join('丙', 'check', clip, status=404), {'error': 'unknown_seat'})
        self.join('甲', 'check', clip)
        self.assertEqual(self.advance('play', 2)['samples'], [7, 9])

    def test_join_retry(self):
        clip = self.open_sample()
        first = self.join('甲', 'a1', clip)
        self.assertEqual(self.join('甲', 'a1', clip), first)
        self.assertEqual(self.join('乙', 'a1', clip, status=409), {'error': 'request_mismatch'})
        self.assertEqual(self.join('甲', 'extra', clip, status=409), {'error': 'seat_connected'})
        self.query('extra', status=404)
        self.leave('甲', 'a1', 'leave')
        self.assertEqual(self.join('甲', 'a1', clip)['status'], 'interrupted')
        self.assertEqual(self.advance('idle', 2)['status'], 'idle')
        self.assertEqual(self.join('甲', 'extra', clip)['status'], 'owed')

    def test_sample_steps(self):
        clip = self.open_sample()
        idle = self.advance('idle', 1)
        self.assertEqual(idle, {'request_id': 'idle', 'status': 'idle', 'play_id': None, 'start': None,
                                'position': None, 'finished': False, 'samples': []})
        self.join('甲', 'a1', clip)
        self.assertEqual(self.advance('idle', 1), idle)
        for invalid in [0, -1, 1.0, True, '1', None]:
            with self.subTest(invalid=invalid):
                self.assertEqual(self.advance('first', invalid, status=400), {'error': 'invalid_steps'})
        first = self.advance('first', 1)
        self.assertEqual((first['play_id'], first['start'], first['position'], first['samples'], first['finished']),
                         (10, 0, 1, [7], False))
        last = self.advance('last', 10**25)
        self.assertEqual((last['play_id'], last['start'], last['position'], last['samples'], last['finished']),
                         (10, 1, 2, [9], True))
        self.assertEqual(self.advance('last', 10**25), last)
        self.assert_order('a1', 'completed', play_id=10)
        self.assertEqual(self.advance('new', 1)['status'], 'idle')

    def test_late_seat_needs_replay(self):
        clip = self.open_sample()
        self.join('甲', 'a1', clip)
        self.assertEqual(self.advance('head', 1)['samples'], [7])
        self.join('乙', 'b1', clip)
        self.assertEqual(self.advance('tail', 1)['samples'], [9])
        first = self.assert_order('a1', 'completed', play_id=10)
        self.assert_order('b1', 'owed')
        replay = self.advance('replay', 2)
        self.assertEqual((replay['play_id'], replay['samples']), (11, [7, 9]))
        self.assert_order('b1', 'completed', play_id=11)
        self.assertEqual(self.query('a1'), first)

    def test_rejoin_does_not_join_two_partial_plays(self):
        clip = self.open_sample()
        self.join('甲', 'a1', clip)
        self.join('乙', 'b1', clip)
        self.advance('head', 1)
        cut = self.leave('乙', 'b1', 'leave-old')
        self.assertEqual((cut['play_id'], cut['position']), (10, 1))
        self.join('乙', 'b2', clip)
        self.assertEqual(self.leave('乙', 'b1', 'leave-old'), cut)
        self.assertEqual(self.leave('乙', 'b2', 'leave-old', status=409), {'error': 'request_mismatch'})
        self.assertEqual(self.leave('乙', 'b1', 'stale', status=409), {'error': 'connection_mismatch'})
        self.advance('tail', 1)
        self.assert_order('a1', 'completed', play_id=10)
        self.assert_order('b1', 'interrupted')
        self.assert_order('b2', 'owed')
        self.assertEqual(self.advance('whole', 2)['play_id'], 11)
        self.assert_order('b2', 'completed', play_id=11)
        self.assert_order('b1', 'interrupted')
        self.assertEqual(self.query('unknown', status=404), {'error': 'unknown_order'})

    def test_replay_after_prior_receipt(self):
        clip = self.open_sample()
        self.join('乙', 'b0', clip)
        self.advance('prior', 2)
        first = self.assert_order('b0', 'completed', play_id=10)
        self.leave('乙', 'b0', 'off-zero')
        self.join('乙', 'b1', clip)
        self.join('甲', 'a1', clip)
        self.advance('head', 1)
        self.leave('乙', 'b1', 'off-one')
        self.join('乙', 'b2', clip)
        self.leave('乙', 'b1', 'stale', status=409)
        self.advance('tail', 1)
        self.assert_order('a1', 'completed', play_id=11)
        self.assert_order('b2', 'owed')
        self.assertEqual(self.advance('whole', 2)['play_id'], 12)
        self.assert_order('b2', 'completed', play_id=12)
        self.assertEqual(self.query('b0'), first)

    def test_active_play_can_finish_after_disconnection(self):
        clip = self.open_sample()
        self.join('甲', 'a1', clip)
        self.advance('head', 1)
        self.leave('甲', 'a1', 'off')
        result = self.advance('tail', 2)
        self.assertEqual((result['play_id'], result['finished'], result['samples']), (10, True, [9]))
        self.assert_order('a1', 'interrupted')
        self.assertEqual(self.advance('idle', 1)['status'], 'idle')
        self.assertEqual(self.post('/seal', room_id='room', request_id='seal')['entries'], [])
