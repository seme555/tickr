import logging
from typing import TypedDict
from .data import db_session
from evizent.models import Event, EventFees


class Fee(TypedDict):
    tickets_event_id: int
    variable_fee: float
    per_ticket_fixed: float
    per_order_fixed: float


def update_event_fees(fees: list[Fee]):
    """
    Update EventFees from the given list of Fee objects.
    """
    with db_session() as session:
        updated_count = 0
        for fee in fees:
            # Get event by tickets_event_id
            event = (
                session.query(Event)
                .filter(Event.tickets_event_id == fee["tickets_event_id"])
                .first()
            )

            if not event:
                logging.warning(
                    f"Event with tickets_event_id {fee['tickets_event_id']!r} not found"
                )
                continue

            # Create or update EventFees record
            event_fees = (
                session.query(EventFees).filter(EventFees.event_id == event.id).first()
            )

            if not event_fees:
                event_fees = EventFees(
                    event_id=event.id,
                    per_order_fixed=float(fee["per_order_fixed"]),
                    per_ticket_fixed=float(fee["per_ticket_fixed"]),
                    variable_fee=float(fee["variable_fee"]),
                )
                session.add(event_fees)
                logging.info(f"Created new fees for event {event.id}: {event.name}")
            else:
                event_fees.per_order_fixed = float(fee["per_order_fixed"])
                event_fees.per_ticket_fixed = float(fee["per_ticket_fixed"])
                event_fees.variable_fee = float(fee["variable_fee"])
                logging.info(f"Updated fees for event {event.id}: {event.name}")
            
            updated_count += 1
        
        # Session commit is handled automatically by the db_session context manager
        logging.info(f"Updated fees for {updated_count} events")

