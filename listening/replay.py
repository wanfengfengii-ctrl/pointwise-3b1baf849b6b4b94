from listening.orders import ListeningOrder, find_order
from listening.pending import read_pending_orders
from listening.receipts import read_first_receipt
from player.earphones import read_connections


def find_replay_orders(db, room_id: str, *, resuming_request: str | None = None) -> tuple[ListeningOrder, ...]:
    unresolved = {item.order_id for item in read_pending_orders(db, room_id)
                  if item.request_id != resuming_request}
    eligible = []
    for connection in read_connections(db, room_id):
        order = find_order(db, room_id, connection.order_id)
        if order.interrupted or order.order_id in unresolved:
            continue
        if read_first_receipt(db, room_id, order.order_id) is None:
            eligible.append(order)
    return tuple(eligible)
