import pytest
from unittest.mock import patch, MagicMock
from evizent.scripts.update_scheduled_events import update_scheduled_events


@pytest.mark.workflow
def test_update_scheduled_events_workflow(mock_ticketscom_client, mock_zyte_responses, event_list, event_map):
    """
    Test the update_scheduled_events workflow.
    This is a workflow test that mocks the integration responses.
    """
    # Mock the events.get_scheduled_events function to return our test data
    with patch("evizent.api.events.get_scheduled_events") as mock_get_scheduled_events:
        # Set up our mock to return a list of events
        mock_get_scheduled_events.return_value = [
            {
                "event_id": "123",
                "tickets_event_id": "456",
                "agency": "FSCV_SNG_MPV",
                "org_id": "45429",
                "name": "Test Event",
                "subdomain": "mpv"
            }
        ]

        # Mock the events.sync_event_maps function
        with patch("evizent.api.events.sync_event_maps") as mock_sync_event_maps:
            # Set up our mock to return a list of events
            mock_sync_event_maps.return_value = [
                {
                    "event_id": "123",
                    "tickets_event_id": "456",
                    "agency": "FSCV_SNG_MPV",
                    "org_id": "45429",
                    "name": "Test Event",
                    "event_map_id": "789",
                    "subdomain": "mpv"
                }
            ]

            # Mock the seats.sync_seat_maps function
            with patch("evizent.api.seats.sync_seat_maps") as mock_sync_seat_maps:
                # Set up our mock to return None (it doesn't return anything)
                mock_sync_seat_maps.return_value = None

                # Call the workflow function
                result = update_scheduled_events()

                # Verify the workflow called the expected functions
                mock_get_scheduled_events.assert_called_once()
                mock_sync_event_maps.assert_called_once()
                mock_sync_seat_maps.assert_called_once()

                # Verify the result
                assert "Updated 1 events" in result


@pytest.mark.workflow
def test_update_scheduled_events_workflow_with_event_ids(mock_ticketscom_client, mock_zyte_responses):
    """
    Test the update_scheduled_events workflow with specific event IDs.
    This is a workflow test that mocks the integration responses.
    """
    # Mock the events.get_scheduled_events function to return our test data
    with patch("evizent.api.events.get_scheduled_events") as mock_get_scheduled_events:
        # Set up our mock to return a list of events
        mock_get_scheduled_events.return_value = [
            {
                "event_id": "123",
                "tickets_event_id": "456",
                "agency": "FSCV_SNG_MPV",
                "org_id": "45429",
                "name": "Test Event 1",
                "subdomain": "mpv"
            },
            {
                "event_id": "789",
                "tickets_event_id": "012",
                "agency": "FSCV_SNG_MPV",
                "org_id": "45429",
                "name": "Test Event 2",
                "subdomain": "mpv"
            },
        ]

        # Mock the events.sync_event_maps function
        with patch("evizent.api.events.sync_event_maps") as mock_sync_event_maps:
            # Set up our mock to return a list of events
            mock_sync_event_maps.return_value = [
                {
                    "event_id": "123",
                    "tickets_event_id": "456",
                    "agency": "FSCV_SNG_MPV",
                    "org_id": "45429",
                    "name": "Test Event 1",
                    "event_map_id": "789",
                    "subdomain": "mpv"
                }
            ]

            # Mock the seats.sync_seat_maps function
            with patch("evizent.api.seats.sync_seat_maps") as mock_sync_seat_maps:
                # Set up our mock to return None (it doesn't return anything)
                mock_sync_seat_maps.return_value = None

                # Call the workflow function with specific event IDs
                result = update_scheduled_events(event_ids=["456"])

                # Verify the workflow called the expected functions
                mock_get_scheduled_events.assert_called_once()
                mock_sync_event_maps.assert_called_once()
                mock_sync_seat_maps.assert_called_once()

                # Verify the result
                assert "Updated 1 events" in result
