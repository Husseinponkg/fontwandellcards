# Invitation and contribution cards

Create invitation or contribution cards with a live preview, then send the card link to guests by
Internet SMS, Mobile SMS (your own SIM) or a WhatsApp template through NextSMS. Every saved card
displays an event RSVP-check QR; scanning it opens a phone lookup for the guest's current RSVP.
Attending guests also receive a personal verification QR after confirming their RSVP.
Guests can confirm attendance or regrets on the public card; the private manage page lists RSVP replies
and shows attending, not attending, and total counts.

The FastAPI routes are implemented in `backend/services/cards.py` and mounted at `/cards`
by `backend/main.py`. This folder contains the templates and static assets used by those routes.
The default Blue Garden theme uses a formal deep-blue layout with a floral border. Navy & Gold,
Ivory Floral, and Send-off Poster designs are also available. The Send-off Poster uses a floral layout with a left-side portrait, dress-color swatches, and contact details.
Card makers can optionally upload a JPEG, PNG, or WebP couple photo (up to 5 MB). Venue and address
details display a compact embedded Google Map and a link to open directions. Public cards open with a
tap-to-open envelope, then reveal the invitation directly. Guests who confirm attendance see a
Swahili confirmation and verified check mark, along with a personal QR that opens a verification-only page.
Uploaded photos retain their natural proportions to avoid cropping; event countdowns use
`Africa/Dar_es_Salaam` local time.
Invitation cards require a venue and event date; they display the venue with the address and Google
Map when available, and show a live countdown. Add an event time for an exact hours/minutes countdown.
Time values accept standard 12/24-hour formats and Swahili clock time such as `Saa 12:00 jioni`.
The private card manager accepts an Excel guest list with `Name` and `Phone` columns and exports an
attendance workbook containing each guest's phone number and RSVP status.

## Tenant RSVP dashboard
- Cards created from the signed-in dashboard are stored with their tenant ID. Cards created from the
  standalone card maker without a tenant session remain unassigned and are not shown in tenant reports.
- The dashboard's RSVPs page shows the latest attending/declined response per guest and exports those
  tenant-scoped records to Excel. Responses remain stored in the card-maker SQLite database.
- Tenants can permanently remove a displayed RSVP response. The invitation and guest entry remain;
  for invited guests, the response, message, and response timestamp are cleared.
- Set `LEGACY_CARDS_OWNER_EMAIL` in the backend environment to the login email that owns existing
  cards. On that tenant's first authenticated dashboard request, previously unowned cards are
  assigned once to that tenant. Other tenants cannot claim those records.

The service needs a writable image directory:

    sudo install -d -o www-data -g www-data -m 750 /var/www/fontwandellcards/backend/uploads/card-images

## Run
From the `backend` directory:

    pip install -r requirements.txt
    uvicorn main:app --reload

## Optional settings
    NEXTSMS_TOKEN                         Dashboard > Customer Profile > Customization > API Keys
    NEXTSMS_SENDER=NEXTSMS                your approved Sender ID (SMS only)
    BASE_URL=https://cards.example.com    public address, used in verification QR codes and messages
    NEXTSMS_WA_ACCOUNT, NEXTSMS_WA_TEMPLATE   default WhatsApp account and approved template
    NEXTSMS_WA_PARAMS=name,title,link         template placeholders, in order
    NEXTSMS_VERIFY_TOKEN                      Verify Token for delivery callbacks
    CALLBACKURL=https://fontwandelevents.com/cards/webhook/nextsms

## How sending works
- Saving a card opens its private manage page: /cards/manage/<id>/<key>. Keep that address private,
  it is what lets you send. The public link /cards/card/<id> can only view the card.
- Guests: one per line, "255712345678, Asha" or "0712345678". Local numbers are converted.
  Use {name} in the message to personalise it.
- Internet SMS uses NextSMS single-recipient requests for one guest and multi-recipient requests
  for multiple guests. Regular SMS works on phones without WhatsApp or a smartphone.
-   The default invitation SMS includes event details and a personal RSVP link; single and bulk sends
  are selected automatically from the number of recipients. WhatsApp sends use the configured
  approved template and must include a `link` placeholder for RSVP tracking.
- Each saved card's event QR checks the RSVP status by phone; an attending guest's personal QR opens their verification-only page.
- Guests can submit an attendance response and optional note from the public card.
- Online feedback needs the card link; guests without web access can use the RSVP contact by phone or SMS.
- Delivery status: press "Refresh delivery status", or point the NextSMS webhook
  (Customization > Webhooks) to https://fontwandelevents.com/cards/webhook/nextsms.
- Mobile SMS needs the Android gateway app connected; WhatsApp needs a Meta-approved template.
