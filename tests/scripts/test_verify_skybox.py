import pytest
from evizent.api.verification import verify_seat_pack_is_available_on_ticketscom
from evizent.models import Event, Venue, Schedule
from evizent.api.data import db_session

@pytest.fixture(autouse=True, scope="module")
def setup_events(skybox_inventory, event_map_33246):
    event_data = skybox_inventory[0]['event']

    schedule = Schedule(id=1, agency="FSCV_SNG_MPV", org_id=45429)
    venue = Venue(id=1, skybox_venue_id=event_data['venue']['id'])
    event = Event(id=1, skybox_event_id=event_data['id'], tickets_event_id=33246, schedule_id=1, venue_id=1)

    with db_session() as session:
        session.add(schedule)
        session.add(venue)
        session.add(event)
        session.commit()

@pytest.fixture(autouse=True)
def mock_event_maps(mocker, event_map_33246):
    # Mock the event maps
    mocker.patch('evizent.api.verification.TicketsComClient.get_event_maps_xml', 
                 return_value=[(33246, event_map_33246)])

@pytest.fixture
def skybox_seat_groups(skybox_inventory):
    return [{'section': row['section'],
                'row': row['row'],
                'low_seat': row['lowSeat'],
                'high_seat': row['highSeat'],
                'skybox_event_id': row['event']['id']} for row in skybox_inventory]


def test_verify_seats_not_available(skybox_seat_groups, seat_map_10606, seat_map_10598, mocker):
    """
    In this one, we make our seats unavailable
    """
    mocker.patch('evizent.api.verification.TicketsComClient.get_seat_maps_xml', 
                 return_value=[(10606, seat_map_10606), 
                               (10598, seat_map_10598)])

    for group in skybox_seat_groups:
        assert not verify_seat_pack_is_available_on_ticketscom(**group)
    
def test_verify_seats_available(skybox_seat_groups, seat_map_10606_avail, seat_map_10598, mocker):
    """
    In this one, they are available, everything is good
    """
    # In this one, we make our seats available
    mocker.patch('evizent.api.verification.TicketsComClient.get_seat_maps_xml', 
                 return_value=[(10606, seat_map_10606_avail), 
                               (10598, seat_map_10598)])
    
    for group in skybox_seat_groups:
        assert verify_seat_pack_is_available_on_ticketscom(**group)

def test_verify_seats_missing(skybox_seat_groups, seat_map_10598, mocker):
    """
    In this one, we pretend the seat is missing from the event
    """
    # Now let's pretend the seat isn't even in the event
    mocker.patch('evizent.api.verification.TicketsComClient.get_seat_maps_xml', 
                 return_value=[(10598, seat_map_10598)])
    
    for group in skybox_seat_groups:
        assert not verify_seat_pack_is_available_on_ticketscom(**group)