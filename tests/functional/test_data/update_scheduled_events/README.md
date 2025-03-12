# Update Scheduled Events Regression Test Data

This directory contains test data for the `test_update_scheduled_events_regression.py` test.

## Directory Structure

```
test_data/update_scheduled_events/
├── README.md                           # This file
├── expected_database_state.json        # Expected final database state
├── schedules_FSCV_SNG_MPV_45429_mpv.json    # Mocked schedules API response
├── schedules_RSXV_CONCERTS_MPV_49789_mlb.json # Mocked schedules API response  
├── eventmap_FSCV_SNG_MPV_45429_15088.xml     # Mocked event map XML
├── seatmap_FSCV_SNG_MPV_45429_15088_12345.xml # Mocked seat map XML
└── actual_state_debug.json             # Generated during test failures
```

## File Naming Convention

### Schedules API Responses
- Format: `schedules_{agency}_{org_id}_{subdomain}.json`
- Example: `schedules_FSCV_SNG_MPV_45429_mpv.json`

### Event Map XML Files  
- Format: `eventmap_{agency}_{org_id}_{event_id}.xml`
- Example: `eventmap_FSCV_SNG_MPV_45429_15088.xml`

### Seat Map XML Files
- Format: `seatmap_{agency}_{org_id}_{event_id}_{seatmap_id}.xml`
- Example: `seatmap_FSCV_SNG_MPV_45429_15088_12345.xml`

## Creating Test Data

To create baseline test data from a known good run:

```bash
cd tests/functional
python test_update_scheduled_events_regression.py --event-ids 15088 --output-dir test_data/update_scheduled_events
```

This will:
1. Run the workflow with real API calls
2. Capture all API responses (schedules JSON, event maps XML, seat maps XML)
3. Capture the final database state
4. Save everything to the specified directory

## Running the Test

The test will:
1. Mock all TicketsCom API calls using the saved responses
2. Run the `update_scheduled_events` workflow
3. Compare the final database state to the expected baseline
4. Fail if there are any differences

## Workflow Steps Being Tested

1. `update_ticket_schedules()` - Gets high-level event data from schedules API
2. `events.sync_event_maps()` - Gets detailed event data from event maps API  
3. `seats.sync_seat_maps()` - Gets seat-level data from seat maps API

All three API calls are now mocked in the regression test. 