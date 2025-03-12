'''
This script is used to process the schedule data from tickets.com API.  It populates the events table, but doesn't 
populate the details of the events such as seats and it doesn't populate the venues. 
'''
from datetime import datetime
import time
import logging
import traceback
import requests
import os
from requests.exceptions import RequestException

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, joinedload

from api_client import EventAPIClient, EventAPIConfig
from models import EventXMLParser, Database, SeatAvailability, DatabaseError, Venue, Event, Schedule


current_time = datetime.now()
log_dir = f"logs/{current_time.strftime('%Y%m%d')}"
# Create directory if it doesn't exist
os.makedirs(log_dir, exist_ok=True)
log_filename = f'{log_dir}/schedule_{current_time.strftime("%H%M%S")}.log'

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler(log_filename), logging.StreamHandler()]
)
logger = logging.getLogger(__name__)


cookies = {
    '_abck': 'D21A67C4ACFE7530595600EBA15E8AE7~0~YAAQXb7CF+zXEZWUAQAA0e8Krw0C93VDfYVo7HjXQh04g1AGLhMJyam+6ySVHywR9b+Fc/xyaHsvREagTj3TZB4Eqciex9ykRl1/jMy6VzPm1v4/opB0/dkeDaSuQWWT4rd2yxI00zocec7NOIh9IEj4njXrVywTf35Sowh7SrcwPqwUixxEPPeHyw0tfCqw/U/aFF5/2Cpx2Tz4H1GpMEeMWpKEaF/j8f8js0yDQsvL3Df9DORpEc7QmAYQWoSTwO9uLPWB0hmszHlki9hXl/1e8uwaGl2ViFKy8dk2AkLX3Mk7+/vYG6sktcOzcwenvfkzPtqWeC7LksQy6oIAUrj4jsZiskXrfFarRTr+ZXhJW5+vXyczxVL+nh7SAtRKrUILmL7gXN27407om9EoEYn66fLDxoC5UbcEtUytR+fbcxU1evWUrDrkMHzDDO+sfR/I1FypjA0qg/Z2htYwo4R543QHUQH5lZnwllcHfnyIuGgbzX/rjbHPuNF3dYQi4fcsVYfpm76rPnxiI/sLYtPKQhy6DEAvbRiKBqgtbkE0hLLIxhtSDyhSqKmKjDv6mKL0NDygGGuSFu2jrrWu2dd0t/iMwk1aIsd9yaqcK9L+gxo8raUH5KgtDhbjn/Q5q5FajMm2ORYEr4ZQISGS3+RGoOXoES+HdP1XKeGPiWlHUtVRY5s=~-1~-1~-1',
    '_ga_06DEFJ80X7': 'GS1.1.1737658627.16.1.1737659276.56.0.0',
    '_ga': 'GA1.2.185039186.1735766457',
    '_gcl_au': '1.1.657844106.1735766457',
    'mpv_consent': 'dismiss',
    '_gid': 'GA1.2.911931646.1738022722',
    '_ga_BXPYFV0LTS': 'GS1.2.1738091918.4.0.1738091918.0.0.0',
    '_fbp': 'fb.1.1738022722910.246165464865952394',
    'bm_sz': 'D4C2FA65F5655D2FC2199AA710CC155D~YAAQDGl8aP/D862UAQAANvJZrhpCKA9B9pdX92LkXYE5GMHIsKIZTQpmgq8DeYYdwlzB8Sw+oYqcXy2QbMg7WRZs4xG8GEbirCxGOw5hrh53BTdoiYVUZjU1mIa+v5MFJHXLS4fONuMd6lMuKAjJntr4AzRlP7mtbmoNu2FISVrKH2C3ziukW2j43yoL6wYhrGCtmxjLVfQyO4/4Owbu719ea07udOAhIjbPXkRUmgNFEjMxpM+UEDhbRarYvCwbSDnN43pl5RDbb4+qOZ15kfPYNaAi+8z1/kSoZ/RdoR16gAhep9RVssqwvGt67h+XxED2RPqjn1UMdeJrWp6Ik0jcmWIRIrEHg6JYwQQtjyKcq1aoBZjGYURo57yqu19IE1yiDQezxnZwRC1VKhX4~3159096~3224882',
    'ak_bmsc': '67B85FD24EC93260BBA8A487737761B4~000000000000000000000000000000~YAAQXb7CF+vXEZWUAQAAmO8KrxrcB1jG38Xgvtr3VfiwzNir/tfYSzF9MLdksHrDUWdbgYSDGb3gl9yYJz7Ho79NFBV+TBHjGMGNCqcVUI1JSLRAfDOv9A3lkG20Yl6LsN2mBAFmDxiRiSmvnKmAlVmWSqFqObt6VOOHivv4rmJKAFK3LNt7DCafMU4P5YtWAZIsFwMZOZssvm4T814oeZD3pccfmjnq8a7at9LY+9u82Jha1m/zU4gIdeUXkdzpbCuyUfFZ8M33Ra7GPLFZ8cwuH0BIW+4LIhmwNHbKuIMrMU6qhvcWV21LkVR9ycvTwkd39AT5oXW75ztccmX4nBGqELDow2KzfGtSn/KNcm7dR7hCxniLLc00r5WW9O4XUGjVsXUPBOtjAnjFMqzLsVrVCf1g+5hWuWwhrxOGC5MqPRTU8uk=',
}

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:134.0) Gecko/20100101 Firefox/134.0',
    'Accept': 'application/json, text/plain, */*',
    'Accept-Language': 'en-US,en;q=0.5',
    # 'Accept-Encoding': 'gzip, deflate, br, zstd',
    'Connection': 'keep-alive',
    'Referer': 'https://mpv.tickets.com/schedule/?agency=LKLD_PLAGENCY_MPV&orgid=39189',
    # 'Cookie': '_abck=D21A67C4ACFE7530595600EBA15E8AE7~0~YAAQXb7CF+zXEZWUAQAA0e8Krw0C93VDfYVo7HjXQh04g1AGLhMJyam+6ySVHywR9b+Fc/xyaHsvREagTj3TZB4Eqciex9ykRl1/jMy6VzPm1v4/opB0/dkeDaSuQWWT4rd2yxI00zocec7NOIh9IEj4njXrVywTf35Sowh7SrcwPqwUixxEPPeHyw0tfCqw/U/aFF5/2Cpx2Tz4H1GpMEeMWpKEaF/j8f8js0yDQsvL3Df9DORpEc7QmAYQWoSTwO9uLPWB0hmszHlki9hXl/1e8uwaGl2ViFKy8dk2AkLX3Mk7+/vYG6sktcOzcwenvfkzPtqWeC7LksQy6oIAUrj4jsZiskXrfFarRTr+ZXhJW5+vXyczxVL+nh7SAtRKrUILmL7gXN27407om9EoEYn66fLDxoC5UbcEtUytR+fbcxU1evWUrDrkMHzDDO+sfR/I1FypjA0qg/Z2htYwo4R543QHUQH5lZnwllcHfnyIuGgbzX/rjbHPuNF3dYQi4fcsVYfpm76rPnxiI/sLYtPKQhy6DEAvbRiKBqgtbkE0hLLIxhtSDyhSqKmKjDv6mKL0NDygGGuSFu2jrrWu2dd0t/iMwk1aIsd9yaqcK9L+gxo8raUH5KgtDhbjn/Q5q5FajMm2ORYEr4ZQISGS3+RGoOXoES+HdP1XKeGPiWlHUtVRY5s=~-1~-1~-1; _ga_06DEFJ80X7=GS1.1.1737658627.16.1.1737659276.56.0.0; _ga=GA1.2.185039186.1735766457; _gcl_au=1.1.657844106.1735766457; mpv_consent=dismiss; _gid=GA1.2.911931646.1738022722; _ga_BXPYFV0LTS=GS1.2.1738091918.4.0.1738091918.0.0.0; _fbp=fb.1.1738022722910.246165464865952394; bm_sz=D4C2FA65F5655D2FC2199AA710CC155D~YAAQDGl8aP/D862UAQAANvJZrhpCKA9B9pdX92LkXYE5GMHIsKIZTQpmgq8DeYYdwlzB8Sw+oYqcXy2QbMg7WRZs4xG8GEbirCxGOw5hrh53BTdoiYVUZjU1mIa+v5MFJHXLS4fONuMd6lMuKAjJntr4AzRlP7mtbmoNu2FISVrKH2C3ziukW2j43yoL6wYhrGCtmxjLVfQyO4/4Owbu719ea07udOAhIjbPXkRUmgNFEjMxpM+UEDhbRarYvCwbSDnN43pl5RDbb4+qOZ15kfPYNaAi+8z1/kSoZ/RdoR16gAhep9RVssqwvGt67h+XxED2RPqjn1UMdeJrWp6Ik0jcmWIRIrEHg6JYwQQtjyKcq1aoBZjGYURo57yqu19IE1yiDQezxnZwRC1VKhX4~3159096~3224882; ak_bmsc=67B85FD24EC93260BBA8A487737761B4~000000000000000000000000000000~YAAQXb7CF+vXEZWUAQAAmO8KrxrcB1jG38Xgvtr3VfiwzNir/tfYSzF9MLdksHrDUWdbgYSDGb3gl9yYJz7Ho79NFBV+TBHjGMGNCqcVUI1JSLRAfDOv9A3lkG20Yl6LsN2mBAFmDxiRiSmvnKmAlVmWSqFqObt6VOOHivv4rmJKAFK3LNt7DCafMU4P5YtWAZIsFwMZOZssvm4T814oeZD3pccfmjnq8a7at9LY+9u82Jha1m/zU4gIdeUXkdzpbCuyUfFZ8M33Ra7GPLFZ8cwuH0BIW+4LIhmwNHbKuIMrMU6qhvcWV21LkVR9ycvTwkd39AT5oXW75ztccmX4nBGqELDow2KzfGtSn/KNcm7dR7hCxniLLc00r5WW9O4XUGjVsXUPBOtjAnjFMqzLsVrVCf1g+5hWuWwhrxOGC5MqPRTU8uk=',
    'Sec-Fetch-Dest': 'empty',
    'Sec-Fetch-Mode': 'cors',
    'Sec-Fetch-Site': 'same-origin',
    'If-None-Match': 'W/"17799-hW5jE9JrsQ9CDm71UcqjvD0NP7Y"',
    # Requests doesn't support trailers
    # 'TE': 'trailers',
}

# Define proxy configuration
#This server seems down
'''
proxies = {
    'http': 'http://159.65.189.5:24000',  # Your proxy IP and port
    'https': 'http://159.65.189.5:24000'
}'''

#random wired proxy server
proxies = {
    'http': f'http://events363:1l2zX6E3@198.14.17.107:61234',
    'https': f'http://events363:1l2zX6E3@198.14.17.107:61234'
}

def process_schedule_data(schedule_json: dict, session: Session) -> None:
    """Process schedule data from tickets.com API and store in database"""
    
    if not schedule_json.get('eventSchedule', {}).get('events'):
        logger.warning("No events found in schedule data")
        return

    events = schedule_json['eventSchedule']['events']
    
    for event_data in events:
        try:
            # Get the schedule
            schedule = session.query(Schedule).filter_by(
                agency=event_data['agency'],
                org_id=event_data['org_id']
            ).first()

            if not schedule:
                logger.warning(f"No schedule found for {event_data['agency']}")
                continue

            #DON"T PROCESS THE VENUES YET.  THE VENUE NAMES ARE NOT RELIABLE. YOU"ll WIND UP WITH A BUNCH OF DUPLICATES.
            
            # Then create/update event
            event = session.query(Event).filter_by(
                tickets_event_id=event_data['eventId']
            ).first()
            
            if not event:
                event = Event()

            # Parse dates
            event_date = datetime.fromisoformat(event_data['dateDetails']['dateTime'].replace('Z', '+00:00'))
            onsale_date = datetime.fromisoformat(event_data['dateDetails']['onsaleDate8601'].replace('Z', '+00:00'))
            offsale_date = datetime.fromisoformat(event_data['dateDetails']['offsaleDate8601'].replace('Z', '+00:00'))
            
            # Update event fields
            event.tickets_event_id = event_data['eventId']
            #event.venue_id = venue.id
            event.name = event_data['description']
            event.publicSynopsis = event_data.get('publicSynopsis', '')
            event.event_date = event_date
            event.onsale_date = onsale_date
            event.offsale_date = offsale_date
            event.schedule_id = schedule.id
            event.status = 'scheduled'  #determines if the event will be monitored or not
            
            if not event.id:
                logger.info(f"Creating new event: {event.name}")
                session.add(event)
            
            session.commit()
            logger.info(f"Successfully processed event: {event.name}")
            
        except Exception as e:
            session.rollback()
            logger.error(f"Error processing event {event_data.get('description')}: {str(e)}")
            logger.error(traceback.format_exc())
            continue

def process_schedule_list(engine, agency_org_ids):
    all_schedule_data = []
    with Session(engine) as session:
        try:
            # First create/update all schedule entries
            schedules = {}  # Dictionary to store schedule objects by agency
            for agency, org_id in agency_org_ids:
                # Check if schedule exists
                schedule = session.query(Schedule).filter_by(
                    agency=agency,
                    org_id=org_id
                ).first()

                if not schedule:
                    schedule = Schedule(
                        agency=agency,
                        org_id=org_id,
                        active=True
                    )
                    session.add(schedule)
                    logger.info(f"Created new schedule entry for {agency}")
                else:
                    logger.info(f"Found existing schedule for {agency}")
                    
                schedules[agency] = schedule  # Store schedule object for later use
                
            # Commit schedules before fetching events
            session.commit()

            # Now fetch events for each schedule
            for agency, org_id in agency_org_ids:
                try:
                    schedule = schedules[agency]  # Get the schedule object we stored
                    
                    params = {
                        'orgId': org_id,
                        'agency': agency,
                    }
                    try:
                        schedule_xml = requests.get(
                            'https://mpv.tickets.com/api/pvodc/v1/eventschedule/', 
                            params=params,
                            headers=headers,
                            cookies=cookies,
                            proxies=proxies,
                            verify=False,  # Sometimes needed with proxies
                            timeout=30
                        )
                        logger.debug(f"Request made through proxy for {agency}")
                        
                    except RequestException as e:
                        logger.error(f"Proxy request failed for {agency}: {str(e)}")
                        # Maybe try without proxy as fallback
                        try:
                            schedule_xml = requests.get(
                                'https://mpv.tickets.com/api/pvodc/v1/eventschedule/', 
                                params=params,
                                headers=headers,
                                cookies=cookies,
                                timeout=30
                            )
                        except RequestException as e:
                            logger.error(f"Direct request also failed for {agency}: {str(e)}")
                            continue
                    
                    logger.debug(f"Event XML Response Status for {agency}: {schedule_xml.status_code}")
                    logger.info(f"Event XML Response for {agency}: {schedule_xml.text}")
                    if schedule_xml.status_code == 200:
                        schedule_data = schedule_xml.json()
                        if schedule_data.get('eventSchedule', {}).get('events'):
                            # Add schedule reference to each event
                            for event in schedule_data['eventSchedule']['events']:
                                event['agency'] = agency
                                event['org_id'] = org_id
                                event['schedule_id'] = schedule.id
                            all_schedule_data.extend(schedule_data['eventSchedule']['events'])
                            logger.info(f"Successfully retrieved {len(schedule_data['eventSchedule']['events'])} events for {agency}")
                        else:
                            logger.warning(f"No events found for {agency}")
                    else:
                        logger.error(f"Failed to get data for {agency}. Status code: {schedule_xml.status_code}")
                        
                    # Update last_check timestamp
                    schedule.last_check = datetime.now()
                    
                    time.sleep(1)
            
                except Exception as e:
                    logger.error(f"Error processing {agency}: {str(e)}")
                    logger.error(traceback.format_exc())
                    continue
            
            # Final commit for last_check updates
            session.commit()

            logger.info(f"Total events collected: {len(all_schedule_data)}")

            # Process all collected data in the same session
            for schedule_data in all_schedule_data:
                try:
                    process_schedule_data({'eventSchedule': {'events': [schedule_data]}}, session)
                except Exception as e:
                    logger.error(f"Error processing event batch: {str(e)}")
                    logger.error(traceback.format_exc())
                    continue

        except Exception as e:
            session.rollback()
            logger.error(f"Fatal error in event processing: {str(e)}")
            logger.error(traceback.format_exc())
            raise


def update_events_from_schedules(engine):
    '''this function runs periodically and gets all the new events from the schedules in the database
    new events are added to a new_events.csv file to be reviewed by a human. 
    Ideally with an email alerting the user that there are new events to review'''

    #TODO: 
    #1. get all the schedules from the database
    #2. for each schedule, get the events from the tickets.com API
    #3. add the new events to the database

if __name__ == "__main__":   
    engine = create_engine('sqlite:///tickets.db')  # e.g. 'postgresql://user:password@localhost:5432/dbname'
   
   #initially populate the database with the following agencies
    agency_org_ids = [('FSCV_SNG_MPV',45429), ('LKLD_PLAGENCY_MPV',39189)]#, ('RIAV_PL_MPV',54529), ('SCEV_PL_MPV',54210), ('SJDV_PLAGENCY_MPV',48969), ('UDEV_PLAGENCY_MPV',53150), ('UNLV_PL_MPV',54489), ('NCAV_PL_MPV',54457), ('OHUV_PLAGENCY_MPV',50289), ('SOKV_PLAGENCY_MPV',43729), ('TATV_PLAGENCY_MPV',48149), ('ASUV_MPV',53490)]
    process_schedule_list(engine, agency_org_ids)

    #subsequently run update_events_from_schedules(engine) to get new events from the schedules in the database 

