# Test Logging Guide

This document explains how to use the logging features when running functional tests.

## Automatic Log File Creation

When you run the regression tests, logs are automatically saved to timestamped files in the `logs/` directory.

### Test Script Logs

When running the test script directly:
```bash
python tests/functional/test_update_scheduled_events_regression.py --output-dir /path/to/output
```

Logs are saved to:
```
logs/test_update_scheduled_events_regression/YYYY-MM-DD_HH-MM-SS.log
```

### Pytest Logs

When running via pytest:
```bash
pytest tests/functional/test_update_scheduled_events_regression.py::TestUpdateScheduledEventsRegression::test_update_scheduled_events_baseline_comparison -v
```

Logs appear in the console output and are also saved to:
```
logs/test_update_scheduled_events_regression/YYYY-MM-DD_HH-MM-SS.log
```

## Log File Structure

The log files contain:
- All INFO, WARNING, and ERROR messages from the test execution
- Database query results and debugging information
- Workflow step completions
- Comparison results between expected and actual database states
- File locations for debug output

## Viewing Logs

You can monitor logs in real-time using:
```bash
tail -f logs/test_update_scheduled_events_regression/2024-01-15_14-30-25.log
```

Or view the complete log:
```bash
cat logs/test_update_scheduled_events_regression/2024-01-15_14-30-25.log
```

## Log Rotation

Logs are automatically rotated when they exceed 10MB, with up to 5 backup files retained.

## Debugging Test Failures

When tests fail:
1. Check the console output for immediate error information
2. Review the detailed log file for complete execution trace
3. Look for the `actual_state_debug.json` file mentioned in error messages
4. Compare the log timestamps with the test execution to understand the sequence of events

## Log Levels

- **INFO**: Normal workflow progress and results
- **WARNING**: Non-critical issues that don't stop execution
- **ERROR**: Critical problems that cause test failures
- **DEBUG**: Detailed execution information (use `LOG_LEVEL=DEBUG` environment variable)

## Environment Variables

You can control logging behavior with:
- `LOG_LEVEL`: Set to DEBUG, INFO, WARNING, or ERROR
- `LOG_FORMAT`: Customize the log message format

Example:
```bash
LOG_LEVEL=DEBUG pytest tests/functional/test_update_scheduled_events_regression.py -v
``` 