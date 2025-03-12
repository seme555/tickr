from .data import db_session
from evizent.models import Event, Section, Seatmap
from evizent.integrations.ticketscom import TicketsComClient
from xml.etree import ElementTree as ET
import logging

def get_seatmap_ids(root: ET):
    """
    Extracts the seatmap configuration from the event map XML.
    """
    config = root.find("seatmap_config")
    if config is None:
        return []
    return [int(el.get('id')) for el in config.iter("seatmap")]

def get_section_ids(root: ET):
    mapping = {}
    for el in root.iter('section'):
        mapping[el.get('code')] = int(el.get('id'))
    return mapping

def get_seat_index(root: ET, section_id:int, row:str, low_seat:int, high_seat:int):
    for el in root.iter("row"):
        seats = el.get('seats')
        if not seats:
            continue
        for seat in seats.split('|'):
            parts = seat.split(',')
            if len(parts) < 5:
                continue
            seat_index = int(parts[1])
            seat_section = int(parts[3])
            seat_row = parts[4]
            #TODO: fix this at the event map/seatmap level. See issue https://github.com/Evizent/evizent-core/issues/45
            if not parts[5].isnumeric():
                logging.warning(f"Found non-numeric seat number, considering that seat unavailable: {parts[5]}")
                return None
            seat_number = int(parts[5])
            if seat_section == section_id and seat_row == row and low_seat <= seat_number <= high_seat:
                return seat_index
    return None

class SeatRange:
    def __init__(self, mask: str):
        self.mask = mask
        self.ranges = []
        self.items = set()
        if not mask:
            return
        for group in mask.split('|'):
            if '-' not in group:
                self.items.add(int(group))
            else:
                start, end = group.split('-')
                self.ranges.append((int(start), int(end)))
    
    def __contains__(self, seat_index: int):
        if seat_index in self.items:
            return True
        for start, end in self.ranges:
            if start <= seat_index <= end:
                return True
        return False
    
    def __repr__(self):
        return f'SeatRange({self.mask!r})'
    
class SeatAvailability:
    def __init__(self, root: ET):
        avail = next(root.iter('availability'))
        if avail is None:
            self.available_selectable_mask = ()
            self.locked_by_current_user_mask = ()
            self.locked_by_others_mask = ()
            self.unavailable_unselectable_mask = ()
            return

        self.available_selectable_mask = SeatRange(avail.get('available_selectable_mask'))
        self.locked_by_current_user_mask = SeatRange(avail.get('locked_by_current_user_mask'))
        self.locked_by_others_mask = SeatRange(avail.get('locked_by_others_mask'))
        self.unavailable_unselectable_mask = SeatRange(avail.get('unavailable_unselectable_mask'))
    
    def __contains__(self, seat_index: int):
        if seat_index is None:
            return False
        seat_index = int(seat_index)
        return (
            seat_index in self.locked_by_current_user_mask or
            seat_index in self.available_selectable_mask and not (
                seat_index in self.locked_by_others_mask or
                seat_index in self.unavailable_unselectable_mask
            )
        )
    
    def __repr__(self):
        items = {k: v for k, v in self.__dict__.items() if isinstance(v, SeatRange) and v.mask}
        return f'SeatAvailability({items!r})'

def check_seat_availability(source:str, section_id:int, row:str, low_seat:int, high_seat:int):
    root = ET.fromstring(source)
    logging.debug(f"Root map response: {ET.tostring(root, encoding='unicode')}")
    seat_index = get_seat_index(root, section_id, row, low_seat, high_seat)
    if seat_index is None:
        return False
    seat_availability = SeatAvailability(root)
    return seat_index in seat_availability


def verify_seat_pack_is_available_on_ticketscom(skybox_event_id:int, section:str, row:str, low_seat:int, high_seat:int):
    """
    Confirms the given seatpack is available on ticketscom.
    """
    with db_session() as session:
        event = session.query(Event).filter(Event.skybox_event_id == int(skybox_event_id)).first()
        if not event:
            logging.error(f"Event with skybox_event_id {skybox_event_id} not found")
            return False
            
        schedule = event.schedule
        if not schedule:
            logging.error(f"No schedule found for event {skybox_event_id}")
            return False
            
        # Extract all schedule attributes we need while in session
        subdomain = schedule.subdomain
        agency = schedule.agency
        org_id = schedule.org_id
        
        if subdomain == "mpv":
            tickets_event_designator = event.tickets_event_id
        elif subdomain == "mlb":
            tickets_event_designator = event.tickets_pid
        else:
            raise ValueError(f"Unknown subdomain: {subdomain}")

    client = TicketsComClient()
    pairs = list(client.get_event_maps_xml(agency, org_id, [tickets_event_designator], subdomain))
    _, source = pairs[0]
    logging.debug(f"Source: {source}")
    if not source:
        logging.debug(f"No source found for event {tickets_event_designator}")
        return False

    root = ET.fromstring(source)
    seatmap_ids = get_seatmap_ids(root)
    section_ids = get_section_ids(root)
    logging.debug(f"Section: {section}")
    logging.debug(f"Seatmap ids: {seatmap_ids}")
    logging.debug(f"Section ids: {section_ids}")

    # Get seatmap_id from database based on section
    with db_session() as session:
        section_obj = session.query(Section).join(
            Event, Section.event_id == Event.id
        ).join(
            Seatmap, Section.seatmap_id == Seatmap.id
        ).filter(
            Event.skybox_event_id == skybox_event_id,
            Section.code == section
        ).first()
        
        if not section_obj:
            logging.error(f"No section found for section {section}")
            return False
            
        seatmap = session.query(Seatmap).get(section_obj.seatmap_id)
        if not seatmap:
            logging.error(f"No seatmap found for section {section}")
            return False
            
        seatmap_ids = seatmap.seatmap_id
        logging.debug(f"Using seatmap_id {seatmap_ids} from section mapping")
        if not section_obj:
            logging.debug(f"No section found for section {section}")
            return False
        logging.debug(f"Using seatmap_id {seatmap_ids} from section mapping")
    
    if section not in section_ids:
        logging.debug(f"Section {section} not found in section_ids {section_ids}")
        return False
        
    # Only process the seatmap that contains our section
    for seatmap_id, source in client.get_seat_maps_xml(agency, org_id, tickets_event_designator, [seatmap_ids], subdomain):
        if source is None:
            logging.debug(f"No source found for seatmap {seatmap_id}")
            continue
        if check_seat_availability(source, section_ids[section], row, low_seat, high_seat):
            return True
            
    return False
    
