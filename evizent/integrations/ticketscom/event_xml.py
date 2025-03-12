from dataclasses import dataclass, field
import logging
from typing import List, Dict, Optional
from datetime import datetime
from sqlalchemy import Numeric
import xml.etree.ElementTree as ET

logger = logging.getLogger(__name__)


def get_seatmap_ids(event_map):
    seatmap_config = event_map.get("seatmap_config", {})
    seatmap = seatmap_config.get("seatmap", ())
    if isinstance(seatmap, dict):
        return seatmap["id"]
    return [sm["id"] for sm in seatmap]


def get_price_mapping(event_map):
    mapping = PriceScaleMapping()

    structure = event_map["price_structure"]
    scales = structure["pricescales"]
    for scale in scales:
        mapping.add_from_availability(scale)

    return mapping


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
    def __init__(self, masks: Dict[str, str] = {}):
        self.available_selectable = AvailabilityMask(masks.get("available_selectable_mask"))
        self.locked_by_current_user = AvailabilityMask(masks.get("locked_by_current_user_mask"))
        self.locked_by_others = AvailabilityMask(masks.get("locked_by_others_mask"))
        self.unavailable_unselectable = AvailabilityMask(masks.get("unavailable_unselectable_mask"))

    def is_available(self, seat_index: int) -> bool:
        """Check if a seat is available"""
        seat_index = int(seat_index)

        return (
            self.available_selectable.contains(seat_index)
            and not self.locked_by_current_user.contains(seat_index)
            and not self.locked_by_others.contains(seat_index)
            and not self.unavailable_unselectable.contains(seat_index)
        )

    def get_reason(self, seat_index: int) -> str:
        """Get the reason why a seat is unavailable"""
        seat_index = int(seat_index)

        if self.is_available(seat_index):
            return "available"

        if not self.available_selectable.contains(seat_index):
            return "not shown in availability"

        if self.locked_by_current_user.contains(seat_index):
            return "locked by current user"

        if self.locked_by_others.contains(seat_index):
            return "locked by another user"

        if self.unavailable_unselectable.contains(seat_index):
            return "unavailable or unselectable"

        return "unknown"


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
            #TODO: review if this is necessary, below is problematic, pricescale_data missing much of below
            ps = PriceScaleInfo(
                id=ps_id,
                ref_price=Numeric(str(pricescale_data["ref_price"])),
                currency=pricescale_data["currency"].strip(),
                code=get_attr(pricescale_data, "code"),
                color=get_attr(pricescale_data, "color"),
                desc=get_attr(pricescale_data, "desc"),
                display_order=get_attr_int(pricescale_data, "display_order", 0),
                min_tickets=get_attr_int(pricescale_data, "min_tickets", 1),
                pricescale_group_id=get_attr_int(pricescale_data, "pricescale_group_id", 0),
                public_desc=get_attr(pricescale_data, "public_desc"),
                public_synopsis=get_attr(pricescale_data, "public_synopsis"),
                short_public_desc=get_attr(pricescale_data, "short_public_desc"),
                text_color=get_attr(pricescale_data, "text_color"),
                buyer_types=pricescale_data.get("buyer_types", []),
            )
            self.pricescales[ps_id] = ps
            logger.debug(f"Added price scale {ps_id} from availability")

        except Exception as e:
            logger.error(f"Error processing availability price scale data: {e}")
            logger.error(f"Price scale data was: {pricescale_data}")

    def add_from_seatmap(self, pricescale_data: Dict, event_id: int):
        """Add pricescale from seatmap endpoint and process mask"""
        try:
            #TODO: This feels like a hack, we should know what the seatmap endpoint returns
            # Handle both single pricescale dict and list of pricescales
            if isinstance(pricescale_data, list):
                for ps_data in pricescale_data:
                    self._process_single_pricescale(ps_data, event_id)
            else:
                self._process_single_pricescale(pricescale_data, event_id)

        except Exception as e:
            logger.error(f"Error processing price scale data: {e}")
            logger.error(f"Price scale data was: {pricescale_data}")

    def _process_single_pricescale(self, pricescale_data: Dict, event_id: int):
        """Process a single price scale from seatmap data"""
        try:
            # Extract info from pricescale data
            ps_id = int(pricescale_data["id"])
            mask = pricescale_data.get("mask", "")

            logger.info(f"Processing price scale ID {ps_id} with mask: {mask}")
            
            # Check if price scale already exists in database
            from evizent.models import PriceScale
            from evizent.api.data import db_session

            with db_session() as session:
                existing_ps = session.query(PriceScale).filter_by(
                    price_scale_id=ps_id,
                    event_id=event_id
                ).first()
                
                if existing_ps:
                    logger.info(f"Price scale {ps_id} already exists in database")
                    
                    # Create a PriceScaleInfo instance from the existing database PriceScale
                    ps_info = PriceScaleInfo(
                        id=ps_id,
                        ref_price=existing_ps.ref_price,
                        currency=existing_ps.currency,
                        code=existing_ps.code,
                        color=existing_ps.color,
                        desc=existing_ps.desc,
                        display_order=existing_ps.display_order,
                        min_tickets=existing_ps.min_tickets,
                        pricescale_group_id=existing_ps.pricescale_group_id,
                        public_desc=existing_ps.public_desc,
                        public_synopsis=existing_ps.public_synopsis,
                        short_public_desc=existing_ps.short_public_desc,
                        text_color=existing_ps.text_color
                    )
                else:      
                    # Create a new PriceScale instance to add to the database
                    ref_price = Numeric(str(pricescale_data["ref_price"]))
                    currency = pricescale_data["currency"].strip()
                    
                    new_price_scale = PriceScale(
                        price_scale_id=ps_id,
                        event_id=event_id,
                        ref_price=ref_price,
                        currency=currency
                    )
                    session.add(new_price_scale)
                    logger.info(f"Added new price scale {ps_id} to database")
                    
                    # Create PriceScaleInfo for our local mapping
                    ps_info = PriceScaleInfo(
                        id=ps_id,
                        ref_price=ref_price,
                        currency=currency
                    )
            
            # Add to our local mapping
            self.pricescales[ps_id] = ps_info
            logger.debug(f"Added price scale {ps_id} to local mapping")

            if mask:
                ranges = mask.split("|")
                logger.info(f"Split mask into ranges: {ranges}")

                for range_str in ranges:
                    range_str = range_str.strip()
                    try:
                        if "-" in range_str:
                            start, end = map(int, range_str.split("-"))
                            logger.info(f"Adding seats {start} to {end} for price scale {ps_id}")
                            for seat_index in range(start, end + 1):
                                self.seat_to_pricescale[seat_index] = ps_id
                        else:
                            seat_index = int(range_str)
                            logger.info(f"Adding seat {seat_index} for price scale {ps_id}")
                            self.seat_to_pricescale[seat_index] = ps_id
                    except ValueError as e:
                        logger.error(f"Error parsing range {range_str}: {e}")

                logger.debug("After processing mask:")
                logger.info(f"Total seats mapped: {len(self.seat_to_pricescale)}")
                logger.info(f"Sample mappings: {dict(list(self.seat_to_pricescale.items())[:5])}")
            else:
                logger.warning(f"No mask found for price scale {ps_id}")

        except Exception as e:
            logger.error(f"Error processing single price scale: {e}")
            logger.error(f"Price scale data was: {pricescale_data}")

    def get_pricescale_id(self, seat_index: int) -> Optional[int]:
        """Get pricescale ID for a seat index"""
        return self.seat_to_pricescale.get(seat_index)

    def get_pricescales(self) -> Dict[int, PriceScaleInfo]:
        """Get all price scales"""
        return self.pricescales


class EventXMLParser:
    def parse_event_xml(self, event_xml: str) -> Dict:
        """Parse event XML into a dictionary structure"""
        root = ET.fromstring(event_xml)
        # Log event XML for debugging
        logger.info(f"Parsing event XML: {event_xml}")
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
        
        # Parse extended definitions
        extended_defs = []
        # Look for extended definitions in both root level and venue level
        root_defs = root.findall(".//extended_defs/extended_def")
        logger.info(f"Found {len(root_defs)} extended definitions at root level")
        for ed_elem in root_defs:
            extended_defs.append(self._parse_extended_def(ed_elem))
        
        # Also check for extended definitions under venue
        venue_elem = root.find("venue")
        if venue_elem is not None:
            venue_defs = venue_elem.findall(".//extended_defs/extended_def")
            logger.info(f"Found {len(venue_defs)} extended definitions under venue")
            for ed_elem in venue_defs:
                extended_defs.append(self._parse_extended_def(ed_elem))

        logger.info(f"Total extended definitions found: {len(extended_defs)}")
        return {
            "map_response": map_response_data,
            "venue": venue_data,
            "master_config": master_config,
            "venue_config": venue_config,
            "price_structure": price_structure,
            "event": event_data,
            "seatmap_config": seatmap_config,
            "extended_defs": extended_defs,
        }

    def parse_seatmap_xml(self, seatmap_xml: str) -> Dict:
        """Parse seatmap-specific XML response"""
        try:
            # Log the first 1000 characters of the XML for debugging
            logger.debug(f"Attempting to parse seatmap XML (first 1000 chars): {seatmap_xml[:1000]}")
            
            # Try to parse the XML
            try:
                root = ET.fromstring(seatmap_xml)
            except ET.ParseError as e:
                logger.error(f"Failed to parse seatmap XML: {str(e)}")
                logger.error(f"XML content (first 1000 chars): {seatmap_xml[:1000]}")
                return {}

            # Debug the XML structure
            logger.debug(f"XML root tag: {root.tag}")
            logger.debug(f"Direct children: {[child.tag for child in root]}")

            seatmap_elem = root.find(".//seatmap")
            if seatmap_elem is None:
                logger.error(f"No seatmap element found in XML: {seatmap_xml[:1000]}")
                return {}

            seatmap_data = {
                "id": int(get_attr(seatmap_elem, "id", "0")),
                "code": get_attr(seatmap_elem, "code"),
                "desc": get_attr(seatmap_elem, "desc"),
                "layouts": [],
                "pricescale_config": None,
                "extended_defs": [],
            }

            # Look for pricescale_config in both possible locations
            pricescale_config = seatmap_elem.find("pricescale_config")
            if pricescale_config is not None:
                logger.debug(
                    f"Found pricescale_config element with attributes: {pricescale_config.attrib}"
                )
                pricescales = []
                for ps in pricescale_config.findall("pricescale"):
                    if ps.get("mask") and ps.get("ref_price") not in (None, ""):
                        pricescales.append({
                            "id": get_attr(ps, "id"),
                            "ref_price": float(get_attr(ps, "ref_price", "0.0")),
                            "currency": get_attr(ps, "currency", "USD"),
                            "mask": get_attr(ps, "mask"),
                        })

                seatmap_data["pricescale_config"] = pricescales
            else:
                logger.warning("No pricescale_config found in seatmap XML")

            # Parse layouts
            try:
                seatmap_data["layouts"] = self._parse_layouts(seatmap_elem.findall(".//layout"))
            except Exception as e:
                logger.error(f"Error parsing layouts: {str(e)}")
                seatmap_data["layouts"] = []

            # Parse view modes and availability masks
            try:
                view_modes = seatmap_elem.findall(".//view_modes/view_mode")
                if view_modes:
                    seatmap_data["view_modes"] = self._parse_view_modes(view_modes)
            except Exception as e:
                logger.error(f"Error parsing view modes: {str(e)}")

            # Parse extended definitions
            try:
                extended_config = seatmap_elem.find(".//extended_config")
                if extended_config is not None:
                    for ed_elem in extended_config.findall("extended_def"):
                        ed_data = {
                            "id": int(get_attr(ed_elem, "id", "0")),
                            "mask": get_attr(ed_elem, "mask"),
                        }
                        seatmap_data["extended_defs"].append(ed_data)
                        logger.debug(f"Parsed extended definition: {ed_data}")
            except Exception as e:
                logger.error(f"Error parsing extended definitions: {str(e)}")

            return seatmap_data

        except Exception as e:
            logger.error(f"Unexpected error parsing seatmap XML: {str(e)}")
            logger.error(f"XML content (first 1000 chars): {seatmap_xml[:1000]}")
            return {}

    def _parse_venue(self, elem: ET.Element) -> Dict:
        if elem is None:
            return {}

        # Parse timestamp
        timestamp_str = get_attr(elem, "timestamp")
        try:
            # Convert "12/11/2024 1:07 AM EST" format to datetime
            timestamp = datetime.strptime(timestamp_str, "%m/%d/%Y %I:%M %p EST")
        except ValueError:
            timestamp = None
        # TODO: rename this to event or something else, it's not about venue
        venue = {
            "code": get_attr(elem, "code"),
            "desc": get_attr(elem, "desc"),
            "display_order": get_attr(elem, "display_order"),
            "id": get_attr(elem, "id"),
            "venue_id": get_attr(elem, "id"),  # Add venue_id field to match id
            "name": get_attr(elem, "name"),
            "orientation": get_attr(elem, "orientation"),
            "public_desc": get_attr(elem, "public_desc"),
            "public_synopsis": get_attr(elem, "public_synopsis"),
            "short_public_desc": get_attr(elem, "short_public_desc"),
            "stage_desc": get_attr(elem, "stage_desc"),
            "timestamp": timestamp,
        }

        # Parse address
        address_elem = elem.find("address")
        if address_elem is not None:
            venue["address"] = {
                "address1": get_attr(address_elem, "address1"),
                "address2": get_attr(address_elem, "address2"),
                "city": get_attr(address_elem, "city"),
                "country_code": get_attr(address_elem, "country_code"),
                "postal_code": get_attr(address_elem, "postal_code"),
                "postal_code_display": get_attr(address_elem, "postal_code_display"),
                "sub_country_code": get_attr(address_elem, "sub_country_code"),
                "sub_country_name": get_attr(address_elem, "sub_country_name"),
            }

        # Parse price scales
        pricescales_elem = elem.find("pricescales")
        if pricescales_elem is not None:
            venue["pricescales"] = [
                {
                    "id": int(get_attr(ps, "id", "0")),
                    "code": get_attr(ps, "code"),
                    "color": get_attr(ps, "color"),
                    "desc": get_attr(ps, "desc"),
                    "display_order": int(get_attr(ps, "display_order", 0)),
                    "min_tickets": int(get_attr(ps, "min_tickets", 1)),
                    "pricescale_group_id": int(get_attr(ps, "pricescale_group_id", 0)),
                    "public_desc": get_attr(ps, "public_desc"),
                    "public_synopsis": get_attr(ps, "public_synopsis"),
                    "short_public_desc": get_attr(ps, "short_public_desc"),
                    "text_color": get_attr(ps, "text_color"),
                    # Note: ref_price and currency come from price_structure
                }
                for ps in pricescales_elem.findall("pricescale")
            ]
        # Parse extended definitions
        venue["extended_defs"] = [
            self._parse_extended_def(ed) for ed in elem.findall("extended_defs/extended_def")
        ]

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
            "capacity": int(get_attr(elem, "capacity", 0)),
            "code": get_attr(elem, "code"),
            "desc": get_attr(elem, "desc"),
            "display_order": int(get_attr(elem, "display_order", 0)),
            "id": get_attr(elem, "id"),
            "nav_image": get_attr(elem, "nav_image"),
            "nav_image_height": int(get_attr(elem, "nav_image_height", 0)),
            "nav_image_width": int(get_attr(elem, "nav_image_width", 0)),
            "nav_trim_image": get_attr(elem, "nav_trim_image"),
            "nav_trim_image_height": int(get_attr(elem, "nav_trim_image_height", 0)),
            "nav_trim_image_width": int(get_attr(elem, "nav_trim_image_width", 0)),
            "timestamp": get_attr(elem, "timestamp"),
        }

        # Parse seat map config
        seat_map_config = elem.find("seat_map_config")
        if seat_map_config is not None:
            config["seat_map_config"] = {
                "hidden_seat_map_ids": get_attr(seat_map_config, "hidden_seat_map_ids"),
                "id": get_attr(seat_map_config, "id"),
            }

        # Parse section config
        section_config = elem.find("section_config")
        if section_config is not None:
            config["section_config"] = {
                "hidden_section_ids": get_attr(section_config, "hidden_section_ids")
            }

        return config

    def _parse_buyer_type(self, elem: ET.Element) -> Dict:
        """Parse buyer type element"""
        return {
            "id": int(get_attr(elem, "id", "0")),
            "code": get_attr(elem, "code"),
            "buyer_type_group_id": int(get_attr(elem, "buyer_type_group_id", 0)),
            "defaultable": get_attr(elem, "defaultable").lower() == "true",
            "desc": get_attr(elem, "desc"),
            "display_indicator": get_attr(elem, "display_indicator"),
            "display_order": int(get_attr(elem, "display_order", 0)),
            "full_price": get_attr(elem, "full_price").lower() == "true",
            "min_tickets": int(get_attr(elem, "min_tickets", 1)),
            "public_desc": get_attr(elem, "public_desc"),
            "public_synopsis": get_attr(elem, "public_synopsis"),
            "short_public_desc": get_attr(elem, "short_public_desc"),
            "user_selectable": get_attr(elem, "user_selectable").lower() == "true",
        }

    def _parse_extended_def(self, elem: ET.Element) -> Dict:
        """Parse extended definition element"""
        return {
            "id": int(get_attr(elem, "id", "0")),
            "code": get_attr(elem, "code"),
            "desc": get_attr(elem, "desc"),
            "display_indicator": get_attr(elem, "display_indicator"),
            "display_message": get_attr(elem, "display_message"),
            "display_message_requires_acknowledgement": elem.get(
                "display_message_requires_acknowledgement", ""
            )
            .strip()
            .lower()
            == "true",
            "display_order": int(get_attr(elem, "display_order", 0)),
            "extended_group_id": int(get_attr(elem, "extended_group_id", 0)),
            "public_desc": get_attr(elem, "public_desc"),
            "public_synopsis": get_attr(elem, "public_synopsis"),
            "short_public_desc": get_attr(elem, "short_public_desc"),
            "type": get_attr(elem, "type"),
            "available_as_filter": get_attr(elem, "available_as_filter"),
        }

    def _parse_master_config(self, elem: ET.Element) -> Dict:
        if elem is None:
            return {}

        master_config = {
            "capacity": get_attr(elem, "capacity"),
            "code": get_attr(elem, "code"),
            "desc": get_attr(elem, "desc"),
            "display_order": get_attr(elem, "display_order"),
            "id": get_attr(elem, "id"),
            "metadata": get_attr(elem, "metadata"),
            "orientation": get_attr(elem, "orientation"),
            "stage_desc": get_attr(elem, "stage_desc"),
            "timestamp": get_attr(elem, "timestamp"),
        }

        # Parse section config
        section_config = elem.find("section_config")
        if section_config is not None:
            master_config["sections"] = [
                self._parse_section(section) for section in section_config.findall("section")
            ]

        # Parse section inventory
        section_inventory = elem.find("section_inventory")
        if section_inventory is not None:
            master_config["section_inventory"] = {
                "as_of_date": get_attr(section_inventory, "as_of_date"),
                "tickets_event_id": get_attr(section_inventory, "event_id"),
                "hold_code_ids": get_attr(section_inventory, "hold_code_ids"),
                "sections": [
                    self._parse_section_inventory(section)
                    for section in section_inventory.findall("section")
                ],
            }

        return master_config

    def _parse_section(self, elem: ET.Element) -> Dict:
        return {
            "code": get_attr(elem, "code"),
            "desc": get_attr(elem, "desc"),
            "display_order": get_attr(elem, "display_order"),
            "hover_coords": get_attr(elem, "hover_coords"),
            "id": get_attr(elem, "id"),
            "public_desc": get_attr(elem, "public_desc"),
            "public_synopsis": get_attr(elem, "public_synopsis"),
            "section_public_code": get_attr(elem, "section_public_code"),
            "short_public_desc": get_attr(elem, "short_public_desc"),
        }

    def _parse_section_inventory(self, elem: ET.Element) -> Dict:
        inventory = {
            "id": get_attr(elem, "id"),
            "available": get_attr(elem, "available"),
            "capacity": get_attr(elem, "capacity"),
            "max_contiguous": get_attr(elem, "max_contiguous"),
        }

        # Parse price scale inventory
        pricescales = []
        for ps in elem.findall("pricescale"):
            pricescales.append(
                {
                    "id": get_attr(ps, "id"),
                    "available": get_attr(ps, "available"),
                    "max_contiguous": get_attr(ps, "max_contiguous"),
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
            "code": get_attr(elem, "code"),
            "desc": get_attr(elem, "desc"),
            "display_order": get_attr(elem, "display_order"),
            "tickets_event_id": get_attr(elem, "event_id"),
            "id": get_attr(elem, "id"),
            "sales_type": get_attr(elem, "sales_type"),
            "timestamp": get_attr(elem, "timestamp"),
            "pricescales": [],
        }

        # Parse each price scale
        for ps in elem.findall("pricescale"):
            # Check if all_in_ref_price exists
            all_in_ref_price_attr = ps.get("all_in_ref_price")
            if all_in_ref_price_attr:
                all_in_ref_price = float(all_in_ref_price_attr)
            else:
                all_in_ref_price = 0.0

            pricescale = {
                "id": get_attr(ps, "id"),
                "code": get_attr(ps, "code"),
                "color": get_attr(ps, "color"),
                "desc": get_attr(ps, "desc"),
                "display_order": get_attr(ps, "display_order"),
                "min_tickets": int(get_attr(ps, "min_tickets", "1")),
                "pricescale_group_id": int(get_attr(ps, "pricescale_group_id", "0")),
                "public_desc": get_attr(ps, "public_desc"),
                "public_synopsis": get_attr(ps, "public_synopsis"),
                "short_public_desc": get_attr(ps, "short_public_desc"),
                "text_color": get_attr(ps, "text_color"),
                "ref_price": float(get_attr(ps, "ref_price", "0.0")),
                "all_in_ref_price": all_in_ref_price,
                "currency": get_attr(ps, "currency", "USD"),
                "buyer_types": [],
            }

            # Parse buyer types for this price scale
            for bt in ps.findall("buyer_type"):
                # Check if all_in_price exists
                all_in_price_attr = bt.get("all_in_price")
                if all_in_price_attr:
                    all_in_price = float(all_in_price_attr)
                else:
                    all_in_price = 0.0

                buyer_type = {
                    "id": get_attr(bt, "id"),
                    "code": get_attr(bt, "code"),
                    "currency": get_attr(bt, "currency", "USD"),
                    "price": float(get_attr(bt, "price", "0.0")),
                    "defaultable": get_attr(bt, "defaultable").lower() == "true",
                    "full_price": get_attr(bt, "full_price").lower() == "true",
                    "all_in_price": all_in_price,
                    "display_order": int(get_attr(bt, "display_order", "0")),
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
            event["dateDetails"] = {attr: date_details.get(attr) for attr in date_details.keys()}

        return event

    def _parse_layouts(
        self,
        layout_elements: List[ET.Element],
    ) -> List[Dict]:
        """Parse layout elements including rows and seats"""
        CELL_HEIGHT = 20
        layouts = []

        for layout_elem in layout_elements:
            cell_coord = layout_elem.get("cell_coord", "").split(",")
            base_x = int(cell_coord[0]) if len(cell_coord) > 0 else 0
            base_y = int(cell_coord[1]) if len(cell_coord) > 1 else 0
            layout_type = get_attr(layout_elem, "type")

            layout = {
                "id": int(get_attr(layout_elem, "id", "0")),
                "code": get_attr(layout_elem, "code"),
                "desc": get_attr(layout_elem, "desc"),
                "cell_coord": get_attr(layout_elem, "cell_coord"),
                "type": layout_type,
                "height": int(get_attr(layout_elem, "height", 0)),
                "width": int(get_attr(layout_elem, "width", 0)),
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
                        y_cell_coord = get_attr_int(row_elem, "y_cell_coord", 0)
                        row = {
                            "y_cell_coord": y_cell_coord,
                            "seats": self._parse_seats(
                                get_attr(row_elem, "seats"),
                                base_x,
                                base_y + (y_cell_coord * CELL_HEIGHT),
                                layout_type,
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
                    seatmap_id = int(get_attr(seatmap_elem, "id", "0"))
                except ValueError:
                    print(f"Invalid seatmap ID: {seatmap_elem.get('id')}")
                    continue  # Skip invalid seatmap IDs

                seatmap_data = {
                    "id": seatmap_id,
                    "code": get_attr(seatmap_elem, "code"),
                    "desc": get_attr(seatmap_elem, "desc"),
                    "displayOrder": int(get_attr(seatmap_elem, "displayOrder", "0")),
                    "height": int(get_attr(seatmap_elem, "height", "0")),
                    "hotspot_coords": get_attr(seatmap_elem, "hotspot_coords"),
                    "metadata": get_attr(seatmap_elem, "metadata"),
                    "tip": get_attr(seatmap_elem, "tip"),
                }
                seatmaps.append(seatmap_data)

            return {"seatmap": seatmaps} if seatmaps else {}

        else:
            logging.warning("No seatmap_config found in XML")
            return {}

    def _parse_seats(
        self,
        seats_str: str,
        base_x: int,
        y_coord: int,
        layout_type: str,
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

                # Do this in a post-process
                # Add pricescale_id if price_mapping is available
                # if price_mapping is not None:
                #    pricescale_id = price_mapping.get_pricescale_id(seat_index)
                #    if pricescale_id is not None:
                #        seat["pricescale_id"] = pricescale_id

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
                    "code": get_attr(vm_elem, "code"),
                    "hold_code_ids": get_attr(vm_elem, "hold_code_ids"),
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


def get_attr(elem: ET.Element, attr: str, default="") -> str:
    """Get a string attribute from an element"""
    return elem.get(attr, default).strip()


def get_attr_int(elem: ET.Element, attr: str, default: int) -> int:
    """Get an integer attribute from an element"""
    val = elem.get(attr, None)
    if val is None:
        return default
    return int(val)
