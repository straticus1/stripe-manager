# Stripe Manager CLI

A command-line tool for L1/L2 support teams to troubleshoot Stripe products, pricing, customers, subscriptions, and payments.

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

## Usage

```bash
./stripemanager.py <command> [subcommand] [options]
```

### Global Options

| Option | Description |
|--------|-------------|
| `-o, --output-file` | Write output to file |
| `-os, --output-format` | Output format: `json`, `yaml`, or `text` (default) |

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
