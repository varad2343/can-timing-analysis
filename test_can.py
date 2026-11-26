import random

from can import (Message, crc15, first_instance_only, frame_bits, random_set, response_time, simulate, stuff,
                 worst_case_bits)

# Three-message counter-example from Davis et al. (2007), in microseconds at 125 kbit/s
EXAMPLE = [Message(1, 1000, 2500), Message(2, 1000, 3500, deadline=3250), Message(3, 1000, 3500, deadline=3250)]


def test_published_counter_example():
    assert [response_time(EXAMPLE, m, tau=8) for m in EXAMPLE] == [2000, 3000, 3500]
    assert first_instance_only(EXAMPLE, EXAMPLE[2], tau=8) == 3000       # optimistic: deadline looks met


def test_simulator_shows_the_missed_deadline():
    seen = simulate(EXAMPLE, 17500)
    assert seen[3] == 3500 > EXAMPLE[2].deadline        # the second instance, as published
    assert all(seen[m.identifier] <= response_time(EXAMPLE, m, tau=8) for m in EXAMPLE)


def test_crc_of_message_with_its_crc_is_zero():
    rng = random.Random(0)
    for _ in range(200):
        bits = [rng.randrange(2) for _ in range(rng.randrange(19, 83))]
        crc = crc15(bits)
        assert crc15(bits + [crc >> i & 1 for i in range(14, -1, -1)]) == 0


def test_stuffing_limits_runs_and_is_reversible():
    rng = random.Random(1)
    for _ in range(500):
        bits = [int(rng.random() < 0.8) for _ in range(90)]
        out = stuff(bits)
        text = "".join(map(str, out))
        assert "000000" not in text and "111111" not in text
        restored, run, last, skip = [], 0, None, False
        for b in out:
            if skip:
                skip, last, run = False, b, 1
                continue
            restored.append(b)
            run = run + 1 if b == last else 1
            last = b
            skip = run == 5
        assert restored == bits


def test_frame_length_never_exceeds_the_bound():
    rng = random.Random(2)
    assert worst_case_bits(8) == 135
    for _ in range(5000):
        size = rng.randrange(9)
        data = [rng.choice([0, 255, 0x0F, 0xF0, rng.randrange(256)]) for _ in range(size)]
        length = len(frame_bits(rng.randrange(2048), data))
        assert 8 * size + 47 <= length <= worst_case_bits(size)


def test_analysis_bounds_every_simulation():
    rng = random.Random(3)
    for trial in range(150):
        base = random_set(rng, rng.randint(3, 12), rng.uniform(0.3, 0.9))
        messages = [Message(m.identifier, m.c, m.period, rng.randint(0, m.period // 10)) for m in base]
        bounds = {m.identifier: response_time(messages, m) for m in messages}
        horizon = 20 * max(m.period for m in messages)
        for run in range(3):
            offsets = {m.identifier: 0 if run == 0 else rng.randrange(m.period) for m in messages}
            first = messages[-1].identifier if run == 1 else None
            if first is not None:
                offsets[first] = 0
            seen = simulate(messages, horizon, offsets, seed=trial * 3 + run, first=first)
            for i, value in seen.items():
                assert bounds[i] is None or value <= bounds[i]
