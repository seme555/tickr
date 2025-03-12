import logging
from urllib.parse import urlencode
from uuid import uuid4
import json
from evizent.integrations import zyte
from .event_xml import EventXMLParser


class TicketsComClient:
    def __init__(self, fingerprint=None, timeout=5):
        self._timeout = timeout

    def _session_url(self, agency: str, org_id: str, subdomain: str) -> str:
        url = f"https://{subdomain}.tickets.com/schedule/?agency={agency}&orgid={org_id}"
        logging.debug(f"Constructed Tickets.com session URL: {url}")
        return url

    def get_scheduled_events(self, agency: str, org_id: str, subdomain: str) -> list[dict]:
        params = {
            "orgId": org_id,
            "agency": agency,
            "supportsVoucherRedemption": "true",
            "accessible": "false",
        }

        url = f"https://{subdomain}.tickets.com/api/pvodc/v1/eventschedule/?{urlencode(params)}"
        logging.debug(f"Constructed Tickets.com events schedule URL: {url}")
        session_url = self._session_url(agency, org_id, subdomain)
        responses = zyte.get_responses([url], session_url=session_url)
        for url, response in responses:
            data = json.loads(response)
            logging.debug(f"data: {data}")
            return data["eventSchedule"]["events"]

    def transform_event(self, data) -> dict:
        """
        We transform the tickets.com events here because this is where we deal with tickets.com,
        the rest of the app should know nothing about tickets.com

        This schema matches evizent.models.Event, if we had Pydantic models or TypedDict definitions,
        we should change to using those instead of just a dict, so that it's consistent.
        """
        return {
            "tickets_event_id": data["eventId"],
            "name": data["description"],
            "publicSynopsis": data.get("publicSynopsis", ""),
            "event_date": normalized_date(data["dateDetails"]["dateTime"]),
            "onsale_date": normalized_date(data["dateDetails"]["onsaleDate8601"]),
            "offsale_date": normalized_date(data["dateDetails"]["offsaleDate8601"]),
            "status": "scheduled",
        }

    def get_event_maps_xml(self, agency: str, org_id: str, tickets_event_ids: list[str], subdomain: str):
        """
        Get detailed event data for multiple events
        """
        if not tickets_event_ids:
            logging.warning("get_event_maps_xml called with empty tickets_event_ids list")
            return

        # Log request details
        logging.info(f"Requesting event maps for agency={agency}, org_id={org_id}, subdomain={subdomain}")
        logging.info(f"Total tickets_event_ids: {len(tickets_event_ids)}")
        logging.info(f"Ticket IDs: {list(tickets_event_ids)}")

        session_url = self._session_url(agency, org_id, subdomain)
        urls = {}
        responses = []
        for tickets_event_id in tickets_event_ids:
            # Use pid for MLB, eventId for MPV
            event_id_param = "pid" if subdomain == "mlb" else "eventId"
            params = {
                event_id_param: tickets_event_id,
                "agency": agency,
                "orgId": org_id,
                "supportsVoucherRedemption": "true",
                "accessible": "false",
            }
            url = f"https://{subdomain}.tickets.com/api/pvodc/v1/events/navmap/availability/?{urlencode(params)}"
            urls[url] = tickets_event_id
            logging.debug(f"Created URL for ticket ID {tickets_event_id}: {url}")

        try:
            # Get responses from Zyte
            logging.info(f"Calling zyte.get_responses with {len(urls)} URLs")
            urls_list = list(urls.keys())
            # Break URLs into chunks of 5 if needed
            if len(urls_list) > 5:
                logging.info(f"Breaking {len(urls_list)} URLs into chunks of 5")
                for i in range(0, len(urls_list), 5):
                    chunk = urls_list[i:i+5]
                    logging.debug(f"Processing chunk {i//5 + 1} with {len(chunk)} URLs")
                    responses.extend(zyte.get_responses(chunk, session_url))
            else:
                responses = zyte.get_responses(urls_list, session_url)

            # Track what we get back
            response_count = 0

            for url, response in responses:
                ticket_id = urls[url]

                if response is None:
                    logging.warning(f"No response data for URL: {url} (ticket ID: {ticket_id})")
                    yield ticket_id, None
                    continue

                response_count += 1
                logging.info(
                    f"Got valid response ({len(response)} bytes) for ticket ID: {ticket_id}"
                )
                yield ticket_id, response

            if response_count < len(urls):
                logging.warning(f"Missing {len(urls) - response_count} responses from Zyte API")

        except Exception as e:
            logging.error(f"Error fetching event maps: {str(e)}")
            # Return empty results if we encounter an error
            for ticket_id in tickets_event_ids:
                yield ticket_id, None

    def get_seat_maps_xml(
        self, agency: str, org_id: str, tickets_event_designator: str, seatmap_ids: list[str], subdomain: str
    ):
        """
        Get detailed seatmap data for multiple seatmaps
        tickets_event_designator is either pid or eventId, depending on the subdomain
        """
        if not seatmap_ids:
            return
        #This is the schedule URL
        session_url = self._session_url(agency, org_id, subdomain)

        urls = {}
        for seatmap_id in seatmap_ids:
            # Use pid for MLB, eventId for MPV
            if subdomain == "mlb":
                event_id_param = "pid"
            else:
                event_id_param = "eventId"
            params = {
                event_id_param: tickets_event_designator,
                "agency": agency,
                "orgId": org_id,
                "supportsVoucherRedemption": "true",
                "accessible": "false",
            }
            url = f"https://{subdomain}.tickets.com/api/pvodc/v1/events/seatmap/{seatmap_id}/availability/?{urlencode(params)}"
            urls[url] = seatmap_id
        logging.debug("urls: %r", list(urls.keys()))
        responses = zyte.get_responses(list(urls.keys()), session_url)
        logging.debug("responses returned:")
        for url, response in responses:
            yield urls[url], response


def normalized_date(date: str):
    return date.replace("Z", "+00:00")
