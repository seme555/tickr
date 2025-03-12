"""
Command Line Scripts

This file is used when you run "evi" from the command line. It's configured in pyproject.toml under
the [project.scripts] section.
"""

import os
import subprocess
import typer
from typing import Annotated

### Environment Variables
from . import env

### Command Line -- see: https://typer.tiangolo.com/tutorial/first-steps/
app = typer.Typer(no_args_is_help=True)

DebugOption = Annotated[
    bool,
    typer.Option(
        "--debug",
        "-d",
        help="Sets log level to DEBUG and caches web requests locally for reuse",
    ),
]

CacheOption = Annotated[
    bool,
    typer.Option(
        help="Toggle caching for web request calls",
    ),
]

LogLevelOption = Annotated[
    str,
    typer.Option(
        "--log-level",
        "-l",
        help="Set the log level for the script",
    ),
]

FullPriceOnlyOption = Annotated[
    bool,
    typer.Option(help="Only process full-price events")
]


@app.command()
def setup():
    """
    Setup the database
    """
    _setup_db()
    print("Database setup complete")


@app.command()
def run(
    path: str,
    debug: DebugOption = False,
    cache: CacheOption = False,
    log_level: LogLevelOption = None,
    full_price_only: FullPriceOnlyOption = False
):
    _setup_opts(debug, cache, log_level)
    _setup_db()
    subprocess.run(["python", path])


@app.command()
def update_scheduled_events(
    id: list[str] = None,
    debug: DebugOption = False,
    cache: CacheOption = False,
    log_level: LogLevelOption = None,
    full_price_only: FullPriceOnlyOption = False
):
    from evizent.scripts.update_scheduled_events import update_scheduled_events, configure_logging

    _setup_opts(debug, cache, log_level)
    _setup_db()
    configure_logging("update_scheduled_events")
    update_scheduled_events(event_ids=id, full_price_only=full_price_only)


### Helpers ###
def _setup_db():
    from sqlalchemy import create_engine
    from evizent.models import Base

    engine = create_engine(os.environ.get("DATABASE_URI"))

    # Create the table
    Base.metadata.create_all(engine)


def _setup_opts(debug: DebugOption = False, cache: CacheOption = False, log_level=None):
    if debug:
        os.environ["LOG_LEVEL"] = "DEBUG"
        os.environ["CACHE_FILES"] = "1"
    if not cache:
        os.environ["CACHE_DISABLED"] = "1"
    else:
        os.environ["CACHE_DISABLED"] = ""
    if log_level:
        os.environ["LOG_LEVEL"] = log_level
