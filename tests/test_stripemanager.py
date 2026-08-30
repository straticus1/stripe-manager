import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import stripemanager


def obj(**kwargs):
    return SimpleNamespace(**kwargs)


class ParsingTests(unittest.TestCase):
    def test_false_filter_is_actually_false(self):
        self.assertFalse(stripemanager.parse_bool('false'))
        self.assertFalse(stripemanager.parse_bool('0'))
        self.assertTrue(stripemanager.parse_bool('yes'))

    def test_output_options_can_follow_nested_command(self):
        argv = [
            'customer', 'get', 'cus_123', '--output-format', 'json',
            '--output-file=result.json',
        ]
        self.assertEqual(
            stripemanager.normalize_global_options(argv),
            ['--output-format', 'json', '--output-file=result.json', 'customer', 'get', 'cus_123'],
        )

    def test_main_passes_normalized_values_to_command(self):
        seen = {}

        def fake_list(args):
            seen.update(vars(args))

        with patch.object(stripemanager, 'list_products', fake_list):
            result = stripemanager.main([
                'products', 'list', '--active', 'false', '--limit', '5',
                '-os', 'json', '-o', 'products.json',
            ])

        self.assertEqual(result, 0)
        self.assertIs(seen['active'], False)
        self.assertEqual(seen['limit'], 5)
        self.assertEqual(seen['output_format'], 'json')
        self.assertEqual(seen['output_file'], 'products.json')

    def test_transactions_alias_uses_balance_transaction_command(self):
        seen = {}

        def fake_list(args):
            seen.update(vars(args))

        with patch.object(stripemanager, 'list_balance_transactions', fake_list):
            result = stripemanager.main(['transactions', '--type', 'charge', '--limit', '10'])

        self.assertEqual(result, 0)
        self.assertEqual(seen['type'], 'charge')
        self.assertEqual(seen['limit'], 10)

    def test_checkup_command_is_available(self):
        seen = {}

        def fake_checkup(args):
            seen.update(vars(args))

        with patch.object(stripemanager, 'get_checkup', fake_checkup):
            result = stripemanager.main(['checkup', '--limit', '25'])

        self.assertEqual(result, 0)
        self.assertEqual(seen['limit'], 25)


class SerializationTests(unittest.TestCase):
    @patch.dict(os.environ, {'STRIPE_API_KEY': 'rk_live_redacted'}, clear=True)
    def test_api_key_context_reports_mode_without_exposing_key(self):
        self.assertEqual(
            stripemanager.api_key_context(),
            {'mode': 'live', 'key_type': 'restricted'},
        )

    def test_account_status_surfaces_blocking_requirements(self):
        account = obj(
            id='acct_123',
            country='US',
            default_currency='usd',
            type='standard',
            details_submitted=True,
            charges_enabled=False,
            payouts_enabled=True,
            capabilities={'card_payments': 'inactive'},
            business_profile=obj(name='Example Co'),
            requirements=obj(
                disabled_reason='requirements.past_due',
                current_deadline=1_700_000_000,
                currently_due=['company.tax_id'],
                eventually_due=[],
                past_due=['company.tax_id'],
                pending_verification=[],
                errors=[obj(requirement='company.tax_id', code='invalid_value', reason='Invalid')],
            ),
        )

        result = stripemanager.serialize_account_status(account)

        self.assertEqual(result['health'], 'action_required')
        self.assertFalse(result['charges_enabled'])
        self.assertEqual(result['requirements']['past_due'], ['company.tax_id'])
        self.assertEqual(result['requirements']['errors'][0]['code'], 'invalid_value')

    def test_missing_optional_account_fields_do_not_crash(self):
        result = stripemanager.serialize_account_status(obj(id='acct_restricted'))
        self.assertEqual(result['health'], 'unknown')
        self.assertEqual(result['requirements']['current_deadline'], 'N/A')

    def test_zero_amount_is_visible(self):
        self.assertEqual(stripemanager.format_amount(0, 'usd'), '0.00 USD')


class OverviewTests(unittest.TestCase):
    @patch.dict(os.environ, {'STRIPE_API_KEY': 'sk_test_redacted'}, clear=True)
    def test_overview_continues_when_one_permission_is_missing(self):
        args = obj(limit=3, output_format='json', output_file=None)
        list_result = obj(data=[], has_more=False)
        captured = {}

        with patch.object(
            stripemanager.stripe.Account, 'retrieve', side_effect=RuntimeError('forbidden')
        ), patch.object(
            stripemanager.stripe.Balance, 'retrieve', return_value=obj(available=[], pending=[])
        ), patch.object(
            stripemanager.stripe.Product, 'list', return_value=list_result
        ), patch.object(
            stripemanager.stripe.Price, 'list', return_value=list_result
        ), patch.object(
            stripemanager.stripe.Subscription, 'list', return_value=list_result
        ), patch.object(
            stripemanager.stripe.Invoice, 'list', return_value=list_result
        ), patch.object(
            stripemanager.stripe.PaymentIntent, 'list', return_value=list_result
        ), patch.object(
            stripemanager.stripe.Dispute, 'list', return_value=list_result
        ), patch.object(
            stripemanager.stripe.WebhookEndpoint, 'list', return_value=list_result
        ), patch.object(
            stripemanager, 'output_result', side_effect=lambda data, *_: captured.update(data)
        ):
            stripemanager.get_overview(args)

        self.assertFalse(captured['account']['available'])
        self.assertTrue(captured['balance']['available'])
        self.assertTrue(captured['catalog']['available'])


class CheckupTests(unittest.TestCase):
    @patch.dict(os.environ, {'STRIPE_API_KEY': 'rk_live_redacted'}, clear=True)
    def test_checkup_surfaces_card_and_dispute_actions(self):
        args = obj(limit=10, output_format='json', output_file=None)
        account = obj(
            id='acct_123', country='US', default_currency='usd', type='standard',
            details_submitted=True, charges_enabled=True, payouts_enabled=True,
            capabilities={'card_payments': 'inactive'}, business_profile=obj(name='Example'),
            requirements=obj(
                disabled_reason=None, current_deadline=None, currently_due=[], eventually_due=[],
                past_due=[], pending_verification=[], errors=[],
            ),
        )
        empty = obj(data=[], has_more=False)
        dispute = obj(
            id='dp_123', status='needs_response',
            evidence_details=obj(due_by=1_700_000_000),
        )
        captured = {}

        with patch.object(
            stripemanager.stripe.Account, 'retrieve', return_value=account
        ), patch.object(
            stripemanager.stripe.PaymentIntent, 'list', return_value=empty
        ), patch.object(
            stripemanager.stripe.Subscription, 'list', return_value=empty
        ), patch.object(
            stripemanager.stripe.Invoice, 'list', return_value=empty
        ), patch.object(
            stripemanager.stripe.Dispute, 'list', return_value=obj(data=[dispute], has_more=False)
        ), patch.object(
            stripemanager.stripe.WebhookEndpoint, 'list', return_value=empty
        ), patch.object(
            stripemanager, 'output_result', side_effect=lambda data, *_: captured.update(data)
        ):
            stripemanager.get_checkup(args)

        checks = {check['id']: check for check in captured['checks']}
        self.assertEqual(captured['mode'], 'live')
        self.assertEqual(captured['overall'], 'action_required')
        self.assertEqual(checks['charges']['status'], 'pass')
        self.assertEqual(checks['card_payments']['status'], 'action_required')
        self.assertEqual(checks['disputes']['status'], 'action_required')


if __name__ == '__main__':
    unittest.main()
