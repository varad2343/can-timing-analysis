# CAN Bus Timing Analysis

![can-timing-analysis technical overview](docs/figure.jpg)

**Subject: Automotive Electronics / Algorithms**

Worst-case response-time analysis of CAN messages, checked against a frame encoder and bus simulator.

## Results
- Reproduces a published case where the older analysis is optimistic
- No simulated response exceeds its bound in randomised tests
- Schedulability drops sharply above 85 % bus load for 20-message sets

User guide: [docs/User_Guide.pdf](docs/User_Guide.pdf).

## Run
```bash
pip install -r requirements.txt
python -m pytest
python experiments.py
```

## Limitations
No bus errors, buffers or CAN FD.
