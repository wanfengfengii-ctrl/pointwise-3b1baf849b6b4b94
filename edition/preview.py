from dataclasses import dataclass

from edition.recording import read_recording
from edition.trim import slice_pcm, validate_sample_range


@dataclass(frozen=True)
class ClipPreview:
    recording_id: str
    start: int
    stop: int
    samples: tuple[int, ...]


def preview_clip(db, recording_id: str, start: int, stop: int) -> ClipPreview:
    original = read_recording(db, recording_id)
    bounds = validate_sample_range(start, stop, len(original.samples))
    return ClipPreview(recording_id, bounds.start, bounds.stop, slice_pcm(original.samples, bounds))
