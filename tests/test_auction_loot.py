"""Rehearsal awards remain separate and private on the existing Loot page."""
import unittest
from unittest.mock import Mock, patch

from app import app
from gruk.auction.rehearsal import RehearsalRoom


class RehearsalLootTests(unittest.TestCase):
    def test_loot_lists_only_own_escaped_awards_without_raw_image_downloads(self):
        self.check_loot('rehearsal')

    def test_basic_sql_shows_owned_artwork_without_a_deed(self):
        self.check_loot('sql')

    def check_loot(self, mode):
        room = RehearsalRoom([dict(slug='test', name='test')])
        room.results = [dict(round_id=1, winner_id='customer:12', outcome='sold',
                             charge=15, item={'name': '<b>Own sword</b>'}),
                        dict(round_id=2, winner_id='customer:12', outcome='vanished',
                             charge=0, item={'name': 'Vanished ore'}),
                        dict(round_id=3, winner_id='customer:99', outcome='sold',
                             charge=10, item={'name': 'Someone else prize'})]
        connection = Mock()
        connection.cursor.return_value.execute.return_value.fetchall.return_value = []
        winnings = room.get_winnings
        def read_winnings(actor):
            # A gallery must release its shop session before an auction read
            # checks out another session from the production pool.
            connection.close.assert_called_once()
            return winnings(actor)
        with patch.dict(app.config, AUCTION_BACKEND=mode, PRODUCTION=False), \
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
        if mode == 'sql':
            self.assertIn('src="/auction/live/winnings/1/image"', response.text)
        else:
            self.assertNotIn('/auction/live/winnings/1/image', response.text)
        self.assertNotIn('/auction/live/winnings/2/image', response.text)
        self.assertNotIn('Download image', response.text)
        self.assertIn('<strong>Vanished ore</strong>', response.text)
        self.assertIn('Vanished, not charged. No collectible.', response.text)
        self.assertIn('Paid 15 ears', response.text)
        self.assertLess(response.text.index('<h2 id="winnings">'),
                        response.text.index('<h2 id="purchases">'))
        connection.close.assert_called_once()
