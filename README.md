# BeaconKeep
A backend-focused API monitoring platform designed to track service availability, measure response times, detect outages, and manage incidents.

## Project progress

BeaconKeep can store and update monitor configurations. Adding deletion will complete the monitor CRUD API.

### Backend setup

- [x] Set up FastAPI and run PostgreSQL with Docker Compose
- [x] Configure SQLAlchemy sessions and create the monitors table with Alembic
- [x] Add application and database health checks at `/health` and `/health/db`
- [x] Validate monitor settings with Pydantic and database constraints
- [x] Add pytest coverage for health checks, monitor schemas, and database models

### Monitor API

- [x] Create a monitor with default or custom settings (`POST /monitors`)
- [x] Retrieve one monitor (`GET /monitors/{monitor_id}`)
- [x] List monitors with limit and offset pagination (`GET /monitors`)
- [x] Update selected settings and reject conflicting changes (`PATCH /monitors/{monitor_id}`)
- [x] Test creation, retrieval, pagination, and partial updates
- [ ] Delete a monitor (`DELETE /monitors/{monitor_id}`)
- [ ] Test deletion, missing and invalid IDs, and preservation of other monitors

### Monitoring and alerts

- [ ] Define the `CheckResult` model and create its database migration
- [ ] Run HTTP checks with HTTPX and compare responses with the expected status code
- [ ] Record response times, timeouts, and failures in the check history
- [ ] Schedule checks for enabled monitors at their configured intervals
- [ ] Open incidents when outages occur and resolve them when services recover
- [ ] Expose check and incident history through the API
- [ ] Send outage and recovery notifications

## Libraries used
|Library/tool|Purpose|
|------------|-------|
|FastAPI|API Framework|
|SQLAlchemy| ORM and db toolkit|
|psycopg| PostgreSQLdriver used by SQLalchemy|
|Pydantic| Request Validation and response schemas|
|Alembic| Versioned database schema migrations|
|pytest| Automated api, schema, and db testing|
|HTTPX | HTTP client used by FastAPI (Dependency)|
|python-dotenv| `.env` config loader|

## Supporting Infrastructure
|Tool|Purpose|
|----|-------|
|PostGreSQL 17| Relational db|
|Docker compose| configures local postgresql container and persistant storage|
|python 3.11| Idunno what its for :/|
