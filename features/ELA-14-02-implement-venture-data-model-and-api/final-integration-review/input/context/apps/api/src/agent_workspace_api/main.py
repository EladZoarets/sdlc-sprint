from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.orm import sessionmaker

from agent_workspace_api.db import create_db_engine
from agent_workspace_api.errors import register_error_handlers
from agent_workspace_api.routes import health, ventures
from agent_workspace_api.settings import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    """Builds an application that owns its engine. Migrations are never run from here."""
    engine = create_db_engine((settings or Settings()).database_url)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        engine.dispose()

    app = FastAPI(title="Agent Workspace API", lifespan=lifespan)
    app.state.engine = engine
    app.state.session_factory = sessionmaker(engine)
    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(ventures.router)
    return app
