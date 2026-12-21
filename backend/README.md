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
