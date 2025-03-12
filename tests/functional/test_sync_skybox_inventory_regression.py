"""
Functional/Regression Tests for sync_skybox_inventory workflow

This test captures the 'golden master' approach for the Skybox inventory sync:
1. Mock Skybox and TicketsCom integrations to return saved data
2. Run the workflow on mocked data  
3. Compare database state to expected baseline
"""

import json
import logging
from unittest.mock import patch, MagicMock
from pathlib import Path
import pytest
from sqlalchemy import text, MetaData, Table
from sqlalchemy.orm import sessionmaker

from evizent.scripts.sync_skybox_inventory import sync_skybox_inventory
from evizent.api.data import db_session, Engine
from evizent.models import Event, Venue, Section, SeatPack, Seat, Schedule
from evizent.integrations.skybox import SkyboxClient
from evizent.integrations.ticketscom import TicketsComClient

# Set up module logger
logger = logging.getLogger(__name__)


class DatabaseStateManager:
    """Handles capturing and restoring complete database state for regression testing"""
    
    # Define tables in dependency order (tables that reference others come after)
    TABLE_ORDER = [
        'schedules',
        'venues', 
        'events',
        'sections',
        'seatmaps',
        'layouts',
        'rows',
        'extended_defs',
        'buyer_types',
        'price_scales',
        'prices',
        'extended_def_mappings',
        'section_inventory',
        'seats',
        'seat_packs',
        'event_fees'
    ]
    
    @classmethod
    def capture_complete_database_state(cls, session):
        """Capture complete database state including all relevant tables"""
        logger.info("Starting complete database state capture")
        state = {}
        
        # Reflect database schema to get all tables
        metadata = MetaData()
        metadata.reflect(bind=session.bind)
        logger.debug(f"Found {len(metadata.tables)} tables in database schema")
        
        for table_name in cls.TABLE_ORDER:
            if table_name in metadata.tables:
                logger.debug(f"Capturing table: {table_name}")
                table = metadata.tables[table_name]
                
                # Execute query to get all rows
                result = session.execute(table.select())
                rows = result.fetchall()
                logger.debug(f"Found {len(rows)} rows in table {table_name}")
                
                # Convert rows to dictionaries
                state[table_name] = []
                for row in rows:
                    row_dict = {}
                    for column in table.columns:
                        value = getattr(row, column.name)
                        # Handle non-serializable types
                        if hasattr(value, 'isoformat'):  # datetime objects
                            value = value.isoformat()
                        elif isinstance(value, bytes):
                            value = value.decode('utf-8', errors='ignore')
                        elif value is not None and not isinstance(value, (str, int, float, bool)):
                            value = str(value)
                        row_dict[column.name] = value
                    state[table_name].append(row_dict)
            else:
                logger.debug(f"Table {table_name} not found in database schema")
        
        total_records = sum(len(records) for records in state.values())
        logger.info(f"Captured complete database state: {len(state)} tables, {total_records} total records")
        return state
    
    @classmethod
    def restore_database_state(cls, session, state):
        """Restore database to captured state"""
        logger.info("Starting database state restoration")
        
        # Clear existing data in reverse dependency order
        total_cleared = 0
        for table_name in reversed(cls.TABLE_ORDER):
            if table_name in state:
                try:
                    result = session.execute(text(f"SELECT COUNT(*) FROM {table_name}"))
                    count_before = result.scalar()
                    session.execute(text(f"DELETE FROM {table_name}"))
                    total_cleared += count_before
                    logger.debug(f"Cleared {count_before} records from table {table_name}")
                except Exception as e:
                    logger.warning(f"Could not clear table {table_name}: {e}")
        
        session.commit()
        logger.info(f"Cleared {total_cleared} total records from database")
        
        # Restore data in dependency order
        metadata = MetaData()
        metadata.reflect(bind=session.bind)
        
        total_restored = 0
        for table_name in cls.TABLE_ORDER:
            if table_name in state and table_name in metadata.tables:
                table = metadata.tables[table_name]
                records = state[table_name]
                
                if records:
                    logger.debug(f"Restoring {len(records)} records to table {table_name}")
                    # Convert datetime strings to datetime objects
                    processed_records = cls._convert_datetime_fields(records, table_name)
                    # Insert records
                    session.execute(table.insert(), processed_records)
                    total_restored += len(records)
                else:
                    logger.debug(f"No records to restore for table {table_name}")
        
        session.commit()
        logger.info(f"Restored {total_restored} total records to database")
    
    @classmethod
    def _convert_datetime_fields(cls, records, table_name):
        """Convert datetime string fields to datetime objects for database insertion"""
        from datetime import datetime
        
        # Define datetime fields for each table
        datetime_fields = {
            'events': ['event_date', 'doors_time', 'onsale_date', 'offsale_date'],
            'seat_packs': ['time_added', 'time_updated'],
            'schedules': ['last_check'],
            'venues': ['timestamp']
        }
        
        if table_name not in datetime_fields:
            return records
        
        fields_to_convert = datetime_fields[table_name]
        processed_records = []
        converted_count = 0
        
        for record in records:
            processed_record = record.copy()
            for field in fields_to_convert:
                if field in processed_record and processed_record[field] is not None:
                    if isinstance(processed_record[field], str):
                        try:
                            # Parse ISO datetime string to datetime object
                            processed_record[field] = datetime.fromisoformat(processed_record[field].replace('Z', '+00:00'))
                            converted_count += 1
                        except ValueError as e:
                            # If parsing fails, set to None
                            logger.warning(f"Failed to parse datetime field {field} in table {table_name}: {e}")
                            processed_record[field] = None
            processed_records.append(processed_record)
        
        if converted_count > 0:
            logger.debug(f"Converted {converted_count} datetime fields in table {table_name}")
        
        return processed_records
    
    @classmethod
    def save_database_state(cls, session, filepath):
        """Save current database state to a JSON file"""
        logger.info(f"Saving database state to {filepath}")
        state = cls.capture_complete_database_state(session)
        
        filepath = Path(filepath)
        filepath.parent.mkdir(parents=True, exist_ok=True)
        
        with open(filepath, 'w') as f:
            json.dump(state, f, indent=2)
        
        logger.info(f"Database state saved to {filepath}")
        return filepath
    
    @classmethod  
    def load_database_state(cls, session, filepath):
        """Load and restore database state from a JSON file"""
        filepath = Path(filepath)
        logger.info(f"Loading database state from {filepath}")
        
        if not filepath.exists():
            logger.error(f"Database state file not found: {filepath}")
            raise FileNotFoundError(f"Database state file not found: {filepath}")
        
        with open(filepath, 'r') as f:
            state = json.load(f)
        
        total_records = sum(len(records) for records in state.values())
        logger.info(f"Loaded state file with {len(state)} tables, {total_records} total records")
        
        cls.restore_database_state(session, state)
        logger.info(f"Database state restored from {filepath}")


class TestSyncSkyboxInventoryRegression:
    
    @pytest.fixture
    def test_data_dir(self):
        """Directory containing test data files and expected database states"""
        data_dir = Path(__file__).parent / "test_data" / "sync_skybox_inventory"
        logger.debug(f"Test data directory: {data_dir}")
        return data_dir
    
    @pytest.fixture  
    def mock_skybox_responses(self, test_data_dir):
        """Mock SkyboxClient to return saved inventory data"""
        def mock_get_skybox_inventory():
            """Return saved Skybox inventory data"""
            inventory_file = test_data_dir / "skybox_inventory.json"
            logger.debug(f"Looking for Skybox inventory file: {inventory_file}")
            
            if inventory_file.exists():
                with open(inventory_file, 'r') as f:
                    inventory_data = json.load(f)
                logger.info(f"Loaded {len(inventory_data)} Skybox inventory records from {inventory_file}")
                return inventory_data
            else:
                logger.warning(f"Skybox inventory file not found: {inventory_file}")
                return []
        
        with patch.object(SkyboxClient, 'get_skybox_inventory', side_effect=mock_get_skybox_inventory):
            logger.info("Skybox inventory mocking enabled")
            yield
            logger.info("Skybox inventory mocking disabled")
    
    @pytest.fixture  
    def mock_ticketscom_responses(self, test_data_dir):
        """Mock TicketsComClient to return saved XML files"""
        def mock_get_event_maps_xml(agency, org, event_ids, subdomain):
            """Return generator of (event_id, xml_content) tuples from saved files"""
            logger.info(f"Mock get_event_maps_xml called for {len(event_ids)} events: {event_ids}")
            
            for event_id in event_ids:
                xml_file = test_data_dir / f"eventmap_{agency}_{org}_{event_id}.xml"
                if xml_file.exists():
                    with open(xml_file, 'r') as f:
                        xml_content = f.read()
                    logger.debug(f"Loaded event map XML for event {event_id}: {len(xml_content)} chars")
                    yield str(event_id), xml_content
                else:
                    logger.warning(f"Event map XML file not found: {xml_file}")
                    yield str(event_id), None
        
        def mock_get_seat_maps_xml(agency, org, event_id, seatmap_ids, subdomain):
            """Return generator of (seatmap_id, xml_content) tuples from saved files"""
            logger.info(f"Mock get_seat_maps_xml called for event_id {event_id} with {len(seatmap_ids)} seatmaps: {seatmap_ids}")
            
            for seatmap_id in seatmap_ids:
                xml_file = test_data_dir / f"seatmap_{agency}_{org}_{event_id}_{seatmap_id}.xml"
                if xml_file.exists():
                    with open(xml_file, 'r') as f:
                        xml_content = f.read()
                    logger.debug(f"Loaded seatmap XML for event {event_id}, seatmap {seatmap_id}: {len(xml_content)} chars")
                    yield str(seatmap_id), xml_content
                else:
                    logger.warning(f"Seatmap XML file not found: {xml_file}")
                    yield str(seatmap_id), None
        
        with patch.object(TicketsComClient, 'get_event_maps_xml', side_effect=mock_get_event_maps_xml), \
             patch.object(TicketsComClient, 'get_seat_maps_xml', side_effect=mock_get_seat_maps_xml):
            logger.info("TicketsCom XML mocking enabled")
            yield
            logger.info("TicketsCom XML mocking disabled")
    
    def capture_database_state(self, session):
        """Capture current database state for comparison"""
        logger.info("Capturing database state for comparison")
        state = {}
        
        # Capture events
        events = session.query(Event).all()
        state['events'] = [
            {
                'tickets_event_id': e.tickets_event_id,
                'name': e.name,
                'status': e.status,
                'skybox_event_id': e.skybox_event_id,
                'venue_id': e.venue_id
            }
            for e in events
        ]
        logger.debug(f"Captured {len(state['events'])} events")
        
        # Capture venues
        venues = session.query(Venue).all()
        state['venues'] = [
            {
                'tickets_venue_id': v.tickets_venue_id,
                'skybox_venue_id': v.skybox_venue_id,
                'code': v.code,
                'name': v.name
            }
            for v in venues
        ]
        logger.debug(f"Captured {len(state['venues'])} venues")
        
        # Capture seat packs
        seat_packs = session.query(SeatPack).all()
        state['seat_packs'] = [
            {
                'inventory_id': sp.inventory_id,
                'event_id': sp.event_id,
                'section_id': sp.section_id,
                'skybox_PO': sp.skybox_PO,
                'skybox_line': sp.skybox_line,
                'list_price': float(sp.list_price) if sp.list_price else None,
                'broadcast': sp.broadcast,
                'status': sp.status,
                'seat_count': len(sp.seats) if sp.seats else 0
            }
            for sp in seat_packs
        ]
        logger.debug(f"Captured {len(state['seat_packs'])} seat packs")
        
        # Capture sections
        sections = session.query(Section).all()
        state['sections'] = [
            {
                'tickets_section_id': s.tickets_section_id,
                'event_id': s.event_id,
                'code': s.code,
                'capacity': s.capacity,
                'available': s.available
            }
            for s in sections
        ]
        logger.debug(f"Captured {len(state['sections'])} sections")
        
        # Capture seat count by section for verification
        seats = session.query(Seat).all()
        seat_counts_by_section = {}
        for seat in seats:
            section_id = str(seat.section_id)  # Convert to string for consistency
            if section_id not in seat_counts_by_section:
                seat_counts_by_section[section_id] = 0
            seat_counts_by_section[section_id] += 1
        
        state['seat_counts_by_section'] = seat_counts_by_section
        logger.debug(f"Captured seat counts for {len(seat_counts_by_section)} sections")
        if seat_counts_by_section:
            sample_keys = list(seat_counts_by_section.keys())[:5]
            logger.debug(f"Sample section IDs captured: {sample_keys} (types: {[type(k) for k in sample_keys]})")
        
        total_records = sum(len(v) if isinstance(v, list) else len(v) if isinstance(v, dict) else 1 for v in state.values())
        logger.info(f"Database state capture complete: {total_records} total items across {len(state)} categories")
        return state
    
    def compare_database_states(self, expected_state, actual_state):
        """Compare two database states and return differences"""
        logger.info("Starting database state comparison")
        differences = []
        
        for table_name in expected_state.keys():
            if table_name not in actual_state:
                differences.append(f"Missing table {table_name} in actual state")
                logger.error(f"Missing table {table_name} in actual state")
                continue
                
            expected_records = expected_state[table_name]
            actual_records = actual_state[table_name]
            
            if isinstance(expected_records, dict) and isinstance(actual_records, dict):
                # Handle dict comparisons (like seat_counts_by_section)
                logger.debug(f"Comparing dictionary table {table_name}")
                logger.debug(f"Expected keys: {list(expected_records.keys())[:10]}...")  # Show first 10 keys
                logger.debug(f"Actual keys: {list(actual_records.keys())[:10]}...")    # Show first 10 keys
                
                # Convert all keys to strings for consistent comparison
                expected_str_keys = {str(k): v for k, v in expected_records.items()}
                actual_str_keys = {str(k): v for k, v in actual_records.items()}
                
                # Check for missing keys in actual
                missing_in_actual = set(expected_str_keys.keys()) - set(actual_str_keys.keys())
                if missing_in_actual:
                    logger.debug(f"Keys missing in actual {table_name}: {missing_in_actual}")
                
                # Check for extra keys in actual
                extra_in_actual = set(actual_str_keys.keys()) - set(expected_str_keys.keys())
                if extra_in_actual:
                    logger.debug(f"Extra keys in actual {table_name}: {extra_in_actual}")
                
                # Compare values for common keys
                for key, expected_value in expected_str_keys.items():
                    actual_value = actual_str_keys.get(key)
                    if expected_value != actual_value:
                        differences.append(
                            f"{table_name}[{key}]: expected {expected_value}, got {actual_value}"
                        )
                        logger.debug(f"Difference in {table_name}[{key}]: expected {expected_value}, got {actual_value}")
                
                # Report missing keys as differences
                for key in missing_in_actual:
                    expected_value = expected_str_keys[key]
                    differences.append(
                        f"{table_name}[{key}]: expected {expected_value}, got None (key missing)"
                    )
                
                # Report extra keys as differences
                for key in extra_in_actual:
                    actual_value = actual_str_keys[key]
                    differences.append(
                        f"{table_name}[{key}]: expected None (key missing), got {actual_value}"
                    )
                
                continue
            
            if len(expected_records) != len(actual_records):
                differences.append(
                    f"Table {table_name}: expected {len(expected_records)} records, "
                    f"got {len(actual_records)}"
                )
                logger.warning(f"Record count mismatch in {table_name}: expected {len(expected_records)}, got {len(actual_records)}")
            
            # Sort records for comparison
            def sort_key(record):
                # Use the first available ID field for sorting
                for key in ['inventory_id', 'tickets_event_id', 'tickets_venue_id', 
                           'tickets_section_id', 'skybox_line', 'event_id']:
                    if key in record and record[key] is not None:
                        return record[key]
                return str(record)
            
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
                        logger.debug(f"Field difference in {table_name}[{i}].{field}: expected {expected_value}, got {actual_value}")
        
        if differences:
            logger.error(f"Found {len(differences)} differences in database state comparison")
        else:
            logger.info("Database state comparison successful - no differences found")
        
        return differences
    
    @pytest.mark.workflow  
    def test_sync_skybox_inventory_baseline_comparison(self, mock_skybox_responses, mock_ticketscom_responses, test_data_dir):
        """
        Test that sync_skybox_inventory produces the expected database state
        when run with mocked Skybox inventory and XML responses.
        """
        from evizent.env import configure_logging
        from datetime import datetime
        import logging
        
        # Configure logging to capture test output
        configure_logging("test_sync_skybox_inventory_regression")
        
        # Log the test start and where logs are being saved
        date_str = datetime.now().strftime("%Y-%m-%d")
        time_str = datetime.now().strftime("%H-%M-%S")
        log_path = f"logs/test_sync_skybox_inventory_regression/{date_str}_{time_str}.log"
        logging.info(f"Starting regression test - logs saved to: {log_path}")
        logging.info(f"Test data directory: {test_data_dir}")
        
        # Load expected database state
        expected_state_file = test_data_dir / "expected_database_state.json"
        logging.info(f"Looking for expected state file: {expected_state_file}")
        
        if not expected_state_file.exists():
            logging.error(f"Expected state file not found: {expected_state_file}")
            pytest.skip(f"Expected state file not found: {expected_state_file}")
        
        with open(expected_state_file, 'r') as f:
            expected_state = json.load(f)
        
        expected_records = sum(len(v) if isinstance(v, list) else len(v) if isinstance(v, dict) else 1 for v in expected_state.values())
        logging.info(f"Loaded expected state: {len(expected_state)} tables, {expected_records} total records")
        
        # Restore baseline database state
        baseline_state_file = test_data_dir / "baseline_database_state.json"
        logging.info(f"Looking for baseline state file: {baseline_state_file}")
        
        if baseline_state_file.exists():
            with db_session() as session:
                DatabaseStateManager.load_database_state(session, baseline_state_file)
            logging.info("Baseline database state restored")
        else:
            # Fallback to manual setup if baseline doesn't exist
            logging.warning("Baseline state file not found, using manual test data setup")
            self._setup_manual_test_data()
        
        # Run the workflow
        logging.info("Running sync_skybox_inventory workflow with mocked data...")
        try:
            result = sync_skybox_inventory()
            logging.info(f"sync_skybox_inventory workflow completed with result: {result}")
        except Exception as e:
            logging.error(f"sync_skybox_inventory workflow failed: {e}")
            raise
        
        # Capture actual database state
        logging.info("Capturing actual database state after workflow execution...")
        with db_session() as session:
            actual_state = self.capture_database_state(session)
            logging.info(f"Captured database state with {len(actual_state)} tables")
        
        # Save actual state for debugging and comparison
        actual_state_file = test_data_dir / "actual_state_latest.json"
        with open(actual_state_file, 'w') as f:
            json.dump(actual_state, f, indent=2)
        logging.info(f"Actual state saved to: {actual_state_file}")
        
        # Log summary of what was captured
        logging.info("📊 Database state summary:")
        for table_name, records in actual_state.items():
            if isinstance(records, list):
                logging.info(f"  {table_name}: {len(records)} records")
                # For seat_packs, show first few for verification
                if table_name == 'seat_packs' and records:
                    logging.info(f"    First 3 seat packs:")
                    for i, sp in enumerate(records[:3]):
                        logging.info(f"      {i+1}. inventory_id={sp.get('inventory_id')}, event_id={sp.get('event_id')}, section_id={sp.get('section_id')}")
                    if len(records) > 3:
                        logging.info(f"    Last seat pack: inventory_id={records[-1].get('inventory_id')}, event_id={records[-1].get('event_id')}")
                # For events, show summary
                elif table_name == 'events' and records:
                    logging.info(f"    Events: {[e.get('tickets_event_id') for e in records[:3]]}")
                # For sections, show summary
                elif table_name == 'sections' and records:
                    logging.info(f"    Sections: {[s.get('tickets_section_id') for s in records[:3]]}")
            elif isinstance(records, dict):
                logging.info(f"  {table_name}: {len(records)} entries")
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
    
    def _setup_manual_test_data(self):
        """Fallback method to manually create test data if baseline file doesn't exist"""
        logger.info("Setting up manual test data")
        
        with db_session() as session:
            # Clear existing data in reverse dependency order
            cleared_tables = 0
            for table_name in reversed(DatabaseStateManager.TABLE_ORDER):
                try:
                    result = session.execute(text(f"SELECT COUNT(*) FROM {table_name}"))
                    count = result.scalar()
                    if count > 0:
                        session.execute(text(f"DELETE FROM {table_name}"))
                        logger.debug(f"Cleared {count} records from table {table_name}")
                        cleared_tables += 1
                except Exception as e:
                    # Some tables might not exist in all database states
                    logger.debug(f"Could not clear table {table_name}: {e}")
            
            session.commit()
            logger.info(f"Cleared {cleared_tables} tables for manual test data setup")
            
            # Create test schedule and events
            logger.debug("Creating test schedule")
            schedule = Schedule(
                agency="test_agency",
                org_id="test_org", 
                subdomain="test_subdomain",
                active=True
            )
            session.add(schedule)
            session.flush()
            
            # Create test events that match your Skybox inventory data
            test_events = [
                {
                    'tickets_event_id': 12345,
                    'skybox_event_id': 67890,
                    'name': 'Test Event 1',
                    'status': 'active'
                }
                # Add more test events as needed based on your inventory data
            ]
            
            logger.debug(f"Creating {len(test_events)} test events")
            for event_data in test_events:
                event = Event(
                    tickets_event_id=event_data['tickets_event_id'],
                    skybox_event_id=event_data['skybox_event_id'],
                    name=event_data['name'],
                    status=event_data['status'],
                    schedule_id=schedule.id
                )
                session.add(event)
            
            session.commit()
            logger.info("Manual test data setup completed")


class SkyboxInventoryCaptureTool:
    """Utility class to help capture baseline data from a 'known good' run"""
    
    @staticmethod
    def capture_skybox_and_database_state(output_dir: Path):
        """
        Run sync_skybox_inventory and capture both the Skybox inventory and final database state.
        Use this with a known good version to create your test fixtures.
        """
        logger.info(f"Starting capture of Skybox inventory and database state to {output_dir}")
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Patch clients to capture responses
        original_get_skybox_inventory = SkyboxClient.get_skybox_inventory
        original_get_event_maps = TicketsComClient.get_event_maps_xml
        original_get_seat_maps = TicketsComClient.get_seat_maps_xml
        
        files_captured = {'inventory': 0, 'eventmaps': 0, 'seatmaps': 0}
        
        def capture_skybox_inventory(self):
            inventory = original_get_skybox_inventory(self)
            # Save inventory data
            inventory_file = output_dir / "skybox_inventory.json"
            with open(inventory_file, 'w') as f:
                json.dump(inventory, f, indent=2)
            files_captured['inventory'] = len(inventory)
            logger.info(f"Captured Skybox inventory: {len(inventory)} records -> {inventory_file}")
            return inventory
        
        def capture_event_maps_xml(self, agency, org, event_ids_param, subdomain):
            logger.info(f"Capturing event maps for {len(event_ids_param)} events")
            for event_id, xml_content in original_get_event_maps(self, agency, org, event_ids_param, subdomain):
                if xml_content:
                    xml_file = output_dir / f"eventmap_{agency}_{org}_{event_id}.xml"
                    with open(xml_file, 'w') as f:
                        f.write(xml_content)
                    files_captured['eventmaps'] += 1
                    logger.debug(f"Captured event map XML for event {event_id}: {len(xml_content)} chars -> {xml_file}")
                yield event_id, xml_content
        
        def capture_seat_maps_xml(self, agency, org, event_id, seatmap_ids, subdomain):
            logger.info(f"Capturing seat maps for event {event_id}: {len(seatmap_ids)} seatmaps")
            for seatmap_id, xml_content in original_get_seat_maps(self, agency, org, event_id, seatmap_ids, subdomain):
                if xml_content:
                    xml_file = output_dir / f"seatmap_{agency}_{org}_{event_id}_{seatmap_id}.xml"
                    with open(xml_file, 'w') as f:
                        f.write(xml_content)
                    files_captured['seatmaps'] += 1
                    logger.debug(f"Captured seatmap XML for event {event_id}, seatmap {seatmap_id}: {len(xml_content)} chars -> {xml_file}")
                yield seatmap_id, xml_content
        
        with patch.object(SkyboxClient, 'get_skybox_inventory', capture_skybox_inventory), \
             patch.object(TicketsComClient, 'get_event_maps_xml', capture_event_maps_xml), \
             patch.object(TicketsComClient, 'get_seat_maps_xml', capture_seat_maps_xml):
            
            # Run the workflow
            logger.info("Running sync_skybox_inventory workflow to capture data")
            try:
                sync_skybox_inventory()
                logger.info("Workflow completed successfully")
            except Exception as e:
                logger.error(f"Workflow failed during capture: {e}")
                raise
        
        # Capture final database state
        logger.info("Capturing final database state")
        with db_session() as session:
            test_instance = TestSyncSkyboxInventoryRegression()
            final_state = test_instance.capture_database_state(session)
        
        # Save database state
        state_file = output_dir / "expected_database_state.json"
        with open(state_file, 'w') as f:
            json.dump(final_state, f, indent=2)
        
        print(f"Captured Skybox inventory, XML files and database state in {output_dir}")
        print(f"📊 Capture summary:")
        print(f"  - Skybox inventory: {files_captured['inventory']} records")
        print(f"  - Event map XMLs: {files_captured['eventmaps']} files")
        print(f"  - Seatmap XMLs: {files_captured['seatmaps']} files")
        print(f"  - Final database state: {state_file}")
        logger.info(f"All files captured successfully to: {output_dir}")
        
        return output_dir
    
    @staticmethod
    def capture_baseline_database_state(output_file: Path):
        """
        Capture the current database state as a baseline for testing.
        Run this after setting up your database in the exact state you want tests to start from.
        """
        logger.info(f"Capturing baseline database state to {output_file}")
        output_file = Path(output_file)
        
        with db_session() as session:
            DatabaseStateManager.save_database_state(session, output_file)
        
        print(f"Baseline database state captured successfully: {output_file}")
        return output_file


# CLI tool to capture baseline data
if __name__ == "__main__":
    import argparse
    from datetime import datetime
    from evizent.env import configure_logging
    
    parser = argparse.ArgumentParser(description="Capture baseline data for Skybox inventory regression tests")
    parser.add_argument("--output-dir", help="Directory to save captured workflow data")
    parser.add_argument("--capture-baseline", help="File path to save current database state as baseline")
    parser.add_argument("--restore-baseline", help="File path to restore database state from baseline")
    
    args = parser.parse_args()
    
    # Configure logging for the test script
    configure_logging("test_sync_skybox_inventory_regression")
    
    if args.output_dir:
        output_path = Path(args.output_dir)
        print(f"Starting capture of workflow data to {output_path}")
        SkyboxInventoryCaptureTool.capture_skybox_and_database_state(output_path)
    elif args.capture_baseline:
        baseline_path = Path(args.capture_baseline)
        print(f"Starting capture of baseline database state to {baseline_path}")
        SkyboxInventoryCaptureTool.capture_baseline_database_state(baseline_path)
    elif args.restore_baseline:
        baseline_path = Path(args.restore_baseline)
        print(f"Starting restoration of database state from {baseline_path}")
        with db_session() as session:
            DatabaseStateManager.load_database_state(session, baseline_path)
    else:
        parser.print_help()
    
    # Show the user where logs are saved
    date_str = datetime.now().strftime("%Y-%m-%d")
    time_str = datetime.now().strftime("%H-%M-%S")
    log_path = f"logs/test_sync_skybox_inventory_regression/{date_str}_{time_str}.log"
    print(f"\n📝 Test logs saved to: {log_path}")
    if args.output_dir:
        print(f"📁 Test data saved to: {args.output_dir}") 