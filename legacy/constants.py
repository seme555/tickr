import json

#This is done with .env now
#from airflow.models import Variable
#SKYBOX_API_CREDENTIALS = Variable.get("skybox_api_credentials", deserialize_json=True)

#constants for directory paths
SECTION_INGEST_FILE = "/opt/airflow/inputs/ticketscom_sections.csv"
TEMP_DIR = "/opt/airflow/outputs/temp"
OUTPUT_SECTIONS_DIR = "/opt/airflow/inputs/ticketscom/sections"
PENDING_MONITOR_TARGETS_DIR = "/opt/airflow/inputs/ticketscom/monitor_pending"
ACTIVE_MONITOR_TARGETS_DIR = "/opt/airflow/inputs/ticketscom/monitor_active"
ARCHIVE_MONITOR_TARGETS_DIR = "/opt/airflow/archive/ticketscom/monitor_archive"
PURCHASE_ORDERS_DIR = "/opt/airflow/inputs/ticketscom/skybox_purchase_orders"
EVENT_INGEST_FILE = "/opt/airflow/inputs/ingest_events.csv"
EVENT_FEES_FILE = "/opt/airflow/inputs/event_fees.csv"
SCREENSHOTS_DIR = "/opt/airflow/outputs/cushion_monitor/screenshots"
#other constants
MARKUP = 1.25 # 25% markup
MIN_MARGIN = 25 # minimum margin we can accept in dollars
EXCHANGE_FEES = 0.10 # exchange fees as a percentage