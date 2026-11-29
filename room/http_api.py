import argparse
import json
import sqlite3
from contextlib import closing
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, HTTPServer

from edition.catalog import read_frozen_clip
from edition.preview import preview_clip
from edition.publish import publish_clip
from edition.recording import register_recording
from handover.archive import read_seal
from handover.seal import seal_room
from listening.coverage import reconcile_performance
from listening.orders import find_order, interrupt_order, join_listening
from listening.pending import mark_pending, read_pending_requests
from listening.receipts import query_listening
from listening.replay import find_replay_orders
from player.advance_requests import bind_advance_request, read_advance_result
from player.earphones import attach_earphone, detach_earphone
from player.play_evidence import record_connection_coverage
from player.play_log import read_current_performance
from player.sample_clock import validate_step_count
from player.transport import PlaybackReplyLost, advance_playback
from room.bootstrap import initialize_workday_store, open_store
from room.opening import Conflict, open_room, read_room


_REQUEST_FIELDS = {
    '/recording': ('recording_id', 'samples'),
    '/preview': ('recording_id', 'start', 'stop'),
    '/publish': ('recording_id', 'start', 'stop'),
    '/clip': ('clip_id',),
    '/open': ('room_id', 'clip_id', 'seats'),
    '/room': ('room_id',),
    '/join': ('room_id', 'seat_id', 'clip_id', 'request_id'),
    '/leave': ('room_id', 'seat_id', 'order_id', 'request_id'),
    '/query': ('room_id', 'order_id'),
    '/advance': ('room_id', 'request_id', 'steps'),
    '/seal': ('room_id', 'request_id'),
    '/read_seal': ('seal_id',),
}
_TEXT_IDS = {'room_id', 'seat_id', 'order_id', 'request_id', 'recording_id'}
_CUTS = {'before_playback_commit', 'after_playback_commit'}


def _validate_text(value, name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError('invalid_' + name)
    try:
        value.encode('utf-8')
    except UnicodeError as error:
        raise ValueError('invalid_' + name) from error


def _validate_request(path: str, body: dict) -> None:
    if path not in _REQUEST_FIELDS:
        raise KeyError('unknown_endpoint')
    if not isinstance(body, dict) or set(body) != set(_REQUEST_FIELDS[path]):
        raise ValueError('invalid_fields')
    for field in _TEXT_IDS.intersection(body):
        _validate_text(body[field], field)
    for field in {'clip_id', 'seal_id'}.intersection(body):
        if type(body[field]) is not int or not 1 <= body[field] <= 2**63 - 1:
            raise ValueError('invalid_' + field)
    if 'seats' in body:
        if not isinstance(body['seats'], list):
            raise ValueError('invalid_seats')
        for seat in body['seats']:
            _validate_text(seat, 'seat_id')


def _settle_committed(db, room_id: str) -> None:
    for request_id in read_pending_requests(db, room_id):
        result = read_advance_result(db, room_id, request_id)
        if result is None or not reconcile_performance(db, room_id, request_id, result):
            break


def _advance(db, room_id: str, request_id: str, steps: int, cut: str | None) -> tuple[int, dict]:
    validate_step_count(steps)
    with db:
        db.execute('BEGIN IMMEDIATE')
        room = read_room(db, room_id)
        request = bind_advance_request(db, room_id, request_id, steps)
        original = read_advance_result(db, room_id, request_id)
        if original is None and room.status != 'open':
            raise Conflict('room_closed')
        _settle_committed(db, room_id)
        if original is not None:
            return 200, original
        if any(pending != request_id for pending in read_pending_requests(db, room_id)):
            raise Conflict('advance_pending')
        eligible = {order.order_id for order in find_replay_orders(db, room_id, resuming_request=request_id)}
        mark_pending(db, room_id, request_id, eligible)
    # The control-side reservation above survives an interruption inside the player.
    try:
        result = advance_playback(db, request, eligible, cut)
    except PlaybackReplyLost:
        return 202, {'status': 'pending', 'request_id': request_id}
    with db:
        db.execute('BEGIN IMMEDIATE')
        _settle_committed(db, room_id)
    return 200, asdict(result)


def dispatch_request(db, path: str, body: dict, *, cut: str | None = None) -> tuple[int, dict]:
    _validate_request(path, body)
    if cut is not None and (path != '/advance' or cut not in _CUTS):
        raise ValueError('invalid_cut')
    match path:
        case '/recording':
            with db:
                return 201, asdict(register_recording(db, **body))
        case '/preview':
            return 200, asdict(preview_clip(db, **body))
        case '/publish':
            with db:
                db.execute('BEGIN IMMEDIATE')
                return 201, asdict(publish_clip(db, **body))
        case '/clip':
            return 200, asdict(read_frozen_clip(db, **body))
        case '/open':
            return 201, asdict(open_room(db, **body))
        case '/room':
            return 200, asdict(read_room(db, **body))
        case '/join':
            with db:
                db.execute('BEGIN IMMEDIATE')
                order, created = join_listening(db, **body)
                if created:
                    attach_earphone(db, order.room_id, order.seat_id, order.order_id)
                    record_connection_coverage(db, order.room_id, order.order_id,
                                               read_current_performance(db, order.room_id))
                return 200, query_listening(db, order.room_id, order.order_id)
        case '/leave':
            with db:
                db.execute('BEGIN IMMEDIATE')
                read_room(db, body['room_id'])
                result, detached = detach_earphone(db, **body)
                if detached:
                    interrupt_order(db, body['room_id'], body['order_id'])
                return 200, result
        case '/advance':
            return _advance(db, **body, cut=cut)
        case '/query':
            with db:
                db.execute('BEGIN IMMEDIATE')
                find_order(db, **body)
                _settle_committed(db, body['room_id'])
                return 200, query_listening(db, **body)
        case '/seal':
            return 200, asdict(seal_room(db, **body))
        case '/read_seal':
            return 200, asdict(read_seal(db, **body))
    raise KeyError('unknown_endpoint')


class WorkdayHandler(BaseHTTPRequestHandler):
    def _read_body(self):
        try:
            length = int(self.headers.get('Content-Length', '0'))
        except ValueError as error:
            raise ValueError('invalid_content_length') from error
        if not 0 < length <= 1_048_576:
            raise ValueError('invalid_content_length')
        try:
            return json.loads(self.rfile.read(length))
        except (ValueError, UnicodeError, RecursionError) as error:
            raise ValueError('invalid_json') from error

    def do_POST(self) -> None:
        try:
            cut = self.headers.get('X-Workday-Cut')
            if cut is not None and not self.server.test_cuts:
                raise ValueError('cuts_disabled')
            body = self._read_body()
            with closing(open_store(self.server.database)) as db:
                status, reply = dispatch_request(db, self.path, body, cut=cut)
        except KeyError as error:
            status, reply = 404, {'error': str(error.args[0])}
        except Conflict as error:
            status, reply = 409, {'error': str(error)}
        except ValueError as error:
            status, reply = 400, {'error': str(error)}
        except sqlite3.Error:
            status, reply = 500, {'error': 'storage_error'}
        payload = json.dumps(reply, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_request(self, code='-', size='-') -> None:
        if isinstance(code, int) and code >= 500:
            super().log_request(code, size)


def serve_workday(database, port: int = 0, *, demo_path=None, test_cuts: bool = False) -> HTTPServer:
    initialize_workday_store(database, demo_path)
    server = HTTPServer(('127.0.0.1', port), WorkdayHandler)
    server.database = database
    server.test_cuts = test_cuts
    return server


def main() -> None:
    parser = argparse.ArgumentParser(description='榆桥社区口述史馆共听服务')
    parser.add_argument('--db', required=True)
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--demo-recording')
    parser.add_argument('--init-only', action='store_true')
    parser.add_argument('--test-cuts', action='store_true')
    args = parser.parse_args()
    if args.init_only:
        initialize_workday_store(args.db, args.demo_recording)
        return
    with serve_workday(args.db, args.port, demo_path=args.demo_recording, test_cuts=args.test_cuts) as server:
        print(json.dumps({'port': server.server_port}), flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            return


if __name__ == '__main__':
    main()
