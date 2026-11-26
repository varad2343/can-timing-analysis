"""CAN 2.0A frames, worst-case response-time analysis and a bus arbitration simulator.

Times are integers in one unit (bit times unless stated otherwise).
"""
import random
from dataclasses import dataclass


def crc15(bits):
    crc = 0
    for b in bits:
        feedback = b ^ (crc >> 14)
        crc = (crc << 1) & 0x7FFF
        if feedback:
            crc ^= 0x4599
    return crc


def stuff(bits):
    """Insert the opposite bit after five equal bits (stuff bits count towards later runs)."""
    out, run, last = [], 0, None
    for b in bits:
        out.append(b)
        run = run + 1 if b == last else 1
        last = b
        if run == 5:
            last, run = 1 - b, 1
            out.append(last)
    return out


def frame_bits(identifier, data):
    """Bits on the wire for a standard data frame, including the 3-bit interframe space."""
    def field(value, width):
        return [value >> i & 1 for i in range(width - 1, -1, -1)]

    head = [0] + field(identifier, 11) + [0, 0, 0] + field(len(data), 4)      # SOF, ID, RTR, IDE, r0, DLC
    for byte in data:
        head += field(byte, 8)
    head += field(crc15(head), 15)
    return stuff(head) + [1] * 13                  # CRC delimiter, ACK, ACK delimiter, EOF, IFS


def worst_case_bits(size):
    """Longest possible standard frame with `size` data bytes."""
    return 8 * size + 47 + (34 + 8 * size - 1) // 4


@dataclass(frozen=True)
class Message:
    identifier: int        # lower value = higher priority
    c: int                 # transmission time
    period: int
    jitter: int = 0
    deadline: int = 0      # 0 = equal to the period


def ceil_div(a, b):
    return -(-a // b)


def response_time(messages, m, tau=1, limit=10_000_000):
    """Worst-case response time of m (Davis, Burns, Bril and Lukkien, 2007). None if unbounded."""
    higher = [k for k in messages if k.identifier < m.identifier]
    blocking = max((k.c for k in messages if k.identifier > m.identifier), default=0)
    level = higher + [m]
    if sum(k.c / k.period for k in level) >= 1:
        return None
    busy = m.c
    while True:                                    # length of the priority level-m busy period
        new = blocking + sum(ceil_div(busy + k.jitter, k.period) * k.c for k in level)
        if new == busy:
            break
        busy = new
        if busy > limit:
            return None
    worst = 0
    for q in range(ceil_div(busy + m.jitter, m.period)):      # every instance in the busy period
        w = blocking + q * m.c
        while True:
            new = blocking + q * m.c + sum(ceil_div(w + k.jitter + tau, k.period) * k.c for k in higher)
            if new == w:
                break
            w = new
        worst = max(worst, m.jitter + w - q * m.period + m.c)
    return worst


def first_instance_only(messages, m, tau=1):
    """The older analysis that checks only the first instance; it can be optimistic."""
    higher = [k for k in messages if k.identifier < m.identifier]
    blocking = max((k.c for k in messages if k.identifier >= m.identifier and k != m), default=0)
    w = blocking
    while True:
        new = blocking + sum(ceil_div(w + k.jitter + tau, k.period) * k.c for k in higher)
        if new == w:
            return m.jitter + w + m.c
        if new > 10_000_000:
            return None
        w = new


def simulate(messages, horizon, offsets=None, seed=0, first=None):
    """Non-preemptive priority arbitration. Returns {identifier: longest response seen}.

    `first` is an identifier allowed to start at time 0 ahead of the others (to create blocking).
    """
    rng = random.Random(seed)
    queue = []
    for m in messages:
        t = offsets[m.identifier] if offsets else 0
        while t < horizon:
            queue.append((t + rng.randint(0, m.jitter), m.identifier, t, m.c))
            t += m.period
    queue.sort()
    worst = {m.identifier: 0 for m in messages}
    pending, now, i = [], 0, 0
    if first is not None:
        job = next(q for q in queue if q[1] == first)
        queue.remove(job)
        now = job[3]
        worst[first] = now - job[2]
    while i < len(queue) or pending:
        if not pending:
            now = max(now, queue[i][0])
        while i < len(queue) and queue[i][0] <= now:
            pending.append((queue[i][1], queue[i][2], queue[i][3]))
            i += 1
        job = min(pending)                         # lowest identifier wins, oldest instance first
        pending.remove(job)
        now += job[2]
        worst[job[0]] = max(worst[job[0]], now - job[1])
    return worst


def random_set(rng, count, utilisation):
    """Random message set at a target bus load, rate-monotonic identifiers."""
    shares = []
    remaining = utilisation
    for i in range(count - 1):                     # UUniFast
        nxt = remaining * rng.random() ** (1 / (count - 1 - i))
        shares.append(remaining - nxt)
        remaining = nxt
    shares.append(remaining)
    items = []
    for u in shares:
        c = worst_case_bits(rng.randint(1, 8))
        items.append((max(int(c / max(u, 1e-4)), c + 1), c))
    return [Message(i, c, period) for i, (period, c) in enumerate(sorted(items))]
