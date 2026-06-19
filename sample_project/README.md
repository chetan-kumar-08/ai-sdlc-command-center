# Demo Order Platform

This sample project represents a small order platform used for the AI SDLC Command Center demo.

Modules:

- auth: validates bearer tokens and user permissions
- user: exposes user profile APIs
- payment: processes payment requests through a gateway
- order: handles order history

Architecture notes:

- Controllers should not contain business logic.
- Services own business rules.
- External gateway calls must have retry, timeout, and fallback handling.
- All high-priority stories must include unit tests and regression tests.
