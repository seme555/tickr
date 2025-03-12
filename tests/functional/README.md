# Functional/Regression Testing Framework

This directory contains functional tests that use the "golden master" or "snapshot" testing approach to ensure that changes to the codebase don't break existing functionality.

## Overview

The framework works by:
1. **Capturing baseline data** from a known good version of the code
2. **Mocking integrations** to return saved XML/JSON responses 
3. **Running workflows** with mocked data
4. **Comparing database states** to detect regressions

## Repository Management

### What Goes in the Repository

✅ **Always include:**
- Test files (`.py`)
- Documentation (`README.md`, `Makefile`)
- Small baseline data (`expected_database_state.json`)
- Small, anonymized XML samples

❌ **Don't include:**
- Debug files (`actual_state_debug.json`)
- Log files (`.log`)
- Temporary files
- Large XML files (use Git LFS instead)
- Sensitive data (anonymize first)

### .gitignore Setup

The repository includes appropriate `.gitignore` rules:

```bash
# Temporary test files are ignored
tests/functional/test_data/*/actual_state_debug.json
tests/functional/test_data/*/*.log

# Baseline data is tracked
tests/functional/test_data/*/expected_database_state.json ✓
```

### Large Files

If your XML files are large (>100MB), consider using Git LFS:

```bash
git lfs install
git lfs track "tests/functional/test_data/*.xml"
git add .gitattributes
```

### Sensitive Data

**Always anonymize test data:**
- Replace real customer names with "Test Customer"
- Use fake email addresses like "test@example.com"  
- Replace real venue names with "Test Venue"
- Use consistent fake IDs (12345, 67890, etc.)

## Test Structure

```
tests/functional/
├── test_update_scheduled_events_regression.py
├── test_sync_skybox_inventory_regression.py
├── test_data/
│   ├── update_scheduled_events/
│   │   ├── eventmap_agency_org_12345.xml
│   │   ├── seatmap_agency_org_12345_1001.xml
│   │   └── expected_database_state.json
│   └── sync_skybox_inventory/
│       ├── skybox_inventory.json
│       ├── eventmap_agency_org_12345.xml
│       └── expected_database_state.json
└── README.md
```

## Step-by-Step Setup

### 1. Capture Baseline Data (Known Good Version)

First, run your workflows on a known good commit to capture the "golden master" data:

#### For update_scheduled_events:

```bash
# Switch to known good commit
git checkout <known-good-commit>

# Run the capture tool with real data
cd projects/evizent-core
python tests/functional/test_update_scheduled_events_regression.py \
    --event-ids 15088 \
    --output-dir tests/functional/test_data/update_scheduled_events

# or to update all the events

python tests/functional/test_update_scheduled_events_regression.py \
    --output-dir tests/functional/test_data/update_scheduled_events

# This will create:
# - XML files for each event/seatmap
# - expected_database_state.json with final DB state


```
### For update_scheduled_seatmaps

fix venues manually

run update_skybox_venues

run ingest_verified... 



#### For sync_skybox_inventory:

```bash
# Switch to known good commit  
git checkout <known-good-commit>

# First, set up your database in the exact state you want tests to START from
# Then capture that state:
python tests/functional/test_sync_skybox_inventory_regression.py --capture-baseline tests/functional/test_data/sync_skybox_inventory/baseline_database_state.json

# Second, Capture Workflow Data
# This runs the actual sync_skybox_inventory workflow and captures:
# - Skybox inventory JSON (input)
# - XML files from TicketsCom (inputs) 
# - Final database state (expected output)
python tests/functional/test_sync_skybox_inventory_regression.py --output-dir tests/functional/test_data/sync_skybox_inventory/

# Alternatively...
# Restore database from baseline (for manual testing)  
python test_sync_skybox_inventory_regression.py --restore-baseline /path/to/baseline_database_state.json


```

### 2. Run Regression Tests

Once you have baseline data, you can run the regression tests:

```bash
# Run specific regression tests
# Now you can run the actual regression test

pytest tests/functional/test_sync_skybox_inventory_regression.py -v


#or to run the single test method, you can run something like

uv run pytest tests/functional/test_update_scheduled_events_regression.py::TestUpdateScheduledEventsRegression::test_update_scheduled_events_baseline_comparison -v

# Run all functional tests
pytest tests/functional/ -m workflow -v
```

### 3. Handling Test Failures

When tests fail, they'll create an `actual_state_debug.json` file showing what the database state actually looks like. Compare this with `expected_database_state.json` to understand what changed.

```bash
# Compare expected vs actual database states
diff tests/functional/test_data/update_scheduled_events/expected_database_state.json \
     tests/functional/test_data/update_scheduled_events/actual_state_debug.json
```

## Advanced Usage

### Custom Event IDs for Testing

Edit the test files to use your specific event IDs:

```python
# In test_update_scheduled_events_regression.py
event = Event(
    tickets_event_id=YOUR_EVENT_ID,  # Change this to match your data
    name="Test Event",
    status="scheduled",
    schedule_id=schedule.id
)
```

### Adding More Database Tables

To capture additional tables, extend the `capture_database_state()` method:

```python
def capture_database_state(self, session):
    state = {}
    
    # Add your new table
    my_table_records = session.query(MyTable).all()
    state['my_table'] = [
        {
            'id': record.id,
            'name': record.name,
            # Add other fields you want to compare
        }
        for record in my_table_records
    ]
    
    return state
```

### Debugging Integration Responses

If you need to see what XML/JSON responses are being used:

```python
# Add logging to see mocked responses
import logging
logging.basicConfig(level=logging.DEBUG)

# Or add print statements in the mock functions
def mock_get_event_maps_xml(agency, org, event_ids, subdomain):
    for event_id in event_ids:
        xml_file = test_data_dir / f"eventmap_{agency}_{org}_{event_id}.xml"
        if xml_file.exists():
            with open(xml_file, 'r') as f:
                content = f.read()
                print(f"Loading XML for event {event_id}: {len(content)} chars")
                yield str(event_id), content
```

## Workflow Integration

### CI/CD Pipeline

Add these tests to your CI pipeline:

```yaml
# .github/workflows/test.yml
- name: Run functional regression tests
  run: |
    pytest tests/functional/ -m workflow --tb=short
```

### Pre-commit Hooks

Run regression tests before major commits:

```bash
# .git/hooks/pre-commit
#!/bin/bash
pytest tests/functional/test_update_scheduled_events_regression.py --tb=short
if [ $? -ne 0 ]; then
    echo "Regression tests failed! Please review changes."
    exit 1
fi
```

## Best Practices

1. **Update baselines carefully**: Only update `expected_database_state.json` when you intentionally change functionality
2. **Use meaningful event IDs**: Choose events that exercise different code paths
3. **Test edge cases**: Capture data for events with different characteristics (different venues, buyer types, etc.)
4. **Document changes**: When updating baselines, document why in commit messages
5. **Small test sets**: Keep test datasets small and focused to make debugging easier

## Troubleshooting

### Test Data Not Found
```
pytest.skip: Expected state file not found
```
**Solution**: Run the capture tool first to generate test data.

### Database Differences
```
Database state differs from expected:
Table events: expected 1 records, got 2
```
**Solution**: Check if your code is creating extra records or modifying existing ones unexpectedly.

### Mock Not Working
```
Real API calls being made during test
```
**Solution**: Check that your mock patches are applied correctly and covering all integration points.

### Date/Time Differences
```
field event_date: expected 2024-01-01T10:00:00, got 2024-01-01T10:00:00.123456
```
**Solution**: Add date formatting or precision handling in your comparison logic.

## Contributing

When adding new functional tests:

1. Follow the same pattern as existing tests
2. Create capture tools for generating baseline data
3. Mock all external integrations
4. Focus on database state comparison
5. Add documentation for new workflows 

# HOW TO USE
# Step 1: Capture Baseline Data (Known Good Version)

# Navigate to your project
cd tests/functional

# Check current status
make status

# Capture baseline for update_scheduled_events (replace with real event IDs)
make capture-update-events EVENT_IDS='15088 12345'

# Capture baseline for sync_skybox_inventory  
make capture-skybox 

# Step 2: Run Regression Tests

# Run all functional tests
make run-tests

# Or run individual workflows
make run-update-events-test
make run-skybox-test 