# Update Scheduled Seatmaps Regression Test Data

This directory contains test data for the `update_scheduled_seatmaps` regression test.

## Overview

The `update_scheduled_seatmaps` workflow:
1. Gets active scheduled events from the database
2. Syncs seat maps for each event by fetching XML from TicketsCom
3. Populates seats, rows, sections, price scales, and pricing data

## Test Data Structure

This directory should contain:

- `baseline_database_state.json` - Starting state of the database before running the workflow
- `expected_database_state.json` - Expected final state after workflow completes
- `seatmap_*.xml` - Mock XML responses from TicketsCom

## Generating Test Data

### Step 1: Capture Baseline State

First, set up your database with events that have event maps but no seat map data:

```bash
# From the evizent-core directory
python -m tests.functional.test_update_scheduled_seatmaps_regression \
  --capture-baseline tests/functional/test_data/update_scheduled_seatmaps/baseline_database_state.json
```

### Step 2: Generate Expected State and XML Files

Run the workflow on a known good version to capture XML responses and final state:

```bash
# Process specific events (recommended for focused testing)
python -m tests.functional.test_update_scheduled_seatmaps_regression \
  --event-ids 15088 15089 \
  --output-dir tests/functional/test_data/update_scheduled_seatmaps

# Or process all active scheduled events
python -m tests.functional.test_update_scheduled_seatmaps_regression \
  --output-dir tests/functional/test_data/update_scheduled_seatmaps
```

This will:
- Save seat map XML files as `seatmap_{agency}_{org}_{event_id}_{seatmap_id}.xml`
- Capture the final database state as `expected_database_state.json`

## Running the Regression Test

Once you have the test data:

```bash
# Run the specific regression test
pytest tests/functional/test_update_scheduled_seatmaps_regression.py::TestUpdateScheduledSeatmapsRegression::test_update_scheduled_seatmaps_baseline_comparison -v

# Or run all workflow tests
pytest -m workflow -v
```

## Database Tables Tracked

The test captures these database tables:

- **events** - Event records
- **venues** - Venue information  
- **sections** - Seating sections
- **rows** - Seat rows within sections
- **seats** - Individual seats with coordinates and pricing
- **buyer_types** - Pricing tiers (full price, discounts, etc.)
- **price_scales** - Pricing structures
- **prices** - Actual prices by buyer type and price scale
- **seat_maps** - Seat map metadata

## Example XML Files

Seat map XML files follow this naming pattern:
- `seatmap_RSXV_CONCERTS_MPV_49789_12345.xml` - Red Sox venue, concerts org, event 49789, seatmap 12345

## Debugging Failed Tests

When tests fail, they create debug files:
- `actual_state_debug.json` - Current database state for comparison
- `actual_state_sorted.json` - Sorted actual state
- `expected_state_sorted.json` - Sorted expected state

Compare these files to understand what changed in the workflow.

## Notes

- Seat map data can be large - tests focus on structural correctness rather than exact seat counts
- XML files contain real venue layouts so coordinate data should be realistic
- Price data includes both base prices and all-in prices with fees 