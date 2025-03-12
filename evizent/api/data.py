import os
import logging
from contextlib import contextmanager
from typing import Any, Generator, Optional, Dict, TypeVar, Union
from functools import lru_cache

from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError
from sqlalchemy.orm.exc import NoResultFound
from sqlalchemy.engine.base import Engine
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import QueuePool
from dotenv import load_dotenv
load_dotenv()

logger = logging.getLogger(__name__)

T = TypeVar('T')

@lru_cache(maxsize=1)
def get_sqlalchemy_engine() -> Engine:
    """
    Get the SQLAlchemy engine based on the connection URI.
    
    Uses LRU cache to ensure only one engine is created per process.
    Configures proper connection pooling with reasonable defaults.
    
    Returns:
        SQLAlchemy engine with connection pooling
    """
    uri = os.getenv("DATABASE_URI")
    if not uri:
        raise ValueError("DATABASE_URI environment variable is not set")
    
    # Configure connection pooling
    return create_engine(
        uri,
        pool_size=5,  # Default number of connections to keep open
        max_overflow=10,  # Allow up to 10 connections beyond pool_size when needed
        pool_timeout=30,  # Wait up to 30 seconds for a connection from the pool
        pool_recycle=3600,  # Recycle connections after 1 hour to prevent stale connections
        pool_pre_ping=True,  # Check connection health before using it
    )


# Create a sessionmaker to be reused
SessionFactory = sessionmaker(bind=get_sqlalchemy_engine())


@contextmanager
def db_session() -> Generator[Session, None, None]:
    """
    Context manager for database sessions.
    
    This ensures that sessions are properly closed regardless of whether
    operations succeed or fail, and handles committing or rolling back
    transaction state.
    
    Example usage:
    ```
    with db_session() as session:
        # perform database operations
        # no need to manually commit or close
    ```
    
    Returns:
        Generator yielding an active SQLAlchemy session
    """
    session = SessionFactory()
    try:
        yield session
        # If we get here, no exception was raised
        try:
            session.commit()
        except SQLAlchemyError as e:
            # Handle commit errors specifically
            logger.error(f"Error committing database session: {str(e)}")
            session.rollback()
            raise
    except Exception as e:
        # If we get here, an exception was raised during the operation
        logger.warning(f"Exception occurred during database operation: {str(e)}")
        try:
            session.rollback()
        except Exception as rollback_error:
            # Handle rollback errors - very rare but possible
            logger.error(f"Error during session rollback: {str(rollback_error)}")
        raise
    finally:
        # This runs in both cases - exception or not
        try:
            session.close()
        except Exception as close_error:
            # Even closing can fail in rare cases
            logger.error(f"Error closing database session: {str(close_error)}")


def retry_db_operation(func, max_retries=3, retry_on=(OperationalError,)):
    """
    Decorator to retry database operations that might fail due to temporary issues.
    
    Args:
        func: The function to retry
        max_retries: Maximum number of retry attempts
        retry_on: Tuple of exception types to retry on
        
    Returns:
        The result of the function call
    """
    def wrapper(*args, **kwargs):
        last_error = None
        for attempt in range(max_retries):
            try:
                return func(*args, **kwargs)
            except retry_on as e:
                last_error = e
                if attempt < max_retries - 1:
                    logger.warning(f"Database operation failed, retrying ({attempt+1}/{max_retries}): {str(e)}")
                    continue
        # If we get here, all retries failed
        logger.error(f"Database operation failed after {max_retries} attempts: {str(last_error)}")
        raise last_error
    return wrapper


def _merge_dicts(*dicts) -> Dict[str, Any]:
    """
    Merge multiple dictionaries into one.
    
    Args:
        *dicts: Dictionaries to merge
        
    Returns:
        A new dictionary with all keys from all input dictionaries
    """
    result = {}
    for d in dicts:
        if d:  # Only update if dictionary is not None
            result.update(d)
    return result


def _create_object_from_params(
    session: Session, 
    model: Any, 
    lookup: Dict[str, Any], 
    params: Dict[str, Any], 
    lock: bool = False
) -> tuple[Any, bool]:
    """
    Create a new object or get existing one to handle race conditions.
    
    Args:
        session: SQLAlchemy session
        model: Model class
        lookup: Dictionary of fields to look up existing object
        params: Dictionary of fields for creating a new object
        lock: Whether to lock the row for update
        
    Returns:
        Tuple of (object, created) where created is True if a new object was created
    """
    obj = model(**params)
    session.add(obj)
    try:
        session.flush()
        return obj, True
    except IntegrityError:
        session.rollback()
        query = session.query(model).filter_by(**lookup)
        if lock:
            query = query.with_for_update()
        try:
            obj = query.one()
            return obj, False
        except NoResultFound:
            # This should be very rare - only if a concurrent transaction deleted the object
            # between our IntegrityError and our query
            logger.error(f"Race condition detected: IntegrityError but object not found for {model.__name__}")
            raise


def get_or_create(
    session: Session, 
    model: Any, 
    defaults: Optional[Dict[str, Any]] = None, 
    **kwargs
) -> tuple[Any, bool]:
    """
    Get or create a new model object by the passed in kwargs.
    
    Args:
        session: SQLAlchemy session
        model: Model class
        defaults: Default values to use when creating a new object
        **kwargs: Lookup parameters
        
    Returns:
        Tuple of (object, created) where created is True if a new object was created
    """
    try:
        return session.query(model).filter_by(**kwargs).one(), False
    except NoResultFound:
        params = _merge_dicts({} if defaults is None else defaults, kwargs)
        return _create_object_from_params(session, model, kwargs, params)


def update_or_create(
    session: Session,
    model: Any,
    filter_by: Dict[str, Any],
    updates: Dict[str, Any],
    defaults: Optional[Dict[str, Any]] = None,
) -> tuple[Any, bool]:
    """
    Update or create a new model object.
    
    Args:
        session: SQLAlchemy session
        model: Model class
        filter_by: Dictionary of fields to look up existing object
        updates: Dictionary of fields to update
        defaults: Default values to use when creating a new object
        
    Returns:
        Tuple of (object, created) where created is True if a new object was created
    """
    try:
        # First try to find existing object
        obj = session.query(model).filter_by(**filter_by).one()
        created = False
    except NoResultFound:
        # If not found, try to create new object
        params = _merge_dicts(filter_by, {} if defaults is None else defaults, updates)
        try:
            obj, created = _create_object_from_params(session, model, filter_by, params, lock=False)
            if created:
                return obj, created
        except IntegrityError:
            # Handle race condition - someone else created the object
            session.rollback()
            obj = session.query(model).filter_by(**filter_by).one()
            created = False
    
    # Apply updates to existing object
    for k, v in updates.items():
        setattr(obj, k, v)
    session.add(obj)
    try:
        session.flush()
    except SQLAlchemyError as e:
        logger.error(f"Error updating {model.__name__}: {str(e)}")
        raise
    
    return obj, created


def check_db_health() -> bool:
    """
    Check database connection health.
    
    Returns:
        True if database is reachable, False otherwise
    """
    try:
        with db_session() as session:
            # Simple query to check database connectivity
            session.execute(text("SELECT 1"))
        return True
    except Exception as e:
        logger.error(f"Database health check failed: {str(e)}")
        return False

