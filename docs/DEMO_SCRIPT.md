# HarvestLink AI — repeatable competition demo

This walkthrough uses **fictional sample accounts and sample produce data**. It is for demonstration only; it is not evidence of live farmer supply, buyer demand, prices, logistics capacity or a completed real-world delivery.

## 1. Start the application

Follow [DEPLOYMENT.md](DEPLOYMENT.md), or run the API locally using the repository's development instructions. Apply migrations with:

```bash
alembic upgrade head
uvicorn app.main:app --reload
```

Open `http://localhost:8000/dashboard`. API reference: `http://localhost:8000/docs`.

## 2. Create the demo administrator

Create the administrator from the server, after running `alembic upgrade head`:

```bash
cd backend
python -m app.create_admin admin@example.com
```

With Docker Compose: `docker compose exec api python -m app.create_admin admin@example.com`.
The command asks for a password. It will not promote an existing account, and public
registration never creates an administrator. For this demo use `DemoOnly-ChangeThis-123!`.

Sign in to `/dashboard` as this administrator. Keep this password for local demo use only; replace it for any shared environment.

## 3. Register the marketplace participants

Use the dashboard registration form to create:

| Role | Sample email | Sample organisation / details |
|---|---|---|
| Farmer | `farmer@example.com` | Amina Demo Farm |
| Buyer | `buyer@example.com` | Northstar Foods (buyer type: wholesaler in the dashboard demo) |
| Logistics provider | `carrier@example.com` | Demo Haulage; service areas Nasarawa and Abuja; mode truck |

Use the same demo-only password for each account. Sign in as administrator and approve the pending user verification cases. These are fictional demo identities; do not treat their approval as a real KYC check.

## 4. Create supply and demand

Sign in as the farmer and submit this sample produce offer:

- Crop: white sesame
- Quantity: 3,000 kg
- Quality: clean, dry, machine-sorted sample lot
- Location: Lafia, Nasarawa State
- Availability: choose a future date
- Asking price: optional; leave blank if not using a verified market quote

Sign in as administrator and approve the farmer's produce listing.

Sign in as the buyer and create this requirement:

- Crop: white sesame
- Minimum quantity: 1 tonne
- Maximum quantity: 5 tonnes
- Unit: tonne
- Destination/location: Nasarawa State
- Quality: clean, dry sesame

The buyer workspace should show the eligible, approved farmer listing with its match score and reasons.

## 5. Complete buyer–farmer negotiation

1. Buyer selects **Express interest** on the match.
2. Farmer opens **Buyer interests** and selects **Accept**.
3. Buyer proposes terms, for example 2 tonnes at NGN 1,500,000 per tonne, delivered to an Abuja warehouse on a mutually agreed future date.
4. Farmer reviews the proposal and selects **Confirm terms**.
5. Both parties can now view the transaction and its event history. An unrelated account should not be able to view it.

The price and delivery details above are illustrative negotiation inputs, not a market quotation or recommended sesame price.

## 6. Request and confirm transport

1. Buyer or farmer selects **Request transport quotes** on the confirmed transaction.
2. Sign in as the verified logistics provider and open **Logistics quotation requests**.
3. Provider submits an illustrative quote, e.g. NGN 250,000 with a two-day estimated transit time.
4. Buyer and farmer each approve the quote from their transaction view.
5. Provider selects **Confirm booking** only after both approvals are recorded.

The request closes after one provider confirms. Other quotations cannot create a second booking against the same request.

## 7. Record outcome

A buyer or farmer can record a delivery report with a short evidence note, or report an issue. A delivery report is a participant-submitted statement; it is not independent proof of delivery. For a live pilot, attach independently checkable delivery evidence and verify the physical outcome outside this demo.

## 8. Optional aggregator and storage workflow

1. Register a buyer account with business role **Aggregator / storekeeper**, then have the administrator approve it.
2. Sign in as the aggregator and record a stock lot with a real ownership/lot reference. Do not enter a third-party supplier lead as owned stock.
3. Register a separate verified buyer account and submit a stock offer against the lot.
4. Return to the aggregator account and accept the offer. The platform reserves the quantity; cancelling the deal releases the reservation.
5. Register a verified buyer account with business role **Independent storage operator** and register a facility with capacity and accepted commodities.
6. As the stock-owning aggregator, request storage for its lot. As the storage operator, review and accept the request. Ownership remains with the aggregator.

## 9. Optional market intelligence and farmer evidence

- A verified participant submits a dated price observation with its source, unit, currency and price range. It remains pending until an administrator reviews it.
- Only approved observations appear in the market summary; no prices are invented when there is insufficient evidence.
- A farmer can attach an HTTPS evidence link to a saved activity and create a scoped, expiring report link for a named recipient. The farmer can revoke that link.
- A farmer can record a crop-health case and request a three-day forecast using coordinates. The crop-health guidance is preliminary and is not a diagnosis or pesticide prescription.
- WhatsApp link challenges can be generated in the farmer dashboard. Live message exchange remains disabled until the Meta business number, credentials and HTTPS webhook are configured and tested.



## Competition demo video storyboard (about 2 minutes)

Record this only after the browser walkthrough has passed. Use fictional accounts and clearly label sample values. Keep the app visible while narrating; do not overlay fake transaction totals, farmer counts or impact metrics.

| Time | Screen action | Suggested narration |
|---|---|---|
| 0:00–0:08 | Title card, then HarvestLink dashboard | “HarvestLink AI helps coordinate agricultural sourcing from a farmer's offer to a buyer-confirmed delivery.” |
| 0:08–0:25 | Sign in as farmer; use the message box; edit the interpreted activity; confirm save | “A farmer can record farm activity in plain language, review every interpreted field and decide what is saved. Records remain self-reported until evidence is reviewed.” |
| 0:25–0:40 | Submit a sample produce offer; open offer progress | “A produce offer enters a durable workflow. The farmer can see each agent stage, current status and retry state.” |
| 0:40–0:55 | Sign in as administrator; approve the demo identity and listing | “Trust checks do not silently certify a farmer. An administrator reviews identity and listing evidence before publication.” |
| 0:55–1:10 | Sign in as buyer; create a sample requirement; show eligible match and reasons | “Matching compares approved supply with verified buyer requirements. A match is a suggestion, not a reservation.” |
| 1:10–1:28 | Express interest; switch to farmer; accept; switch to buyer; propose terms; farmer confirms | “The buyer and farmer control the commercial conversation. Terms are recorded only after the required participant confirmation.” |
| 1:28–1:45 | Request transport quotes; logistics provider submits quote; both sides approve; provider confirms | “Transport is coordinated through quotations and two-party approval before a provider confirms the booking.” |
| 1:45–1:58 | Show aggregator stock and storage booking, then market observation review | “Separate aggregator and storage roles keep stock ownership distinct from storage services. Market observations require a source and human review.” |
| 1:58–2:10 | Show farmer evidence sharing and close on limitations | “Farmers can share a private, expiring report link. This prototype does not process payments, dispatch carriers or guarantee a loan, and live WhatsApp requires Meta setup.” |

### Recording checklist

- Use the same demo accounts and values as the repeatable walkthrough above.
- Wait for the workflow worker to finish before recording the progress result.
- Capture the administrator review and buyer match using actual UI responses from the demo database.
- Do not display API keys, passwords, access tokens, private farmer data or real phone numbers.
- Do not claim a real-world completed transaction, export, farmer count, buyer commitment or loan outcome.
- If any screen fails, stop and fix the workflow before recording; do not edit around a broken feature and imply it worked.
- Keep the final video and narration consistent with the pitch deck's prototype-status and limitation statements.

## Expected demonstration

The demo should show a traceable journey:

**approved farmer supply → buyer match → buyer interest → farmer response → proposed terms → farmer confirmation → logistics quote → both-party approval → provider booking confirmation → delivery report or issue record.**

All displayed sample values and accounts are fictional. No payment, escrow, real carrier dispatch, live WhatsApp messaging or export clearance is performed by this MVP.
