# Ambiguous Requirement — Make Popular URLs Faster (SCN-003)

Make popular URLs redirect faster.

## Ambiguity (blocking until clarified)
- "popular" has no measurable definition (e.g., redirects/hour threshold).
- "faster" has no measurable target (e.g., p95 redirect latency in ms).

## Resolution Protocol
The human supplies measurable definitions at demo time. Thresholds are NOT hard-coded
(research.md D12). Once measurable acceptance criteria are captured, the workflow
replans and proceeds. A caching layer is added behind an interface with no API
contract change.
