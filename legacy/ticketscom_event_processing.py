'''This is the dag that reads new events from the database and processes them and posts to Skybox'''

# Standard library imports
import os
import sys
from datetime import datetime, timedelta
import logging
import traceback
from pathlib import Path

# Third-party imports
import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

# Local imports
from evizent.integrations.skybox import SkyboxClient
from evizent.scripts.constants import MIN_MARGIN, EXCHANGE_FEES, MARKUP
from evizent.OBSOLETE_models_orig import Database, Section, SeatPack, Seat, Event, Schedule
from evizent.scripts.populate_event_info import get_section_dataframe, populate_event_info
from evizent.scripts.seat_selection_algorithm import run_seat_pack_algorithm
#from evizent.integrations.uchrome_plugin.hooks.uchrome_hook import UchromeHook
database_uri = f"sqlite:////home/joeborn/projects/evizent-core/.airflow/models.db"

# Create logs directory if it doesn't exist
log_dir = os.path.join(os.path.dirname(__file__), '..', 'logs')
os.makedirs(log_dir, exist_ok=True)

# Set up logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(os.path.join(log_dir, 'ticketscom_event_processing_debug.log'))
    ]
)

logger = logging.getLogger(__name__)

def process_section_data_and_targets():
    try:
        logger.info("Starting process_section_data_and_targets")
        
        # Initialize database connection
        logger.info("Initializing database connection")
        database_uri = f"sqlite:////home/joeborn/projects/evizent-core/.airflow/models.db"
        engine = create_engine(database_uri)

        db = Database(f'sqlite:///{database_uri}')
        
        # Get new events
        logger.info("Getting scheduled events")
        #returns list of events with status='scheduled' with basic info
        new_events_list = get_scheduled_events()
        logger.info(f"Found {len(new_events_list)} new events")
        
        #new_events_list = [{'tickets_event_id': 32901, 'agency': 'FSCV_SNG_MPV', 'org_id': 45429},{'tickets_event_id': 31048, 'agency': 'FSCV_SNG_MPV', 'org_id': 45429}]
        
        # Process each event
        for event in new_events_list:
            try:
                logger.info(f"Processing event: {event}")
                #will go to tickets.com and populate the database with the detailed seat level info.
                populate_event_info(event['tickets_event_id'], event['agency'], event['org_id'])
            except Exception as e:
                logger.error(f"Error processing event {event}: {str(e)}")
                logger.error(traceback.format_exc())
        '''
        # Get new sections
        new_sections = get_new_sections()
        logger.info(f"Found {len(new_sections)} new sections")
        logger.info(f"new_sections: {new_sections}")
        
        #find the new seat_packs and upload them to Skybox
        try:
            for section in new_sections:
                section_id = section['section_id']
                skybox_event_id = section['skybox_event_id']
                #queries the database for the section_id and returns a dataframe with the section data
                df = get_section_dataframe(section_id)
                if df is None:
                    #TODO: save to validation queue with error_type
                    logger.warning(f"No seats found for: {section_id} Moving to next section...")
                    continue
                # Save DataFrame for debugging
                debug_file = "/opt/airflow/outputs/debug_fee_calcs.csv"
                df.to_csv(debug_file, index=False)
                logger.info(f"Saved debug file to {debug_file}")
                # Prepare target and cushion seat pack
                pack_size = 4
                cushion_packs = 2
                seat_packs = run_seat_pack_algorithm(df, pack_size, cushion_packs)
                
                if seat_packs:
                    logger.info(f"{len(seat_packs)} seat pack(s) found for {section_id}")
                    logger.info(f"seat_packs: {seat_packs}")

                else:
                    logger.info(f"No seat packs found for {section_id}")
                    continue
                
                # Prepare skybox purchase order data
                for seat_pack_data in seat_packs:
                    seat_labels = sorted([int(seat['seat_number']) for seat in seat_pack_data['target_seat_pack']])
                    list_price = calculate_list_price(seat_pack_data['total_price'])
                    logger.info(f"list_price: {list_price} for {seat_pack_data['section_code']}")
                    purchase_order_request_data = {
                        'vendorId': 1994249, # default vendor
                        'lines': [{
                            'accountId': 7120,
                            'quantity': pack_size,
                            'amount': 0, #I believe this is another cost no we don't use (list_price)*pack_size,
                            'lineItemType': 'INVENTORY',
                            'inventory': {
                                'eventId': int(skybox_event_id),
                                'quantity': pack_size,
                                'section': str(seat_pack_data['section_code']),
                                'row': str(seat_pack_data['target_seat_pack'][0]['row']),
                                'lowSeat': seat_labels[0],
                                'highSeat': seat_labels[-1],
                                'cost': 0, # cost is populated upon sale, not here.
                                'listPrice': list_price, #per unit list price   
                                'stockType': 'MOBILE_TRANSFER',
                                'splitType': 'DEFAULT',
                                "publicNotes": "Mobile XFER",
                                "inHandDaysBeforeEvent": 1,
                                'seatType': 'CONSECUTIVE',
                                'broadcast': False,
                                'zoneSeating': False,
                                'hideSeatNumbers': True,
                                'filesUploaded': False,
                                'barCodesEntered': False,
                                'instantTransfer': False
                            },
                            'cancelled': False,
                            'delete': False,
                            'cancel': False
                        }],
                        'purchaseTerm': 'NET30',
                        'paymentMethod': 'CREDITCARD',
                        'deliveryMethod': 'MOBILE_DELIVERY'
                    }
                    # Replace OpenAPI client with direct API call
                    skybox_client = SkyboxClient()
                    try:
                        purchase_order_response = skybox_client.insert_purchase_order(purchase_order_request_data)
                        logger.info("Purchase order created successfully:")
                        purchase_order_id = purchase_order_response.get('id')
                        line_id = purchase_order_response['lines'][0]['id']
                        inventory_id = purchase_order_response['lines'][0]['inventory']['tickets'][0]['inventoryId']
                        logger.info(f"purchase_order_response_data: {purchase_order_response}")
                        purchases_api_response = True  # To maintain existing logic flow
                    except Exception as e:
                        purchases_api_response = None
                        logger.error(f"Exception when inserting purchase order: {e}\n")
                        purchase_order_response = None
                        purchase_order_id = None
                    
                    if purchases_api_response:
                        # Get the database event ID using the skybox_event_id
                        event = db.session.query(Event).filter(Event.skybox_event_id == skybox_event_id).first()
                        if not event:
                            logger.error(f"No event found for skybox_event_id: {skybox_event_id}")
                            continue
                            
                        # Store the target seat pack data before creating the model
                        target_seats = seat_pack_data['target_seat_pack']
                            
                        # Create the SeatPack model instance
                        seat_pack = SeatPack(
                            event_id=event.id,
                            section_id=section_id,
                            list_price=calculate_list_price(seat_pack_data['total_price']),
                            inventory_id=inventory_id,
                            skybox_PO=purchase_order_id,
                            skybox_line=line_id,
                            broadcast=False,
                            time_added=datetime.now(),
                            time_updated=datetime.now()
                        )
                        db.session.add(seat_pack)
                
                        # Update event status to "active"
                        event.status = "active"
                        logger.info(f"Updated event {event.id} status to active")
                
                        # Link seats to the pack
                        for seat_data in target_seats:
                            seat = db.session.query(Seat).get(seat_data['seat_id'])
                            if seat:
                                seat_pack.seats.append(seat)
                            else:
                                logger.error(f"No seat found for seat_id: {seat_data['seat_id']}")
                
                        db.session.commit()

        except Exception as e:
                logger.info(f"Error {e} occured.", exc_info=True)
                #probably a better place for this, but trying to isolate persistent connection errors
                #driver.stop()
                pass
        '''
    except Exception as e:
        logger.error(f"Error in process_section_data_and_targets: {str(e)}")
        logger.error(traceback.format_exc())
        raise



def calculate_list_price(total_price):
    return max((total_price + MIN_MARGIN)*(1+EXCHANGE_FEES), (total_price*MARKUP)*(1+EXCHANGE_FEES))

def get_new_sections():
    """
    Returns a list of sections for events with status='scheduled'
    Each section is a dict with section_id and skybox_event_id
    """
    db = Database(database_uri)
    try:
        # Query sections joined with events
        #TODO: add filter for skybox_event_id != None #.filter(Event.skybox_event_id != None)\
        sections = db.session.query(Section, Event)\
            .join(Event)\
            .filter(Event.status == 'scheduled')\
            .all()
        
        # Format results as list of dicts
        section_list = [
            {
                'section_id': section.id,
                'skybox_event_id': event.skybox_event_id
            }
            for section, event in sections
        ]
        
        logger.info(f"Found {len(section_list)} new sections to process")
        logger.info(f"section_list: {section_list}")
        return section_list

    except Exception as e:
        logger.error(f"Error getting new sections: {str(e)}")
        return []
    finally:
        db.session.close()

def get_scheduled_events():
    """
    Returns a list of events with status='scheduled'
    Each event is a dict with event_id, agency, and org_id
    """
    try:
        # Add debug logging
        db = Database(database_uri)
        
        # Debug query
        logger.info("Executing scheduled events query...")
        current_time = datetime.utcnow()
        future_cutoff = current_time + timedelta(hours=24)
        
        events = db.session.query(Event, Schedule)\
            .join(Schedule)\
            .filter(
                Event.status == 'scheduled',
                #Event.skybox_event_id != None, #if we don't have a skybox event id, we can't upload to skybox
                Event.event_date >= future_cutoff #only process events that aren't in the next day
            )\
            .all()
        
        event_list = [
            {
                'event_id': event.id,
                'tickets_event_id': event.tickets_event_id,
                'agency': schedule.agency,
                'org_id': schedule.org_id
            }
            for event, schedule in events
        ]
        
        logger.info(f"Found {len(event_list)} scheduled events")
        logger.info(f"event_list: {event_list}")
        return event_list

    except Exception as e:
        logger.error(f"Error getting scheduled events: {str(e)}")
        logger.error(f"Exception type: {type(e)}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        return []
    finally:
        if db:
            db.close()

if __name__ == "__main__":   
    # Use absolute path for database
    database_uri = f"sqlite:////home/joeborn/projects/evizent-core/.airflow/models.db"
    engine = create_engine(database_uri)
    process_section_data_and_targets()