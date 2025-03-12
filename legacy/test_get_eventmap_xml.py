from dotenv import load_dotenv
import os

# Load environment variables from .env file
load_dotenv()

from evizent.integrations.ticketscom.client import TicketsComClient

#https://mpv.tickets.com/?agency=FSCV_SNG_MPV&orgid=45429&eventId=30197

# First, get the event map XML
eventId = 9527653
agency = "MLB_MPV"
orgid = "8"
subdomain = "mlb"

client = TicketsComClient()
print("Fetching event map XML...")
event_xml = client.get_event_map_xml(agency, orgid, eventId, subdomain)
print(event_xml)

'''
Example response:
<seatmap_config code="ECSMAL" desc="Event Center Small Scale" display_order="0" id="5876" metadata="header{color:0x000000;fontSize:20;emphasis:b;},Links{color:0x0000ff;fontSize:14;emphasis:i;}" timestamp="3/19/2025 1:08 AM PDT">
<seatmap code="A" desc="Section A" hotspot_coords="395,240,469,241,466,496,398,496" id="10596"/>
<seatmap code="B" desc="Section B" hotspot_coords="300,241,384,240,384,496,302,495" id="10597"/>
<seatmap code="C" desc="Section C" hotspot_coords="216,241,287,241,287,494,216,496" id="10598"/>
<seatmap code="D" desc="Section D" hotspot_coords="399,170,465,171,465,195,400,195" id="10599"/>
<seatmap code="E" desc="Section E" hotspot_coords="304,170,380,170,380,195,305,195" id="10600"/>
<seatmap code="F" desc="Section F" hotspot_coords="217,168,282,167,283,195,218,195" id="10601"/>
<seatmap code="DD-GG" desc="Sections DD,EE,FF,GG" hotspot_coords="634,272,635,245,503,246,503,272|503,286,635,284,634,350,502,351|504,433,636,433,635,370,503,370|634,472,635,444,502,445,502,472" id="10603"/>
<seatmap code="LL-OO" desc="Sections LL,MM,NN,OO" hotspot_coords="48,245,49,274,179,272,179,242|48,285,180,286,180,352,48,351|47,369,180,368,180,434,48,432|46,446,179,445,178,473,46,472" id="10604"/>
<seatmap code="SS-TT" desc="Sections SS,TT" hotspot_coords="208,57,252,58,252,141,210,140|261,58,303,57,303,139,262,140" id="10606"/>
<seatmap code="UU-VV" desc="Sections UU,VV" hotspot_coords="374,57,414,57,414,138,375,138|425,56,465,56,466,139,427,139" id="10607"/>
</seatmap_config>
'''

# Now, get the seat map XML for a specific section
print("\nFetching seat map XML for section A...")
seatmapId = "10596"  # Section A
seat_xml = client.get_seat_map_xml(agency, orgid, eventId, seatmapId)
print(seat_xml)
