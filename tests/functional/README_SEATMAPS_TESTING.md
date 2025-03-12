# Seatmaps Regression Testing

This document explains the complete regression testing setup for the `update_scheduled_seatmaps` workflow.

## What Was Created

We've established a comprehensive testing framework for the `update_scheduled_seatmaps` script that includes:

### 1. Functional Regression Test
- **File**: `tests/functional/test_update_scheduled_seatmaps_regression.py`
- **Purpose**: Full end-to-end workflow testing with mocked external services
- **Pattern**: "Golden master" approach - compare final database state to known good baseline

### 2. Unit Test
- **File**: `tests/scripts/test_update_scheduled_seatmaps.py`
- **Purpose**: Test the script's logic and error handling in isolation
- **Pattern**: Mock all dependencies and verify function calls

### 3. Test Data Infrastructure
- **Directory**: `tests/functional/test_data/update_scheduled_seatmaps/`
- **Contents**: Baseline states, expected states, and mocked XML responses
- **Documentation**: Comprehensive README and logging guide

## Quick Start

### 1. Set Up Test Data

First, prepare your database with events that have event maps but need seatmaps:

```bash
# Capture baseline state (before seatmaps are processed)
cd projects/evizent-core
python -m tests.functional.test_update_scheduled_seatmaps_regression \
  --capture-baseline tests/functional/test_data/update_scheduled_seatmaps/baseline_database_state.json
```

### 2. Generate Expected Results

Run the workflow on a known good version to capture XML responses and final state:

```bash
# For specific events (recommended)
python -m tests.functional.test_update_scheduled_seatmaps_regression \
  --event-ids 15088 15089 \
  --output-dir tests/functional/test_data/update_scheduled_seatmaps

# Or for all active events
python -m tests.functional.test_update_scheduled_seatmaps_regression \
  --output-dir tests/functional/test_data/update_scheduled_seatmaps
```

### 3. Run the Regression Test

```bash
# Test the workflow
pytest tests/functional/test_update_scheduled_seatmaps_regression.py -v

# Or run all workflow tests
pytest -m workflow -v
```

## How It Works

### Workflow Under Test

The `update_scheduled_seatmaps` script:
1. Gets active scheduled events from database
2. For each event, fetches seat map XML from TicketsCom  
3. Processes XML to populate database tables:
   - `seats` - Individual seats with coordinates
   - `rows` - Seat rows within sections
   - `sections` - Seating sections (updated with capacity)
   - `price_scales` - Pricing structures
   - `prices` - Actual pricing by buyer type
   - `seat_maps` - Seat map metadata

### Test Architecture

```
[Baseline DB State] → [Run Workflow] → [Compare Final State]
                           ↓
                    [Mock XML Responses]
```

1. **Restore Baseline**: Database set to known starting state
2. **Mock Integrations**: TicketsCom XML responses from saved files
3. **Run Workflow**: Execute `update_scheduled_seatmaps()`
4. **Capture Results**: Database state after workflow completes
5. **Compare**: Verify final state matches expected results

### File Structure

```
tests/functional/test_data/update_scheduled_seatmaps/
├── README.md                           # Usage instructions
├── baseline_database_state.json        # Starting database state
├── expected_database_state.json        # Expected final state
├── seatmap_RSXV_CONCERTS_MPV_49789_12345.xml  # Mock XML responses
├── seatmap_RSXV_CONCERTS_MPV_49789_12346.xml
├── expected_state_sorted.json          # Generated during test
├── actual_state_sorted.json            # Generated during test
└── actual_state_latest.json            # Generated during test
```

## Key Features

### 1. Comprehensive Database Coverage
Tracks all relevant tables:
- Core entities: events, venues, sections, seats, rows
- Pricing: buyer_types, price_scales, prices
- Metadata: seat_maps

### 2. Robust Sorting & Comparison
- Consistent sorting logic prevents false failures
- Type-safe comparisons handle mixed data types
- Detailed difference reporting for debugging

### 3. Extensive Logging
- Timestamped log files for each test run
- Detailed workflow execution tracking
- Database state summaries for verification

### 4. Capture Tools
- CLI tools to generate baseline and expected states
- XML response capture from live integrations
- Automatic sorting and formatting

## Benefits

### 1. Regression Detection
- Catches unintended changes to seat map processing
- Verifies pricing calculations remain accurate
- Ensures seat coordinate processing is stable

### 2. Refactoring Confidence
- Safe to modify internal implementation
- Comprehensive coverage of edge cases
- Fast feedback on changes

### 3. Documentation
- Test data serves as examples of real workflows
- Clear logging shows expected behavior
- Debugging tools for failed tests

## Example Workflow

1. **Developer makes changes** to seat map processing logic
2. **Test runs automatically** in CI/CD pipeline
3. **If test fails**, developer gets:
   - Detailed diff of database changes
   - Log files showing exactly what changed
   - Sorted comparison files for manual review
4. **Developer can**:
   - Fix the bug if change was unintended
   - Update expected state if change was intentional
   - Add new test cases for edge cases

## Maintenance

### Updating Test Data

When the expected behavior changes legitimately:

```bash
# Regenerate expected state with new correct behavior
python -m tests.functional.test_update_scheduled_seatmaps_regression \
  --event-ids 15088 \
  --output-dir tests/functional/test_data/update_scheduled_seatmaps
```

### Adding New Test Cases

For new event types or edge cases:

1. Set up database with the new scenario
2. Capture baseline state
3. Run workflow to capture expected behavior
4. Add to existing test or create new test method

## Integration with Existing Tests

This complements the existing test suite:

- **Unit tests** (`tests/scripts/`) - Test function logic
- **Integration tests** (`tests/integration/`) - Test API endpoints
- **Functional tests** (`tests/functional/`) - Test complete workflows

The seatmaps regression test provides the highest level of confidence that the complete workflow behaves correctly end-to-end. 