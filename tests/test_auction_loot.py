"""Rehearsal awards remain separate and private on the existing Loot page."""
import unittest
from unittest.mock import Mock, patch

from app import app
from gruk.auction.rehearsal import RehearsalRoom


class RehearsalLootTests(unittest.TestCase):
    def test_loot_lists_only_own_escaped_awards_and_no_vanished_download(self):
        room = RehearsalRoom([dict(slug='test', name='test')])
        room.results = [dict(round_id=1, winner_id='customer:12', outcome='sold',
                             charge=15, item={'name': '<b>Own sword</b>'}),
                        dict(round_id=2, winner_id='customer:12', outcome='vanished',
                             charge=0, item={'name': 'Vanished ore'}),
                        dict(round_id=3, winner_id='customer:99', outcome='sold',
                             charge=10, item={'name': 'Someone else prize'})]
        connection = Mock()
        connection.cursor.return_value.execute.return_value.fetchall.return_value = []
        with patch.dict(app.config, AUCTION_BACKEND='rehearsal', PRODUCTION=False), \
                patch.dict(app.extensions, auction_backend=room), \
                patch('gruk.routes.listorder.get_connection', return_value=connection), \
                patch('gruk.routes.listorder.require_login', return_value=None), \
                patch('gruk.routes.listorder.current_user', return_value={'id': 12, 'is_admin': False}):
            response = app.test_client().get('/listorder')
        self.assertEqual(response.status_code, 200)
        self.assertIn('simulated bids and balances', response.text)
        self.assertIn('&lt;b&gt;Own sword&lt;/b&gt;', response.text)
        self.assertNotIn('Someone else prize', response.text)
        self.assertIn('/auction/live/winnings/1/image', response.text)
        self.assertNotIn('/auction/live/winnings/2/image', response.text)
        self.assertIn('Vanished ore: vanished, not charged', response.text)
        connection.close.assert_called_once()
