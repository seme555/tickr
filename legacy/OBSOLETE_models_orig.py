from dataclasses import dataclass, field
from typing import List, Dict, Optional, Set
from datetime import datetime
from urllib.parse import urljoin
import xml.etree.ElementTree as ET
import traceback
import logging
import re
import dateutil.parser  # You'll need to install python-dateutil if not already installed
from dateutil import tz

from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    Float,
    ForeignKey,
    DateTime,
    Boolean,
    Numeric,
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import (
    relationship,
    Session,
    joinedload,
    sessionmaker,
    scoped_session,
)
from sqlalchemy.types import TypeDecorator

tzinfos = {
    "EST": tz.gettz("America/New_York"),
    "EDT": tz.gettz("America/New_York"),
    "CST": tz.gettz("America/Chicago"),
    "CDT": tz.gettz("America/Chicago"),
    "MST": tz.gettz("America/Denver"),
    "MDT": tz.gettz("America/Denver"),
    "PST": tz.gettz("America/Los_Angeles"),
    "PDT": tz.gettz("America/Los_Angeles"),
}

# comment out so it doesn't interfere with the other file's logging
"""
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s'
)"""

logger = logging.getLogger(__name__)

Base = declarative_base()


class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True)
    venue_id = Column(Integer, ForeignKey("venues.id"))
    schedule_id = Column(Integer, ForeignKey("schedules.id"))
    skybox_event_id = Column(Integer)
    tickets_event_id = Column(Integer)  # From tickets.com XML eventId
    name = Column(String)
    description = Column(String)
    publicSynopsis = Column(String)
    event_date = Column(DateTime)
    doors_time = Column(DateTime)
    onsale_date = Column(DateTime)
    offsale_date = Column(DateTime)
    status = Column(String)  # e.g., 'scheduled', 'cancelled', 'past', 'inactive'

    # Move these relationships from Venue to Event
    price_scales = relationship("PriceScale", back_populates="event")
    # extended_defs = relationship("ExtendedDef", back_populates="event")
    buyer_types = relationship("BuyerType", back_populates="event")

    # Keep the venue relationship
    venue = relationship("Venue", back_populates="events")
    schedule = relationship("Schedule", back_populates="events")
    sections = relationship("Section", back_populates="event")
    seatmaps = relationship("Seatmap", back_populates="event")


# seems completely synonymous with layout, I'm going to try to merge them.
class Section(Base):
    __tablename__ = "sections"

    id = Column(Integer, primary_key=True)
    layout_id = Column(
        Integer
    )  # not using foreign key because I want to eliminate layout altogether, redundant with seatmap
    seatmap_id = Column(Integer, ForeignKey("seatmaps.id"))
    event_id = Column(Integer, ForeignKey("events.id"))
    code = Column(String)  # Section code (e.g., "ORCH", "BALC")
    desc = Column(String)  # Section description
    capacity = Column(Integer)
    available = Column(Integer)
    max_contiguous = Column(Integer)
    status = Column(String)  # e.g., 'open', 'sold_out', 'held'
    public_desc = Column(String)
    section_public_code = Column(String)
    short_public_desc = Column(String)
    # layout_id = Column(Integer, ForeignKey('layouts.id'))
    type = Column(String)  # e.g. "RESERVED", "GENERAL_ADMISSION"

    seatmap = relationship("Seatmap", back_populates="sections")
    event = relationship("Event", back_populates="sections")
    inventory = relationship("SectionInventory", back_populates="section")
    seats = relationship("Seat", back_populates="section")
    rows = relationship("Row", back_populates="section")


# can we get rid of this?
class SectionInventory(Base):
    __tablename__ = "section_inventory"

    id = Column(Integer, primary_key=True)
    section_id = Column(Integer, ForeignKey("sections.id"))
    price_scale_id = Column(Integer, ForeignKey("price_scales.id"))
    available = Column(Integer)
    max_contiguous = Column(Integer)

    section = relationship("Section", back_populates="inventory")


class Seatmap(Base):
    __tablename__ = "seatmaps"

    id = Column(Integer, primary_key=True)
    seatmap_id = Column(
        Integer
    )  # these are not unique, but the seatmap_id + event_id is.
    event_id = Column(Integer, ForeignKey("events.id"))
    code = Column(String)
    desc = Column(String)
    is_primary = Column(Boolean, default=False)

    event = relationship("Event", back_populates="seatmaps")
    layouts = relationship("Layout", back_populates="seatmap")
    sections = relationship("Section", back_populates="seatmap")


# this is the table of TARGET seat packs that are created by the seat_pack algorithm
# I can't imagine we need to store all the cushion packs.
class SeatPack(Base):
    __tablename__ = "seat_packs"

    id = Column(Integer, primary_key=True)
    event_id = Column(Integer, ForeignKey("events.id"))
    skybox_PO = Column(Integer)
    skybox_line = Column(Integer)
    list_price = Column(Numeric(10, 2))
    broadcast = Column(Boolean)
    inventory_id = Column(Integer)
    section_id = Column(Integer, ForeignKey("sections.id"))
    time_added = Column(DateTime)
    time_updated = Column(
        DateTime
    )  # is this the way to do it?  It would nice to track the frequency of movements
    is_archived = Column(Boolean, default=False)
    seats = relationship("Seat", back_populates="seat_pack")


# Layouts and sections are really synonymous. Can we get rid of this or merge with section?
class Layout(Base):
    __tablename__ = "layouts"

    id = Column(Integer, primary_key=True)
    seatmap_id = Column(Integer, ForeignKey("seatmaps.id"))
    layout_id = Column(Integer)  # from the seatmap xml
    code = Column(String)  # e.g., "ORCHL" for Orchestra Left
    desc = Column(String)
    cell_coord = Column(String)  # e.g., "20,168"
    type = Column(String)  # e.g., "RESERVED", "GENERAL_ADMISSION"

    seatmap = relationship("Seatmap", back_populates="layouts")
    # rows = relationship("Row", back_populates="layout")


class Row(Base):
    __tablename__ = "rows"

    id = Column(Integer, primary_key=True)
    # layout_id = Column(Integer, ForeignKey('layouts.id'))
    section_id = Column(Integer, ForeignKey("sections.id"))
    y_cell_coord = Column(Integer)

    # layout = relationship("Layout", back_populates="rows")
    section = relationship("Section", back_populates="rows")
    seats = relationship("Seat", back_populates="row")


class Seat(Base):
    __tablename__ = "seats"

    id = Column(Integer, primary_key=True)
    seat_id = Column(Integer)
    price_scale_id = Column(Integer, ForeignKey("price_scales.id"))
    row_id = Column(Integer, ForeignKey("rows.id"))
    section_id = Column(Integer, ForeignKey("sections.id"))
    seat_pack_id = Column(Integer, ForeignKey("seat_packs.id"))
    seat_index = Column(Integer)
    x_coord = Column(Integer)
    y_coord = Column(Integer)
    row_label = Column(String)  # e.g., "A", "B", etc.
    seat_number = Column(String)
    is_reserved = Column(Boolean, default=True)
    is_available = Column(Boolean, default=False)
    available_reason = Column(String)

    row = relationship("Row", back_populates="seats")
    section = relationship("Section", back_populates="seats")
    seat_pack = relationship("SeatPack", back_populates="seats")
    price_scale = relationship("PriceScale", back_populates="seats")


# this is the table of schedules we check periodically for new events. This will be populated manually to begin with.
class Schedule(Base):
    __tablename__ = "schedules"

    id = Column(Integer, primary_key=True)
    agency = Column(String)  # e.g., 'tickets'
    org_id = Column(Integer)  # Organization/Venue ID from the agency
    active = Column(Boolean, default=True)  # Replaces state field
    subdomain = Column(String)  # e.g., mlb or mpv
    last_check = Column(DateTime)  # When we last checked for events

    events = relationship("Event", back_populates="schedule")


class Venue(Base):
    __tablename__ = "venues"

    id = Column(Integer, primary_key=True)
    # event_id = Column(Integer, ForeignKey('events.id'))
    skybox_venue_id = Column(Integer)
    tickets_venue_id = Column(Integer)  # From tickets.com XML
    code = Column(String)
    desc = Column(String)
    display_order = Column(Integer)
    name = Column(String)
    orientation = Column(String)
    public_desc = Column(String)
    public_synopsis = Column(String)
    short_public_desc = Column(String)
    stage_desc = Column(String)
    timestamp = Column(DateTime)

    # Address fields
    address1 = Column(String)
    address2 = Column(String)
    city = Column(String)
    country_code = Column(String)
    postal_code = Column(String)
    sub_country_code = Column(String)
    sub_country_name = Column(String)

    # Relationships - removed sections and seatmaps
    events = relationship("Event", back_populates="venue")


# Helper Classes
class AvailabilityMask:
    def __init__(self, mask_str: str):
        self.ranges = self._parse_mask(mask_str) if mask_str else []

    def _parse_mask(self, mask_str: str) -> List[tuple]:
        """Parse a mask string into a list of ranges"""
        ranges = []
        if not mask_str:
            return ranges

        for range_str in mask_str.split("|"):
            if "-" in range_str:
                start, end = map(int, range_str.split("-"))
                ranges.append((start, end))
            else:
                num = int(range_str)
                ranges.append((num, num))
        return ranges

    def contains(self, seat_index: int) -> bool:
        """Check if a seat index is within any of the ranges"""
        return any(start <= seat_index <= end for start, end in self.ranges)


class SeatAvailability:
    def __init__(
        self,
        available_selectable_mask: str = "",
        locked_by_current_user_mask: str = "",
        locked_by_others_mask: str = "",
        unavailable_unselectable_mask: str = "",
    ):
        self.available_selectable = AvailabilityMask(available_selectable_mask)
        self.locked_by_current_user = AvailabilityMask(locked_by_current_user_mask)
        self.locked_by_others = AvailabilityMask(locked_by_others_mask)
        self.unavailable_unselectable = AvailabilityMask(unavailable_unselectable_mask)

    def is_available(self, seat_index: int) -> bool:
        """Check if a seat is available"""
        return (
            self.available_selectable.contains(seat_index)
            and not self.locked_by_current_user.contains(seat_index)
            and not self.locked_by_others.contains(seat_index)
            and not self.unavailable_unselectable.contains(seat_index)
        )


@dataclass
class PriceScaleInfo:
    """Helper class to store price scale information from both endpoints"""

    id: int
    ref_price: Numeric
    currency: str
    mask: Optional[str] = None
    code: Optional[str] = None
    color: Optional[str] = None
    desc: Optional[str] = None
    display_order: Optional[int] = None
    min_tickets: Optional[int] = None
    pricescale_group_id: Optional[int] = None
    public_desc: Optional[str] = None
    public_synopsis: Optional[str] = None
    short_public_desc: Optional[str] = None
    text_color: Optional[str] = None
    buyer_types: List[Dict] = field(default_factory=list)

    def matches_availability_data(self, other: "PriceScaleInfo") -> bool:
        """Check if this pricescale matches data from availability endpoint"""
        return (
            self.id == other.id
            and self.ref_price == other.ref_price
            and self.currency == other.currency
        )


class PriceScaleMapping:
    """Helper class to manage seat-to-pricescale mappings"""

    def __init__(self):
        self.seat_to_pricescale: Dict[int, int] = {}
        self.pricescales: Dict[int, PriceScaleInfo] = {}

    def add_from_availability(self, pricescale_data: Dict):
        """Add pricescale from availability endpoint"""
        # not clear what the "availability endpoint" is, but ps_id is just the generic 1001 type thing.
        try:
            ps_id = int(str(pricescale_data["id"]).strip())
            logger.debug(f"Processing price scale from availability - ID: {ps_id}")

            ps = PriceScaleInfo(
                id=ps_id,
                ref_price=Numeric(str(pricescale_data["ref_price"])),
                currency=pricescale_data["currency"].strip(),
                code=pricescale_data.get("code", "").strip(),
                color=pricescale_data.get("color", "").strip(),
                desc=pricescale_data.get("desc", "").strip(),
                display_order=int(pricescale_data.get("display_order", 0)),
                min_tickets=int(pricescale_data.get("min_tickets", 1)),
                pricescale_group_id=int(pricescale_data.get("pricescale_group_id", 0)),
                public_desc=pricescale_data.get("public_desc", "").strip(),
                public_synopsis=pricescale_data.get("public_synopsis", "").strip(),
                short_public_desc=pricescale_data.get("short_public_desc", "").strip(),
                text_color=pricescale_data.get("text_color", "").strip(),
                buyer_types=pricescale_data.get("buyer_types", []),
            )
            # now we have a dictionary of price scales with the id as the key and the price scale info as the value.
            self.pricescales[ps_id] = ps
            logger.debug(f"Added price scale {ps_id} from availability")

        except Exception as e:
            logger.error(f"Error processing availability price scale data: {e}")
            logger.error(f"Price scale data was: {pricescale_data}")

    def add_from_seatmap(self, pricescale_data: Dict):
        """Add pricescale from seatmap endpoint and process mask"""
        try:
            ps_id = int(pricescale_data["id"].strip())
            mask = pricescale_data.get("mask", "").strip()
            logger.debug(f"Processing price scale ID {ps_id} with mask: {mask}")

            if mask:
                ranges = mask.split("|")
                logger.debug(f"Split mask into ranges: {ranges}")

                for range_str in ranges:
                    range_str = range_str.strip()
                    try:
                        if "-" in range_str:
                            start, end = map(int, range_str.split("-"))
                            logger.debug(
                                f"Adding seats {start} to {end} for price scale {ps_id}"
                            )
                            for seat_index in range(start, end + 1):
                                self.seat_to_pricescale[seat_index] = ps_id
                        else:
                            seat_index = int(range_str)
                            logger.debug(
                                f"Adding seat {seat_index} for price scale {ps_id}"
                            )
                            self.seat_to_pricescale[seat_index] = ps_id
                    except ValueError as e:
                        logger.error(f"Error parsing range {range_str}: {e}")

                logger.debug("After processing mask:")
                logger.debug(f"Total seats mapped: {len(self.seat_to_pricescale)}")
                logger.debug(
                    f"Sample mappings: {dict(list(self.seat_to_pricescale.items())[:5])}"
                )
            else:
                logger.warning(f"No mask found for price scale {ps_id}")

        except Exception as e:
            logger.error(f"Error processing price scale data: {e}")
            logger.error(f"Price scale data was: {pricescale_data}")

    def get_pricescale_id(self, seat_index: int) -> Optional[int]:
        """Get pricescale ID for a seat index"""
        return self.seat_to_pricescale.get(seat_index)

    def get_pricescales(self) -> Dict[int, PriceScaleInfo]:
        """Get all price scales"""
        return self.pricescales


class PriceScale(Base):
    __tablename__ = "price_scales"

    id = Column(Integer, primary_key=True)
    price_scale_id = Column(Integer)
    event_id = Column(Integer, ForeignKey("events.id"))
    code = Column(String)
    color = Column(String)
    desc = Column(String)
    display_order = Column(Integer)
    min_tickets = Column(Integer)
    pricescale_group_id = Column(Integer)
    public_desc = Column(String)
    public_synopsis = Column(String)
    short_public_desc = Column(String)
    text_color = Column(String)
    ref_price = Column(Numeric(10, 2))
    currency = Column(String)

    event = relationship("Event", back_populates="price_scales")
    prices = relationship("Price", back_populates="price_scale")
    seats = relationship("Seat", back_populates="price_scale")


"""
class ExtendedDef(Base):
    __tablename__ = 'extended_defs'
    
    id = Column(Integer, primary_key=True)
    event_id = Column(Integer, ForeignKey('events.id'))
    code = Column(String)
    desc = Column(String)
    display_indicator = Column(String)
    display_message = Column(String)
    display_message_requires_acknowledgement = Column(Boolean)
    display_order = Column(Integer)
    extended_group_id = Column(Integer)
    public_desc = Column(String)
    public_synopsis = Column(String)
    short_public_desc = Column(String)
    type = Column(String)
    available_as_filter = Column(String)
    
    event = relationship("Event", back_populates="extended_defs")
"""


class BuyerType(Base):
    __tablename__ = "buyer_types"

    id = Column(Integer, primary_key=True)
    tickets_buyer_type_id = Column(Integer)
    event_id = Column(Integer, ForeignKey("events.id"))
    code = Column(String)
    buyer_type_group_id = Column(Integer)
    defaultable = Column(Boolean)
    desc = Column(String)
    display_indicator = Column(String)
    display_order = Column(Integer)
    full_price = Column(Boolean)
    min_tickets = Column(Integer)
    public_desc = Column(String)
    public_synopsis = Column(String)
    short_public_desc = Column(String)
    user_selectable = Column(Boolean)

    event = relationship("Event", back_populates="buyer_types")
    prices = relationship("Price", back_populates="buyer_type")


class Price(Base):
    __tablename__ = "prices"

    id = Column(Integer, primary_key=True)
    buyer_type_id = Column(Integer, ForeignKey("buyer_types.id"))
    price_scale_id = Column(Integer, ForeignKey("price_scales.id"))
    price = Column(Numeric(10, 2))
    currency = Column(String)

    buyer_type = relationship("BuyerType", back_populates="prices")
    price_scale = relationship("PriceScale", back_populates="prices")


# populate with this sheet: https://docs.google.com/spreadsheets/d/1RV1pv8oKFbA4Kbh5HpMHDcsDew9TZdldGeRc6-tc5Z8/edit?usp=sharing
class EventFees(Base):
    __tablename__ = "event_fees"

    event_id = Column(Integer, ForeignKey("events.id"), primary_key=True)
    per_order_fixed = Column(Numeric(10, 2))
    per_ticket_fixed = Column(Numeric(10, 2))
    variable_fee = Column(Numeric(10, 3))

    event = relationship("Event", backref="fees")


class EventXMLParser:
    def __init__(self):
        self.namespaces = {}

    def parse_event_xml(self, event_xml: str) -> Dict:
        """Parse event XML into a dictionary structure"""
        root = ET.fromstring(event_xml)

        # Get main map_response attributes
        map_response_data = {
            "accessible_context": root.get("accessible_context"),
            "expires": root.get("expires"),
        }

        # Parse all major sections
        venue_data = self._parse_venue(root.find("venue"))
        master_config = self._parse_master_config(root.find("master_config"))
        venue_config = self._parse_venue_config(root.find("venue_config"))
        price_structure = self._parse_price_structure(root.find("price_structure"))
        event_data = self._parse_event(root.find("event"))
        seatmap_config = self._parse_seatmap_config(root.find("seatmap_config"))

        return {
            "map_response": map_response_data,
            "venue": venue_data,
            "master_config": master_config,
            "venue_config": venue_config,
            "price_structure": price_structure,
            "event": event_data,
            "seatmap_config": seatmap_config,
        }

    def parse_seatmap_xml(
        self, seatmap_xml: str, price_mapping: Optional[PriceScaleMapping] = None
    ) -> Dict:
        """Parse seatmap-specific XML response"""
        root = ET.fromstring(seatmap_xml)

        # Debug the XML structure
        logger.debug(f"XML root tag: {root.tag}")
        logger.debug(f"Direct children: {[child.tag for child in root]}")

        seatmap_elem = root.find(".//seatmap")
        if seatmap_elem is None:
            raise ValueError("No seatmap element found in XML")

        # Look for pricescale_config in both possible locations
        pricescale_config = seatmap_elem.find("pricescale_config")
        if pricescale_config is not None:
            logger.debug(
                f"Found pricescale_config element with attributes: {pricescale_config.attrib}"
            )
            for ps in pricescale_config.findall("pricescale"):
                logger.debug(f"Found pricescale element with attributes: {ps.attrib}")
                if ps.get("mask"):
                    logger.debug(f"Found mask: {ps.get('mask')}")
                    if price_mapping is not None:
                        pricescale_data = {
                            "id": ps.get("id", "").strip(),
                            "ref_price": float(ps.get("ref_price", "0.0").strip()),
                            "currency": ps.get("currency", "USD").strip(),
                            "mask": ps.get("mask", "").strip(),
                        }
                        price_mapping.add_from_seatmap(pricescale_data)
                        logger.debug("Added price scale data to mapping")
        else:
            logger.warning("No pricescale_config found in seatmap XML")

        seatmap_data = {
            "id": int(seatmap_elem.get("id", "0").strip()),
            "code": seatmap_elem.get("code", "").strip(),
            "desc": seatmap_elem.get("desc", "").strip(),
            "layouts": [],
        }

        # Parse layouts
        seatmap_data["layouts"] = self._parse_layouts(
            seatmap_elem.findall(".//layout"), price_mapping
        )

        # Parse view modes and availability masks
        view_modes = seatmap_elem.findall(".//view_modes/view_mode")
        if view_modes:
            seatmap_data["view_modes"] = self._parse_view_modes(view_modes)

        # Debug the price mapping after processing
        if price_mapping is not None:
            logger.debug("Price mapping after processing:")
            logger.debug(f"Number of price scales: {len(price_mapping.pricescales)}")
            logger.debug(
                f"Number of seat mappings: {len(price_mapping.seat_to_pricescale)}"
            )
            if price_mapping.seat_to_pricescale:
                logger.debug(
                    f"Sample seat mappings: {dict(list(price_mapping.seat_to_pricescale.items())[:5])}"
                )

        return seatmap_data

    def _parse_venue(self, elem: ET.Element) -> Dict:
        if elem is None:
            return {}

        # Parse timestamp
        timestamp_str = elem.get("timestamp", "").strip()
        try:
            # Convert "12/11/2024 1:07 AM EST" format to datetime
            timestamp = datetime.strptime(timestamp_str, "%m/%d/%Y %I:%M %p EST")
        except ValueError:
            timestamp = None
        # TODO: rename this to event or something else, it's not about venue
        venue = {
            "code": elem.get("code").strip(),
            "desc": elem.get("desc").strip(),
            "display_order": elem.get("display_order").strip(),
            "id": elem.get("id").strip(),
            "name": elem.get("name").strip(),
            "orientation": elem.get("orientation").strip(),
            "public_desc": elem.get("public_desc").strip(),
            "public_synopsis": elem.get("public_synopsis").strip(),
            "short_public_desc": elem.get("short_public_desc").strip(),
            "stage_desc": elem.get("stage_desc").strip(),
            "timestamp": timestamp,
        }

        # Parse address
        address_elem = elem.find("address")
        if address_elem is not None:
            venue["address"] = {
                "address1": address_elem.get("address1").strip(),
                "address2": address_elem.get("address2").strip(),
                "city": address_elem.get("city").strip(),
                "country_code": address_elem.get("country_code").strip(),
                "postal_code": address_elem.get("postal_code").strip(),
                "postal_code_display": address_elem.get("postal_code_display").strip(),
                "sub_country_code": address_elem.get("sub_country_code").strip(),
                "sub_country_name": address_elem.get("sub_country_name").strip(),
            }

        # Parse price scales
        pricescales_elem = elem.find("pricescales")
        if pricescales_elem is not None:
            venue["pricescales"] = [
                {
                    "id": int(ps.get("id", "0").strip()),
                    "code": ps.get("code", "").strip(),
                    "color": ps.get("color", "").strip(),
                    "desc": ps.get("desc", "").strip(),
                    "display_order": int(ps.get("display_order", 0).strip()),
                    "min_tickets": int(ps.get("min_tickets", 1).strip()),
                    "pricescale_group_id": int(
                        ps.get("pricescale_group_id", 0).strip()
                    ),
                    "public_desc": ps.get("public_desc", "").strip(),
                    "public_synopsis": ps.get("public_synopsis", "").strip(),
                    "short_public_desc": ps.get("short_public_desc", "").strip(),
                    "text_color": ps.get("text_color", "").strip(),
                    # Note: ref_price and currency come from price_structure
                }
                for ps in pricescales_elem.findall("pricescale")
            ]
        """
        # Parse extended definitions
        venue['extended_defs'] = [
            self._parse_extended_def(ed)
            for ed in elem.findall('extended_defs/extended_def')
        ]
        """
        # Parse buyer types
        venue["buyer_types"] = [
            self._parse_buyer_type(bt) for bt in elem.findall("buyer_types/buyer_type")
        ]

        return venue

    def _parse_venue_config(self, elem: ET.Element) -> Dict:
        """Parse venue configuration element"""
        if elem is None:
            return {}

        config = {
            "capacity": int(elem.get("capacity", 0).strip()),
            "code": elem.get("code", "").strip(),
            "desc": elem.get("desc", "").strip(),
            "display_order": int(elem.get("display_order", 0).strip()),
            "id": elem.get("id", "").strip(),
            "nav_image": elem.get("nav_image", "").strip(),
            "nav_image_height": int(elem.get("nav_image_height", 0).strip()),
            "nav_image_width": int(elem.get("nav_image_width", 0).strip()),
            "nav_trim_image": elem.get("nav_trim_image", "").strip(),
            "nav_trim_image_height": int(elem.get("nav_trim_image_height", 0).strip()),
            "nav_trim_image_width": int(elem.get("nav_trim_image_width", 0).strip()),
            "timestamp": elem.get("timestamp", "").strip(),
        }

        # Parse seat map config
        seat_map_config = elem.find("seat_map_config")
        if seat_map_config is not None:
            config["seat_map_config"] = {
                "hidden_seat_map_ids": seat_map_config.get(
                    "hidden_seat_map_ids", ""
                ).strip(),
                "id": seat_map_config.get("id", "").strip(),
            }

        # Parse section config
        section_config = elem.find("section_config")
        if section_config is not None:
            config["section_config"] = {
                "hidden_section_ids": section_config.get(
                    "hidden_section_ids", ""
                ).strip()
            }

        return config

    def _parse_buyer_type(self, elem: ET.Element) -> Dict:
        """Parse buyer type element"""
        return {
            "id": int(elem.get("id", "0").strip()),
            "code": elem.get("code", "").strip(),
            "buyer_type_group_id": int(elem.get("buyer_type_group_id", 0).strip()),
            "defaultable": elem.get("defaultable", "").strip().lower() == "true",
            "desc": elem.get("desc", "").strip(),
            "display_indicator": elem.get("display_indicator", "").strip(),
            "display_order": int(elem.get("display_order", 0).strip()),
            "full_price": elem.get("full_price", "").strip().lower() == "true",
            "min_tickets": int(elem.get("min_tickets", 1).strip()),
            "public_desc": elem.get("public_desc", "").strip(),
            "public_synopsis": elem.get("public_synopsis", "").strip(),
            "short_public_desc": elem.get("short_public_desc", "").strip(),
            "user_selectable": elem.get("user_selectable", "").strip().lower()
            == "true",
        }

    '''
    def _parse_extended_def(self, elem: ET.Element) -> Dict:
        """Parse extended definition element"""
        return {
            'id': int(elem.get('id', '0').strip()),
            'code': elem.get('code', '').strip(),
            'desc': elem.get('desc', '').strip(),
            'display_indicator': elem.get('display_indicator', '').strip(),
            'display_message': elem.get('display_message', '').strip(),
            'display_message_requires_acknowledgement': elem.get('display_message_requires_acknowledgement', '').strip().lower() == 'true',
            'display_order': int(elem.get('display_order', 0).strip()),
            'extended_group_id': int(elem.get('extended_group_id', 0).strip()),
            'public_desc': elem.get('public_desc', '').strip(),
            'public_synopsis': elem.get('public_synopsis', '').strip(),
            'short_public_desc': elem.get('short_public_desc', '').strip(),
            'type': elem.get('type', '').strip(),
            'available_as_filter': elem.get('available_as_filter', '').strip()
        }'''

    def _parse_master_config(self, elem: ET.Element) -> Dict:
        if elem is None:
            return {}

        master_config = {
            "capacity": elem.get("capacity").strip(),
            "code": elem.get("code").strip(),
            "desc": elem.get("desc").strip(),
            "display_order": elem.get("display_order").strip(),
            "id": elem.get("id").strip(),
            "metadata": elem.get("metadata").strip(),
            "orientation": elem.get("orientation").strip(),
            "stage_desc": elem.get("stage_desc").strip(),
            "timestamp": elem.get("timestamp").strip(),
        }

        # Parse section config
        section_config = elem.find("section_config")
        if section_config is not None:
            master_config["sections"] = [
                self._parse_section(section)
                for section in section_config.findall("section")
            ]

        # Parse section inventory
        section_inventory = elem.find("section_inventory")
        if section_inventory is not None:
            master_config["section_inventory"] = {
                "as_of_date": section_inventory.get("as_of_date").strip(),
                "tickets_event_id": section_inventory.get("event_id").strip(),
                "hold_code_ids": section_inventory.get("hold_code_ids").strip(),
                "sections": [
                    self._parse_section_inventory(section)
                    for section in section_inventory.findall("section")
                ],
            }

        return master_config

    def _parse_section(self, elem: ET.Element) -> Dict:
        return {
            "code": elem.get("code").strip(),
            "desc": elem.get("desc").strip(),
            "display_order": elem.get("display_order").strip(),
            "hover_coords": elem.get("hover_coords").strip(),
            "id": elem.get("id").strip(),
            "public_desc": elem.get("public_desc").strip(),
            "public_synopsis": elem.get("public_synopsis").strip(),
            "section_public_code": elem.get("section_public_code").strip(),
            "short_public_desc": elem.get("short_public_desc").strip(),
        }

    def _parse_section_inventory(self, elem: ET.Element) -> Dict:
        inventory = {
            "id": elem.get("id").strip(),
            "available": elem.get("available").strip(),
            "capacity": elem.get("capacity").strip(),
            "max_contiguous": elem.get("max_contiguous").strip(),
        }

        # Parse price scale inventory
        pricescales = []
        for ps in elem.findall("pricescale"):
            pricescales.append(
                {
                    "id": ps.get("id").strip(),
                    "available": ps.get("available").strip(),
                    "max_contiguous": ps.get("max_contiguous").strip(),
                }
            )

        if pricescales:
            inventory["pricescales"] = pricescales

        return inventory

    def _parse_price_structure(
        self, elem: ET.Element, price_mapping: Optional[PriceScaleMapping] = None
    ) -> Dict:
        """Parse price structure element and its price scales"""
        if elem is None:
            return {}

        structure = {
            "code": elem.get("code").strip(),
            "desc": elem.get("desc").strip(),
            "display_order": elem.get("display_order").strip(),
            "tickets_event_id": elem.get("event_id").strip(),
            "id": elem.get("id").strip(),
            "sales_type": elem.get("sales_type").strip(),
            "timestamp": elem.get("timestamp").strip(),
            "pricescales": [],
        }

        # Parse each price scale
        for ps in elem.findall("pricescale"):
            pricescale = {
                "id": ps.get("id").strip(),
                "code": ps.get("code", "").strip(),
                "color": ps.get("color", "").strip(),
                "desc": ps.get("desc", "").strip(),
                "display_order": ps.get("display_order", "").strip(),
                "min_tickets": int(ps.get("min_tickets", "1").strip()),
                "pricescale_group_id": int(ps.get("pricescale_group_id", "0").strip()),
                "public_desc": ps.get("public_desc", "").strip(),
                "public_synopsis": ps.get("public_synopsis", "").strip(),
                "short_public_desc": ps.get("short_public_desc", "").strip(),
                "text_color": ps.get("text_color", "").strip(),
                "ref_price": float(ps.get("ref_price", "0.0").strip()),
                "currency": ps.get("currency", "USD").strip(),
                "buyer_types": [],
            }

            # Parse buyer types for this price scale
            for bt in ps.findall("buyer_type"):
                buyer_type = {
                    "id": bt.get("id").strip(),
                    "code": bt.get("code", "").strip(),
                    "currency": bt.get("currency", "USD").strip(),
                    "price": float(bt.get("price", "0.0").strip()),
                    "defaultable": bt.get("defaultable").strip().lower() == "true",
                    "full_price": bt.get("full_price", "").strip().lower() == "true",
                    "display_order": int(bt.get("display_order", "0").strip()),
                }
                pricescale["buyer_types"].append(buyer_type)

            structure["pricescales"].append(pricescale)

            # Add to price mapping if provided
            if price_mapping is not None:
                price_mapping.add_from_availability(pricescale)

        return structure

    def _parse_event(self, elem: ET.Element) -> Dict:
        if elem is None:
            return {}

        event = {attr: elem.get(attr) for attr in elem.keys()}

        # Parse date details
        date_details = elem.find("dateDetails")
        if date_details is not None:
            event["dateDetails"] = {
                attr: date_details.get(attr) for attr in date_details.keys()
            }

        return event

    def _parse_layouts(
        self,
        layout_elements: List[ET.Element],
        price_mapping: Optional[PriceScaleMapping] = None,
    ) -> List[Dict]:
        """Parse layout elements including rows and seats"""
        CELL_HEIGHT = 20
        layouts = []

        for layout_elem in layout_elements:
            cell_coord = layout_elem.get("cell_coord", "").split(",")
            base_x = int(cell_coord[0]) if len(cell_coord) > 0 else 0
            base_y = int(cell_coord[1]) if len(cell_coord) > 1 else 0
            layout_type = layout_elem.get("type", "").strip()

            layout = {
                "id": int(layout_elem.get("id", "0").strip()),
                "code": layout_elem.get("code", "").strip(),
                "desc": layout_elem.get("desc", "").strip(),
                "cell_coord": layout_elem.get("cell_coord", "").strip(),
                "type": layout_type,
                "height": int(layout_elem.get("height", 0).strip()),
                "width": int(layout_elem.get("width", 0).strip()),
                "rows": [],
            }

            # Get rows element
            rows_elem = layout_elem.find("rows")
            if rows_elem is not None:
                # Handle both single row and multiple rows cases
                row_elements = rows_elem.findall("row")
                if not row_elements:
                    row_elements = [rows_elem.find("row")]

                for row_elem in row_elements:
                    if row_elem is not None:
                        y_cell_coord = int(row_elem.get("y_cell_coord", 0))
                        row = {
                            "y_cell_coord": y_cell_coord,
                            "seats": self._parse_seats(
                                row_elem.get("seats", "").strip(),
                                base_x,
                                base_y + (y_cell_coord * CELL_HEIGHT),
                                layout_type,
                                price_mapping,
                            ),
                        }
                        layout["rows"].append(row)

            layouts.append(layout)

        return layouts

    def _parse_seatmap_config(self, seatmap_config_elem: Optional[ET.Element]) -> Dict:
        """Helper function to parse seatmap_config"""
        if seatmap_config_elem is not None:
            seatmaps = []
            for seatmap_elem in seatmap_config_elem.findall("seatmap"):
                try:
                    seatmap_id = int(seatmap_elem.get("id", "0").strip())
                except ValueError:
                    print(f"Invalid seatmap ID: {seatmap_elem.get('id')}")
                    continue  # Skip invalid seatmap IDs

                seatmap_data = {
                    "id": seatmap_id,
                    "code": seatmap_elem.get("code", "").strip(),
                    "desc": seatmap_elem.get("desc", "").strip(),
                    "displayOrder": int(seatmap_elem.get("displayOrder", "0").strip()),
                    "height": int(seatmap_elem.get("height", "0").strip()),
                    "hotspot_coords": seatmap_elem.get("hotspot_coords", "").strip(),
                    "metadata": seatmap_elem.get("metadata", "").strip(),
                    "tip": seatmap_elem.get("tip", "").strip(),
                }
                seatmaps.append(seatmap_data)

            return {"seatmap": seatmaps} if seatmaps else {}

        else:
            print("No seatmap_config found in venue XML")
            return {}

    def _parse_seats(
        self,
        seats_str: str,
        base_x: int,
        y_coord: int,
        layout_type: str,
        price_mapping: Optional[PriceScaleMapping] = None,
    ) -> List[Dict]:
        """Parse seats string into individual seat data"""
        if not seats_str:
            return []

        seats = []
        for seat_str in seats_str.split("|"):
            parts = seat_str.split(",")
            num_parts = len(parts)

            try:
                seat_id = int(parts[0])
                seat_index = int(parts[1])

                # Calculate coordinates and get other data
                x_coord = base_x + int(parts[2]) * 20 if num_parts > 2 else base_x
                section_id = int(parts[3]) if num_parts > 3 else None
                row_label = parts[4] if num_parts > 4 else ""
                seat_number = parts[5] if num_parts > 5 else ""
                is_reserved = layout_type not in ("STANDING_ROOM", "GENERAL_ADMISSION")

                # Initialize seat data
                seat = {
                    "id": seat_id,
                    "seat_index": seat_index,
                    "x_coord": x_coord,
                    "y_coord": y_coord,
                    "section_id": section_id,
                    "row_label": row_label,
                    "seat_number": seat_number,
                    "is_reserved": is_reserved,
                }

                # Add pricescale_id if price_mapping is available
                if price_mapping is not None:
                    pricescale_id = price_mapping.get_pricescale_id(seat_index)
                    if pricescale_id is not None:
                        seat["pricescale_id"] = pricescale_id

                seats.append(seat)

            except (ValueError, IndexError) as e:
                print(f"Error parsing seat string '{seat_str}': {e}")
                continue  # Skip seats that can't be parsed instead of failing

        return seats

    def _parse_view_modes(self, view_mode_elements: List[ET.Element]) -> List[Dict]:
        """Parse view modes and availability masks"""
        view_modes = []

        for vm_elem in view_mode_elements:
            availability = vm_elem.find(".//availability")
            if availability is not None:
                view_mode = {
                    "code": vm_elem.get("code", "").strip(),
                    "hold_code_ids": vm_elem.get("hold_code_ids", "").strip(),
                    "availability": {
                        "available_selectable_mask": availability.get(
                            "available_selectable_mask", ""
                        ).strip(),
                        "locked_by_current_user_mask": availability.get(
                            "locked_by_current_user_mask", ""
                        ).strip(),
                        "locked_by_others_mask": availability.get(
                            "locked_by_others_mask", ""
                        ).strip(),
                        "unavailable_unselectable_mask": availability.get(
                            "unavailable_unselectable_mask", ""
                        ).strip(),
                    },
                }
                view_modes.append(view_mode)

        return view_modes

    def _convert_coords_to_pixels(
        self, x: int, y: int, cell_width: int = 20, cell_height: int = 20
    ) -> tuple:
        """Convert cell coordinates to pixel coordinates"""
        return (x * cell_width, y * cell_height)

    def _check_seat_availability(
        self, seat_index: int, availability_data: Dict
    ) -> bool:
        """Check if a seat is available using availability masks"""
        seat_availability = SeatAvailability(
            available_selectable_mask=availability_data.get(
                "available_selectable_mask", ""
            ).strip(),
            locked_by_current_user_mask=availability_data.get(
                "locked_by_current_user_mask", ""
            ).strip(),
            locked_by_others_mask=availability_data.get(
                "locked_by_others_mask", ""
            ).strip(),
            unavailable_unselectable_mask=availability_data.get(
                "unavailable_unselectable_mask", ""
            ).strip(),
        )
        return seat_availability.is_available(seat_index)


class Database:
    def __init__(self, db_url):
        self.engine = create_engine(db_url)
        Session = sessionmaker(bind=self.engine)
        self.session = scoped_session(Session)

    def close(self):
        if hasattr(self, "session"):
            self.session.remove()

    def save_event_data(self, event_data: Dict):
        """Save parsed event data to database"""
        with Session(self.engine) as session:
            try:
                venue = (
                    session.query(Venue)
                    .filter(Venue.id == event_data["venue"]["id"])
                    .first()
                )
                logger.info(f"venue.id: {event_data['venue']['id']}")
                if not venue:
                    # Create venue
                    venue = Venue(
                        id=int(event_data["venue"]["id"]),
                        skybox_venue_id=int(
                            event_data["venue"].get("skybox_venue_id", 0)
                        ),  # just returns 0
                        tickets_venue_id=int(
                            event_data["venue"].get("venue_id", 0)
                        ),  # this isn't in there either, sadly
                        code=event_data["venue"]["code"],
                        desc=event_data["venue"]["desc"],
                        display_order=event_data["venue"]["display_order"],
                        name=event_data["venue"]["name"],
                        orientation=event_data["venue"]["orientation"],
                        public_desc=event_data["venue"]["public_desc"],
                        public_synopsis=event_data["venue"]["public_synopsis"],
                        short_public_desc=event_data["venue"]["short_public_desc"],
                        stage_desc=event_data["venue"]["stage_desc"],
                        timestamp=event_data["venue"]["timestamp"],
                        # Address fields
                        address1=event_data["venue"]["address"].get("address1"),
                        address2=event_data["venue"]["address"].get("address2"),
                        city=event_data["venue"]["address"].get("city"),
                        country_code=event_data["venue"]["address"].get("country_code"),
                        postal_code=event_data["venue"]["address"].get("postal_code"),
                        sub_country_code=event_data["venue"]["address"].get(
                            "sub_country_code"
                        ),
                        sub_country_name=event_data["venue"]["address"].get(
                            "sub_country_name"
                        ),
                    )
                    session.add(venue)

                event_dict = event_data["event"]
                event = (
                    session.query(Event)
                    .filter(Event.tickets_event_id == event_dict["id"])
                    .first()
                )
                if not event:
                    event = Event(
                        tickets_event_id=int(event_dict["id"]),
                        name=event_dict["public_desc"],
                        description=event_dict["desc"],
                        event_date=dateutil.parser.parse(
                            event_dict["event_date"], tzinfos=tzinfos
                        ).replace(tzinfo=None),
                        onsale_date=dateutil.parser.parse(
                            event_dict["onsale_date"], tzinfos=tzinfos
                        ).replace(tzinfo=None)
                        if event_dict.get("onsale_date")
                        else None,
                        offsale_date=dateutil.parser.parse(
                            event_dict["offsale_date"], tzinfos=tzinfos
                        ).replace(tzinfo=None)
                        if event_dict.get("offsale_date")
                        else None,
                        status="scheduled",
                        venue_id=venue.id,
                    )
                    session.add(event)
                else:
                    # Update existing event with new information
                    event.name = event_dict["public_desc"]
                    event.description = event_dict["desc"]
                    event.event_date = dateutil.parser.parse(
                        event_dict["event_date"], tzinfos=tzinfos
                    ).replace(tzinfo=None)
                    event.onsale_date = (
                        dateutil.parser.parse(
                            event_dict["onsale_date"], tzinfos=tzinfos
                        ).replace(tzinfo=None)
                        if event_dict.get("onsale_date")
                        else None
                    )
                    event.offsale_date = (
                        dateutil.parser.parse(
                            event_dict["offsale_date"], tzinfos=tzinfos
                        ).replace(tzinfo=None)
                        if event_dict.get("offsale_date")
                        else None
                    )
                    event.venue_id = event_data["venue"]["id"]
                    # Don't update status or venue_id as these might be managed elsewhere

                # Create a mapping of price scale IDs to price scales for easy lookup
                # same as the price_structure, ie 1001: with the various price for that type of seat.
                price_structure_scales = {
                    int(ps["id"]): ps  # Convert string id to int
                    for ps in event_data.get("price_structure", {}).get(
                        "pricescales", []
                    )
                }

                # Add price scales, merges information with price structure
                for ps_data in event_data["venue"].get("pricescales", []):
                    ps_id = ps_data["id"]
                    ps_structure = price_structure_scales.get(ps_id, {})
                    # ps_id + event_id gives a unique price scale.
                    price_scale = (
                        session.query(PriceScale)
                        .filter(
                            PriceScale.price_scale_id == ps_id,
                            PriceScale.event_id == event.id,
                        )
                        .first()
                    )
                    if not price_scale:
                        price_scale = PriceScale(
                            price_scale_id=ps_data[
                                "id"
                            ],  # this id + event_id gives the standard price.
                            code=ps_data["code"],
                            color=ps_data["color"],
                            desc=ps_data["desc"],
                            display_order=ps_data["display_order"],
                            min_tickets=ps_data["min_tickets"],
                            pricescale_group_id=ps_data["pricescale_group_id"],
                            public_desc=ps_data["public_desc"],
                            public_synopsis=ps_data["public_synopsis"],
                            short_public_desc=ps_data["short_public_desc"],
                            text_color=ps_data["text_color"],
                            ref_price=ps_structure.get("ref_price", 0.0),
                            currency=ps_structure.get("currency", "USD"),
                        )

                    # Add buyer type prices from price structure
                    if ps_structure:
                        for bt_data in ps_structure.get("buyer_types", []):
                            buyer_type_price = Price(
                                buyer_type_id=bt_data["id"],
                                price=bt_data["price"],
                                currency=bt_data["currency"],
                            )
                            price_scale.prices.append(buyer_type_price)
                    # price_scales pertain to events
                    event.price_scales.append(price_scale)

                # Add buyer types and their prices
                for bt_data in event_data["venue"].get("buyer_types", []):
                    # First check if buyer type already exists for this event
                    buyer_type = (
                        session.query(BuyerType)
                        .filter(
                            BuyerType.tickets_buyer_type_id == bt_data["id"],
                            BuyerType.event_id == event.id,
                        )
                        .first()
                    )

                    if not buyer_type:
                        buyer_type = BuyerType(
                            tickets_buyer_type_id=bt_data["id"],
                            code=bt_data["code"],
                            buyer_type_group_id=bt_data["buyer_type_group_id"],
                            defaultable=bt_data["defaultable"],
                            desc=bt_data["desc"],
                            display_indicator=bt_data["display_indicator"],
                            display_order=bt_data["display_order"],
                            full_price=bt_data["full_price"],
                            min_tickets=bt_data["min_tickets"],
                            public_desc=bt_data["public_desc"],
                            public_synopsis=bt_data["public_synopsis"],
                            short_public_desc=bt_data["short_public_desc"],
                            user_selectable=bt_data["user_selectable"],
                        )
                        session.add(buyer_type)
                    else:
                        # Log differences between existing and new data, If there are multiple types with the same id, we'll have to fix that.
                        logger.info(
                            f"Found existing buyer_type with id {bt_data['id']}"
                        )
                        for key, new_value in bt_data.items():
                            if hasattr(buyer_type, key):
                                existing_value = buyer_type.tickets_buyer_type_id
                                if existing_value != new_value:
                                    logger.info(
                                        f"Buyer Type {bt_data['id']} difference in {key}:"
                                    )
                                    logger.info(f"  Existing: {existing_value}")
                                    logger.info(f"  New: {new_value}")

                    # Only append if it's not already in the relationship
                    if buyer_type not in event.buyer_types:
                        event.buyer_types.append(buyer_type)

                # Add sections with inventory
                for section_data in event_data["master_config"].get("sections", []):
                    section_id = int(section_data["id"])
                    section = session.query(Section).get(section_id)
                    if not section:
                        section = Section(
                            id=int(section_data["id"]),
                            code=section_data["code"],
                            desc=section_data["desc"],
                            public_desc=section_data["public_desc"],
                            section_public_code=section_data["section_public_code"],
                            short_public_desc=section_data["short_public_desc"],
                        )

                    # Add section inventory if available
                    inventory_data = next(
                        (
                            inv
                            for inv in event_data["master_config"]["section_inventory"][
                                "sections"
                            ]
                            if inv["id"] == section_data["id"]
                        ),
                        None,
                    )
                    if inventory_data:
                        section.capacity = inventory_data["capacity"]
                        section.available = inventory_data["available"]
                        section.max_contiguous = inventory_data["max_contiguous"]

                session.commit()

            except Exception as e:
                session.rollback()
                raise DatabaseError(f"Error saving venue data: {str(e)}")
            return event

    def save_seatmap_data(
        self,
        event_id: int,
        venue_id: int,
        seatmap_data: Dict,
        price_mapping: Optional[PriceScaleMapping] = None,
    ):
        """Save parsed seatmap data to database"""
        with Session(self.engine) as session:
            try:
                tickets_event_id = event_id
                event = (
                    session.query(Event)
                    .filter(Event.tickets_event_id == tickets_event_id)
                    .first()
                )
                if not event:
                    raise ValueError(
                        f"Event with tickets_event_id {tickets_event_id} not found"
                    )

                # Get or create the Venue
                venue = session.query(Venue).get(venue_id)
                if not venue:
                    raise ValueError(f"Venue with ID {venue_id} not found")

                # Get availability masks from view modes
                availability_masks = None
                if "view_modes" in seatmap_data:
                    for view_mode in seatmap_data["view_modes"]:
                        if view_mode["code"] == "core":
                            availability_masks = view_mode["availability"]
                            break

                logging.info(
                    f"available_selectable_mask: {availability_masks.get('available_selectable_mask', '')}"
                )
                logging.info(
                    f"locked_by_current_user_mask: {availability_masks.get('locked_by_current_user_mask', '')}"
                )
                logging.info(
                    f"locked_by_others_mask: {availability_masks.get('locked_by_others_mask', '')}"
                )
                logging.info(
                    f"unavailable_unselectable_mask: {availability_masks.get('unavailable_unselectable_mask', '')}"
                )

                seat_availability = (
                    SeatAvailability(
                        available_selectable_mask=availability_masks.get(
                            "available_selectable_mask", ""
                        ),
                        locked_by_current_user_mask=availability_masks.get(
                            "locked_by_current_user_mask", ""
                        ),
                        locked_by_others_mask=availability_masks.get(
                            "locked_by_others_mask", ""
                        ),
                        unavailable_unselectable_mask=availability_masks.get(
                            "unavailable_unselectable_mask", ""
                        ),
                    )
                    if availability_masks
                    else None
                )

                # Get or create seatmap, seatmap_id + event_id is unique.
                seatmap = (
                    session.query(Seatmap)
                    .filter_by(seatmap_id=seatmap_data["id"], event_id=event_id)
                    .first()
                )
                if not seatmap:
                    seatmap = Seatmap(
                        seatmap_id=seatmap_data["id"],
                        event_id=event_id,
                        code=seatmap_data["code"],
                        desc=seatmap_data["desc"],
                    )
                    session.add(seatmap)
                event.seatmaps.append(seatmap)

                # Process layouts and sections (the two are synonymous)
                for layout_data in seatmap_data.get("layouts", []):
                    section = (
                        session.query(Section)
                        .filter_by(layout_id=layout_data["id"], event_id=event.id)
                        .first()
                    )
                    logger.info(
                        f"section: {section}, layout_id: {layout_data['id']}, event_id: {event.id}"
                    )
                    if not section:
                        section = Section(
                            layout_id=layout_data["id"],
                            seatmap_id=seatmap.id,
                            event_id=event.id,
                            code=layout_data["code"],
                            desc=layout_data["desc"],
                            # cell_coord=layout_data['cell_coord'],
                            type=layout_data["type"],
                        )
                        session.add(section)
                    seatmap.sections.append(section)

                    # Process rows
                    row_no = 0
                    for row_data in layout_data.get("rows", []):
                        row_no += 1
                        # TODO: check if  row already exists
                        row = Row(
                            section_id=section.id, y_cell_coord=row_data["y_cell_coord"]
                        )
                        session.add(row)
                        section.rows.append(row)

                        # Process seats
                        for seat_data in row_data.get("seats", []):
                            # Check availability
                            is_available = False
                            available_reason = None
                            if seat_availability:
                                is_available = seat_availability.is_available(
                                    seat_data["seat_index"]
                                )
                                if not is_available:
                                    available_reason = "Not in available mask"
                                    if seat_availability.locked_by_current_user.contains(
                                        seat_data["seat_index"]
                                    ):
                                        available_reason = "Locked by current user"
                                    elif seat_availability.locked_by_others.contains(
                                        seat_data["seat_index"]
                                    ):
                                        available_reason = "Locked by others"
                                    elif seat_availability.unavailable_unselectable.contains(
                                        seat_data["seat_index"]
                                    ):
                                        available_reason = "Unavailable/Unselectable"
                                    else:
                                        logging.info(
                                            f"no availability reason for seat_data['seat_index'], id: {seat_data['seat_index']}, {seat_data['id']}"
                                        )
                                else:
                                    available_reason = "Available"
                            # Get price scale ID for this seat
                            pricescale_id = None
                            if price_mapping is not None:
                                mapped_price_scale_id = price_mapping.get_pricescale_id(
                                    seat_data["seat_index"]
                                )
                                if mapped_price_scale_id is not None:
                                    # Look up the actual PriceScale record using both IDs
                                    price_scale = (
                                        session.query(PriceScale)
                                        .filter_by(
                                            price_scale_id=mapped_price_scale_id,
                                            event_id=event.id,
                                        )
                                        .first()
                                    )
                                    if price_scale:
                                        pricescale_id = price_scale.id
                                        logger.debug(
                                            f"Found price scale {pricescale_id} (mapped from {mapped_price_scale_id}) for seat {seat_data['seat_index']}"
                                        )
                                    else:
                                        logger.warning(
                                            f"Could not find PriceScale record for price_scale_id={mapped_price_scale_id}, event_id={event.id}"
                                        )

                            # Create or update seat
                            seat = (
                                session.query(Seat)
                                .filter_by(seat_id=seat_data["id"], row_id=row.id)
                                .first()
                            )
                            if not seat:
                                seat_kwargs = {
                                    "seat_id": seat_data["id"],
                                    "row_id": row.id,
                                    "seat_index": seat_data["seat_index"],
                                    "x_coord": seat_data["x_coord"],
                                    "y_coord": seat_data["y_coord"],
                                    "section_id": section.id,
                                    "row_label": seat_data[
                                        "row_label"
                                    ],  # this the row letter, A, B, C, etc. we'll need for posting inventory
                                    "seat_number": seat_data["seat_number"],
                                    "is_reserved": seat_data["is_reserved"],
                                    "is_available": is_available,
                                    "available_reason": available_reason,
                                }

                                # Add price scale ID if we have one
                                if pricescale_id is not None:
                                    seat_kwargs["price_scale_id"] = pricescale_id
                                    logger.debug(
                                        f"Setting price scale {pricescale_id} for seat {seat_data['seat_index']}"
                                    )

                                seat = Seat(**seat_kwargs)
                                session.add(seat)

                            else:
                                # Update existing seat
                                seat.is_available = is_available
                                seat.available_reason = available_reason
                                if pricescale_id is not None:
                                    seat.price_scale_id = pricescale_id

                            row.seats.append(seat)

                session.commit()
                logger.info(f"Successfully saved/updated seatmap {seatmap.id}")

            except Exception as e:
                session.rollback()
                logger.error(f"Error saving seatmap data: {str(e)}")
                logger.error(traceback.format_exc())
                raise DatabaseError(f"Error saving seatmap data: {str(e)}")

    def get_venue(self, venue_id: int) -> Optional[Venue]:
        """Retrieve venue data by ID"""
        with Session(self.engine) as session:
            return (
                session.query(Venue)
                .options(
                    joinedload(Venue.sections),
                    joinedload(Venue.price_scales),
                    # joinedload(Venue.extended_defs),
                    joinedload(Venue.buyer_types),
                )
                .filter(Venue.id == venue_id)
                .first()
            )

    def get_price_scale_info(
        self, venue_id: int, price_scale_id: int
    ) -> Optional[Dict]:
        """Get detailed price scale information including buyer type prices"""
        with Session(self.engine) as session:
            price_scale = (
                session.query(PriceScale)
                .options(joinedload(PriceScale.prices).joinedload(Price.buyer_type))
                .filter(
                    PriceScale.venue_id == venue_id, PriceScale.id == price_scale_id
                )
                .first()
            )

            if not price_scale:
                return None

            return {
                "id": price_scale.id,
                "code": price_scale.code,
                "desc": price_scale.desc,
                "ref_price": str(price_scale.ref_price),
                "currency": price_scale.currency,
                "buyer_types": [
                    {
                        "id": btp.buyer_type.id,
                        "code": btp.buyer_type.code,
                        "price": str(btp.price),
                        "currency": btp.currency,
                    }
                    for btp in price_scale.prices
                ],
            }

    def get_price_scales(self, venue_id: int) -> List[Dict]:
        """Get all price scales for a venue with their buyer type prices"""
        with Session(self.engine) as session:
            price_scales = (
                session.query(PriceScale)
                .options(joinedload(PriceScale.prices).joinedload(Price.buyer_type))
                .filter(PriceScale.venue_id == venue_id)
                .all()
            )

            return [
                {
                    "id": ps.id,
                    "code": ps.code,
                    "desc": ps.desc,
                    "ref_price": str(ps.ref_price),  # Convert Decimal to string
                    "currency": ps.currency,
                    "buyer_types": [
                        {
                            "id": btp.buyer_type.id,
                            "code": btp.buyer_type.code,
                            "price": str(btp.price),  # Convert Decimal to string
                            "currency": btp.currency,
                        }
                        for btp in ps.prices
                    ],
                }
                for ps in price_scales
            ]

    def get_section_availability(self, section_id: int) -> Optional[Dict]:
        """Get availability data for a section"""
        with Session(self.engine) as session:
            section = (
                session.query(Section)
                .options(joinedload(Section.inventory))
                .filter(Section.id == section_id)
                .first()
            )

            if not section:
                return None

            return {
                "section_id": section.id,
                "code": section.code,
                "available": section.available,
                "capacity": section.capacity,
                "max_contiguous": section.max_contiguous,
                "price_scales": [
                    {
                        "price_scale_id": inv.price_scale_id,
                        "available": inv.available,
                        "max_contiguous": inv.max_contiguous,
                    }
                    for inv in section.inventory
                ],
            }

    '''
    def get_extended_defs(self, venue_id: int) -> List[Dict]:
        """Get extended definitions for a venue"""
        with Session(self.engine) as session:
            return [
                {
                    'id': ed.id,
                    'code': ed.code,
                    'type': ed.type,
                    'desc': ed.desc,
                    'public_desc': ed.public_desc
                }
                for ed in session.query(ExtendedDef)\
                                .filter(ExtendedDef.venue_id == venue_id)\
                                .all()
            ]
    '''

    def update_seatmap_availability(self, venue_id: int, seatmap_data: Dict):
        """Update seat availability without creating new records"""
        with Session(self.engine) as session:
            try:
                # Get availability masks from view modes
                availability_masks = None
                for view_mode in seatmap_data.get("view_modes", []):
                    # core view mode contains base availability masks that matter, below.
                    if view_mode["code"] == "core":
                        availability_masks = view_mode["availability"]
                        break

                if not availability_masks:
                    raise ValueError("No availability masks found in seatmap data")

                seat_availability = SeatAvailability(
                    available_selectable_mask=availability_masks.get(
                        "available_selectable_mask", ""
                    ),
                    locked_by_current_user_mask=availability_masks.get(
                        "locked_by_current_user_mask", ""
                    ),
                    locked_by_others_mask=availability_masks.get(
                        "locked_by_others_mask", ""
                    ),
                    unavailable_unselectable_mask=availability_masks.get(
                        "unavailable_unselectable_mask", ""
                    ),
                )

                # Update each layout's seats
                for layout_data in seatmap_data["layouts"]:
                    for row_data in layout_data["rows"]:
                        for seat_data in row_data["seats"]:
                            # Get existing seat
                            seat = (
                                session.query(Seat)
                                .filter(
                                    Seat.id == seat_data["id"],
                                    Seat.seat_index == seat_data["seat_index"],
                                )
                                .first()
                            )

                            if seat:
                                # Update availability
                                is_available = seat_availability.is_available(
                                    seat_data["seat_index"]
                                )
                                available_reason = None

                                if not is_available:
                                    if seat_availability.locked_by_current_user.contains(
                                        seat_data["seat_index"]
                                    ):
                                        available_reason = "Locked by current user"
                                    elif seat_availability.locked_by_others.contains(
                                        seat_data["seat_index"]
                                    ):
                                        available_reason = "Locked by others"
                                    elif seat_availability.unavailable_unselectable.contains(
                                        seat_data["seat_index"]
                                    ):
                                        available_reason = "Unavailable/Unselectable"
                                    else:
                                        available_reason = "Not in available mask"

                                # Update the seat
                                seat.is_available = is_available
                                seat.available_reason = available_reason

                # Also update section inventory if present
                if "section_inventory" in seatmap_data:
                    for section_data in seatmap_data["section_inventory"]["sections"]:
                        section = (
                            session.query(Section)
                            .filter(Section.id == section_data["id"])
                            .first()
                        )

                        if section:
                            section.available = section_data["available"]
                            section.max_contiguous = section_data["max_contiguous"]

                            # Update price scale inventory
                            for ps_inv in section_data.get("pricescales", []):
                                inventory = (
                                    session.query(SectionInventory)
                                    .filter(
                                        SectionInventory.section_id == section.id,
                                        SectionInventory.price_scale_id == ps_inv["id"],
                                    )
                                    .first()
                                )

                                if inventory:
                                    inventory.available = ps_inv["available"]
                                    inventory.max_contiguous = ps_inv["max_contiguous"]

                session.commit()

            except Exception as e:
                session.rollback()
                raise DatabaseError(f"Error updating seatmap availability: {str(e)}")

    def get_availability_summary(self, seatmap_id: int) -> Dict:
        """Get a summary of seat availability.  Seems a legacy function, not clear we need it."""
        with Session(self.engine) as session:
            seatmap = (
                session.query(Seatmap)
                .options(
                    joinedload(Seatmap.layouts)
                    .joinedload(Layout.rows)
                    .joinedload(Row.seats)
                )
                .filter(Seatmap.id == seatmap_id)
                .first()
            )

            if not seatmap:
                return {}

            total_seats = 0
            available_seats = 0
            unavailable_by_reason = {}

            for layout in seatmap.layouts:
                for row in layout.rows:
                    for seat in row.seats:
                        total_seats += 1
                        if seat.is_available:
                            available_seats += 1
                        else:
                            reason = seat.available_reason or "Unknown"
                            unavailable_by_reason[reason] = (
                                unavailable_by_reason.get(reason, 0) + 1
                            )

            return {
                "total_seats": total_seats,
                "available_seats": available_seats,
                "unavailable_seats": total_seats - available_seats,
                "availability_percentage": (available_seats / total_seats * 100)
                if total_seats > 0
                else 0,
                "unavailable_by_reason": unavailable_by_reason,
            }

    def get_seatmap(self, seatmap_id: int) -> Optional[Dict]:
        """Get complete seatmap data including layouts, rows, and seats"""
        with Session(self.engine) as session:
            seatmap = (
                session.query(Seatmap)
                .options(
                    joinedload(Seatmap.layouts)
                    .joinedload(Layout.rows)
                    .joinedload(Row.seats)
                )
                .filter(Seatmap.id == seatmap_id)
                .first()
            )

            if not seatmap:
                return None

            # Convert the seatmap and related data to a dictionary
            seatmap_data = {
                "id": seatmap.id,
                "code": seatmap.code,
                "desc": seatmap.desc,
                "layouts": [],
            }
            for layout in seatmap.layouts:
                layout_data = {
                    "id": layout.id,
                    "code": layout.code,
                    "desc": layout.desc,
                    "cell_coord": layout.cell_coord,
                    "type": layout.type,
                    "rows": [],
                }
                for row in layout.rows:
                    row_data = {"y_cell_coord": row.y_cell_coord, "seats": []}
                    for seat in row.seats:
                        seat_data = {
                            "id": seat.id,
                            "seat_index": seat.seat_index,
                            "x_coord": seat.x_coord,
                            "y_coord": seat.y_coord,
                            "section_id": seat.section_id,
                            "row_label": seat.row_label,
                            "seat_number": seat.seat_number,
                            "is_reserved": seat.is_reserved,
                            "is_available": seat.is_available,
                            "available_reason": seat.available_reason,
                        }
                        row_data["seats"].append(seat_data)
                    layout_data["rows"].append(row_data)
                seatmap_data["layouts"].append(layout_data)

            return seatmap_data

    def process_price_structure(
        self, price_structure: Dict, price_mapping: PriceScaleMapping
    ):
        """Process price structure data and create mapping"""
        logger.info("Processing price structure...")

        if "pricescales" in price_structure:
            # each ps represents a type of seat and has a series of prices for buyer_types/coupons for that type of seat.
            for ps in price_structure["pricescales"]:
                logger.info(f"Processing price scale: {ps}")
                price_mapping.add_from_availability(ps)

    def process_seatmap_pricescales(
        self, seatmap_data: Dict, price_mapping: PriceScaleMapping
    ):
        """Process price scales with their masks from seatmap data"""
        # adds yet another dictionary to the seatmap_data, mapping seat_id to ps_id and the ps_id to the price scale.
        logger.info("Processing seatmap price scales...")

        # Debug the state of price_mapping
        logger.debug(
            f"Price mapping has {len(price_mapping.seat_to_pricescale)} seat mappings"
        )
        logger.debug(f"Price mapping has {len(price_mapping.pricescales)} price scales")

        if price_mapping is None:
            logger.warning("No price mapping provided")
            return

        if not price_mapping.seat_to_pricescale:
            logger.warning("Price mapping has no seat mappings")

        seatmap_data["price_mapping"] = {
            "seat_to_pricescale": price_mapping.seat_to_pricescale,
            "pricescales": price_mapping.pricescales,
        }

        logger.info("Finished processing price scales")

    def add_schedule_entry(
        self, agency: str, org_id: int, active: bool = True
    ) -> Schedule:
        """Add a new schedule entry for periodic event checks"""
        with Session(self.engine) as session:
            try:
                # Check if entry already exists
                existing = (
                    session.query(Schedule)
                    .filter(Schedule.agency == agency)
                    .filter(Schedule.org_id == org_id)
                    .first()
                )

                if existing:
                    logger.info(f"Schedule entry already exists for {agency}:{org_id}")
                    existing.active = active  # Update active status if needed
                    schedule = existing
                else:
                    # Create new schedule entry
                    schedule = Schedule(
                        agency=agency, org_id=org_id, active=active, last_check=None
                    )
                    session.add(schedule)

                session.commit()
                return schedule

            except Exception as e:
                session.rollback()
                logger.error(f"Error adding schedule entry: {e}")
                raise DatabaseError(f"Failed to add schedule entry: {str(e)}")

    def verify_tables(self):
        inspector = inspect(self.engine)
        tables = inspector.get_table_names()
        required_tables = [
            "events",
            "sections",
            "seats",
            "seat_packs",
        ]  # add all required tables
        missing_tables = [table for table in required_tables if table not in tables]
        if missing_tables:
            raise DatabaseError(f"Missing required tables: {missing_tables}")


class DatabaseError(Exception):
    """Custom exception for database operations"""

    pass
