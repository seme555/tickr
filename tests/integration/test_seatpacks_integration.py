import pytest
from evizent.api.seats import load_seatmap_data, update_seatmap_availability
from evizent.api.seatpacks import update_seatpacks
from evizent.api.events import load_event_map
from evizent.integrations.ticketscom import get_price_mapping


@pytest.mark.integration_test
def test_sync_seatpacks_with_skybox(event_data, event_map, seat_map):
    """
    Test syncing seatpacks with skybox.
    This is an integration test that requires the actual Skybox API.
    """
    # Make sure the event_map is loaded before
    load_event_map(event_map)

    price_mapping = get_price_mapping(event_map)
    event_id = event_data["eventId"]
    venue_id = event_map["venue"]["id"]

    load_seatmap_data(event_id, venue_id, seat_map, price_mapping)
    update_seatmap_availability(venue_id, seat_map)

    # Run the main function here
    # update_seatpacks()

    # TODO: Should look at skybox and verify our updates are correct
    # assert False
