import pytest
from unittest.mock import patch, MagicMock
from evizent.scripts.update_skybox_venues import update_skybox_venues


@pytest.mark.workflow
def test_update_skybox_venues_workflow(mock_skybox_client):
    """
    Test the update_skybox_venues workflow.
    This is a workflow test that mocks the integration responses.
    """
    # Mock the venues.sync_skybox_venues function
    with patch("evizent.api.venues.sync_skybox_venues") as mock_sync_skybox_venues:
        # Set up our mock to return no conflicts
        mock_sync_skybox_venues.return_value = False
        
        # Call the workflow function
        result = update_skybox_venues()
        
        # Verify the workflow called the expected functions
        mock_sync_skybox_venues.assert_called_once()
        
        # Verify the result
        assert "✅ Workflow complete" in result
        assert "No conflicts found" in result


@pytest.mark.workflow
def test_update_skybox_venues_workflow_with_conflicts(mock_skybox_client):
    """
    Test the update_skybox_venues workflow when there are conflicts.
    This is a workflow test that mocks the integration responses.
    """
    # Mock the venues.sync_skybox_venues function
    with patch("evizent.api.venues.sync_skybox_venues") as mock_sync_skybox_venues:
        # Set up our mock to return conflicts
        mock_sync_skybox_venues.return_value = True
        
        # Call the workflow function
        result = update_skybox_venues()
        
        # Verify the workflow called the expected functions
        mock_sync_skybox_venues.assert_called_once()
        
        # Verify the result
        assert "✅ Workflow complete" in result
        assert "Conflicts found" in result
