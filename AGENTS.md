# TotalSell Agent Guidelines

## Project Overview
TotalSell is a self-hosted back-office management platform built with:
- **Backend**: FastAPI (Python 3.12+) with PostgreSQL
- **Frontend**: SvelteKit with Tailwind CSS
- **Infrastructure**: Docker Compose for local development

## Key Directories
- `/backend` - FastAPI application
- `/frontend` - SvelteKit frontend
- `/backend/app` - Core backend application code

## Essential Commands

### Development Setup
```bash
# Setup environment
cp .env.example .env

# Start all services
docker-compose up --build

# Backend development
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

# Frontend development
cd frontend
npm install
npm run dev
```

### Testing
```bash
# Backend tests
cd backend
source .venv/bin/activate
pytest

# Frontend tests (follow SvelteKit/Vitest conventions)
cd frontend
# Check package.json for test scripts
```

### Database Management
```bash
# Apply migrations
cd backend
alembic upgrade head

# Create new migration
alembic revision --autogenerate -m "description"
```

## Code Organization

### Backend Structure
- `/app/main.py` - FastAPI application entry point
- `/app/config.py` - Environment configuration
- `/app/database.py` - Database connection/session
- `/app/models/` - SQLAlchemy ORM models
- `/app/schemas/` - Pydantic request/response schemas
- `/app/routers/` - API route handlers (one file per module)
- `/app/services/` - Business logic

### Frontend Structure
- `/src/routes` - SvelteKit pages and endpoints
- `/src/lib` - Shared libraries, components, utilities
- `/src/lib/i18n` - Internationalization (English/Persian)

## Key Conventions

### API Design
- Base URL: `/api/v1/`
- Authentication: `Authorization: Bearer <JWT>`
- Response format: `{ success, data, meta, error }`
- Pagination: `?page=1&page_size=20`
- Filtering: `?search=term&category_id=5`
- Sorting: `?sort_by=created_at&sort_dir=desc`

### Database Rules
- Monetary values: `NUMERIC(15, 2)` (never FLOAT)
- Timestamps: Stored UTC, displayed local
- Soft deletes: All master data uses `deleted_at`
- Immutable records: Journal entries corrected via reversals
- FIFO inventory: Implemented via `inventory_lots` table

### Backend Development
- API-first: endpoints built before UI
- Modular routers: New modules = new router files
- Transactional writes: Invoice operations use single DB transaction
- Idempotency: Financial writes should accept idempotency keys

### Frontend Development
- SvelteKit with Tailwind CSS
- RTL support built-in for Persian language
- ZXing-js for browser-based barcode scanning
- Component library: Skeleton UI
- Code formatting: Prettier (per CONTRIBUTING.md guidelines)

### Backend Code Quality
- Code formatting: Black (per CONTRIBUTING.md guidelines)
- Linting: Follows standard Python practices

## Testing Guidelines
- Backend tests located in `/tests` directory
- Run backend tests with pytest from `/backend`
- Frontend tests follow SvelteKit/Vitest conventions
- Check frontend package.json for available test scripts

## Docker Services
- Backend API: `http://localhost:8000`
- Swagger docs: `http://localhost:8000/docs`
- Frontend: `http://localhost:5173`
- PostgreSQL: `localhost:5432`

## Environment Setup
- Copy `.env.example` to `.env` for local development
- Default admin credentials defined in `.env`
- Never commit actual `.env` file to git

## Architecture Notes
- Financial writes (invoices, payments) must be wrapped in single DB transaction
- Invoice numbers must be allocated safely under concurrent requests
- Reports should read from canonical records, tolerate rebuilding cached summaries
- No offline financial writes until explicit sync/conflict resolution designed

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

When the user types `/graphify`, use the installed graphify skill or instructions before doing anything else.

Rules:
- For codebase questions, first run `graphify query "<question>"` when graphify-out/graph.json exists. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- Dirty graphify-out/ files are expected after hooks or incremental updates; dirty graph files are not a reason to skip graphify. Only skip graphify if the task is about stale or incorrect graph output, or the user explicitly says not to use it.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).

<!-- aimem:start (managed by ~/Projects/AI-Memory — edit there, not here) -->
## Project memory (Obsidian vault) — MANDATORY

This project keeps a shared, cross-agent memory vault at `~/Projects/AI-Memory`
(plain Markdown; read and write it with your normal file tools).

**Before planning or editing code (read):**
1. Run `aimem context "/Users/grayhat/Projects/Live/TotalSell"` — or read the hub note
   `~/Projects/AI-Memory/10 Projects/TotalSell/TotalSell.md`, the newest file in
   `~/Projects/AI-Memory/10 Projects/TotalSell/Log/`, and `TotalSell-Graph.md`.
2. Reuse that history: past decisions, what already broke, how modules connect.
   Do not re-explore the codebase from zero when the memory already answers it.
   * If `TotalSell-Graphify.md` exists, a symbol-level graph (typed edges +
     communities) is there too — for code questions try
     `graphify query "<question>"` in the project first, it returns a scoped subgraph.

**Before you finish your answer (write):**
3. `aimem log "/Users/grayhat/Projects/Live/TotalSell" --agent "<your-name>" --summary "<what changed and why>" \
      --files "path/a,path/b" --tags "feature|fix|refactor" --next "<next step>"`
4. Architectural choice? `aimem decide "/Users/grayhat/Projects/Live/TotalSell" "<short title>" --context "..." --decision "..." --consequences "..."`
5. Added/removed files, modules or imports? `aimem scan "/Users/grayhat/Projects/Live/TotalSell"` to refresh the graph.
6. Non-obvious insight worth keeping? `aimem note "/Users/grayhat/Projects/Live/TotalSell" "<title>" --body "..."`.

If `aimem` is not on PATH use `~/Projects/AI-Memory/bin/aimem`.
Never write secrets, tokens or `.env` values into the vault.
<!-- aimem:end -->
