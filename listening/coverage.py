from listening.orders import find_order
from listening.pending import resolve_pending
from listening.receipts import issue_first_receipt
from player.play_evidence import read_playback_evidence


def reconcile_performance(db, room_id: str, request_id: str, result: dict) -> bool:
    if result['finished']:
        evidence = read_playback_evidence(db, room_id, result['play_id'])
        if evidence is None:
            return False
        orders = []
        for order_id in evidence.order_ids:
            order = find_order(db, room_id, order_id)
            if order.clip_id != evidence.performance.clip_id:
                return False
            orders.append(order)
        for order in orders:
            issue_first_receipt(db, order, evidence.performance.play_id)
    resolve_pending(db, room_id, request_id)
    return True
