# Update Scheduled Seatmaps Regression Test - Logging

This document explains the logging behavior for the `update_scheduled_seatmaps` regression test.

## Log File Location

Test logs are automatically saved to timestamped files:
```
logs/test_update_scheduled_seatmaps_regression/{date}_{time}.log
```

Example: `logs/test_update_scheduled_seatmaps_regression/2024-01-15_14-30-22.log`

## Test Execution Logging

When you run the test, it logs:

1. **Test Start** - When the test begins and where logs are saved
2. **Baseline Restoration** - Loading and restoring starting database state
3. **Workflow Execution** - Running `update_scheduled_seatmaps()`
4. **State Capture** - Capturing final database state
5. **Comparison Results** - Whether expected vs actual states match

## Sample Log Output

```
2024-01-15 14:30:22,123 INFO Starting seatmaps regression test - logs saved to: logs/test_update_scheduled_seatmaps_regression/2024-01-15_14-30-22.log
2024-01-15 14:30:22,124 INFO Test data directory: /home/joeborn/projects/evizent-core/tests/functional/test_data/update_scheduled_seatmaps
2024-01-15 14:30:22,125 INFO Loading baseline database state from: baseline_database_state.json
2024-01-15 14:30:22,200 INFO ✅ Baseline database state restored
2024-01-15 14:30:22,201 INFO Running update_scheduled_seatmaps workflow...
2024-01-15 14:30:22,202 INFO Starting update_scheduled_events workflow
2024-01-15 14:30:22,203 INFO Getting active scheduled events...
2024-01-15 14:30:22,250 INFO Syncing seat maps...
2024-01-15 14:30:25,500 INFO ✅ Workflow complete
2024-01-15 14:30:25,501 INFO Workflow completed with result: Updated 2 events
2024-01-15 14:30:25,502 INFO Capturing actual database state...
2024-01-15 14:30:25,600 INFO Captured database state with 9 tables
2024-01-15 14:30:25,610 INFO Sorted expected state saved to: expected_state_sorted.json
2024-01-15 14:30:25,620 INFO Sorted actual state saved to: actual_state_sorted.json
2024-01-15 14:30:25,621 INFO 🔍 You can now manually compare these two sorted files to verify they match
2024-01-15 14:30:25,622 INFO Unsorted actual state also saved to: actual_state_latest.json
2024-01-15 14:30:25,623 INFO 📊 Database state summary (sorted):
2024-01-15 14:30:25,624 INFO   events: 2 records
2024-01-15 14:30:25,625 INFO   venues: 1 records
2024-01-15 14:30:25,626 INFO   sections: 15 records
2024-01-15 14:30:25,627 INFO   rows: 120 records
2024-01-15 14:30:25,628 INFO   seats: 2500 records
2024-01-15 14:30:25,629 INFO     First 3 seats (sorted):
2024-01-15 14:30:25,630 INFO       1. section_id=1001, row_label=A, seat_number=1
2024-01-15 14:30:25,631 INFO       2. section_id=1001, row_label=A, seat_number=2
2024-01-15 14:30:25,632 INFO       3. section_id=1001, row_label=A, seat_number=3
2024-01-15 14:30:25,633 INFO     Last seat: section_id=1015, row_label=Z, seat_number=25
2024-01-15 14:30:25,634 INFO   buyer_types: 4 records
2024-01-15 14:30:25,635 INFO   price_scales: 8 records
2024-01-15 14:30:25,636 INFO   prices: 32 records
2024-01-15 14:30:25,637 INFO   seat_maps: 2 records
2024-01-15 14:30:25,638 INFO Comparing expected vs actual database states...
2024-01-15 14:30:25,700 INFO ✅ Database states match perfectly!
2024-01-15 14:30:25,701 INFO ✅ Actual state verified and saved to: actual_state_latest.json
```

## Files Generated

The test creates several files for debugging and comparison:

1. **expected_state_sorted.json** - Expected database state with consistent sorting
2. **actual_state_sorted.json** - Actual database state with same sorting 
3. **actual_state_latest.json** - Unsorted actual state for reference
4. **actual_state_debug.json** - Created only if test fails, for debugging

## Failed Test Logging

If the test fails (database states don't match):

```
2024-01-15 14:30:25,700 ERROR Found 3 differences between expected and actual states
2024-01-15 14:30:25,701 ERROR Difference: Table seats, record 0, field price_scale_id: expected 1001, got 1002
2024-01-15 14:30:25,702 ERROR Difference: Table sections, record 2, field capacity: expected 200, got 195
2024-01-15 14:30:25,703 ERROR Difference: Table price_scales, record 1, field ref_price: expected 75.0, got 80.0
2024-01-15 14:30:25,704 ERROR Failure debug state also saved to: actual_state_debug.json
```

## Data Capture Logging

When using the CLI tools to capture test data:

```bash
# Capture baseline
python -m tests.functional.test_update_scheduled_seatmaps_regression \
  --capture-baseline tests/functional/test_data/update_scheduled_seatmaps/baseline_database_state.json

# Capture full workflow
python -m tests.functional.test_update_scheduled_seatmaps_regression \
  --event-ids 15088 \
  --output-dir tests/functional/test_data/update_scheduled_seatmaps
```

These commands also log to the same directory and show:
- Which events are being processed
- XML files being captured
- Database state being saved

## pytest Integration

The test integrates with pytest's logging system. You can control log levels:

```bash
# More verbose logging
pytest tests/functional/test_update_scheduled_seatmaps_regression.py -v -s --log-cli-level=DEBUG

# Just see the test results
pytest tests/functional/test_update_scheduled_seatmaps_regression.py -v
```

Note: Logs are always saved to files regardless of pytest log level settings. 