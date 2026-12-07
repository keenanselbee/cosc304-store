"""Response formatting must not keep the auction's SQL read lock alive."""
from unittest.mock import patch

from auction_sql_fixture import SqlAuctionCase
from gruk.auction import sql_backend as backend
from gruk.database.connection import get_connection, close_connection


class StateSnapshotTests(SqlAuctionCase):
    def test_formatting_releases_room_lock_and_uses_the_copied_snapshot(self):
        self.open_round()
        original = backend.sql_presentation.dialogue_state
        before = backend.get_room_state(self.alice)
        calls = []

        def after_snapshot(lot):
            connection = get_connection()
            cursor = None
            try:
                cursor = connection.cursor()
                # This independent writer times out if formatting still owns
                # the original shared room lock. Only the fixture is changed.
                cursor.execute('SET LOCK_TIMEOUT 100')
                cursor.execute('UPDATE auction_room SET revision=revision+1 WHERE eventId=?', self.event)
                connection.commit()
                calls.append(True)
            finally:
                close_connection(connection, cursor)
            return original(lot)

        with patch.object(backend.sql_presentation, 'dialogue_state', side_effect=after_snapshot):
            state = backend.get_room_state(self.alice)
        self.assertEqual(calls, [True])
        state.pop('server_time'); before.pop('server_time')
        self.assertEqual(state, before, 'The copied response must not mix in a later writer')
        self.assertEqual(backend.get_room_state(self.alice)['revision'], before['revision'] + 1)
        self.assertNotIn('admin', state)
