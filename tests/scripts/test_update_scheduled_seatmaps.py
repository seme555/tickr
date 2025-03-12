"""
Unit tests for update_scheduled_seatmaps script
"""

import pytest
from unittest.mock import patch, MagicMock
from evizent.scripts.update_scheduled_seatmaps import update_scheduled_seatmaps


class TestUpdateScheduledSeatmapsScript:
    """Test the update_scheduled_seatmaps script functionality"""
    
    @patch('evizent.api.seats.sync_seat_maps')
    @patch('evizent.api.events.get_active_scheduled_events')
    def test_update_scheduled_seatmaps_with_event_ids(self, mock_get_events, mock_sync_seat_maps):
        """Test update_scheduled_seatmaps with specific event IDs"""
        # Mock the event data
        mock_events = [
            {
                'event_id': 1,
                'tickets_event_id': 12345,
                'agency': 'RSXV',
                'org_id': 'CONCERTS_MPV'
            },
            {
                'event_id': 2,
                'tickets_event_id': 12346,
                'agency': 'RSXV',
                'org_id': 'CONCERTS_MPV'
            }
        ]
        mock_get_events.return_value = mock_events
        
        # Call the function
        result = update_scheduled_seatmaps(event_ids=['12345', '12346'])
        
        # Verify the calls
        mock_get_events.assert_called_once_with(event_ids=['12345', '12346'], full_price_only=False)
        mock_sync_seat_maps.assert_called_once_with(mock_events, called_by_sync_skybox=False)
        
        # Verify the result
        assert result == "Updated 2 events"
    
    @patch('evizent.api.seats.sync_seat_maps')
    @patch('evizent.api.events.get_active_scheduled_events')
    def test_update_scheduled_seatmaps_no_event_ids(self, mock_get_events, mock_sync_seat_maps):
        """Test update_scheduled_seatmaps without specific event IDs (all events)"""
        # Mock the event data
        mock_events = [
            {
                'event_id': 1,
                'tickets_event_id': 12345,
                'agency': 'RSXV',
                'org_id': 'CONCERTS_MPV'
            },
            {
                'event_id': 2,
                'tickets_event_id': 12346,
                'agency': 'FSCV',
                'org_id': 'SNG_MPV'
            },
            {
                'event_id': 3,
                'tickets_event_id': 12347,
                'agency': 'RSXV',
                'org_id': 'CONCERTS_MPV'
            }
        ]
        mock_get_events.return_value = mock_events
        
        # Call the function
        result = update_scheduled_seatmaps()
        
        # Verify the calls
        mock_get_events.assert_called_once_with(event_ids=None, full_price_only=False)
        mock_sync_seat_maps.assert_called_once_with(mock_events, called_by_sync_skybox=False)
        
        # Verify the result
        assert result == "Updated 3 events"
    
    @patch('evizent.api.seats.sync_seat_maps')
    @patch('evizent.api.events.get_active_scheduled_events')
    def test_update_scheduled_seatmaps_full_price_only(self, mock_get_events, mock_sync_seat_maps):
        """Test update_scheduled_seatmaps with full_price_only filter"""
        # Mock the event data
        mock_events = [
            {
                'event_id': 1,
                'tickets_event_id': 12345,
                'agency': 'RSXV',
                'org_id': 'CONCERTS_MPV'
            }
        ]
        mock_get_events.return_value = mock_events
        
        # Call the function with full_price_only=True
        result = update_scheduled_seatmaps(full_price_only=True)
        
        # Verify the calls
        mock_get_events.assert_called_once_with(event_ids=None, full_price_only=True)
        mock_sync_seat_maps.assert_called_once_with(mock_events, called_by_sync_skybox=False)
        
        # Verify the result
        assert result == "Updated 1 events"
    
    @patch('evizent.api.seats.sync_seat_maps')
    @patch('evizent.api.events.get_active_scheduled_events')
    def test_update_scheduled_seatmaps_no_events(self, mock_get_events, mock_sync_seat_maps):
        """Test update_scheduled_seatmaps when no events are found"""
        # Mock empty event data
        mock_get_events.return_value = []
        
        # Call the function
        result = update_scheduled_seatmaps()
        
        # Verify the calls
        mock_get_events.assert_called_once_with(event_ids=None, full_price_only=False)
        mock_sync_seat_maps.assert_called_once_with([], called_by_sync_skybox=False)
        
        # Verify the result
        assert result == "Updated 0 events"
    
    @patch('evizent.api.seats.sync_seat_maps')
    @patch('evizent.api.events.get_active_scheduled_events')
    def test_update_scheduled_seatmaps_sync_error(self, mock_get_events, mock_sync_seat_maps):
        """Test update_scheduled_seatmaps when sync_seat_maps raises an exception"""
        # Mock the event data
        mock_events = [
            {
                'event_id': 1,
                'tickets_event_id': 12345,
                'agency': 'RSXV',
                'org_id': 'CONCERTS_MPV'
            }
        ]
        mock_get_events.return_value = mock_events
        
        # Mock sync_seat_maps to raise an exception
        mock_sync_seat_maps.side_effect = Exception("Sync failed")
        
        # Call the function and expect an exception
        with pytest.raises(Exception, match="Sync failed"):
            update_scheduled_seatmaps()
        
        # Verify the calls
        mock_get_events.assert_called_once_with(event_ids=None, full_price_only=False)
        mock_sync_seat_maps.assert_called_once_with(mock_events, called_by_sync_skybox=False)
    
    @patch('evizent.api.seats.sync_seat_maps')
    @patch('evizent.api.events.get_active_scheduled_events')
    def test_update_scheduled_seatmaps_empty_event_ids(self, mock_get_events, mock_sync_seat_maps):
        """Test update_scheduled_seatmaps with empty event_ids list"""
        # Mock empty event data
        mock_get_events.return_value = []
        
        # Call the function with empty event_ids
        result = update_scheduled_seatmaps(event_ids=[])
        
        # Verify the calls
        mock_get_events.assert_called_once_with(event_ids=[], full_price_only=False)
        mock_sync_seat_maps.assert_called_once_with([], called_by_sync_skybox=False)
        
        # Verify the result
        assert result == "Updated 0 events" 