# Stripe Manager CLI

A command-line tool for L1/L2 support teams to inspect Stripe account health,
products/services, pricing, customers, subscriptions, invoices, payments, and
balance transactions.

The overview, status, and inspection commands are read-only. Stripe still
enforces the permissions of the API key supplied to the tool, so use a
restricted key with only the read permissions your support role requires.
Never commit a key or paste one into a ticket. The `products set` and `prices
set` commands do write to Stripe and should not be available to L1/L2 keys.

## Installation

```bash
pip install -r requirements.txt
```

## Configuration

Set your Stripe API key as an environment variable:

```bash
export STRIPE_API_KEY=sk_live_xxx   # Production
# or
export STRIPE_API_KEY=sk_test_xxx   # Test mode
```

For L1/L2 use, prefer a restricted key (`rk_...`) configured in Stripe with
read access to the resources the team needs. Missing permissions are reported
per section by `overview`, allowing the other sections to remain useful.

## Usage

```bash
./stripemanager.py <command> [subcommand] [options]
```

### Global Options

| Option | Description |
|--------|-------------|
| `-o, --output-file` | Write output to file |
| `-os, --output-format` | Output format: `json`, `yaml`, or `text` (default) |

Output options may appear before or after a nested command.

### Support Overview

Get a compact snapshot of account status, balances, catalog, billing,
payments/disputes, and webhook health:

```bash
./stripemanager.py overview
./stripemanager.py overview --limit 50 --output-format json
```

The overview uses a sample of the latest records (20 per resource by default),
not all-time totals. Each section says whether more records are available.

### Account Status

Show the configured test/live mode and key type (without exposing the key),
whether charges and payouts are enabled, capability states, and any verification
requirements or deadlines:

```bash
./stripemanager.py account status
./stripemanager.py account status -os json
```

### Account Checkup

Run an opinionated, read-only health check and get a concise list of items that
are healthy, informational, warnings, or require action:

```bash
./stripemanager.py checkup
./stripemanager.py checkup --limit 50
./stripemanager.py checkup -os json -o stripe-checkup.json
```

The checkup covers:

- Test versus live mode and restricted versus unrestricted key type
- Account onboarding, charge processing, card-payment capability, and payouts
- Currently due, past-due, or invalid verification requirements
- Recent payment errors and unhealthy subscription/invoice states
- Disputes requiring a response, including evidence deadlines
- Disabled webhook endpoints

Payment, billing, dispute, and webhook checks inspect the latest 20 records by
default. This keeps the command quick and useful for operational triage; it is
not an all-time audit. A restricted key without access to one resource produces
an `unknown` check instead of hiding results from the other checks.

## Commands

### Universal Search

Quickly find anything by email, name, or Stripe ID:

```bash
./stripemanager.py search "john@example.com"
./stripemanager.py search "cus_xxxxx"
./stripemanager.py search "sub_xxxxx"
```

### Products

```bash
./stripemanager.py products list [--limit N] [--active true/false]
./stripemanager.py products get <product_id>
./stripemanager.py products set <file.json> [-j|-y]
```

### Prices

```bash
./stripemanager.py prices list [--product <id>] [--limit N]
./stripemanager.py prices get <price_id>
./stripemanager.py prices set <file.json> [-j|-y]
```

### Plan Groups

View products organized with their associated prices:

```bash
./stripemanager.py plan-groups
```

### Customers

```bash
# Look up customer
./stripemanager.py customer lookup --email john@example.com
./stripemanager.py customer lookup --search "John Doe"

# Get full customer details (includes subscriptions, payment methods, recent invoices)
./stripemanager.py customer get <customer_id>
```

### Subscriptions

```bash
./stripemanager.py subscription list [--customer <id>] [--status active|canceled|past_due]
./stripemanager.py subscription get <subscription_id>
```

### Invoices

```bash
./stripemanager.py invoice list [--customer <id>] [--status draft|open|paid|void]
./stripemanager.py invoice get <invoice_id>
```

### Payment Troubleshooting

```bash
# List charges
./stripemanager.py payment charges [--customer <id>]

# Get charge details
./stripemanager.py payment charge <charge_id>

# List payment intents
./stripemanager.py payment intents [--customer <id>]

# Diagnose a failed payment (provides troubleshooting suggestions!)
./stripemanager.py payment diagnose <pi_xxx|ch_xxx|in_xxx>
```

### Coupons

```bash
./stripemanager.py coupon list
./stripemanager.py coupon get <coupon_id>
```

### Refunds

```bash
./stripemanager.py refund list [--charge <id>]
```

### Disputes

```bash
./stripemanager.py dispute list
./stripemanager.py dispute get <dispute_id>
```

### Events & Webhooks

```bash
# List recent events
./stripemanager.py event list [--type <event_type>]

# Get event details
./stripemanager.py event get <event_id>

# List webhook endpoints
./stripemanager.py event webhooks
```

### Balance

```bash
./stripemanager.py balance get
./stripemanager.py balance transactions [--type <type>]
```

The transaction list also has a more discoverable top-level alias:

```bash
./stripemanager.py transactions [--type charge] [--limit 50]
```

## Examples

### Common Support Scenarios

**Customer can't complete payment:**
```bash
# Find the customer
./stripemanager.py search "customer@email.com"

# Check their recent payment attempts
./stripemanager.py payment intents --customer cus_xxxxx

# Diagnose the failed payment
./stripemanager.py payment diagnose pi_xxxxx
```

**Customer says they were charged but don't have access:**
```bash
# Look up the customer
./stripemanager.py customer get cus_xxxxx

# Check their subscription status
./stripemanager.py subscription get sub_xxxxx

# Check the invoice
./stripemanager.py invoice get in_xxxxx
```

**Export data for escalation:**
```bash
./stripemanager.py customer get cus_xxxxx -os json -o customer_data.json
```

If a command fails, the CLI prints a concise error and includes Stripe's
request ID when available so L2 can correlate it with Dashboard/API logs.

## Output Formats

- **text** (default): Human-readable format with status indicators
- **json**: JSON format for programmatic use
- **yaml**: YAML format for configuration files

## Status Indicators

The text output uses visual indicators:
- `✓` - Success/Active
- `✗` - Failed/Canceled
- `⚠` - Warning (past_due, unpaid)
- `◐` - Pending/In progress
- `⏸` - Paused

## License

MIT
