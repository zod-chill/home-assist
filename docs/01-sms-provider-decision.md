# SMS Provider Decision

**Status:** Final — Task 06 (2026-12-24)
**Winner:** **Twilio**

## Recommendation

Twilio is the winner. At ~50 texts/month the per-text price gap between Twilio
($0.0083) and the cheapest options (Bird $0.0035, Telnyx $0.0040) is worth
roughly $0.15–0.30 per month — noise. What matters at this volume is
onboarding friction and docs quality, and Twilio is the safe, well-documented
default for a small personal app: no-credit-card free trial with $15 credit,
the clearest console flow for buying a number and reading out credentials,
excellent REST/SDK docs, and a first-party Python SDK (`twilio`) that task 07
will use.

**Alternatives:** the cheaper bulk option is **Bird** at ~$0.007–0.0085 per
text all-in ($0.0035/segment + carrier fee) — worth revisiting only if volume
ever grows large enough for the $0.0048/segment gap to matter.

## Provider comparison

All prices verified against each vendor's live pricing page on **2026-12-24**
(Twilio: twilio.com/en-us/sms/pricing/us; Bird: bird.com/pricing/sms/us;
Telnyx: telnyx.com/pricing/messaging; Plivo: plivo.com/sms/pricing/us;
Vonage: vonage.com/communications-apis/sms/pricing). Carrier fees are
pass-through, per segment, for AT&T / T-Mobile / Verizon long-code outbound
($0.0035 / $0.0045 / $0.0050).

| Provider | US SMS (per segment) | + carrier fee (AT&T/T-Mobile/Verizon) | All-in per text | Local number | Trial/notes |
|---|---|---|---|---|---|
| Bird | $0.0035 | +$0.0035–0.005 | ~$0.007–0.0085 | ~$0.50/mo | Cheapest published rate; pay-as-you-go, no trial credit; smaller platform |
| Telnyx | $0.0040 | +$0.0035–0.005 | ~$0.0075–0.0085 | $1.00/mo | $5 test credit; strong API; 24/7 human support gated to a $2,000/mo plan |
| Plivo | $0.0077 | +$0.0035–0.005 | ~$0.0112–0.0127 | $0.50/mo | ⚠️ SMS is Enterprise-plan-gated ($1,000/mo min) — disqualified |
| **Twilio** | **$0.0083** | **+$0.0035–0.005** | **~$0.0118–0.0133** | **$1.15/mo** | **$15 free credit, no card; 30-day trial; best docs/ecosystem** |
| Vonage | $0.0086 | +$0.0035–0.005 | ~$0.0121–0.0136 | $1.28/mo + $1.09 setup | RCS/WhatsApp extras we don't need |

## Total monthly cost — Twilio at ~50 texts/month

| Item | Cost | Type |
|---|---|---|
| 50 texts × $0.0118–0.0133 all-in | $0.59–$0.67 | recurring /mo |
| US local number rental | $1.15 | recurring /mo |
| 10DLC sole-proprietor brand registration | $4.50 | **one-time** |
| 10DLC campaign vetting | $15.00 | **one-time** |
| 10DLC campaign fee (low-volume use case) | $1.50–$2.00 | recurring /mo |

- **First month ≈ $22.80–$23.35** (includes the $19.50 one-time 10DLC).
- **Ongoing ≈ $3.30–$3.85/month** after that.
- If 10DLC registration is skipped (see below): ongoing ≈ **$1.80/month** and
  no one-time cost — at the cost of the "Unknown Sender" label and reduced
  deliverability.

## Procurement: account → number → credentials

1. **Create a Twilio account** — go to
   <https://www.twilio.com/try-twilio> and sign up (email + password, **no
   credit card required**). You land in the Console at
   <https://console.twilio.com>. The account starts in **trial mode** with
   $15 of free credit and a 30-day expiry.
2. **Buy a US phone number** — Console → **Phone Numbers → Buy a number** →
   "Buy a number" tab → Country: **United States** → search by city or ZIP →
   pick a number → **Buy** ($1.15/month). Note the E.164 number, e.g.
   `+15551234567` — this becomes `SMS_FROM`.
3. **Obtain API credentials** — Console → **Account Info** (top of the left
   nav). Copy:
   - **Account SID** (starts with `AC`) → `TWILIO_ACCOUNT_SID`
   - **Auth Token** (Account Info → Auth Token section) → `TWILIO_AUTH_TOKEN`

   The auth token is shown once per display; if you lose it, regenerate it
   under Account Info → Auth Token → "Generate new token".

## Env vars the app uses

The app reads exactly these four names (task 07 adds them to
`backend/app/core/config.py`'s `Settings`, which loads `backend/.env` via
pydantic-settings). All four go in **`backend/.env`** (gitignored), mirrored
as placeholders in **`backend/.env.example`** (committed):

| Env var | Value | Where it goes |
|---|---|---|
| `SMS_PROVIDER` | `fake` or `twilio` | `backend/.env` |
| `SMS_FROM` | purchased number, E.164, e.g. `+15551234567` | `backend/.env` |
| `TWILIO_ACCOUNT_SID` | `AC…` from Account Info | `backend/.env` |
| `TWILIO_AUTH_TOKEN` | Auth Token from Account Info | `backend/.env` |

## 10DLC registration

**What it is:** A2P 10DLC (application-to-person, 10-digit long code) is the
US carrier framework that requires apps sending SMS from a 10-digit number to
register a **brand** and a **campaign** with The Campaign Registry (TCR),
routed through Twilio's Trust Center. Unregistered long-code A2P traffic is
still delivered but filtered more aggressively, and recipients see the sender
as "Unknown".

**Who does what:** the human account owner does everything in the Twilio
console; the app itself does no 10DLC work — it just sends from the
registered number.

**Can it be skipped at ~50 texts/month?** Yes, in practice — that is the
short-term path. But the low-friction registration path is cheap and takes
~15 minutes with no EIN, so do it once:

1. Console → **Messaging → A2P 10DLC → Brands → Register a brand** → choose
   **Sole Proprietor** (no EIN required, personal details only) → $4.50
   one-time.
2. **Campaigns → Create a campaign** → use case **Low Volume** → $15 one-time
   vetting + $1.50–$2.00/month.
3. Attach the purchased number to the campaign.

Trial accounts can also send A2P 10DLC traffic from trial numbers without
registration, which is how the manual test below works before any 10DLC
signup.

## Manual test send (before task 08 runs)

With `backend/.env` filled in, send a real SMS straight to the Twilio
Messages REST API — no app code needed:

```bash
set -a; source backend/.env; set +a
curl -X POST "https://api.twilio.com/2010-04-01/Accounts/$TWILIO_ACCOUNT_SID/Messages.json" \
  --user "$TWILIO_ACCOUNT_SID:$TWILIO_AUTH_TOKEN" \
  -d "From=$SMS_FROM" \
  -d "To=+15551234567" \
  -d "Body=home-assist: manual test"
```

Or without curl, stdlib-only:

```bash
set -a; source backend/.env; set +a
python3 -c "
import base64, json, os, urllib.request
sid, token = os.environ['TWILIO_ACCOUNT_SID'], os.environ['TWILIO_AUTH_TOKEN']
auth = 'Basic ' + base64.b64encode(f'{sid}:{token}'.encode()).decode()
req = urllib.request.Request(
    f'https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json',
    data=f'From={os.environ[\"SMS_FROM\"]}&To=+15551234567&Body=home-assist+test'.encode(),
    headers={'Authorization': auth, 'Content-Type': 'application/x-www-form-urlencoded'},
)
print(json.load(urllib.request.urlopen(req))['status'])
"
```

A `201 Created` response (or `status: "queued"` in the JSON) means the text
is on its way. **Trial-account caveat:** trial accounts can only send to
**verified numbers** — add the recipient's number under Console → **Trial →
Verified numbers** first, or the send fails with a 63350 error.
