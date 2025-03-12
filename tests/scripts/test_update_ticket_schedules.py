import pytest
from unittest.mock import patch, MagicMock
from evizent.scripts.update_ticket_schedules import update_ticket_schedules


@pytest.mark.workflow
def test_update_ticket_schedules_workflow(mock_ticketscom_client):
    """
    Test the update_ticket_schedules workflow.
    This is a workflow test that mocks the integration responses.
    """
    # Mock the ticketscom client's get_scheduled_events method
    mock_ticketscom_client.get_scheduled_events.return_value = [
        {
            "eventId": "123",
            "description": "Test Event",
            "dateDetails": {
                "dateTime": "2025-04-01T19:00:00Z",
                "onsaleDate8601": "2025-03-01T10:00:00Z",
                "offsaleDate8601": "2025-04-01T19:00:00Z"
            }
        }
    ]
    
    # Mock the transform_event method
    mock_ticketscom_client.transform_event.return_value = {
        "tickets_event_id": "123",
        "name": "Test Event",
        "event_date": "2025-04-01T19:00:00Z",
        "onsale_date": "2025-03-01T10:00:00Z",
        "offsale_date": "2025-04-01T19:00:00Z",
        "status": "scheduled"
    }
    
    # Mock the events.load_event_data function
    with patch("evizent.api.events.load_event_data") as mock_load_event_data:
        # Call the workflow function
        result = update_ticket_schedules()
        
        # Verify that load_event_data was called with the subdomain parameter
        calls = mock_load_event_data.call_args_list
        for call in calls:
            args, kwargs = call
            assert 'subdomain' in kwargs or len(args) >= 4, "Subdomain not passed to load_event_data"

        # Verify the workflow called the expected functions
        mock_ticketscom_client.get_scheduled_events.assert_called()
        mock_load_event_data.assert_called()
        
        # Verify the result
        assert "✅ Workflow complete" in result


@pytest.mark.workflow
def test_update_ticket_schedules_workflow_with_error(mock_ticketscom_client):
    """
    Test the update_ticket_schedules workflow when there's an error.
    This is a workflow test that mocks the integration responses.
    """
    # Mock the ticketscom client's get_scheduled_events method to raise an exception
    mock_ticketscom_client.get_scheduled_events.side_effect = Exception("Test error")
    
    # Call the workflow function
    result = update_ticket_schedules()
    
    # Verify the workflow called the expected functions
    mock_ticketscom_client.get_scheduled_events.assert_called()
    
    # Verify the result
    assert "Error" in result
    assert "Test error" in result
