# SMS Setup — Twilio (zero to working credentials)

Follow these steps in order. Total time: ~15 minutes. Cost: $19.50 one-time
(10DLC) + ~$1.80–3.85/month.

## 1. Create a Twilio account (free trial, no card)

1. Go to <https://www.twilio.com/try-twilio> and click **Start your free
   account**.
2. Sign up with your email + password. **No credit card is required.**
3. You land in the Console at <https://console.twilio.com>, in **trial mode**:
   $15 free credit, 30-day expiry.

## 2. Buy a US phone number ($1.15/month)

1. Console → **Phone Numbers → Buy a number** → "Buy a number" tab.
2. Country: **United States**. Search by city or ZIP, pick a number, click
   **Buy**.
3. Copy the E.164 number (e.g. `+15551234567`). This is your `SMS_FROM`.

## 3. Get the API credentials

1. Console → **Account Info** (top of the left nav).
2. Copy the **Account SID** (starts with `AC`). → `TWILIO_ACCOUNT_SID`
3. Under Account Info → **Auth Token**, copy the token. → `TWILIO_AUTH_TOKEN`
   (if you ever lose it: Account Info → Auth Token → "Generate new token").

## 4. Put the secrets in the repo

Create `backend/.env` (gitignored). Mirror `backend/.env.example` and fill in:

```dotenv
DATABASE_URL=postgresql+psycopg://home_assist:home_assist@localhost:5432/home_assist
CORS_ORIGINS=["http://localhost:5173"]
APP_VERSION=0.1.0
SMS_PROVIDER=twilio
SMS_FROM=+15551234567
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=your_auth_token
```

| Env var | Value | Source |
|---|---|---|
| `SMS_PROVIDER` | `twilio` (or `fake` for dev) | — |
| `SMS_FROM` | the number from step 2 | Twilio Console → Phone Numbers |
| `TWILIO_ACCOUNT_SID` | `AC…` | Console → Account Info |
| `TWILIO_AUTH_TOKEN` | the token | Console → Account Info → Auth Token |

Never commit `backend/.env`. `backend/.env.example` holds the same names with
placeholder values only.

## 5. Test-send a real SMS

```bash
set -a; source backend/.env; set +a
curl -X POST "https://api.twilio.com/2010-04-01/Accounts/$TWILIO_ACCOUNT_SID/Messages.json" \
  --user "$TWILIO_ACCOUNT_SID:$TWILIO_AUTH_TOKEN" \
  -d "From=$SMS_FROM" \
  -d "To=+15551234567" \
  -d "Body=home-assist: setup test"
```

`201 Created` = success. **Trial caveat:** trial accounts can only send to
**verified numbers** — add the recipient number under Console → **Trial →
Verified numbers** first.

## 6. (Recommended) 10DLC registration — ~15 min, no EIN

1. Console → **Messaging → A2P 10DLC → Brands → Register a brand** →
   **Sole Proprietor** (personal details only) → $4.50 one-time.
2. **Campaigns → Create a campaign** → use case **Low Volume** → $15 one-time
   vetting + $1.50–2.00/month.
3. Attach the number from step 2 to the campaign.

Until this is done the number still sends, but recipients see "Unknown" as the
sender and deliverability is lower. At our volume (~50 texts/month) that is
tolerable short-term.

## Billing & trial caveats

- **Free trial credit:** $15, no card. Trial expires in **30 days** — upgrade
  (add a payment method) before then or the account is closed and the number
  released.
- **When credit runs out / after upgrade:** you're on pay-as-you-go. Usage
  bills to the card on file; if the account runs out of funds, new sends fail
  with an error (nothing is silently dropped or queued forever).
- **Recurring:** number rental $1.15/month + 10DLC campaign fee
  $1.50–2.00/month (step 6).
- **One-time:** 10DLC brand $4.50 + campaign vetting $15.00 (step 6).
- **Per text:** $0.0083 + $0.0035–0.005 carrier fee ≈ **$0.0118–0.0133** per
  160-character segment. A message over 160 chars (or with emoji) bills as
  multiple segments — keep notification texts short.
