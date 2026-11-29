from edition.catalog import PublishedClip, store_frozen_clip
from edition.preview import preview_clip


def publish_clip(db, recording_id: str, start: int, stop: int) -> PublishedClip:
    chosen = preview_clip(db, recording_id, start, stop)
    return store_frozen_clip(db, chosen.recording_id, chosen.start, chosen.stop, chosen.samples)
