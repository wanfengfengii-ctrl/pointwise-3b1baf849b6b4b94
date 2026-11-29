import argparse
import json
from pathlib import Path

from room.http_api import WorkdayHandler, serve_workday


class RuntimeHandler(WorkdayHandler):
    def do_GET(self) -> None:
        if self.path != '/health':
            self.send_error(404)
            return
        payload = b'{"status":"ready"}'
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def main() -> None:
    parser = argparse.ArgumentParser(description='Start the listening room service and its readiness endpoint')
    parser.add_argument('--host', required=True, choices=['127.0.0.1'])
    parser.add_argument('--port', required=True, type=int)
    parser.add_argument('--db', required=True)
    args = parser.parse_args()
    sample = Path(__file__).resolve().parent / 'examples' / 'workday.json'
    with serve_workday(args.db, args.port, demo_path=sample) as server:
        server.RequestHandlerClass = RuntimeHandler
        print(json.dumps({'port': server.server_port}), flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            return


if __name__ == '__main__':
    main()
