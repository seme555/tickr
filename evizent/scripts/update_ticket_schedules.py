"""
Event Sync Workflow
This script takes in a list of schedules (agency, org_id) and loads the new events, with high level,
but not detailed seat level data into the database.
"""

from evizent.env import logging, configure_logging
from evizent.integrations.ticketscom import TicketsComClient
from evizent.api.events import load_event_data

AGENCIES = [
    # Format: (agency, org_id, subdomain)
    ("FSCV_SNG_MPV", 45429, "mpv"),
    #("LKLD_PLAGENCY_MPV", 39189, "mpv"),
    #("MILB_MPV", 53713, "mlb"),
    #("ASUV_MPV", 53490, "mpv"), 
    #("RIAV_PL_MPV", 54529, "mpv"),
    ("RSXV_CONCERTS_MPV", 49789, "mlb"),
    #("WTFV_PLAGENCY_MPV", 44689, "mpv")
]

def update_ticket_schedules():
    """
    Syncs schedules across agencies.

    `agencies` should be tuples of (agency name, org id, subdomain)
    """
    schedules = request_ticketscom_agency_events()
    return load_schedules(schedules)


def request_ticketscom_agency_events():
    """Request events from TicketsCom for each schedule"""
    client = TicketsComClient()
    schedules = []
    for agency, org_id, subdomain in AGENCIES:
        logging.info(f"Requesting events for {agency} ({org_id}) on {subdomain}")
        events = client.get_scheduled_events(agency, org_id, subdomain)
        schedules.append({
            "agency": agency, 
            "org_id": org_id, 
            "events": events,
            "subdomain": subdomain
        })
    return schedules


def load_schedules(schedules):
    """Loads the schedules into the database"""
    total = 0
    logging.info("Loading schedules...")

    for sched in schedules:
        load_event_data(**sched)
        count = len(sched["events"])
        total += count
        logging.info(f"{sched['agency']} {sched['org_id']} - events: {count}")

    logging.info(f"Total events: {total}")
    return total

if __name__ == "__main__":
    configure_logging("update_ticket_schedules")
    update_ticket_schedules()
