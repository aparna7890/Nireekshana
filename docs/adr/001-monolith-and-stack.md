# ADR-001: Single-process monolith, Streamlit, SQLite

## Status
Accepted

## Context
The spec explicitly rules out auth, multi-tenancy, billing, and external
deployment as non-goals: this is a tool for one organizer, running locally,
during one event.

## Decision
A single Python process: Streamlit runs the UI and calls pipeline functions
directly (no HTTP boundary). SQLite is the only datastore. No separate API
layer, message queue, or container.

## Rationale
- **Microservices would add complexity with no benefit.** One user, one
  process, one machine. An HTTP boundary between the dashboard and the
  scoring pipeline requires serialization, error handling across a network
  boundary, and deployment coordination — all cost, no gain, for a local
  single-user tool.
- **SQLite is the right scope call.** Single organizer, no concurrent
  writers. SQLite handles this perfectly and adds zero ops burden. If the
  tool later needs concurrent reviewers, the DB layer (`src/db.py`) is the
  only thing that changes — the pipeline modules never know what DB they
  are talking to.
- **Streamlit reduces the dashboard to ~150 lines.** A React/FastAPI split
  would triple the frontend code for no user-visible gain at this scope.

## Consequences
- Cannot serve concurrent users without a real database and web server.
  Acknowledged — this is a documented non-goal, not a gap.
- Every pipeline function is a plain Python call, making them trivially
  testable without starting a server or mocking HTTP.
