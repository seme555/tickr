import logging
from datetime import datetime
import os

# Local imports
from evizent.integrations.skybox import SkyboxClient
from evizent.scripts.constants import MIN_MARGIN, EXCHANGE_FEES, MARKUP
from evizent.OBSOLETE_models_orig import Database, Section, SeatPack, Seat, Event, Schedule
from evizent.scripts.populate_event_info import get_section_dataframe, populate_event_info
from evizent.scripts.seat_selection_algorithm import run_seat_pack_algorithm
#from evizent.integrations.uchrome_plugin.hooks.uchrome_hook import UchromeHook
database_uri = f"sqlite:////home/joeborn/projects/evizent-core/.airflow/models.db"
# Set up logging directory
current_time = datetime.now()
log_dir = f"logs/{current_time.strftime('%Y%m%d')}"
os.makedirs(log_dir, exist_ok=True)
log_filename = f'{log_dir}/update_seatpacks_{current_time.strftime("%H%M%S")}.log'

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler(log_filename), logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

def update_seatpacks():
    """
    This function 
    1.Updates the seatpacks that already exist in skybox with the new seatpacks as necessary.
    2.Calculates and uploads the seatpacks for the new "scheduled" events to Skybox and 
    This function runs immediately after the seat availability is updated in the database.

    """ 
    # Update existing seatpacks
    db = Database(database_uri)
    try:
        # Query sections that have active seatpacks
        sections_with_active_packs = db.session.query(Section)\
            .join(SeatPack)\
            .filter(SeatPack.status != 'archived')\
            .all()

        logger.info(f"Found {len(sections_with_active_packs)} sections with active seatpacks")

    except Exception as e:
        logger.error(f"Error querying sections with active seatpacks: {str(e)}")
    for section in sections_with_active_packs:
        section_id = section.id
        skybox_event_id = section.skybox_event_id
        #queries the database for the section_id and returns a dataframe with the section data
        df = get_section_dataframe(section_id)
        if df is None:
            logger.warning(f"No seats found for: {section_id} Moving to next section...")
            continue
        # Prepare target and cushion seat pack
        pack_size = 4
        cushion_packs = 2
        new_seat_packs = run_seat_pack_algorithm(df, pack_size, cushion_packs)
 
        # Get existing seat packs from database
        existing_packs = db.session.query(SeatPack).filter(
            SeatPack.section_id == section_id,
            SeatPack.status != 'archived' #broadcast or not is relevant here
        ).all()

        target_seat_packs = []
        
        for seat_pack in existing_packs:
            no_seat_available = True
            existing_price = seat_pack.list_price
            
            for new_seat_pack in new_seat_packs:
                if int(section.section_id) != int(new_seat_pack['section_id']):
                    logging.info(f"Skipping section {new_seat_pack['section_id']}FIX THIS: not the same as {section.section_id}")
                    continue

                new_pack_list_price = calculate_list_price(new_seat_pack['total_price'])
                new_seat_pack = new_seat_pack['target_seat_pack']
                #new_seat_pack_price = new_seat_pack[0]['seat_price']
                new_seat_labels = sorted([int(seat['seat_label']) for seat in new_seat_pack])

                if new_pack_list_price == existing_price:
                    if new_seat_labels == seat_pack.seat_labels and new_seat_pack[0]['row'] == seat_pack.row:
                        # Seat pack still available and protected, nothing to do
                        target_seat_packs.append(seat_pack)
                        no_seat_available = False
                        break
                    else:
                        # Check if prices are within $0.02 of each other, some kind of floating point error?
                        if abs(new_pack_list_price - existing_price) <= 0.02:
                            logger.info(f"Prices within $0.02 tolerance - New price: ${new_pack_list_price}, Existing price: ${existing_price}")
                        # Target pack has changed, update seat pack in Skybox and database
                        response_data = update_skybox_inventory(
                            seat_pack.purchase_id, 
                            seat_pack.line_id, 
                            section.section_name,
                            new_seat_labels, 
                            new_seat_pack[0]['row']
                        )
                        #TODO: make this more robust, if there's no response data, we should know why.
                        if response_data:
                            # Update database
                            seat_pack.seat_labels = new_seat_labels
                            seat_pack.row = new_seat_pack[0]['row']
                            seat_pack.low_seat = new_seat_labels[0]
                            seat_pack.high_seat = new_seat_labels[-1]
                            db.session.commit()
                            
                            target_seat_packs.append(seat_pack)
                            no_seat_available = False
                            break

            if no_seat_available:
                #TODO: deal with errors in updating skybox, if that fails, this will be out of sync with skybox

                # Delete from Skybox and mark as inactive in database
                response_data = delete_skybox_inventory(seat_pack.purchase_id, seat_pack.line_id)
                if response_data is None:  # Deletion successful
                    seat_pack.is_active = False
                    db.session.commit()

        # If no active seat packs remain, mark section as inactive
        if not target_seat_packs:
            section.is_active = False
            db.session.commit()
            logging.info(f"No target_seat_packs, marking section {section.section_id} as inactive")

        
    # Upload new seatpacks - Get new sections from database
    new_sections = get_new_sections()
    for section in new_sections:
        section_id = section['section_id']
        skybox_event_id = section['skybox_event_id']
        #queries the database for the section_id and returns a dataframe with the section data
        df = get_section_dataframe(section_id)
        if df is None:
            #TODO: save to validation queue with error_type
            logger.warning(f"No seats found for: {section_id} Moving to next section...")
            continue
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
        #upload the seatpacks to skybox and update the database
        load_seat_packs(seat_packs, section_id, skybox_event_id)
        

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

def calculate_list_price(total_price):
    return max((total_price + MIN_MARGIN)*(1+EXCHANGE_FEES), (total_price*MARKUP)*(1+EXCHANGE_FEES))

def load_seat_packs(seat_packs, section_id, skybox_event_id):
# Prepare skybox purchase order data
    for seat_pack_data in seat_packs:
        seat_labels = sorted([int(seat['seat_number']) for seat in seat_pack_data['target_seat_pack']])
        pack_size = len(seat_labels)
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
        #insert the purchase order into skybox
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
            db = Database(f'sqlite:///{database_uri}')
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

#TODO: this should actually unbroadcast the seats rather than delete since there may be errors and it's much easier to re-broadcast than repost previously cancelled inventory
def delete_skybox_inventory(purchase_id, line_id):
    #purchase_id_list = [purchase_id] #SB API expects a list
    skybox_api_configuration = skybox_openapi_client.Configuration()
    skybox_api_configuration.api_key['Account'] = SKYBOX_API_CREDENTIALS["account_id"]
    skybox_api_configuration.api_key['Authorization_Token'] = SKYBOX_API_CREDENTIALS["authorization_token"]
    skybox_api_configuration.api_key['Application_Token'] = SKYBOX_API_CREDENTIALS["application_token"]

    with skybox_openapi_client.ApiClient(skybox_api_configuration) as skybox_api_client:
         purchase_api_instance = skybox_openapi_client.PurchasesApi(skybox_api_client)
    try:
        inventory_api_response = purchase_api_instance.purchases_cancel_purchase_line(purchase_id, line_id)
        logging.info(f"purchase_id: {purchase_id} successfully deleted")
        #inventory_response_data = inventory_api_response.to_dict()
        return None
    except ApiException as e:
        inventory_api_response = None
        logging.error(f"Exception when deleting purchase_id: {purchase_id} ({e})\n", exc_info=True)
        #logging.error(f"Reason: {e.reason}")
        #logging.error(f"HTTP response headers: {e.headers}")
        #logging.error(f"HTTP response body: {e.body}")
        #logging.error(f"Exception when deleting purchase_id: {purchase_id} {e}\n")
        #error_message = f"Exception when deleting purchase_id: {purchase_id} {e}\n"
        #TODO:send_error_email(error_message)
        return None

#https://skybox.vividseats.com/api-docs/#/Inventory/inventoryUpdatePurchaseInventory
def update_skybox_inventory(purchase_id, line_id, section, seatlabels, row):

    new_line_data = {
        'section': section,
        'row': row,
        'lowSeat': seatlabels[0],
        'force': True,
        'seatType': 'CONSECUTIVE'
    }
    new_line = PurchaseLineReplaceAction.from_dict(new_line_data)
    logging.info(f"Updating inventory for purchase_id: {purchase_id}, section: {section}, row: {row}")

    skybox_api_configuration = skybox_openapi_client.Configuration()
    skybox_api_configuration.api_key['Account'] = SKYBOX_API_CREDENTIALS["account_id"]
    skybox_api_configuration.api_key['Authorization_Token'] = SKYBOX_API_CREDENTIALS["authorization_token"]
    skybox_api_configuration.api_key['Application_Token'] = SKYBOX_API_CREDENTIALS["application_token"]

    with skybox_openapi_client.ApiClient(skybox_api_configuration) as skybox_api_client:
        purchases_api_instance = skybox_openapi_client.PurchasesApi(skybox_api_client)
        try:
            api_response = purchases_api_instance.purchases_replace_purchase_line(purchase_id, line_id, new_line)
            logging.info("Purchase line replaced successfully:")
            response_data = api_response.to_dict()
            logging.info(f"Response data: {response_data}")
            return response_data
        except ApiException as e:
            logging.error(f"Exception when calling PurchasesApi->purchases_replace_purchase_line: {e}\n", exc_info=True)
            error_message = f"Exception when calling PurchasesApi->purchases_replace_purchase_line: {e}\n Request data: {new_line_data}"
            # TODO:send_error_email(error_message)
            return None
