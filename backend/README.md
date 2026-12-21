# Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Health endpoint: `http://localhost:8000/health`; API docs: `http://localhost:8000/docs`. PostgreSQL is the intended database. Configure `DATABASE_URL`; never commit production secrets.

## Database migrations

Apply the checked-in schema before starting the API:

```bash
cd backend
# Set DATABASE_URL in .env for your local PostgreSQL instance, or use SQLite locally.
alembic upgrade head
```

Check the current migration revision with `alembic current`. Never run migrations against production until a backup and deployment plan are in place.

## AMFI latest mutual-fund NAV feed

The provider client reads only AMFI's official publications:
- Mutual Funds: `https://portal.amfiindia.com/spages/NAVAll.txt`
- SIF: `https://portal.amfiindia.com/spages/SIF_NAVAll.txt`

`app.providers.amfi_client.fetch_latest_nav_rows()` fetches and parses the MF feed; `fetch_latest_sif_nav_rows()` does the same for SIF. It does not write to the database. The raw publication should be archived with retrieval metadata before production ingestion is enabled. The fetch client rejects oversized, non-UTF-8, and unexpected responses; automated tests use mocked HTTP and do not download sample financial data.
