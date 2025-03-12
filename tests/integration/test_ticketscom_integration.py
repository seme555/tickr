import json
import pytest
from evizent.integrations.zyte import get_responses_async
from evizent.integrations.ticketscom import (
    TicketsComClient,
    EventXMLParser,
    get_seatmap_ids,
    get_price_mapping,
)

AGENCY = ("FSCV_SNG_MPV", 45429, "mpv")

@pytest.fixture(scope="module")
def client():
    return TicketsComClient()


@pytest.fixture(scope="module")
def parser():
    return EventXMLParser()


def save_fixture(name, data):
    with open(f"tests/fixtures/{name}", "w") as o:
        if name.endswith(".xml"):
            o.write(data)
        else:
            json.dump(data, o)


@pytest.mark.integration_test
def test_get_scheduled_events(client):
    """
    Get scheduled events from the tickets com client, this will spin up the headless chrome to get
    the fingerprint (headers + cookies) needed.
    """
    events = client.get_scheduled_events(*AGENCY)
    save_fixture("event-list.json", events)
    save_fixture("event-data.json", events[0])
    assert len(events) >= 1


@pytest.mark.integration_test
def test_get_event_map(event_data, client, parser):
    # Get the event map
    xml = client.get_event_maps_xml(*AGENCY, event_data["eventId"])

    # Make sure we actually got the event xml
    assert xml.startswith("<?xml ")
    save_fixture("event-map-source.xml", xml)

    # Parse
    event_map = parser.parse_event_xml(xml)
    assert event_map["map_response"]
    assert event_map["venue"]["id"]

    save_fixture("event-map.json", event_map)


@pytest.mark.integration_test
def test_get_seat_map(event_data, event_map, parser, client):
    seatmap_data = None

    # Get the first processable seatmap
    for map_id in get_seatmap_ids(event_map):
        # This try block is just here so that we only process one seat map, as a lot come back but
        # not all are processable
        try:
            xml = client.get_seat_map_xml(*AGENCY, event_data["eventId"], map_id)

            assert xml.startswith("<?xml ")
            save_fixture("seat-map.xml", xml)

            # Parse
            seatmap_data = parser.parse_seatmap_xml(xml)
            save_fixture("seat-map.json", seatmap_data)

            break
        except Exception as e:
            print(repr(e))

    assert seatmap_data
    assert seatmap_data["id"]


@pytest.mark.asyncio
@pytest.mark.integration_test
async def test_get_seat_map_zyte_no_session(event_data, event_map, parser, client):
    urls = [
        "https://mpv.tickets.com/api/pvodc/v1/events/seatmap/3364/availability/?eventId=3804&agency=LKLD_PLAGENCY_MPV&orgId=39189&supportsVoucherRedemption=true&accessible=false"
    ]

    # Getting it without a session url should fail
    async for url, body in get_responses_async(urls):
        assert body is None


@pytest.mark.asyncio
@pytest.mark.integration_test
async def test_get_seat_map_zyte():
    urls = [
        "https://mpv.tickets.com/api/pvodc/v1/events/seatmap/3364/availability/?eventId=3804&agency=LKLD_PLAGENCY_MPV&orgId=39189&supportsVoucherRedemption=true&accessible=false",
        "https://mpv.tickets.com/api/pvodc/v1/events/seatmap/3366/availability/?eventId=3804&agency=LKLD_PLAGENCY_MPV&orgId=39189&supportsVoucherRedemption=true&accessible=false",
        "https://mpv.tickets.com/api/pvodc/v1/events/seatmap/3361/availability/?eventId=3804&agency=LKLD_PLAGENCY_MPV&orgId=39189&supportsVoucherRedemption=true&accessible=false",
        "https://mpv.tickets.com/api/pvodc/v1/events/seatmap/3327/availability/?eventId=3804&agency=LKLD_PLAGENCY_MPV&orgId=39189&supportsVoucherRedemption=true&accessible=false",
        "https://mpv.tickets.com/api/pvodc/v1/events/seatmap/3381/availability/?eventId=3804&agency=LKLD_PLAGENCY_MPV&orgId=39189&supportsVoucherRedemption=true&accessible=false",
        "https://mpv.tickets.com/api/pvodc/v1/events/seatmap/3301/availability/?eventId=3804&agency=LKLD_PLAGENCY_MPV&orgId=39189&supportsVoucherRedemption=true&accessible=false",
        "https://mpv.tickets.com/api/pvodc/v1/events/seatmap/3263/availability/?eventId=3804&agency=LKLD_PLAGENCY_MPV&orgId=39189&supportsVoucherRedemption=true&accessible=false",
        "https://mpv.tickets.com/api/pvodc/v1/events/seatmap/3341/availability/?eventId=3804&agency=LKLD_PLAGENCY_MPV&orgId=39189&supportsVoucherRedemption=true&accessible=false",
    ]

    session_url = "https://mpv.tickets.com/schedule/?agency=LKLD_PLAGENCY_MPV&orgid=39189"
    session_url_with_event = (
        "https://mpv.tickets.com/?agency=LKLD_PLAGENCY_MPV&orgid=39189&eventId=3804"
    )

    # Getting it without a session url should fail
    async for url, body in get_responses_async(urls[:1]):
        assert body is None

    # Getting it with a session url should work
    async for url, body in get_responses_async(urls, session_url):
        print(url)
        assert body and len(body) > 100
