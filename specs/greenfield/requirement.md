# Greenfield Requirement — Build the URL Shortener (SCN-001)

Build a URL shortener with create, redirect, analytics, delete, and health.

## Measurable Acceptance Criteria
- POST /api/urls returns 201 with a unique short_code and short_url for a valid http/https URL.
- GET /{short_code} returns 307 to the original URL for an active, non-expired code and increments click_count.
- GET /api/urls/{short_code}/analytics returns 200 with click_count and last_accessed_at.
- DELETE /api/urls/{short_code} returns 204 and subsequent redirect returns 410.
- GET /health returns 200 {"status":"ok"}.
- Malformed URLs are rejected with 400; identical long URLs yield distinct short codes with independent analytics.
