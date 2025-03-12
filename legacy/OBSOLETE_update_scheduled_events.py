from datetime import timedelta

from evizent.api import events, seats
from evizent.api.events import EventInfo



def update_scheduled_events():
    """
    Get scheduled events from the database and process them to ultimately create seatpacks
    """
    # NOTE: This does not actually run the code!
    # This builds a DAG and registers it with Airflow.
    # see: https://airflow.apache.org/docs/apache-airflow/2.2.1/tutorial.html#it-s-a-dag-definition-file

    info = get_scheduled_events()
    info = sync_event_maps(info)
    sync_seat_maps(info)

def get_scheduled_events() -> list[EventInfo]:
    """
    Queries the api for all scheduled events.

    See evizent.api.events::get_scheduled_events() for more.
    """
    return events.get_scheduled_events()

def sync_event_maps(info: list[EventInfo]) -> list[EventInfo]:
    """
    Goes to the ticket provider for each event and updates it with extended event map data, and
    then loads that into the database.

    TODO: parallelize this
    """
    return events.sync_event_maps(info)

def sync_seat_maps(info: list[EventInfo]) -> list[EventInfo]:
    """
    Gets the detailed seat maps for each event, loads them into the database

    Returns

    TODO: parallelize this
    """
    return seats.sync_seat_maps(info)

if __name__ == "__main__":
    # This registers the dag
    update_scheduled_events()
