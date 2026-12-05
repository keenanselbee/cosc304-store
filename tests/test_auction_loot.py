"""SQL Loot presentation escapes saved text and releases the shop connection."""
import unittest
from unittest.mock import Mock, patch

from app import app


class SqlLootPresentationTests(unittest.TestCase):
    def test_owned_rows_are_escaped_and_shop_connection_is_released(self):
        room = Mock()
        rows = [dict(round_id=1, award_id=10, outcome='sold', charge=15, item={'name': '<b>Own sword</b>'}),
                dict(round_id=2, outcome='vanished', charge=0, item={'name': 'Vanished ore'})]
        connection = Mock()
        connection.cursor.return_value.execute.return_value.fetchall.return_value = []
        def read_winnings(actor):
            # A gallery must release its shop session before an auction read
            # checks out another session from the production pool.
            connection.close.assert_called_once()
            self.assertEqual(actor, dict(id='customer:12'))
            return rows
        with patch.dict(app.config, AUCTION_BACKEND='sql', PRODUCTION=False), \
                patch.object(room, 'get_winnings', side_effect=read_winnings), \
                patch.dict(app.extensions, auction_backend=room), \
                patch('gruk.routes.listorder.get_connection', return_value=connection), \
                patch('gruk.routes.listorder.require_login', return_value=None), \
                patch('gruk.routes.listorder.current_user', return_value={'id': 12, 'is_admin': False}):
            response = app.test_client().get('/listorder')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('simulated bids and balances', response.text)
        self.assertIn('&lt;b&gt;Own sword&lt;/b&gt;', response.text)
        self.assertNotIn('<b>Own sword</b>', response.text)
        self.assertNotIn('Someone else prize', response.text)
        self.assertIn('src="/auction/live/awards/10/image"', response.text)
        self.assertNotIn('/auction/live/winnings/2/image', response.text)
        self.assertNotIn('Download image', response.text)
        self.assertIn('<strong>Vanished ore</strong>', response.text)
        self.assertIn('Vanished, not charged. No collectible.', response.text)
        self.assertIn('Paid 15 ears', response.text)
        self.assertLess(response.text.index('<h2 id="winnings">'),
                        response.text.index('<h2 id="purchases">'))
        connection.close.assert_called_once()
