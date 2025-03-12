import pytest
from evizent.api.events import load_event_map
#from evizent.api.venues import sync_skybox_venues
from evizent.models import Venue, Event
from evizent.api.data import db_session


def find_venue(venue: dict, query_results: list):
    venue_name = venue["name"]
    venue_city = venue["address"]["city"]

    for id, truncated_name, city in query_results:
        if venue_name.startswith(truncated_name) and venue_city == city:
            return True
    return False

'''
@pytest.mark.integration_test
def test_sync_skybox(event_map):
    """
    Test syncing venues with Skybox.
    This is an integration test that requires the actual Skybox API.
    """
    event_id = load_event_map(event_map)

    # First let's remove the skybox_id
    _remove_skybox_venue_id_with_event(event_id)

    conflicts = sync_skybox_venues()
    assert not conflicts

    # Let's do it again and make sure it doesn't fail
    conflicts = sync_skybox_venues()
    assert not conflicts


@pytest.mark.integration_test
def test_sync_skybox_conflicts(mocker, event_map, events_with_conflict):
    """
    Test syncing venues with Skybox when there are conflicts.
    This is an integration test that mocks the Skybox API response.
    """
    event_id = load_event_map(event_map)

    # First let's remove the skybox_id
    _remove_skybox_venue_id_with_event(event_id)

    # We will mock the response that comes back from skybox,
    # so it has multiple events with similar names
    mocker.patch(
        "evizent.integrations.skybox.SkyboxClient.search_events",
        return_value=events_with_conflict,
    )

    conflicts = sync_skybox_venues()
    assert conflicts

    # Let's do it again and make sure it doesn't fail
    conflicts = sync_skybox_venues()
    assert conflicts
'''

def _remove_skybox_venue_id_with_event(event_id):
    with db_session() as session:
        event = session.query(Event).get(event_id)
        venue = event.venue
        venue.skybox_venue_id = 0
        session.commit()


@pytest.fixture
def events_with_conflict():
    return [
        {
            "id": 5267963,
            "name": "The Price Is Right Live (18+ Event)",
            "date": "2025-03-28T20:00:00",
            "venue": {
                "id": 3785,
                "name": "Fantasy Springs Resort Casino",
                "address": "84245 Indio Springs Dr",
                "city": "Indio",
                "state": "CA",
                "country": "US",
                "postalCode": "92203",
                "phone": "(760) 342-5000",
                "timeZone": "America/Los_Angeles",
            },
            "performerId": 18946,
            "performer": {
                "id": 18946,
                "name": "The Price Is Right Live",
                "eventType": "THEATER",
                "category": {"id": 69, "name": "Other Theater", "eventType": "THEATER"},
            },
            "keywords": "The Price Is Right Live, Fantasy Springs Resort Casino, Indio, CA, The Price Is Right Live (18+ Event)",
            "chartUrl": "http://d2o50i5c2dr30a.cloudfront.net/c3117a30-73c1-4e8f-8d39-cc60f6ec0d51.jpg",
            "stubhubEventId": 155628583,
            "stubhubEventUrl": "https://www.stubhub.com/the-price-is-right-live-indio-tickets-3-28-2025/event/155628583/",
            "tags": None,
            "notes": None,
            "eiEventId": 0,
            "optOutReplenishment": False,
            "ticketCount": None,
            "mySoldTickets": 0,
            "myCancelledTickets": 0,
            "disabled": False,
            "vividSeatsEventUrl": "http://www.vividseats.com/shop/viewTickets.shtml?productionId=5267963",
        },
        {
            "id": 5279227,
            "name": "Dancing with the Stars",
            "date": "2025-04-04T20:00:00",
            "venue": {
                "id": 3784758,
                "name": "Fantasy Springs Resort Casino #2",
                "address": "84246 Indio Springs Dr",
                "city": "Indio",
                "state": "CA",
                "country": "US",
                "postalCode": "92203",
                "phone": "(760) 342-5001",
                "timeZone": "America/Los_Angeles",
            },
            "performerId": 11491,
            "performer": {
                "id": 11491,
                "name": "Dancing with the Stars",
                "eventType": "THEATER",
                "category": {
                    "id": 22,
                    "name": "Ballet and Dance",
                    "eventType": "THEATER",
                },
            },
            "keywords": "Dancing with the Stars, Fantasy Springs Resort Casino, Indio, CA, Dancing with the Stars",
            "chartUrl": "http://d2o50i5c2dr30a.cloudfront.net/ef591997-0669-427d-b73c-d47d7af39105.jpg",
            "stubhubEventId": 155750503,
            "stubhubEventUrl": "https://www.stubhub.com/dancing-with-the-stars-tour-indio-tickets-4-4-2025/event/155750503/?qid=5101a49bb384a09344d845a5f5527d6f&index=stubhub_breadcrumb_exp&ut=cc0aa5793aea526e8f9de41380517c4b0157c0e7&quantity=2",
            "tags": None,
            "notes": None,
            "eiEventId": 0,
            "optOutReplenishment": False,
            "ticketCount": None,
            "mySoldTickets": 0,
            "myCancelledTickets": 0,
            "disabled": False,
            "vividSeatsEventUrl": "http://www.vividseats.com/shop/viewTickets.shtml?productionId=5279227",
        },
    ]
