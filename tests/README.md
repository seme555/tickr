# Test Structure

This directory contains tests for the Evizent Core project. The tests are organized into three categories:

## Test Categories

### Unit Tests (`tests/unit/`)

Unit tests focus on testing individual functions in isolation. These tests should:
- Test a single function or small piece of functionality
- Mock all external dependencies, including integration responses
- Be fast and not require external services
- Use the `@pytest.mark.unit` decorator

### Workflow Tests (`tests/workflow/`)

Workflow tests focus on testing the workflow scripts in `evizent/scripts/`. These tests should:
- Test the entire workflow from start to finish
- Mock integration responses but test the actual workflow logic
- Verify that the workflow correctly orchestrates the various components
- Use the `@pytest.mark.workflow` decorator

### Integration Tests (`tests/integration/`)

Integration tests focus on testing the integration with external services. These tests should:
- Test the actual integration with external services
- Not mock the integration responses
- Verify that the integration code correctly interacts with the external service
- Use the `@pytest.mark.integration_test` decorator

## Running Tests

### Running All Tests

```bash
pytest
```

### Running Only Unit Tests

```bash
pytest tests/unit/
```

### Running Only Workflow Tests

```bash
pytest tests/workflow/
```

### Running Only Integration Tests

```bash
pytest tests/integration/
```

### Running Tests Without Integration Tests

```bash
pytest -k "not integration_test"
```

### Running Tests With Integration Tests

```bash
pytest --integration
```

## Fixtures

Fixtures for mocking integration responses are defined in `conftest.py`. These fixtures should be used in unit and workflow tests to mock the integration responses.

Example:

```python
def test_some_function(mock_ticketscom_client):
    # Configure the mock
    mock_ticketscom_client.get_scheduled_events.return_value = [{"eventId": "123"}]
    
    # Call the function that uses the client
    result = some_function()
    
    # Assert the result
    assert result == expected_result
