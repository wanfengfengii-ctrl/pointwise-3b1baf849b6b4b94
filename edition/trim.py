from dataclasses import dataclass


@dataclass(frozen=True)
class SampleRange:
    start: int
    stop: int


def validate_sample_range(start: int, stop: int, length: int) -> SampleRange:
    if type(start) is not int or type(stop) is not int or not 0 <= start < stop <= length:
        raise ValueError('invalid_sample_range')
    return SampleRange(start, stop)


def slice_pcm(samples: tuple[int, ...], bounds: SampleRange) -> tuple[int, ...]:
    return samples[bounds.start:bounds.stop]
