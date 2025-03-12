import logging
from dateutil import tz

from sqlalchemy import (
    Column,
    Integer,
    String,
    ForeignKey,
    DateTime,
    Boolean,
    Numeric,
)
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import (
    relationship,
)
from sqlalchemy.types import TypeDecorator, DateTime as DTType
from datetime import datetime
import pytz

# Custom DateTime type that forces UTC storage
class UTCDateTime(TypeDecorator):
    """
    Custom DateTime type that ensures all datetimes are stored as UTC,
    regardless of the database backend.
    
    This provides consistent timezone handling between PostgreSQL and SQLite:
    - PostgreSQL: naturally handles timezone-aware datetimes
    - SQLite: stores naive datetimes, but we manage the timezone conversion
    """
    impl = DTType

    def process_bind_param(self, value, dialect):
        """Convert incoming datetime to naive UTC for storage"""
        if value is not None:
            if value.tzinfo is None:
                # If naive datetime, assume it's already in UTC (for backward compatibility)
                # or convert from local time if it seems to be in local time
                return value
            else:
                # Convert timezone-aware datetime to UTC and make it naive
                utc_value = value.astimezone(pytz.UTC)
                return utc_value.replace(tzinfo=None)
        return value

    def process_result_value(self, value, dialect):
        """Convert stored naive datetime back to timezone-aware UTC"""
        if value is not None:
            # Always return as UTC-aware datetime
            if value.tzinfo is None:
                return pytz.UTC.localize(value)
            else:
                # If somehow it already has timezone info, convert to UTC
                return value.astimezone(pytz.UTC)
        return value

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

class Base(declarative_base()):
    __abstract__ = True

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True)
    venue_id = Column(Integer, ForeignKey("venues.id"))
    schedule_id = Column(Integer, ForeignKey("schedules.id"))
    tickets_pid = Column(Integer) #seems primarily needed for mlb
    skybox_event_id = Column(Integer)
    tickets_event_id = Column(Integer, unique=True)  # From tickets.com XML eventId
    name = Column(String)
    description = Column(String)
    publicSynopsis = Column(String)
    event_date = Column(UTCDateTime)
    doors_time = Column(UTCDateTime)
    onsale_date = Column(UTCDateTime)
    offsale_date = Column(UTCDateTime)
    status = Column(String)  # e.g., 'scheduled'- to be populated, 'cancelled', 'past', 'inactive', 'active'- actively selling

    # Move these relationships from Venue to Event
    price_scales = relationship("PriceScale", back_populates="event")
    extended_defs = relationship("ExtendedDef", back_populates="event")
    buyer_types = relationship("BuyerType", back_populates="event")

    # Keep the venue relationship
    venue = relationship("Venue", back_populates="events")
    schedule = relationship("Schedule", back_populates="events")
    sections = relationship("Section", back_populates="event")
    seatmaps = relationship("Seatmap", back_populates="event")
    seat_packs = relationship("SeatPack", back_populates="event")


# seems completely synonymous with layout, I'm going to try to merge them.
class Section(Base):
    __tablename__ = "sections"

    id = Column(Integer, primary_key=True)
    tickets_section_id = Column(
        Integer
    )  # not using foreign key because I want to eliminate layout altogether, redundant with seatmap
    seatmap_id = Column(Integer, ForeignKey("seatmaps.id"))#seatmap and layout are synonymous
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
    seatmap_id = Column(Integer)  # these are not unique, but the seatmap_id + event_id is.
    event_id = Column(Integer, ForeignKey("events.id"))
    code = Column(String)
    desc = Column(String)
    is_primary = Column(Boolean, default=False)
    available_selected_mask = Column(String)  # New column for tracking available selected seats
    last_hash = Column(String)  # Hash of the last processed seatmap XML for change detection

    event = relationship("Event", back_populates="seatmaps")
    layouts = relationship("Layout", back_populates="seatmap")
    sections = relationship("Section", back_populates="seatmap")
    extended_def_mappings = relationship("ExtendedDefMapping", back_populates="seatmap")


# this is the table of TARGET seat packs that are created by the seat_pack algorithm
# I can't imagine we need to store all the cushion packs.
class SeatPack(Base):
    __tablename__ = "seat_packs"

    id = Column(Integer, primary_key=True)
    event_id = Column(Integer, ForeignKey("events.id"))
    skybox_PO = Column(Integer)
    skybox_line = Column(Integer)
    list_price = Column(Numeric(10, 2))
    status = Column(String)
    broadcast = Column(Boolean, default=False)
    inventory_id = Column(Integer)
    section_id = Column(Integer, ForeignKey("sections.id"))
    time_added = Column(UTCDateTime)
    time_updated = Column(
        UTCDateTime
    )  # is this the way to do it?  It would nice to track the frequency of movements
    seats = relationship("Seat", back_populates="seat_pack")
    event = relationship("Event", back_populates="seat_packs")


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
    last_check = Column(UTCDateTime)  # When we last checked for events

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
    timestamp = Column(UTCDateTime)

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
    all_in_ref_price = Column(Numeric(10, 2)) 
    currency = Column(String)

    event = relationship("Event", back_populates="price_scales")
    prices = relationship("Price", back_populates="price_scale")
    seats = relationship("Seat", back_populates="price_scale")


class ExtendedDef(Base):
    __tablename__ = 'extended_defs'
    
    id = Column(Integer, primary_key=True)
    tickets_extended_def_id = Column(Integer) #I would not trust these to be unique.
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
    mappings = relationship("ExtendedDefMapping", back_populates="extended_def")


class ExtendedDefMapping(Base):
    __tablename__ = 'extended_def_mappings'
    
    id = Column(Integer, primary_key=True)
    extended_def_id = Column(Integer, ForeignKey('extended_defs.id'))
    seatmap_id = Column(Integer, ForeignKey('seatmaps.id'))
    mask = Column(String)
    
    extended_def = relationship("ExtendedDef", back_populates="mappings")
    seatmap = relationship("Seatmap", back_populates="extended_def_mappings")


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
    all_in_price = Column(Numeric(10, 2))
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
