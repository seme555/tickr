from datetime import datetime
import time
import logging
import traceback
import os
import json
import pandas as pd
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_
import base64
import requests
import sys
import tempfile
#import chromedriver_autoinstaller
import subprocess
from packaging import version
import shutil
import random
import glob
# Update the Python path first
import os
import sys
from urllib.parse import urljoin
from pathlib import Path

current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)  # Go up one level
plugins_dir = os.path.join(project_root, 'plugins')  # Path to plugins directory
sys.path.extend([project_root, plugins_dir])

# Now import everything else after the path is updated
import json
from datetime import datetime, timedelta
import logging
import requests
import shutil
import time
'''
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from selenium.common.exceptions import TimeoutException, WebDriverException
'''
from airflow.decorators import dag, task
from airflow.operators.python import PythonOperator
from airflow.utils.dates import days_ago
from airflow.utils.email import send_email

from evizent.integrations.zyte import get_cookies_from_url

# Set up logging
current_time = datetime.now()
log_dir = f"logs/{current_time.strftime('%Y%m%d')}"

# Create directory if it doesn't exist
os.makedirs(log_dir, exist_ok=True)

# Create log file path
log_filename = f'{log_dir}/test_cookies_{current_time.strftime("%H%M%S")}.log'

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_filename, mode='w'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)
# Get absolute path to the project root
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN_PATH = os.path.join(PROJECT_ROOT, 'plugins', 'uchrome_plugin', 'hooks')

# Add the specific hook directory to Python path
sys.path.append(PLUGIN_PATH)

#from selenium import webdriver
#from selenium.webdriver.chrome.options import Options
#from selenium.webdriver.chrome.service import Service
#from webdriver_manager.chrome import ChromeDriverManager
#from selenium.webdriver.common.by import By
#from selenium.webdriver.support.ui import WebDriverWait
#from selenium.webdriver.support import expected_conditions as EC
#from database.uchrome_plugin.hooks.uchrome_hook import UchromeHook

#from plugins.database.api_client import EventAPIClient, EventAPIConfig
from evizent.OBSOLETE_models_orig import EventXMLParser, Database, PriceScaleMapping, SeatAvailability, DatabaseError, Event, Section, Seat, Row, PriceScale, Price, BuyerType, EventFees

# Set up logging
import os
from datetime import datetime

# Get current time for log file name
current_time = datetime.now()
log_dir = f"logs/{current_time.strftime('%Y%m%d')}"

# Create directory if it doesn't exist
os.makedirs(log_dir, exist_ok=True)

# Create log file path
log_filename = f'{log_dir}/venue_script_{current_time.strftime("%H%M%S")}.log'

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_filename, mode='w'),  # 'w' mode creates a new file
        logging.StreamHandler(sys.stdout)
    ]
)

# Get logger for this file
logger = logging.getLogger(__name__)

# Get the absolute path to the database
database_uri = f"sqlite:////home/joeborn/projects/evizent-core/.airflow/models.db"

def populate_event_info_list(scheduled_events):
    """
    Takes a list of scheduled events and populates event info for each one.
    
    Args:
        scheduled_events: List of events from get_scheduled_events()
        
    Returns:
        True when complete
    """
    logger.info(f"Processing {len(scheduled_events)} scheduled events")

    
    for event_info in scheduled_events:
        print(event_info)
        try:
            logger.info(f"Processing event {event_info['tickets_event_id']}")
            populate_event_info(
                tickets_event_id=event_info['tickets_event_id'],
                agency=event_info['agency'], 
                org_id=event_info['org_id']
            )
        except Exception as e:
            logger.error(f"Error processing event {event_info['tickets_event_id']}: {str(e)}")
            continue

    return True

def populate_event_info(tickets_event_id, agency, org_id, supports_voucher_redemption=True, accessible=False):
    try:
        # Initialize database with correct path
        db = Database(database_uri)
        '''
        config = EventAPIConfig(
            event_id=tickets_event_id,  # Replace with your event ID
            agency=agency,
            org_id=org_id,
            supports_voucher_redemption=supports_voucher_redemption,
            accessible=accessible
        )'''
        cookies = get_cookies(tickets_event_id, agency, org_id)
        #headers = get_headers(tickets_event_id, agency, org_id)

        headers = {
        'accept': 'application/json',
        'accept-language': 'en-US',
        # 'cookie': '_scid=QhneUsZDn2VOSLl00n2tKUmumtup5rUynWW6dw; _sctr=1%7C1726113600000; _scid_r=XBneUsZDn2VOSLl00n2tKUmumtup5rUynWW6cQ; _ga_3SYJ0V7DVP=GS1.2.1726629899.7.1.1726630202.60.0.0; _clck=1r68j0k%7C2%7Cfq1%7C0%7C1746; _ga_HJJQLQFSL9=GS1.1.1728977632.3.1.1728978719.60.0.0; AMCV_A7E93BC75245AE440A490D4D%40AdobeOrg=1075005958%7CMCIDTS%7C20021%7CMCMID%7C14124628167461092652231441580730035982%7CMCAAMLH-1730428730%7C7%7CMCAAMB-1730428730%7CRKhpRz8krg2tLO6pguXWp5olkAcUniQYPHaMWWgdJ3xzPWQmdj0y%7CMCOPTOUT-1729831130s%7CNONE%7CMCSYNCSOP%7C411-20028%7CvVersion%7C4.4.1; _ga_HEF9K0LVES=GS1.2.1729823930.28.1.1729825445.0.0.0; _ga_EPJDZK6XS2=GS1.2.1729823930.2.1.1729825445.51.0.0; mbox=PC#0451d44723ea45f6a578c3f73b5f9a0e.34_0#1793070247|session#e390ae1dbc4840f48aba8d405dd57551#1729825791; AMCV_A65F776A5245B01B0A490D44%40AdobeOrg=179643557%7CMCIDTS%7C20030%7CMCMID%7C18245815196597300101459034341528424965%7CMCAAMLH-1731193212%7C7%7CMCAAMB-1731193212%7CRKhpRz8krg2tLO6pguXWp5olkAcUniQYPHaMWWgdJ3xzPWQmdj0y%7CMCOPTOUT-1730595612s%7CNONE%7CMCSYNCSOP%7C411-20037%7CvVersion%7C5.5.0; OptanonConsent=isGpcEnabled=0&datestamp=Sat+Nov+02+2024+19%3A01%3A34+GMT-0400+(Eastern+Daylight+Time)&version=202403.2.0&browserGpcFlag=0&isIABGlobal=false&hosts=&consentId=4be66813-1c31-4954-96ac-bba1da3b877f&interactionCount=1&isAnonUser=1&landingPath=https%3A%2F%2Fwww.tickets.com%2F&groups=C0001%3A1%2CC0003%3A1%2CC0002%3A1%2CC0004%3A1; mpv_consent=dismiss; _gcl_au=1.1.2112648986.1739303635; _gid=GA1.2.1836064439.1739563984; _abck=BA8D2B221326157FEDE158A06EB23A5E~0~YAAQLqERAhxbUuCUAQAANhMYBg31hG847AZ/5lLSO/x3AO225VB/rB3rzc3AJb4LKTqiM4HmcwqyBiY38S2JpCxTKYFctUMNvH5UCkJnBYQDnk9decL5ksgP1RE/3vZ8i39j+bkOpF3NlowV4kguy+Y933yi8ySzVnWuEtiu+T/S9XYvUPH6EKtPzSUl+0yyOx/gZ7/OFlqK4zTvYiEeb1Llr8J3SxaY2o9tf6pSC0T9L3cplVrL5PLmtc2HYsEGHtYTBIsuZcVHiTf9IaXI+PD611LQK3nSYWvPVnzSR8VvsdfE1ficXpOu/TsChYtm9eAcnvKb3hwglET8sJ9Bjy32MV3Jba531q0+DJjzWD5udhMG0lajwLrGRZp7kzKjOf40EP5fIm3KQUbULaa8c70mVWnM2J8sk4lyff+pPxEezxE2UWN4GDaZoavyk2xg3WVtyqmPszmYA5yDge5u8QxfBQEWhyNKLufK0xTZSQ77d6nzrVcDzUxaIT0FIiuHN0imGFIAGLKSHjtQottg3GJK15QcXynkFetkmzDAuljRUpS1pIYa9f0MeTMiataVpYBiF5i+lzrk6vnJOOSukMywn7osyJ4T22OxSP9HVWBnFeOfcvi8v4XOOLeqDJc7bK3/w5veevdG68zibDY=~-1~-1~-1; bm_mi=9B7431068B82CAB1E504E01E0EB7D450~YAAQLqERAjBfUuCUAQAA8VMYBhr5lQc8ayXoxhaidnuWGTaxI9CrEwR+QIF/JLMVQLBGEA+pLBma6cQ4PMhOTyu8ZEyXsb0OH3FG4k4deD+U8vPflqmdWaQR1B+5LLl6Ep4mTgF6QuLU9x9lF/ce8UjHSjU8TToidf+G4YrFuPRwrEkyGpuHDlLm+m7PtFtRI6NqLkQNdjCGT7XfbTnA460smbSrWgqnXdCYu80CDVo8gIuvH1dOyL1MsRrIxl8osWezrjGqioa1VhCRSkunMRQt1PRtNgY1luQm6I6P6hguPpag/BCDIZ5qeoEB5g==~1; bm_sz=241AC41EC0377B61D66D9A7928FA05E6~YAAQLqERAjJfUuCUAQAA8VMYBhqpWAej6G1x8ZVNQhyxfp3UOzduh2o+oJE31TLTUqUW1eGjWgyQeOnGjhiZGmRTxwGlJgCmwrEzSMnt8LPhKcpd0ejIhSeN2P2Sdbh3KeN5dHoYrx27nLMeLQnrCe6vKCTlV8FT1DLSVodqpO9tptM6V6Qg53YUykjjLi7UmdjINFemL3VpAZPUL7HbyzWycqbMf8457+cJdzQFfNzwM15aTDNh7UtszWGWGnDjJmSiEn26MKYrMfevK75k2Du6CyNUIxEgQlfDenBW2tqqpq0pb2kyRcwxflxg3SOuiIogbVtNki+dcogz822EdIAD+E/aQRwj25NDWcRSPrWLRATJZaYluWi9vUgLct7MUkEjVHAjEtoqZhxxh0HOd6q43/+Bzz7kZy7BEcewzw==~4604226~3753269; _dd_s=logs=1&id=0e801afb-aa94-40e7-8f67-583a5b76172b&created=1739563992623&expire=1739564914322; _ga=GA1.1.1681158094.1726131623; _ga_06DEFJ80X7=GS1.1.1739563985.3.1.1739564014.31.0.0; ak_bmsc=F2C7E1A64DC44C4153D2339CE9AF49FC~000000000000000000000000000000~YAAQLqERAgJgUuCUAQAAj10YBhoLCkRyXPZAxnQkRcvfj6G2NbdhoSX3L9W/N336o7QMW8N6Wol1LcylweCxe8EtjhBxRapI+6VctB0LJ/exxo/vDukZ5XLJU/5QlEx7pxB2e2/KGQLUJchyoPMqbAyGDqTqWSsKWkHS64YUQ111Tz9DV5wgjw4LNpjo3y2bObHF9iH7VDJnwWTyqzrVnp9W7O/q1TvBcJhjlvS7anDi+v92MJtFdrS4uYAYnDiMQQu71/X0wFvGfRQXzQTyVnJsmB8hAMLc62Dywrlt5gdCTd4UAjrRc4XBPh2WgnqJsvfMM6u/Ac2yA1/PHGH7bppdMBDBTl6YPpqph1w/TD0Z9U0l+nvzWO84tF4tef6QvSQpYD0E26FesYeFhAg3OkTq/r1t21bbcLSJhsXuKYufj7J0zMqrca7la1goWKCs6zKNieDkKMu7tyJK0gOr2YPykjbwNczpfK+Mg5SpqObpqobR; bm_sv=FF2EE1E8EBEA061460D625E0FDD78229~YAAQLqERAgNgUuCUAQAAj10YBhoTd2u4u8Ei1GJTB154Tw2f+cXLFRytFP3kKPYK2KFB6zLiXctDeD9CowGC/xHqebPXG5uoD1YAf7M+L/9MISGscGL5l7iEGylN5R7y73l6gh5e3GnjtUqhK1sVoQEVuZ9SMVYwLD7JWmwOvGfDae3Pk+CQneGHHhaGNysvS8OBFj+1UbY7rDYM080jX4UUa1b33J61g5/1SNPRy+N5go2F3uROPEsCRNe9uqH+cw==~1',
        'priority': 'u=1, i',
        'referer': 'https://mpv.tickets.com/?agency=FSCV_SNG_MPV&orgid=45429&eventId=32901',
        'sec-ch-ua': '"Chromium";v="130", "Google Chrome";v="130", "Not?A_Brand";v="99"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-platform': '"Linux"',
        'sec-fetch-dest': 'empty',
        'sec-fetch-mode': 'cors',
        'sec-fetch-site': 'same-origin',
        'user-agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36',
        'x-referer': 'https://mpv.tickets.com/schedule/?agency=FSCV_SNG_MPV&orgid=45429',
        }
        
        params = {
        'eventId': tickets_event_id,
        'agency': agency,
        'orgId': org_id,
        'supportsVoucherRedemption': 'true',
        'accessible': 'false',
        }
        proxy_auth = os.getenv('PROXY_AUTH', 'brd-auth-token:Xpm55UaN6B3tEHhPJb2DEkWYgSZY47yD')
        proxy_host = os.getenv('PROXY_HOST', '159.65.189.5:24000')
        
        proxies = {
            'http': f'http://{proxy_auth}@{proxy_host}',
            'https': f'https://{proxy_auth}@{proxy_host}'
        }

        #client = EventAPIClient(config)
        parser = EventXMLParser()
        try:
            #client.set_cookies(cookies)
            #client.update_headers(headers)

            # Step 1: Get and parse venue map
            logger.info("Fetching event map...")
            # Get cookies result
            cookies_result = get_cookies(tickets_event_id, agency, org_id)
            
            # Extract just the cookie_dict from the result
            cookie_dict = cookies_result['cookies']

            #TODO: log response to "http://geo.brdtest.com/mygeo.json"
            # from https://gist.github.com/walidmujahid/b8b02eb44a17b8bc2b143d241785682b#file-basic-md

            logger.info(f"Getting event map for {tickets_event_id}, params: {params}, headers: {headers}, cookies: {cookie_dict}, proxies: {proxies}")
            response = requests.get(
                "https://mpv.tickets.com/api/pvodc/v1/events/navmap/availability/",
                params=params,
                headers=headers,
                cookies=cookie_dict,
                proxies=proxies,
                verify=False,
                timeout=30
            )
            event_xml = response.text
            #event_xml = client.get_event_map()
            
            # Debug logging
            logger.info("Raw API Response:")
            logger.info(event_xml) 


            event_data = parser.parse_event_xml(event_xml)
            '''the parsed data is virtually impossible to read.
            # Debug logging
            logger.info("Parsed Event Data:")
            logger.info(str(event_data))
            '''
            # Safer event name access
            event_name = event_data.get('event', {}).get('public_desc', 'Unknown Event')
            logger.info(f"Processing event: {event_name}")

            # Create price mapping from venue data
            price_mapping = PriceScaleMapping()
            
            # Process price scales from event_data
            if 'price_structure' in event_data:
                logger.info("Processing price structure from event data...")
                db.process_price_structure(event_data['price_structure'], price_mapping)
                logger.info(f"Price mapping after processing price structure: {price_mapping.pricescales}")

            logger.info("Saving event data to database...")
            db.save_event_data(event_data)

            # Step 2: Extract and process seatmaps
            seatmap_ids = []
            seatmap_config = event_data.get('seatmap_config', {})
            if 'seatmap' in seatmap_config:
                seatmaps = seatmap_config['seatmap']
                #creates list of seatmap ids.
                seatmap_ids = [sm['id'] for sm in seatmaps] if isinstance(seatmaps, list) else [seatmaps['id']]

            logger.info(f"Found seatmap IDs: {seatmap_ids}")

            for seatmap_id in seatmap_ids:
                logger.info(f"Processing seatmap {seatmap_id}...")
                #seatmap_xml = client.get_seatmap(seatmap_id)
                cookies_result = get_cookies(tickets_event_id, agency, org_id)
                cookie_dict = cookies_result['cookies']
                logger.info(f"getting seatmap")
                seatmap_xml = get_seatmap(seatmap_id, params, cookie_dict, headers, proxies)
                logger.info(f"Seatmap XML: {seatmap_xml}")
                
                try:
                    # Parse seatmap data and process price scales
                    seatmap_data = parser.parse_seatmap_xml(seatmap_xml, price_mapping)
                    db.process_seatmap_pricescales(seatmap_data, price_mapping)
                    logger.info(f"Parsed Seatmap Data: {seatmap_data}")
                    
                    venue_id = event_data['venue']['id']
                    
                    # Save seatmap data with price mapping
                    db.save_seatmap_data(tickets_event_id, venue_id, seatmap_data, price_mapping)

                    try:
                        db.update_seatmap_availability(venue_id, seatmap_data)
                        logger.info(f"Seatmap {seatmap_id} availability updated.")
                        '''broken and seems worthless anyway    
                        # Log price scale mapping results
                        for seat_index, ps_id in price_mapping.seat_to_pricescale.items():
                            ps_info = price_mapping.pricescales.get(ps_id)
                            if ps_info:
                                logger.debug(f"Seat {seat_index} mapped to price scale {ps_id} "
                                           f"(${ps_info.ref_price} {ps_info.currency})")
                        '''
                    except Exception as e:
                        logger.error(f"Error updating availability for seatmap {seatmap_id}: {e}")

                    time.sleep(2)
                except Exception as e:
                    logger.error(f"Error processing seatmap {seatmap_id}: {e}")
                    logger.error(traceback.format_exc())
                    time.sleep(2)
                    continue

        except Exception as e:
            logger.error(f"Error in main: {e}")
            logger.error(traceback.format_exc())

    except Exception as e:
        logger.error(f"Error in populate_event_info: {e}")
        logger.error(traceback.format_exc())

def get_seatmap(seatmap_id: str, params, cookies, headers, proxies) -> str:
    """
    Get detailed seatmap data including availability masks
    Returns: XML string response
    """
    try:
        response = requests.get(
            f"https://mpv.tickets.com/api/pvodc/v1/events/seatmap/{seatmap_id}/availability/",
            params  = params,
            cookies = cookies,
            headers = headers,
            proxies = proxies
        )
        response.raise_for_status()
        return response.text
    
    except Exception as e:
        logger.error(f"Error fetching seatmap {seatmap_id}: {str(e)}")
        raise

def calculate_total_price(event_id, seat_price):    
    """
    Calculate total price including fees for a seat.
    
    Args:
        event_id: ID of the event
        seat_price: Base price of the seat
        
    Returns:
        Total price including fees, or None if seat_price is None
    """
    if seat_price is None:
        return None
        
    try:
        # Get the absolute path to the database

        db = Database(database_uri)
        
        with Session(db.engine) as session:
            # Query event fees
            fees = session.query(EventFees).filter(EventFees.event_id == event_id).first()
            
            if not fees:
                logger.warning(f"No fees found for event {event_id}, returning base seat price")
                return None #too dangerous to return a number, fees not populated is a red flag
                
            # Calculate total price
            # Assuming per_order_fixed is split among 3 tickets on average
            ave_order_size = 3
            total_price = (
                seat_price * (fees.variable_fee) +  # Apply percentage fee
                fees.per_ticket_fixed +                 # Add per-ticket fee
                fees.per_order_fixed / ave_order_size   # Add portion of per-order fee
            )
            
            return round(total_price, 2)  # Round to 2 decimal places
            
    except Exception as e:
        logger.error(f"Error calculating total price: {str(e)}")
        logger.error(traceback.format_exc())
        return None #too dangerous to return a number, could lose money on the sale.

def get_section_dataframe(section_id: int) -> pd.DataFrame:
    """
    Get all available seats for a section with their full prices.
    
    Args:
        section_id: ID of the section to query
        
    Returns:
        DataFrame containing available seats with their prices and related information
    """

    db = Database(database_uri)
        
    with Session(db.engine) as session:
        # Query section to get its event and related data
        section = session.query(Section).filter(Section.id == section_id).first()
        if not section:
            raise ValueError(f"Section {section_id} not found")
            
        # Get all available seats with their related data
        ''' returns a list of seat objects with the following structure:
        [
            <Seat Object 1> {
                .section -> <Section Object>  # From join(Section)
                .row -> <Row Object>         # From join(Row)
                .price_scale -> <PriceScale Object or None>  # From outerjoin(PriceScale)
                    .prices -> [             # From outerjoin(Price)
                        <Price Object> {
                            .buyer_type -> <BuyerType Object or None>  # From outerjoin(BuyerType)
                        }
                    ]
            },
            <Seat Object 2>,
            ...
        ]
        '''
        seats = session.query(Seat)\
            .join(Section, Seat.section_id == Section.id)\
            .join(Row, Seat.row_id == Row.id)\
            .outerjoin(PriceScale, Seat.price_scale_id == PriceScale.id)\
            .outerjoin(Price, PriceScale.id == Price.price_scale_id)\
            .outerjoin(BuyerType, and_(
                Price.buyer_type_id == BuyerType.id,
                BuyerType.code == 'FULL'
            ))\
            .filter(
                and_(
                    Seat.section_id == section_id,
                    Seat.is_available == True
                )
            )\
            .all()
        logger.info(f"No of Seats: {len(seats)}")

        # Prepare data for DataFrame
        seat_data = []
        for seat in seats:
            # Get the price data directly from the joined data
            full_price = None
            seat_price = None
            currency = None
            
            if seat.price_scale:
                #logger.info(f"Price scale found for seat {seat.id}: ref_price={seat.price_scale.ref_price}")
                seat_price = seat.price_scale.ref_price

            total_price = calculate_total_price(section.event_id, seat_price) if seat_price is not None else None

            seat_data.append({
                'seat_id': seat.id,
                'section_id': seat.section_id,
                'section_code': seat.section.code if seat.section else None,
                'row': seat.row_label if seat.row else None,
                'seat_number': seat.seat_number,
                'x_coord': seat.x_coord,
                'y_coord': seat.y_coord,
                'price_scale_id': seat.price_scale_id,
                'seat_price': seat_price,
                'total_price': total_price,
                'currency': currency
            })
        
        # Convert to DataFrame
        df = pd.DataFrame(seat_data)
        
            # Debug: print column names
    logger.info(f"DataFrame columns: {df.columns.tolist()}")
    # Log first 5 rows of dataframe
    if not df.empty:
        logger.info("First 5 rows of seat data:")
        logger.info("\n" + df.head().to_string())
    else:
        logger.info("DataFrame is empty - no seats found")
    
    # Sort by available columns
    try:
        df = df.sort_values(['section_code', 'row', 'seat_number'])
            # Log first 5 rows of dataframe
        if not df.empty:
            logger.info("First 5 rows of seat data:")
            logger.info("\n" + df.head().to_string())
        else:
            logger.info("DataFrame is empty - no seats found")
    except KeyError as e:
        logger.warning(f"Sorting columns not found: {e}")
        # Fallback sorting if needed
        sort_columns = [col for col in ['section_code', 'row', 'seat_number'] if col in df.columns]
        if sort_columns:
            df = df.sort_values(sort_columns)
        
    return df

def get_cookies(event_id, agency, org_id):

    target_url = f'https://mpv.tickets.com/?agency={agency}&orgid={org_id}&eventId={event_id}#/event/E{event_id}'
    cookies = get_cookies_from_url(target_url)
    return cookies

def test_proxy_connection():
    """
    Tests the proxy connection by checking IP address
    """
    try:
        response = requests.get('https://api.ipify.org?format=json')
        ip = response.json()['ip']
        logger.info(f"Current IP address: {ip}")
        return ip
    except Exception as e:
        logger.error(f"Failed to get IP address: {str(e)}")
        return None

def main():
    # Add your main execution code here
    pass

if __name__ == "__main__":
    main()