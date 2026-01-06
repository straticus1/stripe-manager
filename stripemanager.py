#!/usr/bin/env python3
"""
Stripe Manager CLI - A tool for L1/L2 support teams to troubleshoot
Stripe products, pricing, customers, subscriptions, and payments.
"""

import argparse
import json
import os
import sys
from datetime import datetime
from typing import Any, Optional

try:
    import stripe
except ImportError:
    print("Error: stripe package not installed. Run: pip install stripe")
    sys.exit(1)

try:
    import yaml
    YAML_AVAILABLE = True
except ImportError:
    YAML_AVAILABLE = False

# ============================================================================
# Configuration
# ============================================================================

def init_stripe():
    """Initialize Stripe with API key from environment."""
    api_key = os.environ.get('STRIPE_API_KEY') or os.environ.get('STRIPE_SECRET_KEY')
    if not api_key:
        print("Error: STRIPE_API_KEY or STRIPE_SECRET_KEY environment variable not set")
        sys.exit(1)
    stripe.api_key = api_key
    return True

# ============================================================================
# Output Formatting
# ============================================================================

def format_timestamp(ts: Optional[int]) -> str:
    """Convert Unix timestamp to readable date."""
    if ts is None:
        return "N/A"
    return datetime.fromtimestamp(ts).strftime('%Y-%m-%d %H:%M:%S')

def format_amount(amount: Optional[int], currency: str = 'usd') -> str:
    """Format amount in cents to currency string."""
    if amount is None:
        return "N/A"
    return f"{amount / 100:.2f} {currency.upper()}"

def format_status(status: str) -> str:
    """Format status with visual indicator."""
    status_map = {
        'active': '✓ active',
        'canceled': '✗ canceled',
        'past_due': '⚠ past_due',
        'unpaid': '⚠ unpaid',
        'trialing': '◐ trialing',
        'incomplete': '◐ incomplete',
        'incomplete_expired': '✗ incomplete_expired',
        'paused': '⏸ paused',
        'succeeded': '✓ succeeded',
        'failed': '✗ failed',
        'pending': '◐ pending',
        'paid': '✓ paid',
        'open': '◐ open',
        'draft': '○ draft',
        'void': '✗ void',
        'uncollectible': '✗ uncollectible',
    }
    return status_map.get(status, status)

def output_result(data: Any, output_format: str = 'text', output_file: Optional[str] = None):
    """Output data in specified format."""
    if output_format == 'json':
        result = json.dumps(data, indent=2, default=str)
    elif output_format == 'yaml':
        if not YAML_AVAILABLE:
            print("Error: PyYAML not installed. Run: pip install pyyaml")
            sys.exit(1)
        result = yaml.dump(data, default_flow_style=False, sort_keys=False)
    else:  # text
        result = format_as_text(data)

    if output_file:
        with open(output_file, 'w') as f:
            f.write(result)
        print(f"Output written to {output_file}")
    else:
        print(result)

def format_as_text(data: Any, indent: int = 0) -> str:
    """Format data as human-readable text."""
    if isinstance(data, dict):
        lines = []
        for key, value in data.items():
            prefix = "  " * indent
            if isinstance(value, (dict, list)):
                lines.append(f"{prefix}{key}:")
                lines.append(format_as_text(value, indent + 1))
            else:
                lines.append(f"{prefix}{key}: {value}")
        return "\n".join(lines)
    elif isinstance(data, list):
        if not data:
            return "  " * indent + "(empty)"
        lines = []
        for i, item in enumerate(data):
            prefix = "  " * indent
            if isinstance(item, dict):
                lines.append(f"{prefix}[{i}]")
                lines.append(format_as_text(item, indent + 1))
            else:
                lines.append(f"{prefix}- {item}")
        return "\n".join(lines)
    else:
        return str(data)

# ============================================================================
# Product Commands
# ============================================================================

def list_products(args):
    """List all products."""
    init_stripe()
    params = {'limit': args.limit, 'active': args.active if args.active is not None else None}
    params = {k: v for k, v in params.items() if v is not None}

    products = stripe.Product.list(**params)

    result = []
    for p in products.data:
        result.append({
            'id': p.id,
            'name': p.name,
            'active': p.active,
            'description': p.description or '',
            'created': format_timestamp(p.created),
            'metadata': dict(p.metadata) if p.metadata else {}
        })

    output_result(result, args.output_format, args.output_file)

def get_product(args):
    """Get product details with associated prices."""
    init_stripe()

    product = stripe.Product.retrieve(args.product_id)
    prices = stripe.Price.list(product=args.product_id, limit=100)

    result = {
        'id': product.id,
        'name': product.name,
        'active': product.active,
        'description': product.description,
        'created': format_timestamp(product.created),
        'updated': format_timestamp(product.updated),
        'metadata': dict(product.metadata) if product.metadata else {},
        'prices': []
    }

    for price in prices.data:
        price_data = {
            'id': price.id,
            'active': price.active,
            'currency': price.currency,
            'unit_amount': format_amount(price.unit_amount, price.currency) if price.unit_amount else 'N/A',
            'type': price.type,
            'nickname': price.nickname or '',
        }
        if price.recurring:
            price_data['recurring'] = {
                'interval': price.recurring.interval,
                'interval_count': price.recurring.interval_count,
            }
        result['prices'].append(price_data)

    output_result(result, args.output_format, args.output_file)

def set_product(args):
    """Create or update a product from a file."""
    init_stripe()

    # Read input file
    with open(args.input_file, 'r') as f:
        if args.input_format == 'yaml':
            if not YAML_AVAILABLE:
                print("Error: PyYAML not installed. Run: pip install pyyaml")
                sys.exit(1)
            data = yaml.safe_load(f)
        else:
            data = json.load(f)

    # Check if updating existing or creating new
    product_id = data.pop('id', None)

    if product_id:
        product = stripe.Product.modify(product_id, **data)
        print(f"Updated product: {product.id}")
    else:
        product = stripe.Product.create(**data)
        print(f"Created product: {product.id}")

    result = {
        'id': product.id,
        'name': product.name,
        'active': product.active,
    }
    output_result(result, args.output_format, args.output_file)

# ============================================================================
# Price Commands
# ============================================================================

def list_prices(args):
    """List prices, optionally filtered by product."""
    init_stripe()

    params = {'limit': args.limit}
    if args.product_id:
        params['product'] = args.product_id
    if args.active is not None:
        params['active'] = args.active

    prices = stripe.Price.list(**params)

    result = []
    for p in prices.data:
        price_data = {
            'id': p.id,
            'product': p.product,
            'active': p.active,
            'currency': p.currency,
            'unit_amount': format_amount(p.unit_amount, p.currency) if p.unit_amount else 'N/A',
            'type': p.type,
            'nickname': p.nickname or '',
        }
        if p.recurring:
            price_data['interval'] = f"{p.recurring.interval_count} {p.recurring.interval}"
        result.append(price_data)

    output_result(result, args.output_format, args.output_file)

def get_price(args):
    """Get detailed price information."""
    init_stripe()

    price = stripe.Price.retrieve(args.price_id, expand=['product'])

    result = {
        'id': price.id,
        'active': price.active,
        'product_id': price.product.id if hasattr(price.product, 'id') else price.product,
        'product_name': price.product.name if hasattr(price.product, 'name') else 'N/A',
        'currency': price.currency,
        'unit_amount': format_amount(price.unit_amount, price.currency) if price.unit_amount else None,
        'type': price.type,
        'billing_scheme': price.billing_scheme,
        'nickname': price.nickname,
        'created': format_timestamp(price.created),
        'metadata': dict(price.metadata) if price.metadata else {},
    }

    if price.recurring:
        result['recurring'] = {
            'interval': price.recurring.interval,
            'interval_count': price.recurring.interval_count,
            'usage_type': price.recurring.usage_type,
        }

    if price.tiers:
        result['tiers'] = [{'up_to': t.up_to, 'unit_amount': t.unit_amount, 'flat_amount': t.flat_amount} for t in price.tiers]

    output_result(result, args.output_format, args.output_file)

def set_price(args):
    """Create a new price from a file."""
    init_stripe()

    with open(args.input_file, 'r') as f:
        if args.input_format == 'yaml':
            if not YAML_AVAILABLE:
                print("Error: PyYAML not installed")
                sys.exit(1)
            data = yaml.safe_load(f)
        else:
            data = json.load(f)

    price = stripe.Price.create(**data)
    print(f"Created price: {price.id}")

    result = {
        'id': price.id,
        'product': price.product,
        'unit_amount': format_amount(price.unit_amount, price.currency) if price.unit_amount else 'N/A',
    }
    output_result(result, args.output_format, args.output_file)

# ============================================================================
# Customer Commands
# ============================================================================

def lookup_customer(args):
    """Look up a customer by email, ID, or search query."""
    init_stripe()

    if args.email:
        customers = stripe.Customer.list(email=args.email, limit=10)
        customer_list = customers.data
    elif args.customer_id:
        customer = stripe.Customer.retrieve(args.customer_id)
        customer_list = [customer]
    elif args.search:
        # Use Stripe Search API
        customers = stripe.Customer.search(query=f'name~"{args.search}" OR email~"{args.search}"', limit=10)
        customer_list = customers.data
    else:
        print("Error: Provide --email, --id, or --search")
        sys.exit(1)

    result = []
    for c in customer_list:
        result.append({
            'id': c.id,
            'email': c.email,
            'name': c.name,
            'phone': c.phone,
            'created': format_timestamp(c.created),
            'balance': format_amount(c.balance, c.currency or 'usd'),
            'delinquent': c.delinquent,
            'metadata': dict(c.metadata) if c.metadata else {},
        })

    output_result(result, args.output_format, args.output_file)

def get_customer(args):
    """Get full customer details including subscriptions and payment methods."""
    init_stripe()

    customer = stripe.Customer.retrieve(args.customer_id, expand=['subscriptions', 'sources'])

    # Get payment methods
    payment_methods = stripe.PaymentMethod.list(customer=args.customer_id, type='card', limit=10)

    # Get recent invoices
    invoices = stripe.Invoice.list(customer=args.customer_id, limit=5)

    result = {
        'id': customer.id,
        'email': customer.email,
        'name': customer.name,
        'phone': customer.phone,
        'created': format_timestamp(customer.created),
        'balance': format_amount(customer.balance, customer.currency or 'usd'),
        'delinquent': customer.delinquent,
        'default_source': customer.default_source,
        'invoice_settings': {
            'default_payment_method': customer.invoice_settings.default_payment_method if customer.invoice_settings else None,
        },
        'metadata': dict(customer.metadata) if customer.metadata else {},
        'subscriptions': [],
        'payment_methods': [],
        'recent_invoices': [],
    }

    # Add subscriptions
    if customer.subscriptions:
        for sub in customer.subscriptions.data:
            result['subscriptions'].append({
                'id': sub.id,
                'status': format_status(sub.status),
                'current_period_end': format_timestamp(sub.current_period_end),
                'cancel_at_period_end': sub.cancel_at_period_end,
            })

    # Add payment methods
    for pm in payment_methods.data:
        result['payment_methods'].append({
            'id': pm.id,
            'type': pm.type,
            'card_brand': pm.card.brand if pm.card else None,
            'card_last4': pm.card.last4 if pm.card else None,
            'card_exp': f"{pm.card.exp_month}/{pm.card.exp_year}" if pm.card else None,
        })

    # Add recent invoices
    for inv in invoices.data:
        result['recent_invoices'].append({
            'id': inv.id,
            'status': format_status(inv.status),
            'amount_due': format_amount(inv.amount_due, inv.currency),
            'created': format_timestamp(inv.created),
        })

    output_result(result, args.output_format, args.output_file)

# ============================================================================
# Subscription Commands
# ============================================================================

def list_subscriptions(args):
    """List subscriptions with optional filters."""
    init_stripe()

    params = {'limit': args.limit}
    if args.customer_id:
        params['customer'] = args.customer_id
    if args.status:
        params['status'] = args.status
    if args.price_id:
        params['price'] = args.price_id

    subscriptions = stripe.Subscription.list(**params)

    result = []
    for sub in subscriptions.data:
        items = [{'price_id': item.price.id, 'quantity': item.quantity} for item in sub.items.data]
        result.append({
            'id': sub.id,
            'customer': sub.customer,
            'status': format_status(sub.status),
            'items': items,
            'current_period_start': format_timestamp(sub.current_period_start),
            'current_period_end': format_timestamp(sub.current_period_end),
            'cancel_at_period_end': sub.cancel_at_period_end,
            'created': format_timestamp(sub.created),
        })

    output_result(result, args.output_format, args.output_file)

def get_subscription(args):
    """Get detailed subscription information."""
    init_stripe()

    sub = stripe.Subscription.retrieve(args.subscription_id, expand=['customer', 'default_payment_method', 'latest_invoice'])

    result = {
        'id': sub.id,
        'status': format_status(sub.status),
        'customer': {
            'id': sub.customer.id if hasattr(sub.customer, 'id') else sub.customer,
            'email': sub.customer.email if hasattr(sub.customer, 'email') else 'N/A',
            'name': sub.customer.name if hasattr(sub.customer, 'name') else 'N/A',
        },
        'items': [],
        'current_period_start': format_timestamp(sub.current_period_start),
        'current_period_end': format_timestamp(sub.current_period_end),
        'cancel_at_period_end': sub.cancel_at_period_end,
        'cancel_at': format_timestamp(sub.cancel_at) if sub.cancel_at else None,
        'canceled_at': format_timestamp(sub.canceled_at) if sub.canceled_at else None,
        'trial_start': format_timestamp(sub.trial_start) if sub.trial_start else None,
        'trial_end': format_timestamp(sub.trial_end) if sub.trial_end else None,
        'created': format_timestamp(sub.created),
        'metadata': dict(sub.metadata) if sub.metadata else {},
    }

    # Add subscription items with full details
    for item in sub.items.data:
        item_data = {
            'id': item.id,
            'price_id': item.price.id,
            'price_nickname': item.price.nickname,
            'unit_amount': format_amount(item.price.unit_amount, item.price.currency) if item.price.unit_amount else 'N/A',
            'quantity': item.quantity,
        }
        if item.price.recurring:
            item_data['interval'] = f"{item.price.recurring.interval_count} {item.price.recurring.interval}"
        result['items'].append(item_data)

    # Add payment method info
    if sub.default_payment_method and hasattr(sub.default_payment_method, 'card'):
        pm = sub.default_payment_method
        result['payment_method'] = {
            'id': pm.id,
            'card_brand': pm.card.brand,
            'card_last4': pm.card.last4,
            'card_exp': f"{pm.card.exp_month}/{pm.card.exp_year}",
        }

    # Add latest invoice info
    if sub.latest_invoice and hasattr(sub.latest_invoice, 'id'):
        inv = sub.latest_invoice
        result['latest_invoice'] = {
            'id': inv.id,
            'status': format_status(inv.status),
            'amount_due': format_amount(inv.amount_due, inv.currency),
            'payment_intent': inv.payment_intent,
        }

    output_result(result, args.output_format, args.output_file)

# ============================================================================
# Invoice Commands
# ============================================================================

def list_invoices(args):
    """List invoices with optional filters."""
    init_stripe()

    params = {'limit': args.limit}
    if args.customer_id:
        params['customer'] = args.customer_id
    if args.status:
        params['status'] = args.status
    if args.subscription_id:
        params['subscription'] = args.subscription_id

    invoices = stripe.Invoice.list(**params)

    result = []
    for inv in invoices.data:
        result.append({
            'id': inv.id,
            'customer': inv.customer,
            'status': format_status(inv.status),
            'amount_due': format_amount(inv.amount_due, inv.currency),
            'amount_paid': format_amount(inv.amount_paid, inv.currency),
            'created': format_timestamp(inv.created),
            'due_date': format_timestamp(inv.due_date) if inv.due_date else 'N/A',
            'subscription': inv.subscription,
        })

    output_result(result, args.output_format, args.output_file)

def get_invoice(args):
    """Get detailed invoice with line items."""
    init_stripe()

    invoice = stripe.Invoice.retrieve(args.invoice_id, expand=['customer', 'subscription', 'payment_intent', 'charge'])

    result = {
        'id': invoice.id,
        'number': invoice.number,
        'status': format_status(invoice.status),
        'customer': {
            'id': invoice.customer.id if hasattr(invoice.customer, 'id') else invoice.customer,
            'email': invoice.customer.email if hasattr(invoice.customer, 'email') else 'N/A',
        },
        'subscription': invoice.subscription.id if hasattr(invoice.subscription, 'id') else invoice.subscription,
        'amount_due': format_amount(invoice.amount_due, invoice.currency),
        'amount_paid': format_amount(invoice.amount_paid, invoice.currency),
        'amount_remaining': format_amount(invoice.amount_remaining, invoice.currency),
        'subtotal': format_amount(invoice.subtotal, invoice.currency),
        'tax': format_amount(invoice.tax, invoice.currency) if invoice.tax else 'N/A',
        'total': format_amount(invoice.total, invoice.currency),
        'created': format_timestamp(invoice.created),
        'due_date': format_timestamp(invoice.due_date) if invoice.due_date else 'N/A',
        'paid_at': format_timestamp(invoice.status_transitions.paid_at) if invoice.status_transitions and invoice.status_transitions.paid_at else None,
        'hosted_invoice_url': invoice.hosted_invoice_url,
        'invoice_pdf': invoice.invoice_pdf,
        'line_items': [],
        'discounts': [],
    }

    # Add line items
    for line in invoice.lines.data:
        result['line_items'].append({
            'description': line.description,
            'amount': format_amount(line.amount, invoice.currency),
            'quantity': line.quantity,
            'price_id': line.price.id if line.price else None,
        })

    # Add discount info
    if invoice.discount:
        result['discounts'].append({
            'coupon_id': invoice.discount.coupon.id if invoice.discount.coupon else None,
            'coupon_name': invoice.discount.coupon.name if invoice.discount.coupon else None,
        })

    # Add payment info
    if invoice.payment_intent and hasattr(invoice.payment_intent, 'status'):
        pi = invoice.payment_intent
        result['payment_intent'] = {
            'id': pi.id,
            'status': format_status(pi.status),
            'amount': format_amount(pi.amount, pi.currency),
        }
        if pi.last_payment_error:
            result['payment_intent']['last_error'] = {
                'code': pi.last_payment_error.code,
                'message': pi.last_payment_error.message,
                'decline_code': pi.last_payment_error.decline_code if hasattr(pi.last_payment_error, 'decline_code') else None,
            }

    output_result(result, args.output_format, args.output_file)

# ============================================================================
# Payment Troubleshooting Commands
# ============================================================================

def list_charges(args):
    """List charges for troubleshooting payments."""
    init_stripe()

    params = {'limit': args.limit}
    if args.customer_id:
        params['customer'] = args.customer_id

    charges = stripe.Charge.list(**params)

    result = []
    for c in charges.data:
        charge_data = {
            'id': c.id,
            'customer': c.customer,
            'amount': format_amount(c.amount, c.currency),
            'status': format_status(c.status),
            'paid': c.paid,
            'refunded': c.refunded,
            'created': format_timestamp(c.created),
            'description': c.description,
            'payment_method': c.payment_method,
        }
        if c.failure_code:
            charge_data['failure_code'] = c.failure_code
            charge_data['failure_message'] = c.failure_message
        result.append(charge_data)

    output_result(result, args.output_format, args.output_file)

def get_charge(args):
    """Get detailed charge information for troubleshooting."""
    init_stripe()

    charge = stripe.Charge.retrieve(args.charge_id, expand=['customer', 'payment_intent', 'balance_transaction', 'invoice'])

    result = {
        'id': charge.id,
        'amount': format_amount(charge.amount, charge.currency),
        'amount_captured': format_amount(charge.amount_captured, charge.currency),
        'amount_refunded': format_amount(charge.amount_refunded, charge.currency),
        'status': format_status(charge.status),
        'paid': charge.paid,
        'captured': charge.captured,
        'refunded': charge.refunded,
        'disputed': charge.disputed,
        'created': format_timestamp(charge.created),
        'description': charge.description,
        'customer': {
            'id': charge.customer.id if hasattr(charge.customer, 'id') else charge.customer,
            'email': charge.customer.email if hasattr(charge.customer, 'email') else 'N/A',
        },
        'payment_method_details': {},
        'outcome': {},
        'metadata': dict(charge.metadata) if charge.metadata else {},
    }

    # Payment method details
    if charge.payment_method_details:
        pmd = charge.payment_method_details
        if pmd.card:
            result['payment_method_details'] = {
                'type': 'card',
                'brand': pmd.card.brand,
                'last4': pmd.card.last4,
                'exp_month': pmd.card.exp_month,
                'exp_year': pmd.card.exp_year,
                'funding': pmd.card.funding,
                'country': pmd.card.country,
            }

    # Outcome (important for troubleshooting)
    if charge.outcome:
        result['outcome'] = {
            'network_status': charge.outcome.network_status,
            'reason': charge.outcome.reason,
            'risk_level': charge.outcome.risk_level,
            'risk_score': charge.outcome.risk_score,
            'seller_message': charge.outcome.seller_message,
            'type': charge.outcome.type,
        }

    # Failure info
    if charge.failure_code:
        result['failure'] = {
            'code': charge.failure_code,
            'message': charge.failure_message,
        }

    # Invoice link
    if charge.invoice:
        result['invoice_id'] = charge.invoice.id if hasattr(charge.invoice, 'id') else charge.invoice

    output_result(result, args.output_format, args.output_file)

def list_payment_intents(args):
    """List payment intents for troubleshooting."""
    init_stripe()

    params = {'limit': args.limit}
    if args.customer_id:
        params['customer'] = args.customer_id

    payment_intents = stripe.PaymentIntent.list(**params)

    result = []
    for pi in payment_intents.data:
        pi_data = {
            'id': pi.id,
            'customer': pi.customer,
            'amount': format_amount(pi.amount, pi.currency),
            'status': format_status(pi.status),
            'created': format_timestamp(pi.created),
            'description': pi.description,
        }
        if pi.last_payment_error:
            pi_data['last_error'] = {
                'code': pi.last_payment_error.code,
                'message': pi.last_payment_error.message,
            }
        result.append(pi_data)

    output_result(result, args.output_format, args.output_file)

def diagnose_payment(args):
    """Diagnose a failed payment and provide troubleshooting info."""
    init_stripe()

    # Try to find the payment by various IDs
    payment_info = None

    if args.payment_id.startswith('pi_'):
        pi = stripe.PaymentIntent.retrieve(args.payment_id, expand=['latest_charge', 'customer', 'invoice'])
        payment_info = {
            'type': 'payment_intent',
            'id': pi.id,
            'status': pi.status,
            'amount': format_amount(pi.amount, pi.currency),
            'customer_id': pi.customer.id if hasattr(pi.customer, 'id') else pi.customer,
            'customer_email': pi.customer.email if hasattr(pi.customer, 'email') else 'N/A',
        }
        if pi.last_payment_error:
            payment_info['error'] = {
                'code': pi.last_payment_error.code,
                'message': pi.last_payment_error.message,
                'decline_code': getattr(pi.last_payment_error, 'decline_code', None),
                'param': getattr(pi.last_payment_error, 'param', None),
            }
        if pi.latest_charge and hasattr(pi.latest_charge, 'outcome'):
            payment_info['outcome'] = {
                'network_status': pi.latest_charge.outcome.network_status,
                'reason': pi.latest_charge.outcome.reason,
                'seller_message': pi.latest_charge.outcome.seller_message,
            }
    elif args.payment_id.startswith('ch_'):
        charge = stripe.Charge.retrieve(args.payment_id, expand=['customer', 'payment_intent'])
        payment_info = {
            'type': 'charge',
            'id': charge.id,
            'status': charge.status,
            'amount': format_amount(charge.amount, charge.currency),
            'customer_id': charge.customer.id if hasattr(charge.customer, 'id') else charge.customer,
            'customer_email': charge.customer.email if hasattr(charge.customer, 'email') else 'N/A',
        }
        if charge.failure_code:
            payment_info['error'] = {
                'code': charge.failure_code,
                'message': charge.failure_message,
            }
        if charge.outcome:
            payment_info['outcome'] = {
                'network_status': charge.outcome.network_status,
                'reason': charge.outcome.reason,
                'seller_message': charge.outcome.seller_message,
            }
    elif args.payment_id.startswith('in_'):
        invoice = stripe.Invoice.retrieve(args.payment_id, expand=['payment_intent', 'customer', 'charge'])
        payment_info = {
            'type': 'invoice',
            'id': invoice.id,
            'status': invoice.status,
            'amount': format_amount(invoice.amount_due, invoice.currency),
            'customer_id': invoice.customer.id if hasattr(invoice.customer, 'id') else invoice.customer,
            'customer_email': invoice.customer.email if hasattr(invoice.customer, 'email') else 'N/A',
        }
        if invoice.payment_intent and hasattr(invoice.payment_intent, 'last_payment_error') and invoice.payment_intent.last_payment_error:
            payment_info['error'] = {
                'code': invoice.payment_intent.last_payment_error.code,
                'message': invoice.payment_intent.last_payment_error.message,
            }
    else:
        print(f"Error: Unrecognized payment ID format: {args.payment_id}")
        print("Expected: pi_xxx (PaymentIntent), ch_xxx (Charge), or in_xxx (Invoice)")
        sys.exit(1)

    # Add troubleshooting suggestions based on error
    payment_info['troubleshooting'] = get_troubleshooting_suggestions(payment_info.get('error', {}))

    output_result(payment_info, args.output_format, args.output_file)

def get_troubleshooting_suggestions(error: dict) -> list:
    """Get troubleshooting suggestions based on error code."""
    suggestions = []
    code = error.get('code', '')
    decline_code = error.get('decline_code', '')

    error_suggestions = {
        'card_declined': [
            "Customer should try a different payment method",
            "Check if the card has sufficient funds",
            "Verify the card is not expired",
            "Customer should contact their bank",
        ],
        'insufficient_funds': [
            "Customer needs to add funds to their account",
            "Suggest using a different payment method",
        ],
        'expired_card': [
            "Customer needs to update their card information",
            "Remove expired card and add a new one",
        ],
        'incorrect_cvc': [
            "Customer entered wrong CVC - ask them to re-enter",
            "Verify they're using the correct card",
        ],
        'processing_error': [
            "Temporary issue - retry the payment",
            "If persists, try a different payment method",
        ],
        'authentication_required': [
            "Customer needs to complete 3D Secure authentication",
            "Ensure the payment flow supports SCA",
        ],
        'do_not_honor': [
            "Generic decline from card issuer",
            "Customer should contact their bank",
            "Try a different payment method",
        ],
        'fraudulent': [
            "Payment flagged as potentially fraudulent",
            "Review Radar rules if legitimate customer",
            "Customer should contact their bank",
        ],
    }

    if code in error_suggestions:
        suggestions.extend(error_suggestions[code])
    if decline_code and decline_code in error_suggestions:
        suggestions.extend(error_suggestions[decline_code])

    if not suggestions:
        suggestions = [
            "Review the error message for specific details",
            "Check Stripe Dashboard for more information",
            "Customer may need to contact their bank",
        ]

    return suggestions

# ============================================================================
# Coupon Commands
# ============================================================================

def list_coupons(args):
    """List all coupons."""
    init_stripe()

    coupons = stripe.Coupon.list(limit=args.limit)

    result = []
    for c in coupons.data:
        coupon_data = {
            'id': c.id,
            'name': c.name,
            'valid': c.valid,
            'created': format_timestamp(c.created),
        }
        if c.percent_off:
            coupon_data['discount'] = f"{c.percent_off}% off"
        elif c.amount_off:
            coupon_data['discount'] = f"{format_amount(c.amount_off, c.currency)} off"

        if c.duration == 'repeating':
            coupon_data['duration'] = f"{c.duration_in_months} months"
        else:
            coupon_data['duration'] = c.duration

        if c.redeem_by:
            coupon_data['redeem_by'] = format_timestamp(c.redeem_by)

        result.append(coupon_data)

    output_result(result, args.output_format, args.output_file)

def get_coupon(args):
    """Get coupon details."""
    init_stripe()

    coupon = stripe.Coupon.retrieve(args.coupon_id)

    result = {
        'id': coupon.id,
        'name': coupon.name,
        'valid': coupon.valid,
        'percent_off': coupon.percent_off,
        'amount_off': format_amount(coupon.amount_off, coupon.currency) if coupon.amount_off else None,
        'currency': coupon.currency,
        'duration': coupon.duration,
        'duration_in_months': coupon.duration_in_months,
        'max_redemptions': coupon.max_redemptions,
        'times_redeemed': coupon.times_redeemed,
        'redeem_by': format_timestamp(coupon.redeem_by) if coupon.redeem_by else None,
        'created': format_timestamp(coupon.created),
        'metadata': dict(coupon.metadata) if coupon.metadata else {},
    }

    output_result(result, args.output_format, args.output_file)

# ============================================================================
# Event/Webhook Commands
# ============================================================================

def list_events(args):
    """List recent events for troubleshooting."""
    init_stripe()

    params = {'limit': args.limit}
    if args.type:
        params['type'] = args.type

    events = stripe.Event.list(**params)

    result = []
    for e in events.data:
        event_data = {
            'id': e.id,
            'type': e.type,
            'created': format_timestamp(e.created),
        }
        # Extract relevant object ID from the event data
        if e.data and e.data.object:
            event_data['object_id'] = getattr(e.data.object, 'id', 'N/A')
        result.append(event_data)

    output_result(result, args.output_format, args.output_file)

def get_event(args):
    """Get detailed event information."""
    init_stripe()

    event = stripe.Event.retrieve(args.event_id)

    result = {
        'id': event.id,
        'type': event.type,
        'created': format_timestamp(event.created),
        'api_version': event.api_version,
        'request': {
            'id': event.request.id if event.request else None,
            'idempotency_key': event.request.idempotency_key if event.request else None,
        },
        'data': event.data.object.to_dict() if event.data and event.data.object else {},
    }

    output_result(result, args.output_format, args.output_file)

def list_webhooks(args):
    """List webhook endpoints."""
    init_stripe()

    webhooks = stripe.WebhookEndpoint.list(limit=args.limit)

    result = []
    for w in webhooks.data:
        result.append({
            'id': w.id,
            'url': w.url,
            'status': w.status,
            'enabled_events': w.enabled_events[:5] if len(w.enabled_events) > 5 else w.enabled_events,
            'events_count': len(w.enabled_events),
            'created': format_timestamp(w.created),
        })

    output_result(result, args.output_format, args.output_file)

# ============================================================================
# Refund Commands
# ============================================================================

def list_refunds(args):
    """List refunds."""
    init_stripe()

    params = {'limit': args.limit}
    if args.charge_id:
        params['charge'] = args.charge_id

    refunds = stripe.Refund.list(**params)

    result = []
    for r in refunds.data:
        result.append({
            'id': r.id,
            'charge': r.charge,
            'amount': format_amount(r.amount, r.currency),
            'status': format_status(r.status),
            'reason': r.reason,
            'created': format_timestamp(r.created),
        })

    output_result(result, args.output_format, args.output_file)

# ============================================================================
# Dispute Commands
# ============================================================================

def list_disputes(args):
    """List disputes."""
    init_stripe()

    disputes = stripe.Dispute.list(limit=args.limit)

    result = []
    for d in disputes.data:
        result.append({
            'id': d.id,
            'charge': d.charge,
            'amount': format_amount(d.amount, d.currency),
            'status': d.status,
            'reason': d.reason,
            'created': format_timestamp(d.created),
            'evidence_due_by': format_timestamp(d.evidence_details.due_by) if d.evidence_details else 'N/A',
        })

    output_result(result, args.output_format, args.output_file)

def get_dispute(args):
    """Get dispute details."""
    init_stripe()

    dispute = stripe.Dispute.retrieve(args.dispute_id, expand=['charge'])

    result = {
        'id': dispute.id,
        'amount': format_amount(dispute.amount, dispute.currency),
        'status': dispute.status,
        'reason': dispute.reason,
        'charge_id': dispute.charge.id if hasattr(dispute.charge, 'id') else dispute.charge,
        'created': format_timestamp(dispute.created),
        'evidence_due_by': format_timestamp(dispute.evidence_details.due_by) if dispute.evidence_details else None,
        'is_charge_refundable': dispute.is_charge_refundable,
        'metadata': dict(dispute.metadata) if dispute.metadata else {},
    }

    if dispute.evidence:
        result['evidence_submitted'] = {
            'customer_name': dispute.evidence.customer_name,
            'customer_email': dispute.evidence.customer_email_address,
            'has_receipt': bool(dispute.evidence.receipt),
        }

    output_result(result, args.output_format, args.output_file)

# ============================================================================
# Balance Commands
# ============================================================================

def get_balance(args):
    """Get current account balance."""
    init_stripe()

    balance = stripe.Balance.retrieve()

    result = {
        'available': [],
        'pending': [],
    }

    for b in balance.available:
        result['available'].append({
            'amount': format_amount(b.amount, b.currency),
            'currency': b.currency,
        })

    for b in balance.pending:
        result['pending'].append({
            'amount': format_amount(b.amount, b.currency),
            'currency': b.currency,
        })

    output_result(result, args.output_format, args.output_file)

def list_balance_transactions(args):
    """List balance transactions."""
    init_stripe()

    params = {'limit': args.limit}
    if args.type:
        params['type'] = args.type

    transactions = stripe.BalanceTransaction.list(**params)

    result = []
    for t in transactions.data:
        result.append({
            'id': t.id,
            'type': t.type,
            'amount': format_amount(t.amount, t.currency),
            'fee': format_amount(t.fee, t.currency),
            'net': format_amount(t.net, t.currency),
            'status': t.status,
            'created': format_timestamp(t.created),
            'source': t.source,
        })

    output_result(result, args.output_format, args.output_file)

# ============================================================================
# Plan Group Commands (for organizing pricing)
# ============================================================================

def list_plan_groups(args):
    """List products organized as plan groups (products with multiple prices)."""
    init_stripe()

    products = stripe.Product.list(active=True, limit=100)

    result = []
    for product in products.data:
        prices = stripe.Price.list(product=product.id, active=True, limit=100)

        if prices.data:
            group = {
                'product_id': product.id,
                'product_name': product.name,
                'description': product.description or '',
                'prices': []
            }

            for price in prices.data:
                price_info = {
                    'price_id': price.id,
                    'nickname': price.nickname or '',
                    'unit_amount': format_amount(price.unit_amount, price.currency) if price.unit_amount else 'N/A',
                    'currency': price.currency,
                }
                if price.recurring:
                    price_info['interval'] = f"{price.recurring.interval_count} {price.recurring.interval}"
                else:
                    price_info['type'] = 'one_time'
                group['prices'].append(price_info)

            result.append(group)

    output_result(result, args.output_format, args.output_file)

# ============================================================================
# Search Command
# ============================================================================

def search(args):
    """Universal search across customers, subscriptions, invoices, charges."""
    init_stripe()

    results = {'customers': [], 'subscriptions': [], 'invoices': [], 'charges': []}
    query = args.query

    # Search customers
    try:
        customers = stripe.Customer.search(query=f'email~"{query}" OR name~"{query}"', limit=5)
        for c in customers.data:
            results['customers'].append({
                'id': c.id,
                'email': c.email,
                'name': c.name,
            })
    except Exception:
        pass

    # If query looks like an ID, try direct lookups
    if query.startswith('cus_'):
        try:
            c = stripe.Customer.retrieve(query)
            results['customers'].append({'id': c.id, 'email': c.email, 'name': c.name})
        except Exception:
            pass
    elif query.startswith('sub_'):
        try:
            s = stripe.Subscription.retrieve(query)
            results['subscriptions'].append({'id': s.id, 'customer': s.customer, 'status': s.status})
        except Exception:
            pass
    elif query.startswith('in_'):
        try:
            i = stripe.Invoice.retrieve(query)
            results['invoices'].append({'id': i.id, 'customer': i.customer, 'status': i.status})
        except Exception:
            pass
    elif query.startswith('ch_'):
        try:
            c = stripe.Charge.retrieve(query)
            results['charges'].append({'id': c.id, 'customer': c.customer, 'amount': format_amount(c.amount, c.currency)})
        except Exception:
            pass
    elif query.startswith('pi_'):
        try:
            pi = stripe.PaymentIntent.retrieve(query)
            results['payment_intents'] = [{'id': pi.id, 'customer': pi.customer, 'status': pi.status}]
        except Exception:
            pass

    # Filter out empty results
    results = {k: v for k, v in results.items() if v}

    if not results:
        print(f"No results found for: {query}")
        return

    output_result(results, args.output_format, args.output_file)

# ============================================================================
# Main CLI
# ============================================================================

def main():
    parser = argparse.ArgumentParser(
        description='Stripe Manager CLI - Tool for L1/L2 support teams',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s search "john@example.com"
  %(prog)s customer lookup --email john@example.com
  %(prog)s customer get cus_xxx
  %(prog)s subscription list --customer cus_xxx
  %(prog)s payment diagnose pi_xxx
  %(prog)s invoice get in_xxx
  %(prog)s products list
  %(prog)s prices list --product prod_xxx
        """
    )

    # Global options
    parser.add_argument('-o', '--output-file', help='Output to file')
    parser.add_argument('-os', '--output-format', choices=['json', 'yaml', 'text'], default='text', help='Output format')

    subparsers = parser.add_subparsers(dest='command', help='Commands')

    # Search command
    search_parser = subparsers.add_parser('search', help='Universal search')
    search_parser.add_argument('query', help='Search query (email, name, or Stripe ID)')
    search_parser.set_defaults(func=search)

    # Products commands
    products_parser = subparsers.add_parser('products', help='Product commands')
    products_sub = products_parser.add_subparsers(dest='subcommand')

    prod_list = products_sub.add_parser('list', help='List products')
    prod_list.add_argument('--limit', type=int, default=20)
    prod_list.add_argument('--active', type=bool, default=None)
    prod_list.set_defaults(func=list_products)

    prod_get = products_sub.add_parser('get', help='Get product details')
    prod_get.add_argument('product_id', help='Product ID')
    prod_get.set_defaults(func=get_product)

    prod_set = products_sub.add_parser('set', help='Create/update product from file')
    prod_set.add_argument('input_file', help='Input file path')
    prod_set.add_argument('-j', '--json', dest='input_format', action='store_const', const='json', default='json')
    prod_set.add_argument('-y', '--yaml', dest='input_format', action='store_const', const='yaml')
    prod_set.set_defaults(func=set_product)

    # Prices commands
    prices_parser = subparsers.add_parser('prices', help='Price commands')
    prices_sub = prices_parser.add_subparsers(dest='subcommand')

    price_list = prices_sub.add_parser('list', help='List prices')
    price_list.add_argument('--product', dest='product_id', help='Filter by product')
    price_list.add_argument('--active', type=bool, default=None)
    price_list.add_argument('--limit', type=int, default=20)
    price_list.set_defaults(func=list_prices)

    price_get = prices_sub.add_parser('get', help='Get price details')
    price_get.add_argument('price_id', help='Price ID')
    price_get.set_defaults(func=get_price)

    price_set = prices_sub.add_parser('set', help='Create price from file')
    price_set.add_argument('input_file', help='Input file path')
    price_set.add_argument('-j', '--json', dest='input_format', action='store_const', const='json', default='json')
    price_set.add_argument('-y', '--yaml', dest='input_format', action='store_const', const='yaml')
    price_set.set_defaults(func=set_price)

    # Customer commands
    customer_parser = subparsers.add_parser('customer', help='Customer commands')
    customer_sub = customer_parser.add_subparsers(dest='subcommand')

    cust_lookup = customer_sub.add_parser('lookup', help='Look up customer')
    cust_lookup.add_argument('--email', help='Search by email')
    cust_lookup.add_argument('--id', dest='customer_id', help='Search by customer ID')
    cust_lookup.add_argument('--search', help='Search by name or email')
    cust_lookup.set_defaults(func=lookup_customer)

    cust_get = customer_sub.add_parser('get', help='Get full customer details')
    cust_get.add_argument('customer_id', help='Customer ID')
    cust_get.set_defaults(func=get_customer)

    # Subscription commands
    sub_parser = subparsers.add_parser('subscription', help='Subscription commands')
    sub_sub = sub_parser.add_subparsers(dest='subcommand')

    sub_list = sub_sub.add_parser('list', help='List subscriptions')
    sub_list.add_argument('--customer', dest='customer_id', help='Filter by customer')
    sub_list.add_argument('--status', choices=['active', 'canceled', 'past_due', 'unpaid', 'trialing', 'all'])
    sub_list.add_argument('--price', dest='price_id', help='Filter by price')
    sub_list.add_argument('--limit', type=int, default=20)
    sub_list.set_defaults(func=list_subscriptions)

    sub_get = sub_sub.add_parser('get', help='Get subscription details')
    sub_get.add_argument('subscription_id', help='Subscription ID')
    sub_get.set_defaults(func=get_subscription)

    # Invoice commands
    inv_parser = subparsers.add_parser('invoice', help='Invoice commands')
    inv_sub = inv_parser.add_subparsers(dest='subcommand')

    inv_list = inv_sub.add_parser('list', help='List invoices')
    inv_list.add_argument('--customer', dest='customer_id', help='Filter by customer')
    inv_list.add_argument('--subscription', dest='subscription_id', help='Filter by subscription')
    inv_list.add_argument('--status', choices=['draft', 'open', 'paid', 'void', 'uncollectible'])
    inv_list.add_argument('--limit', type=int, default=20)
    inv_list.set_defaults(func=list_invoices)

    inv_get = inv_sub.add_parser('get', help='Get invoice details')
    inv_get.add_argument('invoice_id', help='Invoice ID')
    inv_get.set_defaults(func=get_invoice)

    # Payment commands
    pay_parser = subparsers.add_parser('payment', help='Payment troubleshooting commands')
    pay_sub = pay_parser.add_subparsers(dest='subcommand')

    pay_charges = pay_sub.add_parser('charges', help='List charges')
    pay_charges.add_argument('--customer', dest='customer_id', help='Filter by customer')
    pay_charges.add_argument('--limit', type=int, default=20)
    pay_charges.set_defaults(func=list_charges)

    pay_charge = pay_sub.add_parser('charge', help='Get charge details')
    pay_charge.add_argument('charge_id', help='Charge ID')
    pay_charge.set_defaults(func=get_charge)

    pay_intents = pay_sub.add_parser('intents', help='List payment intents')
    pay_intents.add_argument('--customer', dest='customer_id', help='Filter by customer')
    pay_intents.add_argument('--limit', type=int, default=20)
    pay_intents.set_defaults(func=list_payment_intents)

    pay_diagnose = pay_sub.add_parser('diagnose', help='Diagnose failed payment')
    pay_diagnose.add_argument('payment_id', help='Payment Intent, Charge, or Invoice ID')
    pay_diagnose.set_defaults(func=diagnose_payment)

    # Coupon commands
    coupon_parser = subparsers.add_parser('coupon', help='Coupon commands')
    coupon_sub = coupon_parser.add_subparsers(dest='subcommand')

    coupon_list = coupon_sub.add_parser('list', help='List coupons')
    coupon_list.add_argument('--limit', type=int, default=20)
    coupon_list.set_defaults(func=list_coupons)

    coupon_get = coupon_sub.add_parser('get', help='Get coupon details')
    coupon_get.add_argument('coupon_id', help='Coupon ID')
    coupon_get.set_defaults(func=get_coupon)

    # Refund commands
    refund_parser = subparsers.add_parser('refund', help='Refund commands')
    refund_sub = refund_parser.add_subparsers(dest='subcommand')

    refund_list = refund_sub.add_parser('list', help='List refunds')
    refund_list.add_argument('--charge', dest='charge_id', help='Filter by charge')
    refund_list.add_argument('--limit', type=int, default=20)
    refund_list.set_defaults(func=list_refunds)

    # Dispute commands
    dispute_parser = subparsers.add_parser('dispute', help='Dispute commands')
    dispute_sub = dispute_parser.add_subparsers(dest='subcommand')

    dispute_list = dispute_sub.add_parser('list', help='List disputes')
    dispute_list.add_argument('--limit', type=int, default=20)
    dispute_list.set_defaults(func=list_disputes)

    dispute_get = dispute_sub.add_parser('get', help='Get dispute details')
    dispute_get.add_argument('dispute_id', help='Dispute ID')
    dispute_get.set_defaults(func=get_dispute)

    # Event commands
    event_parser = subparsers.add_parser('event', help='Event/webhook commands')
    event_sub = event_parser.add_subparsers(dest='subcommand')

    event_list = event_sub.add_parser('list', help='List recent events')
    event_list.add_argument('--type', help='Filter by event type')
    event_list.add_argument('--limit', type=int, default=20)
    event_list.set_defaults(func=list_events)

    event_get = event_sub.add_parser('get', help='Get event details')
    event_get.add_argument('event_id', help='Event ID')
    event_get.set_defaults(func=get_event)

    event_webhooks = event_sub.add_parser('webhooks', help='List webhook endpoints')
    event_webhooks.add_argument('--limit', type=int, default=20)
    event_webhooks.set_defaults(func=list_webhooks)

    # Balance commands
    balance_parser = subparsers.add_parser('balance', help='Balance commands')
    balance_sub = balance_parser.add_subparsers(dest='subcommand')

    balance_get = balance_sub.add_parser('get', help='Get current balance')
    balance_get.set_defaults(func=get_balance)

    balance_tx = balance_sub.add_parser('transactions', help='List balance transactions')
    balance_tx.add_argument('--type', help='Filter by type')
    balance_tx.add_argument('--limit', type=int, default=20)
    balance_tx.set_defaults(func=list_balance_transactions)

    # Plan groups
    pg_parser = subparsers.add_parser('plan-groups', help='List products with their prices (plan groups)')
    pg_parser.set_defaults(func=list_plan_groups)

    # Legacy compatibility
    parser.add_argument('--list-products', action='store_true', help='List all products (legacy)')
    parser.add_argument('--set-product', action='store_true', help='Set product from file (legacy)')
    parser.add_argument('-j', '--json', dest='input_format', action='store_const', const='json')
    parser.add_argument('-y', '--yaml', dest='input_format', action='store_const', const='yaml')
    parser.add_argument('-s', '--product', dest='legacy_product')
    parser.add_argument('-p', '--price', dest='legacy_price')
    parser.add_argument('-pg', '--plan-group', dest='legacy_plan_group', action='store_true')

    args = parser.parse_args()

    # Handle legacy commands
    if args.list_products:
        args.limit = 20
        args.active = None
        list_products(args)
        return

    if args.legacy_plan_group:
        list_plan_groups(args)
        return

    if hasattr(args, 'func'):
        args.func(args)
    else:
        parser.print_help()

if __name__ == '__main__':
    main()
