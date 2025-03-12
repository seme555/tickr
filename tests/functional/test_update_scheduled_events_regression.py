"""
Functional/Regression Tests for update_scheduled_events workflow

This test captures the 'golden master' approach:
1. Mock integrations to return saved XML files
2. Run the workflow on mocked data  
3. Compare database state to expected baseline
"""

import json
import os
import tempfile
from unittest.mock import patch, MagicMock
from pathlib import Path
import pytest
from sqlalchemy import text

from evizent.scripts.update_scheduled_events import update_scheduled_events
from evizent.api.data import db_session
from evizent.models import Event, Venue, Section, BuyerType, PriceScale, ExtendedDef, Schedule, Price, Seatmap
from evizent.integrations.ticketscom import TicketsComClient


class TestUpdateScheduledEventsRegression:
    
    @pytest.fixture
    def test_data_dir(self):
        """Directory containing test XML files and expected database states"""
        return Path(__file__).parent / "test_data" / "update_scheduled_events"
    
    @pytest.fixture  
    def mock_ticketscom_responses(self, test_data_dir):
        """Mock TicketsComClient to return saved XML files and JSON responses"""
        
        def mock_get_scheduled_events(agency, org_id, subdomain):
            """Return saved JSON response from file"""
            json_file = test_data_dir / f"schedules_{agency}_{org_id}_{subdomain}.json"
            if json_file.exists():
                with open(json_file, 'r') as f:
                    return json.load(f)
            else:
                # Return empty list if no saved response
                return []
        
        def mock_get_event_maps_xml(agency, org, event_ids, subdomain):
            """Return generator of (event_id, xml_content) tuples from saved files"""
            for event_id in event_ids:
                xml_file = test_data_dir / f"eventmap_{agency}_{org}_{event_id}.xml"
                if xml_file.exists():
                    with open(xml_file, 'r') as f:
                        yield str(event_id), f.read()
                else:
                    yield str(event_id), None
        
        def mock_get_seat_maps_xml(agency, org, event_id, seatmap_ids, subdomain):
            """Return generator of (seatmap_id, xml_content) tuples from saved files"""
            for seatmap_id in seatmap_ids:
                xml_file = test_data_dir / f"seatmap_{agency}_{org}_{event_id}_{seatmap_id}.xml"
                if xml_file.exists():
                    with open(xml_file, 'r') as f:
                        yield str(seatmap_id), f.read()
                else:
                    yield str(seatmap_id), None
        
        with patch.object(TicketsComClient, 'get_scheduled_events', side_effect=mock_get_scheduled_events), \
             patch.object(TicketsComClient, 'get_event_maps_xml', side_effect=mock_get_event_maps_xml), \
             patch.object(TicketsComClient, 'get_seat_maps_xml', side_effect=mock_get_seat_maps_xml):
            yield
    
    def capture_database_state(self, session):
        """Capture current database state for comparison"""
        state = {}
        
        # Capture schedules
        schedules = session.query(Schedule).all()
        state['schedules'] = [
            {
                'id': s.id,
                'agency': s.agency,
                'org_id': s.org_id,
                'subdomain': s.subdomain,
                'active': s.active,
                'last_check': s.last_check.isoformat() if s.last_check else None
            }
            for s in schedules
        ]
        
        # Capture events
        events = session.query(Event).all()
        state['events'] = [
            {
                'tickets_event_id': e.tickets_event_id,
                'name': e.name,
                'description': e.description,
                'status': e.status,
                'venue_id': e.venue_id,
                'event_date': e.event_date.isoformat() if e.event_date else None,
                'onsale_date': e.onsale_date.isoformat() if e.onsale_date else None,
                'offsale_date': e.offsale_date.isoformat() if e.offsale_date else None
            }
            for e in events
        ]
        
        # Capture venues
        venues = session.query(Venue).all()
        state['venues'] = [
            {
                'tickets_venue_id': v.tickets_venue_id,
                'code': v.code,
                'name': v.name,
                'description': v.desc,
                'city': v.city,
                'address1': v.address1
            }
            for v in venues
        ]
        
        # Capture sections
        sections = session.query(Section).all()
        state['sections'] = [
            {
                'tickets_section_id': s.tickets_section_id,
                'event_id': s.event_id,
                'code': s.code,
                'desc': s.desc,
                'capacity': s.capacity,
                'available': s.available,
                'max_contiguous': s.max_contiguous
            }
            for s in sections
        ]
        
        # Capture buyer types
        buyer_types = session.query(BuyerType).all()
        state['buyer_types'] = [
            {
                'tickets_buyer_type_id': bt.tickets_buyer_type_id,
                'event_id': bt.event_id,
                'code': bt.code,
                'desc': bt.desc,
                'full_price': bt.full_price,
                'min_tickets': bt.min_tickets
            }
            for bt in buyer_types
        ]
        
        # Capture price scales
        price_scales = session.query(PriceScale).all()
        state['price_scales'] = [
            {
                'price_scale_id': ps.price_scale_id,
                'event_id': ps.event_id,
                'code': ps.code,
                'desc': ps.desc,
                'ref_price': float(ps.ref_price) if ps.ref_price else None,
                'all_in_ref_price': float(ps.all_in_ref_price) if ps.all_in_ref_price else None
            }
            for ps in price_scales
        ]
        
        # Capture extended definitions
        extended_defs = session.query(ExtendedDef).all()
        state['extended_defs'] = [
            {
                'tickets_extended_def_id': ed.tickets_extended_def_id,
                'event_id': ed.event_id,
                'code': ed.code,
                'desc': ed.desc,
                'type': ed.type,
                'display_message': ed.display_message
            }
            for ed in extended_defs
        ]
        
        # Capture prices
        prices = session.query(Price).all()
        state['prices'] = [
            {
                'buyer_type_id': p.buyer_type_id,
                'price_scale_id': p.price_scale_id,
                'price': float(p.price) if p.price else None,
                'all_in_price': float(p.all_in_price) if p.all_in_price else None
            }
            for p in prices
        ]
        
        # Capture seat maps
        seat_maps = session.query(Seatmap).all()
        state['seat_maps'] = [
            {
                'seatmap_id': sm.seatmap_id,
                'event_id': sm.event_id,
                'code': sm.code,
                'desc': sm.desc
            }   
            for sm in seat_maps
        ]
        
        return state
    
    def _apply_sorting_to_state(self, state):
        """Apply the same sorting logic that will be used in comparison to ensure consistency"""
        sorted_state = {}
        
        for table_name, records in state.items():
            if not isinstance(records, list):
                # Keep non-list items as-is (shouldn't happen but safety check)
                sorted_state[table_name] = records
                continue
                
            # Apply the same sort key logic used in compare_database_states
            def sort_key(record):
                def safe_str(value):
                    """Convert any value to string, handling None values"""
                    return str(value) if value is not None else ''
                
                def safe_int(value):
                    """Convert value to int for proper numeric sorting, fallback to string"""
                    try:
                        return int(value) if value is not None else 0
                    except (ValueError, TypeError):
                        return 0
                
                # Table-specific sorting logic (same as in compare_database_states)
                if table_name == 'sections':
                    return (
                        safe_int(record.get('tickets_section_id', 0)),
                        safe_int(record.get('event_id', 0))
                    )
                
                elif table_name == 'events':
                    return (
                        safe_int(record.get('tickets_event_id', 0)),
                        safe_str(record.get('name', ''))
                    )
                
                elif table_name == 'venues':
                    return (
                        safe_int(record.get('tickets_venue_id', 0)),
                        safe_str(record.get('code', '')),
                        safe_str(record.get('name', ''))
                    )
                
                elif table_name == 'buyer_types':
                    return (
                        safe_int(record.get('event_id', 0)),
                        safe_int(record.get('tickets_buyer_type_id', 0))
                    )
                
                elif table_name == 'price_scales':
                    return (
                        safe_int(record.get('event_id', 0)),
                        safe_int(record.get('price_scale_id', 0))
                    )
                
                elif table_name == 'extended_defs':
                    return (
                        safe_int(record.get('event_id', 0)),
                        safe_int(record.get('tickets_extended_def_id', 0))
                    )
                
                elif table_name == 'prices':
                    return (
                        safe_int(record.get('price', 0)),
                        safe_int(record.get('all_in_price', 0))
                    )
                
                elif table_name == 'seat_maps':
                    return (
                        safe_int(record.get('event_id', 0)),
                        safe_int(record.get('seatmap_id', 0))
                    )
                
                elif table_name == 'schedules':
                    return (
                        safe_str(record.get('agency', '')),
                        safe_int(record.get('org_id', 0)),
                        safe_str(record.get('subdomain', ''))
                    )
                
                else:
                    # Generic fallback - find the best primary key and use it
                    primary_key = None
                    for key in ['id', 'tickets_event_id', 'tickets_venue_id', 'tickets_section_id', 
                               'tickets_buyer_type_id', 'tickets_extended_def_id']:
                        if key in record:
                            primary_key = record[key]
                            break
                    
                    if primary_key is not None:
                        return (
                            safe_int(primary_key),
                            safe_str(record.get('code', '')),
                            safe_str(record.get('desc', '')),
                            safe_str(record.get('name', ''))
                        )
                    
                    # Ultimate fallback: sort by all field values
                    try:
                        return tuple(safe_str(v) for v in sorted(record.values(), key=safe_str))
                    except Exception as e:
                        # If sorting still fails, use a simple string representation
                        return (safe_str(record),)
            
            # Sort the records and add to the sorted state
            sorted_state[table_name] = sorted(records, key=sort_key)
        
        return sorted_state
    
    def compare_database_states(self, expected_state, actual_state):
        """Compare two database states and return differences"""
        differences = []
        
        for table_name in expected_state.keys():
            if table_name not in actual_state:
                differences.append(f"Missing table {table_name} in actual state")
                continue
                
            expected_records = expected_state[table_name]
            actual_records = actual_state[table_name]
            
            if len(expected_records) != len(actual_records):
                differences.append(
                    f"Table {table_name}: expected {len(expected_records)} records, "
                    f"got {len(actual_records)}"
                )
            
            # Sort records for comparison with stable multi-field sorting
            def sort_key(record):
                # Create a tuple of sorting criteria for stable ordering
                # Use table-specific sorting for better consistency
                
                def safe_str(value):
                    """Convert any value to string, handling None values"""
                    return str(value) if value is not None else ''
                
                def safe_int(value):
                    """Convert value to int for proper numeric sorting, fallback to string"""
                    try:
                        return int(value) if value is not None else 0
                    except (ValueError, TypeError):
                        return 0
                
                # Table-specific sorting logic
                if table_name == 'sections':
                    # Sort sections by tickets_section_id, then event_id
                    return (
                        safe_int(record.get('tickets_section_id', 0)),
                        safe_int(record.get('event_id', 0))
                        
                    )
                
                elif table_name == 'events':
                    # Sort events by tickets_event_id, then id
                    return (
                        safe_int(record.get('tickets_event_id', 0)),
                        safe_str(record.get('name', ''))
                    )
                
                elif table_name == 'venues':
                    # Sort venues by tickets_venue_id, then code
                    return (
                        safe_int(record.get('tickets_venue_id', 0)),
                        safe_str(record.get('code', '')),
                        safe_str(record.get('name', ''))
                    )
                
                elif table_name == 'buyer_types':
                    # Sort buyer types by event_id, then tickets_buyer_type_id
                    return (
                        safe_int(record.get('event_id', 0)),
                        safe_int(record.get('tickets_buyer_type_id', 0))
                    )
                
                elif table_name == 'price_scales':
                    # Sort price scales by event_id, then price_scale_id, then code
                    return (
                        safe_int(record.get('event_id', 0)),
                        safe_int(record.get('price_scale_id', 0))
                    )
                
                elif table_name == 'extended_defs':
                    # Sort extended defs by event_id, then tickets_extended_def_id
                    return (
                        safe_int(record.get('event_id', 0)),
                        safe_int(record.get('tickets_extended_def_id', 0))
                    )
                
                elif table_name == 'prices':
                    # Sort prices by buyer_type_id, then price_scale_id
                    return (
                        safe_int(record.get('price', 0)),
                        safe_int(record.get('all_in_price', 0))
                    )
                
                elif table_name == 'seat_maps':
                    # Sort seat maps by event_id, then seatmap_id
                    return (
                        safe_int(record.get('event_id', 0)),
                        safe_int(record.get('seatmap_id', 0))
                    )
                
                elif table_name == 'schedules':
                    # Sort schedules by agency, then org_id
                    return (
                        safe_str(record.get('agency', '')),
                        safe_int(record.get('org_id', 0)),
                        safe_str(record.get('subdomain', ''))
                    )
                
                else:
                    # Generic fallback - find the best primary key and use it
                    primary_key = None
                    for key in ['id', 'tickets_event_id', 'tickets_venue_id', 'tickets_section_id', 
                               'tickets_buyer_type_id', 'tickets_extended_def_id']:
                        if key in record:
                            primary_key = record[key]
                            break
                    
                    if primary_key is not None:
                        return (
                            safe_int(primary_key),
                            safe_str(record.get('code', '')),
                            safe_str(record.get('desc', '')),
                            safe_str(record.get('name', ''))
                        )
                    
                    # Ultimate fallback: sort by all field values
                    try:
                        return tuple(safe_str(v) for v in sorted(record.values(), key=safe_str))
                    except Exception as e:
                        # If sorting still fails, use a simple string representation
                        return (safe_str(record),)
            
            expected_sorted = sorted(expected_records, key=sort_key)
            actual_sorted = sorted(actual_records, key=sort_key)
            
            for i, (expected, actual) in enumerate(zip(expected_sorted, actual_sorted)):
                for field, expected_value in expected.items():
                    actual_value = actual.get(field)
                    if expected_value != actual_value:
                        differences.append(
                            f"Table {table_name}, record {i}, field {field}: "
                            f"expected {expected_value}, got {actual_value}"
                        )
        
        return differences
    
    @pytest.mark.workflow
    def test_update_scheduled_events_baseline_comparison(self, mock_ticketscom_responses, test_data_dir):
        """
        Test that update_scheduled_events produces the expected database state
        when run with mocked XML responses.
        """
        from evizent.env import configure_logging
        from datetime import datetime
        import logging
        
        # Configure logging to capture test output
        configure_logging("test_update_scheduled_events_regression")
        
        # Log the test start and where logs are being saved
        date_str = datetime.now().strftime("%Y-%m-%d")
        time_str = datetime.now().strftime("%H-%M-%S")
        log_path = f"logs/test_update_scheduled_events_regression/{date_str}_{time_str}.log"
        logging.info(f"Starting regression test - logs saved to: {log_path}")
        logging.info(f"Test data directory: {test_data_dir}")
        # Load expected database state
        expected_state_file = test_data_dir / "expected_database_state.json"
        if not expected_state_file.exists():
            pytest.skip(f"Expected state file not found: {expected_state_file}")
        
        with open(expected_state_file, 'r') as f:
            expected_state = json.load(f)
        
        # Create a test event in 'scheduled' status to trigger the workflow
        with db_session() as session:
            # Clear existing data
            session.execute(text("DELETE FROM extended_def_mappings"))
            session.execute(text("DELETE FROM prices"))
            session.execute(text("DELETE FROM price_scales"))  
            session.execute(text("DELETE FROM buyer_types"))
            session.execute(text("DELETE FROM extended_defs"))
            session.execute(text("DELETE FROM sections"))
            session.execute(text("DELETE FROM events"))
            session.execute(text("DELETE FROM venues"))
            session.execute(text("DELETE FROM schedules"))
            
            # Create the necessary schedules that update_ticket_schedules will use
            # Based on AGENCIES list in update_ticket_schedules.py
            schedules = [
                ("FSCV_SNG_MPV", 45429, "mpv"),
                ("RSXV_CONCERTS_MPV", 49789, "mlb"),
            ]
            
            for agency, org_id, subdomain in schedules:
                schedule = Schedule(
                    agency=agency,
                    org_id=org_id,
                    subdomain=subdomain,
                    active=True
                )
                session.add(schedule)
            
            session.commit()
        
        # Run the workflow
        logging.info("Running update_scheduled_events workflow...")
        result = update_scheduled_events()
        logging.info(f"Workflow completed with result: {result}")
        
        # Capture actual database state
        logging.info("Capturing actual database state...")
        with db_session() as session:
            actual_state = self.capture_database_state(session)
            logging.info(f"Captured database state with {len(actual_state)} tables")
        
        # Apply the same sorting logic used in comparison to both states for manual comparison
        sorted_expected_state = self._apply_sorting_to_state(expected_state)
        sorted_actual_state = self._apply_sorting_to_state(actual_state)
        
        # Save both sorted states for manual comparison
        expected_sorted_file = test_data_dir / "expected_state_sorted.json"
        actual_sorted_file = test_data_dir / "actual_state_sorted.json"
        
        with open(expected_sorted_file, 'w') as f:
            json.dump(sorted_expected_state, f, indent=2)
        with open(actual_sorted_file, 'w') as f:
            json.dump(sorted_actual_state, f, indent=2)
            
        logging.info(f"Sorted expected state saved to: {expected_sorted_file}")
        logging.info(f"Sorted actual state saved to: {actual_sorted_file}")
        logging.info("🔍 You can now manually compare these two sorted files to verify they match")
        
        # Also save unsorted actual state for reference
        actual_state_file = test_data_dir / "actual_state_latest.json"
        with open(actual_state_file, 'w') as f:
            json.dump(actual_state, f, indent=2)
        logging.info(f"Unsorted actual state also saved to: {actual_state_file}")
        
        # Log summary of what was captured (using sorted data for verification)
        logging.info("📊 Database state summary (sorted):")
        for table_name, records in sorted_actual_state.items():
            if isinstance(records, list):
                logging.info(f"  {table_name}: {len(records)} records")
                # For sections, show first few for verification
                if table_name == 'sections' and records:
                    logging.info(f"    First 3 sections by tickets_section_id (sorted):")
                    for i, section in enumerate(records[:3]):
                        logging.info(f"      {i+1}. tickets_section_id={section.get('tickets_section_id')}, event_id={section.get('event_id')}, code={section.get('code')}")
                    if len(records) > 3:
                        logging.info(f"    Last section: tickets_section_id={records[-1].get('tickets_section_id')}, event_id={records[-1].get('event_id')}, code={records[-1].get('code')}")
            else:
                logging.info(f"  {table_name}: {type(records).__name__}")
        
        # Compare states
        logging.info("Comparing expected vs actual database states...")
        differences = self.compare_database_states(expected_state, actual_state)
        
        if differences:
            logging.error(f"Found {len(differences)} differences between expected and actual states")
            for diff in differences[:10]:  # Log first 10 differences
                logging.error(f"Difference: {diff}")
            if len(differences) > 10:
                logging.error(f"... and {len(differences) - 10} more differences")
                
            # Save actual state for debugging with failure-specific name
            debug_file = test_data_dir / "actual_state_debug.json"
            with open(debug_file, 'w') as f:
                json.dump(actual_state, f, indent=2)
            logging.error(f"Failure debug state also saved to: {debug_file}")
            
            pytest.fail(
                f"Database state differs from expected:\n" + 
                "\n".join(differences) +
                f"\nActual state saved to {debug_file} for debugging"
            )
        else:
            logging.info("✅ Database states match perfectly!")
            logging.info(f"✅ Actual state verified and saved to: {actual_state_file}")


class DatabaseStateCaptureTool:
    """Utility class to help capture baseline data from a 'known good' run"""
    
    @staticmethod
    def capture_xml_and_database_state(event_ids: list[str], output_dir: Path):
        """
        Run update_scheduled_events and capture both the XML responses and final database state.
        Use this with a known good version to create your test fixtures.
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Patch TicketsComClient to capture XML responses and JSON responses
        original_get_scheduled_events = TicketsComClient.get_scheduled_events
        original_get_event_maps = TicketsComClient.get_event_maps_xml
        original_get_seat_maps = TicketsComClient.get_seat_maps_xml
        
        def capture_scheduled_events(self, agency, org_id, subdomain):
            """Capture schedules API response"""
            response = original_get_scheduled_events(self, agency, org_id, subdomain)
            if response:
                json_file = output_dir / f"schedules_{agency}_{org_id}_{subdomain}.json"
                with open(json_file, 'w') as f:
                    json.dump(response, f, indent=2)
            return response
        
        def capture_event_maps_xml(self, agency, org, event_ids_param, subdomain):
            for event_id, xml_content in original_get_event_maps(self, agency, org, event_ids_param, subdomain):
                if xml_content:
                    xml_file = output_dir / f"eventmap_{agency}_{org}_{event_id}.xml"
                    with open(xml_file, 'w') as f:
                        f.write(xml_content)
                yield event_id, xml_content
        
        def capture_seat_maps_xml(self, agency, org, event_id, seatmap_ids, subdomain):
            for seatmap_id, xml_content in original_get_seat_maps(self, agency, org, event_id, seatmap_ids, subdomain):
                if xml_content:
                    xml_file = output_dir / f"seatmap_{agency}_{org}_{event_id}_{seatmap_id}.xml"
                    with open(xml_file, 'w') as f:
                        f.write(xml_content)
                yield seatmap_id, xml_content
        
        with patch.object(TicketsComClient, 'get_scheduled_events', capture_scheduled_events), \
             patch.object(TicketsComClient, 'get_event_maps_xml', capture_event_maps_xml), \
             patch.object(TicketsComClient, 'get_seat_maps_xml', capture_seat_maps_xml):
            
            # Run the workflow
            update_scheduled_events(event_ids=event_ids)
        
        # Capture final database state
        with db_session() as session:
            test_instance = TestUpdateScheduledEventsRegression()
            final_state = test_instance.capture_database_state(session)
        
        # Apply the same sorting logic that will be used in comparison
        sorted_final_state = test_instance._apply_sorting_to_state(final_state)
        
        # Save database state
        state_file = output_dir / "expected_database_state.json"
        with open(state_file, 'w') as f:
            json.dump(sorted_final_state, f, indent=2)
        
        print(f"Captured XML files, JSON responses, and database state in {output_dir}")
        return output_dir


# CLI tool to capture baseline data
if __name__ == "__main__":
    import argparse
    from datetime import datetime
    from evizent.env import configure_logging
    
    parser = argparse.ArgumentParser(description="Capture baseline data for regression tests")
    parser.add_argument("--event-ids", nargs="+", help="Event IDs to capture (if not provided, will capture all events in database)")
    parser.add_argument("--output-dir", required=True, help="Directory to save captured data")
    
    args = parser.parse_args()
    
    # Configure logging for the test script
    configure_logging("test_update_scheduled_events_regression")
    
    # If no event IDs provided, get all scheduled events like the real workflow does
    if args.event_ids is None:
        from evizent.scripts.update_ticket_schedules import update_ticket_schedules
        from evizent.api import events
        
        print("No event IDs specified, will update ticket schedules and capture all scheduled events")
        
        # First update ticket schedules to populate the database
        update_ticket_schedules()
        
        # Then get all scheduled events
        scheduled_events = events.get_scheduled_events()
        event_ids = [str(event["tickets_event_id"]) for event in scheduled_events if event.get("tickets_event_id")]
        
        if not event_ids:
            print("No scheduled events found after updating ticket schedules")
            exit(1)
        print(f"Found {len(event_ids)} scheduled events to capture")
    else:
        event_ids = args.event_ids
    
    output_path = Path(args.output_dir)
    DatabaseStateCaptureTool.capture_xml_and_database_state(event_ids, output_path)
    
    # Show the user where logs are saved
    date_str = datetime.now().strftime("%Y-%m-%d")
    time_str = datetime.now().strftime("%H-%M-%S") 
    log_path = f"logs/test_update_scheduled_events_regression/{date_str}_{time_str}.log"
    print(f"\n📝 Test logs saved to: {log_path}")
    print(f"📁 Test data saved to: {output_path}") 