"""Only SQL can provide bidding; showcase cannot start an auction backend."""
import os
import unittest
from unittest.mock import patch

from flask import Flask
from gruk.auction import sql_backend
from gruk.auction.contracts import AuctionError
from gruk.auction.runtime import configure_auction


class BackendBoundaryTests(unittest.TestCase):
    def test_balance_adjustment_rejects_wrong_action(self):
        with self.assertRaises(AuctionError) as caught:
            sql_backend.adjust_auction_balances(dict(id='customer:1'), {})
        self.assertEqual(caught.exception.code, 'invalid_input')

    def test_basic_sql_launcher_uses_sql_and_showcase_has_no_backend(self):
        for mode in ('sql', 'showcase'):
            app = Flask(__name__)
            app.config['PRODUCTION'] = False
            with patch.dict(os.environ, AUCTION_BACKEND=mode, GRUK_SQL_LAUNCHER='1'):
                configure_auction(app)
            if mode == 'sql':
                self.assertIs(app.extensions['auction_backend'], sql_backend)
            else:
                self.assertNotIn('auction_backend', app.extensions)

    def test_retired_or_unknown_backend_and_unapproved_sql_start_are_rejected(self):
        for mode, production in [('rehearsal', False), ('rehearsal', True), ('typo', False),
                                 ('sql', False), ('sql', True)]:
            app = Flask(__name__)
            app.config['PRODUCTION'] = production
            with self.subTest(mode=mode, production=production), patch.dict(
                    os.environ, AUCTION_BACKEND=mode, GRUK_SQL_LAUNCHER='0', DB_USER='sa'):
                with self.assertRaises(ValueError):
                    configure_auction(app)
                self.assertNotIn('auction_backend', app.extensions)
