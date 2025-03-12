"""
Test script for uploading seat packs to Skybox.

This script tests the upload_seat_packs function with a specific seat pack configuration.
"""

import logging
from decimal import Decimal
from evizent.api.seatpacks import upload_seat_packs
from evizent.api.data import db_session
from evizent.models import Event, Section, Seat, SeatPack

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_upload_seat_packs():
    """
    Test uploading a specific seat pack configuration to Skybox.
    """
    # Test data
    section_id = 2781
    skybox_event_id = 5486509
    
    # Sample seat pack data from the log
    seat_packs = [{
        'section_id': 2781,
        'section_code': 'H40',
        'total_price': 128.75,
        'is_tracking': True,
        'target_seat_pack': [
            {
                'seat_id': 533092,
                'section_id': 2781,
                'section_code': 'H40',
                'row': '1',
                'seat_number': 1,
                'x_coord': 260,
                'y_coord': 394,
                'price_scale_id': 684,
                'seat_price': Decimal('92.25'),
                'total_price': Decimal('128.75'),
                'currency': None
            },
            {
                'seat_id': 533093,
                'section_id': 2781,
                'section_code': 'H40',
                'row': '1',
                'seat_number': 2,
                'x_coord': 280,
                'y_coord': 394,
                'price_scale_id': 684,
                'seat_price': Decimal('92.25'),
                'total_price': Decimal('128.75'),
                'currency': None
            },
            {
                'seat_id': 533094,
                'section_id': 2781,
                'section_code': 'H40',
                'row': '1',
                'seat_number': 3,
                'x_coord': 300,
                'y_coord': 394,
                'price_scale_id': 684,
                'seat_price': Decimal('92.25'),
                'total_price': Decimal('128.75'),
                'currency': None
            },
            {
                'seat_id': 533095,
                'section_id': 2781,
                'section_code': 'H40',
                'row': '1',
                'seat_number': 4,
                'x_coord': 320,
                'y_coord': 394,
                'price_scale_id': 684,
                'seat_price': Decimal('92.25'),
                'total_price': Decimal('128.75'),
                'currency': None
            }
        ],
        'cushion_packs': [
            {
                'seat_id': 533084,
                'section_id': 2781,
                'section_code': 'H40',
                'row': '3',
                'seat_number': 1,
                'x_coord': 260,
                'y_coord': 354,
                'price_scale_id': 684,
                'seat_price': Decimal('92.25'),
                'total_price': Decimal('128.75'),
                'currency': None
            },
            {
                'seat_id': 533085,
                'section_id': 2781,
                'section_code': 'H40',
                'row': '3',
                'seat_number': 2,
                'x_coord': 280,
                'y_coord': 354,
                'price_scale_id': 684,
                'seat_price': Decimal('92.25'),
                'total_price': Decimal('128.75'),
                'currency': None
            },
            {
                'seat_id': 533086,
                'section_id': 2781,
                'section_code': 'H40',
                'row': '3',
                'seat_number': 3,
                'x_coord': 300,
                'y_coord': 354,
                'price_scale_id': 684,
                'seat_price': Decimal('92.25'),
                'total_price': Decimal('128.75'),
                'currency': None
            },
            {
                'seat_id': 533087,
                'section_id': 2781,
                'section_code': 'H40',
                'row': '3',
                'seat_number': 4,
                'x_coord': 320,
                'y_coord': 354,
                'price_scale_id': 684,
                'seat_price': Decimal('92.25'),
                'total_price': Decimal('128.75'),
                'currency': None
            },
            {
                'seat_id': 533088,
                'section_id': 2781,
                'section_code': 'H40',
                'row': '2',
                'seat_number': 1,
                'x_coord': 260,
                'y_coord': 374,
                'price_scale_id': 684,
                'seat_price': Decimal('92.25'),
                'total_price': Decimal('128.75'),
                'currency': None
            },
            {
                'seat_id': 533089,
                'section_id': 2781,
                'section_code': 'H40',
                'row': '2',
                'seat_number': 2,
                'x_coord': 280,
                'y_coord': 374,
                'price_scale_id': 684,
                'seat_price': Decimal('92.25'),
                'total_price': Decimal('128.75'),
                'currency': None
            },
            {
                'seat_id': 533090,
                'section_id': 2781,
                'section_code': 'H40',
                'row': '2',
                'seat_number': 3,
                'x_coord': 300,
                'y_coord': 374,
                'price_scale_id': 684,
                'seat_price': Decimal('92.25'),
                'total_price': Decimal('128.75'),
                'currency': None
            },
            {
                'seat_id': 533091,
                'section_id': 2781,
                'section_code': 'H40',
                'row': '2',
                'seat_number': 4,
                'x_coord': 320,
                'y_coord': 374,
                'price_scale_id': 684,
                'seat_price': Decimal('92.25'),
                'total_price': Decimal('128.75'),
                'currency': None
            }
        ]
    }]

    # Verify event exists
    with db_session() as session:
        event = session.query(Event).filter(Event.skybox_event_id == skybox_event_id).first()
        if not event:
            logger.error(f"No event found for skybox_event_id: {skybox_event_id}")
            return False

        # Verify section exists
        section = session.query(Section).filter(Section.id == section_id).first()
        if not section:
            logger.error(f"No section found for section_id: {section_id}")
            return False

        # Verify all seats exist
        for seat_pack in seat_packs:
            for seat_data in seat_pack['target_seat_pack']:
                seat = session.query(Seat).get(seat_data['seat_id'])
                if not seat:
                    logger.error(f"No seat found for seat_id: {seat_data['seat_id']}")
                    return False

    # Upload seat packs
    try:
        upload_seat_packs(seat_packs, section_id, skybox_event_id)
        logger.info("Successfully uploaded seat packs")
        return True
    except Exception as e:
        logger.error(f"Error uploading seat packs: {str(e)}")
        return False

if __name__ == "__main__":
    success = test_upload_seat_packs()
    if success:
        logger.info("Test completed successfully")
    else:
        logger.error("Test failed") 

"""
Result should look like this (but presumes dbase in proper state):

INFO:root:request: {'vendorId': 2097256, 'lines': [{'accountId': 7911, 'quantity': 4, 'amount': 0, 'lineItemType': 'INVENTORY', 'inventory': {'eventId': 5486509, 'quantity': 4, 'section': 'H40', 'row': '1', 'lowSeat': 1, 'highSeat': 4, 'cost': 0, 'listPrice': 177.03, 'stockType': 'MOBILE_TRANSFER', 'splitType': 'DEFAULT', 'publicNotes': 'Limited View Through Sound Mixer Tent or Delay Towers', 'inHandDaysBeforeEvent': 1, 'seatType': 'CONSECUTIVE', 'broadcast': False, 'zoneSeating': False, 'hideSeatNumbers': True, 'filesUploaded': False, 'barCodesEntered': False, 'instantTransfer': False}, 'cancelled': False, 'delete': False, 'cancel': False}], 'purchaseTerm': 'NET30', 'paymentMethod': 'CREDITCARD', 'deliveryMethod': 'MOBILE_DELIVERY'}
INFO:root:Inserting purchase order: {'vendorId': 2097256, 'lines': [{'accountId': 7911, 'quantity': 4, 'amount': 0, 'lineItemType': 'INVENTORY', 'inventory': {'eventId': 5486509, 'quantity': 4, 'section': 'H40', 'row': '1', 'lowSeat': 1, 'highSeat': 4, 'cost': 0, 'listPrice': 177.03, 'stockType': 'MOBILE_TRANSFER', 'splitType': 'DEFAULT', 'publicNotes': 'Limited View Through Sound Mixer Tent or Delay Towers', 'inHandDaysBeforeEvent': 1, 'seatType': 'CONSECUTIVE', 'broadcast': False, 'zoneSeating': False, 'hideSeatNumbers': True, 'filesUploaded': False, 'barCodesEntered': False, 'instantTransfer': False}, 'cancelled': False, 'delete': False, 'cancel': False}], 'purchaseTerm': 'NET30', 'paymentMethod': 'CREDITCARD', 'deliveryMethod': 'MOBILE_DELIVERY'}
INFO:httpx:HTTP Request: POST https://skybox.vividseats.com/services/purchases "HTTP/1.1 400 Bad Request"
WARNING:root:Skybox found existing seats: [{'message': 'A duplicate seat number already exists for this event, section: H40, row: 1, seat: 1', 'messageTemplate': 'A duplicate seat number already exists for this event, section: H40, row: 1, seat: 1', 'path': 'ticket.seatNumber', 'invalidValue': '1'}]
INFO:__main__:Successfully uploaded seat packs

"""