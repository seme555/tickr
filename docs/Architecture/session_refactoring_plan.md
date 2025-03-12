# Session Management Refactoring Plan

## Summary of Issues

Our codebase has inconsistent session management with several critical issues:

1. **Inconsistent Session Handling**: We use both the context manager pattern and manual session management.
2. **Missing Session Cleanup**: Many functions don't properly close sessions, especially when errors occur.
3. **Direct Session Manipulations**: Many files call `session.commit()`, `session.rollback()`, and `session.close()` directly.
4. **Improper Error Handling**: Some code catches exceptions but doesn't clean up sessions properly.
5. **Legacy Code Issues**: The `legacy` folder has problematic session management patterns that might still be affecting the system.

## Improvements Made So Far

1. Enhanced the `db_session()` context manager in `evizent/api/data.py` to handle committing, rolling back, and closing sessions automatically.
2. Refactored `evizent/api/seats.py` to properly use the `db_session()` context manager.
3. Refactored `evizent/scripts/ingest_event_fees.py` to use the improved `db_session()`.

## Files Requiring Refactoring

The following files contain session management issues that need to be fixed:

### API Files
1. `evizent/api/venues.py` - Contains direct session.commit() calls
2. `evizent/api/seatpacks.py` - Multiple session.commit() calls throughout
3. `evizent/api/fees.py` - Direct session.commit() calls
4. `evizent/api/events.py` - Multiple session.commit() calls

### Script Files
1. `evizent/scripts/ingest_verified_datasets.py` - Manual session management
2. `evizent/scripts/verify_skybox_inventory.py` - Potential session issues
3. `evizent/scripts/sync_skybox_inventory.py` - Potential session issues
4. `evizent/scripts/update_skybox_venues.py` - Potential session issues
5. `evizent/scripts/update_scheduled_events.py` - Potential session issues
6. `evizent/scripts/update_ticket_schedules.py` - Potential session issues

### Integration Files
1. `evizent/integrations/skybox.py` - Contains session.commit() calls
2. `evizent/integrations/ticketscom/event_xml.py` - Contains session.commit() calls

### Test Files
Some test files also have session management issues that should be fixed:
1. `tests/scripts/test_verify_skybox.py`
2. `tests/integration/test_venues_integration.py`

## Refactoring Steps

For each file, follow these steps:

1. **Identify Session Management Code**:
   - Look for `session.commit()`, `session.rollback()`, and `session.close()` calls
   - Look for functions that create sessions but don't use context managers

2. **Apply Refactoring Pattern**:
   - Replace manual session management with `with db_session() as session:` context manager
   - Remove explicit commits, rollbacks, and closes within the context block
   - Ensure proper exception handling is maintained

3. **Test Each Change**:
   - After refactoring a file, run relevant tests to ensure functionality is maintained
   - Pay special attention to transactions that might span multiple operations

## Testing Strategy

After refactoring each group of files, run:
1. Unit tests for the specific components
2. Integration tests to ensure system still works end-to-end
3. Workflow tests to check multi-step operations

## Prioritization

Refactor files in this order:
1. Core API files
2. Script files 
3. Integration files
4. Test files

## Additional Recommendations

1. **Session Pooling**: Consider implementing session pooling for better performance
2. **Standardized Error Handling**: Create centralized error handling patterns
3. **Session Debug Logging**: Add logging to track session lifecycles during development
4. **Connection Monitoring**: Add monitoring to detect open connections and session leaks 