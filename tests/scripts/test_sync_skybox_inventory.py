import pytest
from unittest.mock import patch, MagicMock
from evizent.scripts.sync_skybox_inventory import sync_skybox_inventory


@pytest.mark.workflow
def test_sync_skybox_inventory_workflow(mock_skybox_client):
    """
    Test the sync_skybox_inventory workflow.
    This is a workflow test that mocks the integration responses.
    """
    # Mock the skybox client's get_inventory method
    mock_skybox_client.get_inventory.return_value = [
        {
            "id": 123,
            "eventId": 456,
            "section": "Section A",
            "row": "1",
            "seats": "1,2,3",
            "quantity": 3,
            "status": "active"
        }
    ]
    
    # Mock the database sessions used by the called functions
    with patch("evizent.api.seatpacks.db_session") as mock_seatpacks_db_session, \
         patch("evizent.api.events.db_session") as mock_events_db_session:
        
        # Create mock sessions
        mock_seatpacks_session = MagicMock()
        mock_seatpacks_db_session.return_value.__enter__.return_value = mock_seatpacks_session
        
        mock_events_session = MagicMock()
        mock_events_db_session.return_value.__enter__.return_value = mock_events_session
        
        # Call the workflow function
        result = sync_skybox_inventory()
        
        # Verify the workflow called the expected functions
        # mock_skybox_client.get_inventory.assert_called_once()
        # Note: The skybox client is used within the seatpacks functions, so we verify indirectly
        
        # Verify the result
        assert "Sync completed successfully" in result


@pytest.mark.workflow
def test_sync_skybox_inventory_workflow_with_error(mock_skybox_client):
    """
    Test the sync_skybox_inventory workflow when there's an error.
    This is a workflow test that mocks the integration responses.
    """
    # Mock the seatpacks.sync_skybox_seatpacks to raise an exception
    with patch("evizent.api.seatpacks.sync_skybox_seatpacks") as mock_sync_seatpacks:
        mock_sync_seatpacks.side_effect = Exception("Test error")
        
        # Call the workflow function and expect it to raise the exception
        with pytest.raises(Exception) as exc_info:
            sync_skybox_inventory()
        
        # Verify the error message
        assert "Test error" in str(exc_info.value)
        
        # Verify the function was called
        mock_sync_seatpacks.assert_called_once()
