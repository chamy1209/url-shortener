# Brownfield Requirement — Add Optional URL Expiration (SCN-002)

Add optional URL expiration to the existing URL shortener without breaking core redirect.

## Impact Expectations
- Impacted: models.py, policy.py, service.py, api.py
- Review-only: repository.py, analytics.py
- Unaffected: generator.py

## Measurable Acceptance Criteria
- A code with expires_at in the past returns 410 on redirect.
- Analytics remain retrievable after expiry.
- Non-expired codes still redirect with 307.
- No change to the existing create/redirect API contract shape.
