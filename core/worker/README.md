# Worker (planned)

Background jobs candidate for modular monolith before microservices:

- media thumbnails / transcoding
- EXIF extraction
- feed/event aggregation
- email/notifications

## Minimal contract (future)
- idempotent jobs (`job_id`, `dedupe_key`)
- retries with backoff
- job status table (`queued/running/done/failed`)
- structured logs with correlation id

Current state: not implemented; media processing is synchronous in request flow.
