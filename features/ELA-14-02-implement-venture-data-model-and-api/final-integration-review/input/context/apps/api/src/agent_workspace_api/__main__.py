import argparse
import os

import uvicorn

DEFAULT_PORT = 3001
DEFAULT_HOST = "127.0.0.1"


def resolve_port(value: str | None) -> int:
    """The PORT value as a number, or 3001 when it is unset, empty or not numeric."""
    try:
        return int(value or "")
    except ValueError:
        return DEFAULT_PORT


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m agent_workspace_api")
    parser.add_argument("--reload", action="store_true", help="restart when source files change")
    arguments = parser.parse_args()
    uvicorn.run(
        "agent_workspace_api.main:create_app",
        factory=True,
        host=os.environ.get("HOST") or DEFAULT_HOST,
        port=resolve_port(os.environ.get("PORT")),
        reload=arguments.reload,
    )


if __name__ == "__main__":
    main()
