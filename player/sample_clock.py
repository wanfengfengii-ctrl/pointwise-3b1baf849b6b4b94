from dataclasses import dataclass


@dataclass(frozen=True)
class SampleStep:
    start: int
    stop: int
    finished: bool


def validate_step_count(steps: int) -> int:
    if type(steps) is not int or steps <= 0:
        raise ValueError('invalid_steps')
    return steps


def step_samples(position: int, length: int, steps: int) -> SampleStep:
    stop = min(position + validate_step_count(steps), length)
    return SampleStep(position, stop, stop == length)
