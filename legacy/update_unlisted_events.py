"""
Update Unlisted Events Workflow

Updates events that have no skybox_event_id (NULL) to mark them as not listed (-1)
and sets their status accordingly.
"""

from evizent.env import logging, configure_logging
from evizent.api.data import db_session
from sqlalchemy import text


def update_unlisted_events() -> str:
    """
    Updates events with NULL skybox_event_id to -1 and status to 'not listed'.
    
    Returns:
        str: Summary of the operation
    """
    logging.info("Starting update_unlisted_events workflow")
    
    with db_session() as session:
        # Update all events where skybox_event_id is NULL
        result = session.execute(
            text("""
                UPDATE events 
                SET skybox_event_id = -1,
                    status = 'not listed'
                WHERE skybox_event_id IS NULL
                RETURNING id
            """)
        )
        
        # Count affected rows
        affected_rows = len(result.fetchall())
        
        session.commit()
        
    logging.info(f"Updated {affected_rows} events")
    return f"Updated {affected_rows} events to not listed status"


if __name__ == "__main__":
    configure_logging("update_unlisted_events")
    update_unlisted_events() 