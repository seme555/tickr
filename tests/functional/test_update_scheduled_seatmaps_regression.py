"""
Functional/Regression Tests for update_scheduled_seatmaps workflow

This test captures the 'golden master' approach:
1. Mock TicketsCom integrations to return saved XML files
2. Run the workflow on mocked data  
3. Compare database state to expected baseline
"""

import json
import os
import tempfile
from unittest.mock import patch, MagicMock
from pathlib import Path
import pytest
from sqlalchemy import text, inspect

from evizent.scripts.update_scheduled_seatmaps import update_scheduled_seatmaps
from evizent.api.data import db_session
from evizent.models import Event, Venue, Section, Seat, Row, BuyerType, PriceScale, ExtendedDef, Schedule, Price, Seatmap, SeatPack, ExtendedDefMapping
from evizent.integrations.ticketscom import TicketsComClient


class TestUpdateScheduledSeatmapsRegression:
    
    @pytest.fixture
    def test_data_dir(self):
        """Directory containing test XML files and expected database states"""
        return Path(__file__).parent / "test_data" / "update_scheduled_seatmaps"
    
    @pytest.fixture  
    def mock_ticketscom_responses(self, test_data_dir):
        """Mock TicketsComClient to return saved XML files"""
        
        def mock_get_seat_maps_xml(self, agency, org, event_id, seatmap_ids, subdomain):
            """Return generator of (seatmap_id, xml_content) tuples from saved files"""
            for seatmap_id in seatmap_ids:
                xml_file = test_data_dir / f"seatmap_{agency}_{org}_{event_id}_{seatmap_id}.xml"
                if xml_file.exists():
                    with open(xml_file, 'r') as f:
                        yield str(seatmap_id), f.read()
                else:
                    yield str(seatmap_id), None
        
        with patch.object(TicketsComClient, 'get_seat_maps_xml', mock_get_seat_maps_xml):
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
                'active': s.active,
                'subdomain': s.subdomain,
                'last_check': s.last_check.isoformat() if s.last_check else None
            }
            for s in schedules
        ]
        
        # Capture venues
        venues = session.query(Venue).all()
        state['venues'] = [
            {
                'id': v.id,
                'tickets_venue_id': v.tickets_venue_id,
                'skybox_venue_id': v.skybox_venue_id,
                'code': v.code,
                'name': v.name,
                'desc': v.desc,
                'address1': v.address1,
                'city': v.city,
                'country_code': v.country_code
            }
            for v in venues
        ]
        
        # Capture events
        events = session.query(Event).all()
        state['events'] = [
            {
                'id': e.id,
                'tickets_event_id': e.tickets_event_id,
                'name': e.name,
                'status': e.status,
                'venue_id': e.venue_id,
                'tickets_pid': e.tickets_pid,
                'schedule_id': e.schedule_id,
                'skybox_event_id': e.skybox_event_id,
                'event_date': e.event_date.isoformat() if e.event_date else None         
            }
            for e in events
        ]
        
        # Capture seat maps
        seat_maps = session.query(Seatmap).all()
        state['seatmaps'] = [
            {
                'id': sm.id,
                'seatmap_id': sm.seatmap_id,
                'event_id': sm.event_id,
                'code': sm.code,
                'desc': sm.desc,
                'is_primary': sm.is_primary,
                'available_selected_mask': sm.available_selected_mask
            }   
            for sm in seat_maps
        ]
        
        # Capture sections
        sections = session.query(Section).all()
        state['sections'] = [
            {
                'id': s.id,
                'tickets_section_id': s.tickets_section_id,
                'event_id': s.event_id,
                'seatmap_id': s.seatmap_id,
                'code': s.code,
                'desc': s.desc,
                'capacity': s.capacity,
                'available': s.available,
                'max_contiguous': s.max_contiguous,
                'status': s.status,
                'type': s.type
            }
            for s in sections
        ]
        
        # Capture rows
        rows = session.query(Row).all()
        state['rows'] = [
            {
                'section_id': r.section_id,
                'y_cell_coord': r.y_cell_coord
            }
            for r in rows
        ]
        
        # Capture seats
        seats = session.query(Seat).all()
        state['seats'] = [
            {
                'seat_id': s.seat_id,
                'seat_pack_id': s.seat_pack_id,
                'seat_number': s.seat_number,
                'row_label': s.row_label,
                'seat_index': s.seat_index,
                'x_coord': s.x_coord,
                'y_coord': s.y_coord,
                'is_available': s.is_available,
                'is_reserved': s.is_reserved,
                'available_reason': s.available_reason
            }
            for s in seats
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
                'min_tickets': bt.min_tickets,
                'buyer_type_group_id': bt.buyer_type_group_id,
                'defaultable': bt.defaultable,
                'user_selectable': bt.user_selectable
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
                'all_in_ref_price': float(ps.all_in_ref_price) if ps.all_in_ref_price else None,
                'currency': ps.currency,
                'color': ps.color,
                'min_tickets': ps.min_tickets
            }
            for ps in price_scales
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
        
        # Capture seat packs
        seat_packs = session.query(SeatPack).all()
        state['seat_packs'] = [
            {
                'id': sp.id,
                'event_id': sp.event_id,
                'section_id': sp.section_id,
                'skybox_PO': sp.skybox_PO,
                'skybox_line': sp.skybox_line,
                'list_price': float(sp.list_price) if sp.list_price else None,
                'status': sp.status,
                'broadcast': sp.broadcast,
                'inventory_id': sp.inventory_id,
                'time_added': sp.time_added.isoformat() if sp.time_added else None,
                'time_updated': sp.time_updated.isoformat() if sp.time_updated else None
            }
            for sp in seat_packs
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
                'display_indicator': ed.display_indicator,
                'display_message': ed.display_message,
                'display_order': ed.display_order,
                'extended_group_id': ed.extended_group_id,
                'available_as_filter': ed.available_as_filter
            }
            for ed in extended_defs
        ]
        
        # Capture extended definition mappings
        extended_def_mappings = session.query(ExtendedDefMapping).all()
        state['extended_def_mappings'] = [
            {
                'extended_def_id': edm.extended_def_id,
                'seatmap_id': edm.seatmap_id,
                'mask': edm.mask
            }
            for edm in extended_def_mappings
        ]
        
        return state
    
    def _apply_sorting_to_state(self, state):
        """Apply the same sorting logic that will be used in comparison to ensure consistency"""
        sorted_state = {}
        
        for table_name, records in state.items():
            if not isinstance(records, list):
                sorted_state[table_name] = records
                continue
                
            def sort_key(record):
                def safe_str(value):
                    return str(value) if value is not None else ''
                
                def safe_int(value):
                    try:
                        return int(value) if value is not None else 0
                    except (ValueError, TypeError):
                        return 0
                
                # Table-specific sorting logic
                if table_name == 'events':
                    return (
                        safe_int(record.get('tickets_event_id', 0)),
                        safe_int(record.get('skybox_event_id', 0))
                    )
                
                elif table_name == 'venues':
                    return (
                        safe_int(record.get('tickets_venue_id', 0)),
                        safe_int(record.get('skybox_venue_id', 0))
                    )
                
                elif table_name == 'sections':
                    return (
                        safe_int(record.get('tickets_section_id', 0)),
                        safe_int(record.get('event_id', 0))
                    )
                
                elif table_name == 'rows':
                    return (
                        safe_int(record.get('section_id', 0)),
                        safe_int(record.get('y_cell_coord', 0))
                    )
                
                elif table_name == 'seats':
                    return (
                        safe_int(record.get('seat_id', 0)),
                        safe_int(record.get('seat_number', 0)),
                        safe_int(record.get('seat_index', 0))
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
                
                elif table_name == 'prices':
                    return (
                        safe_int(record.get('buyer_type_id', 0)),
                        safe_int(record.get('price_scale_id', 0))
                    )
                
                elif table_name == 'seatmaps':
                    return (
                        safe_int(record.get('event_id', 0)),
                        safe_int(record.get('seatmap_id', 0))
                    )
                
                elif table_name == 'schedules':
                    return (
                        safe_int(record.get('org_id', 0)),
                        safe_str(record.get('agency', ''))
                    )
                
                elif table_name == 'seat_packs':
                    return (
                        safe_int(record.get('event_id', 0)),
                        safe_int(record.get('section_id', 0)),
                        safe_int(record.get('skybox_PO', 0))
                    )
                
                elif table_name == 'extended_defs':
                    return (
                        safe_int(record.get('event_id', 0)),
                        safe_int(record.get('tickets_extended_def_id', 0))
                    )
                
                elif table_name == 'extended_def_mappings':
                    return (
                        safe_int(record.get('extended_def_id', 0)),
                        safe_int(record.get('seatmap_id', 0))
                    )
                
                else:
                    # Generic fallback
                    primary_key = record.get('id', record.get('tickets_event_id', 0))
                    return (safe_int(primary_key),)
            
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
            
            # Apply sorting to both for comparison
            expected_sorted = self._apply_sorting_to_state({table_name: expected_records})[table_name]
            actual_sorted = self._apply_sorting_to_state({table_name: actual_records})[table_name]
            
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
    def test_update_scheduled_seatmaps_baseline_comparison(self, mock_ticketscom_responses, test_data_dir):
        """
        Test that update_scheduled_seatmaps produces the expected database state
        when run with mocked XML responses.
        """
        from evizent.env import configure_logging
        from datetime import datetime
        import logging
        
        # Configure logging to capture test output
        configure_logging("test_update_scheduled_seatmaps_regression")
        
        # Log the test start and where logs are being saved
        date_str = datetime.now().strftime("%Y-%m-%d")
        time_str = datetime.now().strftime("%H-%M-%S")
        log_path = f"logs/test_update_scheduled_seatmaps_regression/{date_str}_{time_str}.log"
        logging.info(f"Starting seatmaps regression test - logs saved to: {log_path}")
        logging.info(f"Test data directory: {test_data_dir}")
        
        # Load baseline database state (starting point)
        baseline_state_file = test_data_dir / "baseline_database_state.json"
        if baseline_state_file.exists():
            logging.info(f"Loading baseline database state from: {baseline_state_file}")
            with open(baseline_state_file, 'r') as f:
                baseline_state = json.load(f)
            
            # Restore baseline state
            with db_session() as session:
                self._restore_database_state(session, baseline_state)
                logging.info("✅ Baseline database state restored")
        else:
            logging.warning(f"Baseline state file not found: {baseline_state_file}")
            logging.info("Test will run with current database state")
        
        # Load expected database state (ending point)
        expected_state_file = test_data_dir / "expected_database_state.json"
        if not expected_state_file.exists():
            pytest.skip(f"Expected state file not found: {expected_state_file}")
        
        with open(expected_state_file, 'r') as f:
            expected_state = json.load(f)
        
        # Run the workflow
        logging.info("Running update_scheduled_seatmaps workflow...")
        result = update_scheduled_seatmaps()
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
                # For seats, show first few for verification
                if table_name == 'seats' and records:
                    logging.info(f"    First 3 seats (sorted):")
                    for i, seat in enumerate(records[:3]):
                        logging.info(f"      {i+1}. section_id={seat.get('section_id')}, row_label={seat.get('row_label')}, seat_number={seat.get('seat_number')}")
                    if len(records) > 3:
                        last_seat = records[-1]
                        logging.info(f"    Last seat: section_id={last_seat.get('section_id')}, row_label={last_seat.get('row_label')}, seat_number={last_seat.get('seat_number')}")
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
    
    def _restore_database_state(self, session, state):
        """Restore database to captured state"""
        from datetime import datetime
        import pytz
        
        def parse_datetime(date_str):
            """Convert ISO format string back to datetime object"""
            if date_str is None:
                return None
            if isinstance(date_str, str):
                try:
                    # Parse ISO format datetime string
                    if date_str.endswith('+00:00'):
                        # Remove the +00:00 and add UTC timezone
                        dt = datetime.fromisoformat(date_str.replace('+00:00', ''))
                        return pytz.UTC.localize(dt)
                    else:
                        # Parse as naive datetime and assume UTC
                        dt = datetime.fromisoformat(date_str)
                        if dt.tzinfo is None:
                            return pytz.UTC.localize(dt)
                        return dt
                except ValueError:
                    print(f"  ⚠️  Warning: Could not parse datetime: {date_str}")
                    return None
            return date_str  # Already a datetime object
        
        # Clear existing data in dependency order (tables that reference others come after)
        table_order = [
            'extended_def_mappings',  # References extended_defs and seatmaps
            'prices',                 # References buyer_types and price_scales
            'seats',                  # References rows, sections, seat_packs, price_scales
            'seat_packs',            # References events and sections
            'rows',                  # References sections
            'extended_defs',         # References events
            'buyer_types',           # References events
            'price_scales',          # References events
            'sections',              # References events and seatmaps
            'seatmaps',              # References events
            'events',                # References venues and schedules
            'venues',                # Independent
            'schedules'              # Independent
        ]
        
        # Check which tables actually exist in the database
        inspector = inspect(session.bind)
        existing_tables = set(inspector.get_table_names())
        
        print("🗑️  Clearing existing data...")
        # Only delete from tables that exist and are in our state
        for table_name in table_order:
            if table_name in state and table_name in existing_tables:
                try:
                    session.execute(text(f"DELETE FROM {table_name}"))
                    print(f"  ✅ Cleared {table_name}")
                except Exception as e:
                    print(f"  ⚠️  Warning: Could not clear {table_name}: {e}")
            elif table_name in state:
                print(f"  ⏭️  Skipping {table_name} (table doesn't exist in database)")
        
        session.commit()
        
        print("\n📥 Restoring data...")
        # Restore data (reverse order)
        for table_name in reversed(table_order):
            if table_name in state and state[table_name] and table_name in existing_tables:
                records = state[table_name]
                records_added = 0
                try:
                    for record in records:
                        # Create a copy of the record to modify
                        record_copy = record.copy()
                        
                        # Convert datetime strings back to datetime objects for specific tables
                        if table_name == 'schedules':
                            if 'last_check' in record_copy:
                                record_copy['last_check'] = parse_datetime(record_copy['last_check'])
                            obj = Schedule(**record_copy)
                        elif table_name == 'events':
                            # Convert all datetime fields
                            datetime_fields = ['event_date', 'doors_time', 'onsale_date', 'offsale_date']
                            for field in datetime_fields:
                                if field in record_copy:
                                    record_copy[field] = parse_datetime(record_copy[field])
                            obj = Event(**record_copy)
                        elif table_name == 'seat_packs':
                            # Convert datetime fields
                            datetime_fields = ['time_added', 'time_updated']
                            for field in datetime_fields:
                                if field in record_copy:
                                    record_copy[field] = parse_datetime(record_copy[field])
                            obj = SeatPack(**record_copy)
                        elif table_name == 'venues':
                            if 'timestamp' in record_copy:
                                record_copy['timestamp'] = parse_datetime(record_copy['timestamp'])
                            obj = Venue(**record_copy)
                        elif table_name == 'seatmaps':
                            obj = Seatmap(**record_copy)
                        elif table_name == 'sections':
                            obj = Section(**record_copy)
                        elif table_name == 'price_scales':
                            obj = PriceScale(**record_copy)
                        elif table_name == 'buyer_types':
                            obj = BuyerType(**record_copy)
                        elif table_name == 'extended_defs':
                            obj = ExtendedDef(**record_copy)
                        elif table_name == 'rows':
                            obj = Row(**record_copy)
                        elif table_name == 'seats':
                            obj = Seat(**record_copy)
                        elif table_name == 'prices':
                            obj = Price(**record_copy)
                        elif table_name == 'extended_def_mappings':
                            obj = ExtendedDefMapping(**record_copy)
                        else:
                            continue
                        
                        session.add(obj)
                        records_added += 1
                    
                    session.commit()
                    print(f"  ✅ Restored {records_added} records to {table_name}")
                    
                except Exception as e:
                    session.rollback()
                    print(f"  ❌ Error restoring {table_name}: {e}")
            elif table_name in state and table_name not in existing_tables:
                print(f"  ⏭️  Skipping {table_name} (table doesn't exist in database)")
            elif table_name in state and not state[table_name]:
                print(f"  ⏭️  Skipping {table_name} (no data to restore)")
        
        print("\n✅ Database restoration completed")


class SeatmapsCaptureTool:
    """Utility class to help capture baseline data from a 'known good' run"""
    
    @staticmethod
    def capture_baseline_database_state(output_file: Path):
        """
        Capture the current database state as a baseline for testing.
        Run this after setting up your database with events that have event maps but need seatmaps processed.
        """
        output_file = Path(output_file)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        with db_session() as session:
            test_instance = TestUpdateScheduledSeatmapsRegression()
            baseline_state = test_instance.capture_database_state(session)
        
        # Sort the baseline state for consistency
        sorted_baseline_state = test_instance._apply_sorting_to_state(baseline_state)
        
        with open(output_file, 'w') as f:
            json.dump(sorted_baseline_state, f, indent=2)
        
        print(f"Baseline database state captured to: {output_file}")
        return output_file
    
    @staticmethod
    def capture_seatmaps_and_database_state(event_ids: list[str], output_dir: Path):
        """
        Run update_scheduled_seatmaps and capture both the XML responses and final database state.
        Use this with a known good version to create your test fixtures.
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Patch TicketsComClient to capture XML responses
        original_get_seat_maps = TicketsComClient.get_seat_maps_xml
        
        def capture_seat_maps_xml(self, agency, org, event_id, seatmap_ids, subdomain):
            for seatmap_id, xml_content in original_get_seat_maps(self, agency, org, event_id, seatmap_ids, subdomain):
                if xml_content:
                    xml_file = output_dir / f"seatmap_{agency}_{org}_{event_id}_{seatmap_id}.xml"
                    with open(xml_file, 'w') as f:
                        f.write(xml_content)
                yield seatmap_id, xml_content
        
        with patch.object(TicketsComClient, 'get_seat_maps_xml', capture_seat_maps_xml):
            # Run the workflow
            update_scheduled_seatmaps(event_ids=event_ids)
        
        # Capture final database state
        with db_session() as session:
            test_instance = TestUpdateScheduledSeatmapsRegression()
            final_state = test_instance.capture_database_state(session)
        
        # Apply sorting to the final state
        sorted_final_state = test_instance._apply_sorting_to_state(final_state)
        
        # Save database state
        state_file = output_dir / "expected_database_state.json"
        with open(state_file, 'w') as f:
            json.dump(sorted_final_state, f, indent=2)
        
        print(f"Captured seat map XML files and database state in {output_dir}")
        return output_dir
    
    @staticmethod
    def restore_baseline_database_state(baseline_file: Path):
        """
        Restore the database to a previously captured baseline state.
        Use this to reset your database to a known starting point for testing.
        """
        baseline_file = Path(baseline_file)
        if not baseline_file.exists():
            raise FileNotFoundError(f"Baseline state file not found: {baseline_file}")
        
        print(f"Loading baseline database state from: {baseline_file}")
        with open(baseline_file, 'r') as f:
            baseline_state = json.load(f)
        
        # Restore the baseline state
        with db_session() as session:
            test_instance = TestUpdateScheduledSeatmapsRegression()
            test_instance._restore_database_state(session, baseline_state)
            print("✅ Baseline database state restored")
        
        # Print summary of what was restored
        print("\n📊 Restored database state summary:")
        for table_name, records in baseline_state.items():
            if isinstance(records, list):
                print(f"  {table_name}: {len(records)} records")
                
                # Show some sample data for key tables
                if table_name == 'events' and records:
                    print(f"    Sample event: ID={records[0].get('id')}, tickets_event_id={records[0].get('tickets_event_id')}")
                elif table_name == 'sections' and records:
                    print(f"    Sample section: ID={records[0].get('id')}, tickets_section_id={records[0].get('tickets_section_id')}")
                elif table_name == 'seats' and records:
                    print(f"    Total seats restored: {len(records)}")
            else:
                print(f"  {table_name}: {type(records).__name__}")
        
        print(f"\n✅ Database successfully restored from: {baseline_file}")
        return baseline_file


# CLI tool to capture baseline data
if __name__ == "__main__":
    import argparse
    from datetime import datetime
    from evizent.env import configure_logging
    
    parser = argparse.ArgumentParser(description="Capture baseline data for seatmaps regression tests")
    parser.add_argument("--event-ids", nargs="+", help="Event IDs to process (if not provided, will process all active scheduled events)")
    parser.add_argument("--output-dir", help="Directory to save captured workflow data")
    parser.add_argument("--capture-baseline", help="File path to save current database state as baseline")
    parser.add_argument("--restore-baseline", help="File path to restore database to a previously captured baseline state")
    
    args = parser.parse_args()
    
    # Configure logging for the test script
    configure_logging("test_update_scheduled_seatmaps_regression")
    
    if args.capture_baseline:
        baseline_path = Path(args.capture_baseline)
        SeatmapsCaptureTool.capture_baseline_database_state(baseline_path)
    elif args.output_dir:
        # If no event IDs provided, get all active scheduled events
        if args.event_ids is None:
            from evizent.api import events
            
            print("No event IDs specified, will process all active scheduled events")
            
            active_events = events.get_active_scheduled_events()
            event_ids = [str(event["tickets_event_id"]) for event in active_events if event.get("tickets_event_id")]
            
            if not event_ids:
                print("No active scheduled events found")
                exit(1)
            print(f"Found {len(event_ids)} active scheduled events to process")
        else:
            event_ids = args.event_ids
        
        output_path = Path(args.output_dir)
        SeatmapsCaptureTool.capture_seatmaps_and_database_state(event_ids, output_path)
    elif args.restore_baseline:
        baseline_path = Path(args.restore_baseline)
        SeatmapsCaptureTool.restore_baseline_database_state(baseline_path)
    else:
        print("Please specify either --capture-baseline, --output-dir, or --restore-baseline")
        exit(1)
    
    # Show the user where logs are saved
    date_str = datetime.now().strftime("%Y-%m-%d")
    time_str = datetime.now().strftime("%H-%M-%S") 
    log_path = f"logs/test_update_scheduled_seatmaps_regression/{date_str}_{time_str}.log"
    print(f"\n📝 Test logs saved to: {log_path}") 