# Invitation and contribution cards

Create invitation or contribution cards with a live preview and a QR code, then send the card
link to guests by Internet SMS, Mobile SMS (your own SIM) or a WhatsApp template through NextSMS.
Guests can RSVP and leave a message on the public card; replies are visible on its private manage page.

The FastAPI routes are implemented in `backend/services/cards.py` and mounted at `/cards`
by `backend/main.py`. This folder contains the templates and static assets used by those routes.
Card makers can optionally upload a JPEG, PNG, or WebP couple photo (up to 5 MB). Venue and address
details display an embedded Google Map and a link to open directions.

The service needs a writable image directory:

    sudo install -d -o www-data -g www-data -m 750 /var/www/fontwandellcards/backend/uploads/card-images

## Run
From the `backend` directory:

    pip install -r requirements.txt
    uvicorn main:app --reload

## Optional settings
    NEXTSMS_TOKEN                         Dashboard > Customer Profile > Customization > API Keys
    NEXTSMS_SENDER=NEXTSMS                your approved Sender ID (SMS only)
    BASE_URL=https://cards.example.com    public address, used in QR codes and messages
    NEXTSMS_WA_ACCOUNT, NEXTSMS_WA_TEMPLATE   default WhatsApp account and approved template
    NEXTSMS_WA_PARAMS=name,title,link         template placeholders, in order
    NEXTSMS_VERIFY_TOKEN                      Verify Token for delivery callbacks

## How sending works
- Saving a card opens its private manage page: /cards/manage/<id>/<key>. Keep that address private,
  it is what lets you send. The public link /cards/card/<id> can only view the card.
- Guests: one per line, "255712345678, Asha" or "0712345678". Local numbers are converted.
  Use {name} in the message to personalise it.
- Internet SMS uses NextSMS single-recipient requests for one guest and multi-recipient requests
  for multiple guests. Regular SMS works on phones without WhatsApp or a smartphone.
- The default SMS includes event details and the RSVP contact when provided, so recipients can
  read the essentials without opening the card link.
- The unsaved preview uses `backend/services/image.png`; each saved card gets a QR code for its own link.
- Guests can submit an attendance response and optional note from the public card.
- Online feedback needs the card link; guests without web access can use the RSVP contact by phone or SMS.
- "Test only" calls the NextSMS /test/ endpoints: nothing is sent or charged.
- Delivery status: press "Refresh delivery status", or point the NextSMS webhook
  (Customization > Webhooks) to https://<your-domain>/cards/webhook/nextsms.
- Mobile SMS needs the Android gateway app connected; WhatsApp needs a Meta-approved template.
