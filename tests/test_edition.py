from tests.http_fixture import WorkdayCase


class EditionTests(WorkdayCase):
    def test_publish_keeps_source_slice(self):
        clip = self.post('/publish', status=201, recording_id='r1', start=1, stop=3)
        self.assertEqual(clip, {'clip_id': 1, 'recording_id': 'r1', 'start': 1, 'stop': 3, 'samples': [7, 9]})
        self.post('/publish', status=201, recording_id='r1', start=0, stop=1)
        self.assertEqual(self.post('/clip', clip_id=1), clip)

    def test_preview_matches_publish(self):
        arguments = {'recording_id': 'r1', 'start': 1, 'stop': 3}
        preview = self.post('/preview', **arguments)
        self.assertEqual(preview, {**arguments, 'samples': [7, 9]})
        self.assertEqual(self.post('/clip', status=404, clip_id=1), {'error': 'unknown_clip'})
        self.assertEqual(self.post('/publish', status=201, **arguments), {'clip_id': 1, **preview})

    def test_invalid_slice_has_no_release(self):
        for start, stop in [(1, 4), (1, 1), (-1, 2), (2, 1), (True, 2), (0, 2.0), ('0', 2), (0, None)]:
            for route in ['/preview', '/publish']:
                with self.subTest(route=route, start=start, stop=stop):
                    self.assertEqual(self.post(route, status=400, recording_id='r1', start=start, stop=stop),
                                     {'error': 'invalid_sample_range'})
        self.assertEqual(self.post('/publish', status=404, recording_id='missing', start=0, stop=1),
                         {'error': 'unknown_recording'})
        self.post('/clip', status=404, clip_id=1)
        clip = self.post('/publish', status=201, recording_id='r1', start=1, stop=3)
        self.assertEqual((clip['clip_id'], clip['samples']), (1, [7, 9]))

    def test_seed_repeat_preserves_user_data(self):
        self.post('/recording', status=201, recording_id='user', samples=[4, 0, -2])
        clip = self.post('/publish', status=201, recording_id='user', start=1, stop=3)
        self.assertEqual(clip['samples'], [0, -2])
        room = self.post('/open', status=201, room_id='custom', clip_id=clip['clip_id'], seats=['甲'])
        self.workday.restart()
        sample = self.post('/preview', recording_id='r1', start=0, stop=3)
        self.assertEqual(sample['samples'], [5, 7, 9])
        self.assertEqual(self.post('/clip', clip_id=clip['clip_id']), clip)
        self.assertEqual(self.post('/room', room_id='custom'), room)

    def test_invalid_pcm_never_registers(self):
        for pcm in [[], [False], [1.0], [None], ['1'], '123']:
            with self.subTest(pcm=pcm):
                self.assertEqual(self.post('/recording', status=400, recording_id='test', samples=pcm),
                                 {'error': 'invalid_pcm'})
        self.post('/preview', status=404, recording_id='test', start=0, stop=1)
        self.post('/recording', status=201, recording_id='test', samples=[0])
        self.post('/recording', status=400, recording_id='test', samples=[1])
        self.assertEqual(self.post('/preview', recording_id='test', start=0, stop=1)['samples'], [0])
