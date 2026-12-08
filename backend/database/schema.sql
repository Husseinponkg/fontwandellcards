-- ============================================================================
-- 00_create_db.sql
-- Run with psql as a superuser. Requires PostgreSQL 15+
-- (security_invoker views, ON DELETE SET NULL (column_list)).
-- ============================================================================

-- FIX 4: Idempotent database creation (CREATE DATABASE has no IF NOT EXISTS)
SELECT 'CREATE DATABASE cards'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'cards')\gexec


-- ============================================================================
-- 02_schema.sql  TABLES, CONSTRAINTS, INDEXES, VIEWS   (PostgreSQL 15+)
-- ============================================================================

-- ---------------------------------------------------------------------------
-- PLATFORM LEVEL
-- ---------------------------------------------------------------------------
CREATE TABLE admins (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    email       VARCHAR(150) NOT NULL UNIQUE,
    password    VARCHAR(255) NOT NULL,            -- store a bcrypt/argon2 hash only
    created_at  TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE packages (
    id                   SERIAL PRIMARY KEY,
    created_by_admin_id  INT REFERENCES admins(id) ON DELETE SET NULL,
    name                 VARCHAR(100) NOT NULL UNIQUE,
    price_tzs            DECIMAL(12,2) NOT NULL CHECK (price_tzs >= 0),
    sms_credits          INT NOT NULL DEFAULT 0 CHECK (sms_credits >= 0),
    whatsapp_credits     INT NOT NULL DEFAULT 0 CHECK (whatsapp_credits >= 0),
    email_credits        INT NOT NULL DEFAULT 0 CHECK (email_credits >= 0),
    description          TEXT,
    is_active            BOOLEAN NOT NULL DEFAULT TRUE,
    created_at           TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at           TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE platform_payment_accounts (
    id                    SERIAL PRIMARY KEY,
    payment_type          VARCHAR(30) NOT NULL CHECK (payment_type IN ('lipa_namba','selcom_namba')),
    network_or_provider   VARCHAR(60) NOT NULL,
    till_number           VARCHAR(30) NOT NULL UNIQUE,
    account_name          VARCHAR(120) NOT NULL,
    ussd_instructions     TEXT,
    is_active             BOOLEAN NOT NULL DEFAULT TRUE,
    created_at            TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at            TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- ---------------------------------------------------------------------------
-- TENANTS
-- ---------------------------------------------------------------------------
CREATE TABLE tenants (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    email       VARCHAR(150) NOT NULL UNIQUE,
    password    VARCHAR(255) NOT NULL,            -- hash only
    phone       VARCHAR(20)  NOT NULL,
    created_at  TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE tenant_wallets (
    tenant_id         INT PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
    sms_balance       INT NOT NULL DEFAULT 0 CHECK (sms_balance >= 0),
    whatsapp_balance  INT NOT NULL DEFAULT 0 CHECK (whatsapp_balance >= 0),
    email_balance     INT NOT NULL DEFAULT 0 CHECK (email_balance >= 0),
    updated_at        TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE sending_channels (
    tenant_id         INT PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
    sms_enabled       BOOLEAN NOT NULL DEFAULT FALSE,
    sms_sender_id     VARCHAR(11),
    email_enabled     BOOLEAN NOT NULL DEFAULT FALSE,
    reply_to_email    VARCHAR(150),
    whatsapp_enabled  BOOLEAN NOT NULL DEFAULT FALSE,
    created_at        TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at        TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE tenant_settings (
    id             SERIAL PRIMARY KEY,
    tenant_id      INT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    setting_name   VARCHAR(100) NOT NULL,
    setting_value  VARCHAR(255) NOT NULL,
    created_at     TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at     TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (tenant_id, setting_name)
);

CREATE TABLE feedbacks (
    id             SERIAL PRIMARY KEY,
    tenant_id      INT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    feedback_text  TEXT NOT NULL,
    created_at     TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at     TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- ---------------------------------------------------------------------------
-- CREDIT ORDERS & PAYMENTS
-- ---------------------------------------------------------------------------
CREATE SEQUENCE credit_order_number_seq;

CREATE TABLE credit_orders (
    id                        SERIAL PRIMARY KEY,
    order_number              VARCHAR(30) NOT NULL UNIQUE
        DEFAULT ('ORD-' || to_char(CURRENT_TIMESTAMP,'YYYY') || '-' ||
                 lpad(nextval('credit_order_number_seq')::TEXT, 4, '0')),
    tenant_id                 INT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    package_id                INT REFERENCES packages(id) ON DELETE SET NULL,
    sms_credits_ordered       INT NOT NULL DEFAULT 0 CHECK (sms_credits_ordered >= 0),
    whatsapp_credits_ordered  INT NOT NULL DEFAULT 0 CHECK (whatsapp_credits_ordered >= 0),
    email_credits_ordered     INT NOT NULL DEFAULT 0 CHECK (email_credits_ordered >= 0),
    total_amount_tzs          DECIMAL(12,2) NOT NULL CHECK (total_amount_tzs > 0),
    status                    VARCHAR(25) NOT NULL DEFAULT 'awaiting_payment'
        CHECK (status IN ('awaiting_payment','payment_submitted','completed','cancelled')),
    created_at                TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at                TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (id, tenant_id),
    CONSTRAINT chk_at_least_one_credit CHECK (
        sms_credits_ordered > 0 OR whatsapp_credits_ordered > 0 OR email_credits_ordered > 0)
);

CREATE TABLE payment_transactions (
    id                      SERIAL PRIMARY KEY,
    order_id                INT NOT NULL,
    tenant_id               INT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    payment_account_id      INT NOT NULL REFERENCES platform_payment_accounts(id) ON DELETE RESTRICT,
    payment_channel         VARCHAR(30) NOT NULL CHECK (payment_channel IN ('lipa_namba','selcom_namba')),
    receipt_reference       VARCHAR(60) NOT NULL UNIQUE,
    payer_phone             VARCHAR(20) NOT NULL,
    payer_name              VARCHAR(100),
    amount_paid_tzs         DECIMAL(12,2) NOT NULL CHECK (amount_paid_tzs > 0),
    receipt_screenshot_url  TEXT,
    status                  VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending','confirmed','rejected')),
    confirmed_by_admin_id   INT REFERENCES admins(id) ON DELETE SET NULL,
    confirmed_at            TIMESTAMPTZ,
    admin_remarks           TEXT,
    created_at              TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at              TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (order_id, tenant_id) REFERENCES credit_orders(id, tenant_id) ON DELETE CASCADE
);

-- ---------------------------------------------------------------------------
-- ACTIVITIES, TEMPLATES, INVITATIONS, CONTRIBUTIONS
-- (composite FKs guarantee a child can never point at another tenant's row)
-- ---------------------------------------------------------------------------
CREATE TABLE activities (
    id                    SERIAL PRIMARY KEY,
    tenant_id             INT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    title                 VARCHAR(150) NOT NULL,
    activity_type         VARCHAR(50) NOT NULL DEFAULT 'wedding',
    activity_date         TIMESTAMPTZ NOT NULL,
    location_name         VARCHAR(255) NOT NULL,
    location_map_url      TEXT,
    payment_instructions  TEXT,
    description           TEXT,
    status                VARCHAR(20) NOT NULL DEFAULT 'upcoming'
        CHECK (status IN ('upcoming','ongoing','completed','cancelled')),
    created_at            TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at            TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (id, tenant_id)
);

CREATE TABLE card_templates (
    id                 SERIAL PRIMARY KEY,
    tenant_id          INT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    activity_id        INT NOT NULL,
    card_type          VARCHAR(20) NOT NULL CHECK (card_type IN ('contribution','invitation')),
    name               VARCHAR(100) NOT NULL,
    header             VARCHAR(255),
    footer             VARCHAR(255),
    html_template      TEXT NOT NULL,
    preview_image_url  TEXT,
    design_config      JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at         TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at         TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (id, tenant_id),
    FOREIGN KEY (activity_id, tenant_id) REFERENCES activities(id, tenant_id) ON DELETE CASCADE
);

CREATE TABLE invitations (
    id                       SERIAL PRIMARY KEY,
    tenant_id                INT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    activity_id              INT NOT NULL,
    card_template_id         INT,
    card_type                VARCHAR(20) NOT NULL DEFAULT 'invitation'
        CHECK (card_type IN ('contribution','invitation')),
    -- these three are auto-filled by trigger trg_invitations_before_write
    invitation_code          VARCHAR(15) NOT NULL UNIQUE,
    qr_code                  VARCHAR(255) NOT NULL UNIQUE,
    public_slug              VARCHAR(64) NOT NULL UNIQUE,
    rendered_card_image_url  TEXT,
    invitee_name             VARCHAR(100) NOT NULL,
    invitee_phone            VARCHAR(20),
    invitee_email            VARCHAR(100),
    number_of_invites        INT NOT NULL DEFAULT 1 CHECK (number_of_invites >= 1),
    checked_in_count         INT NOT NULL DEFAULT 0 CHECK (checked_in_count >= 0),
    status                   VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending','accepted','confirmed','declined','checked_in')),
    created_at               TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at               TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (id, tenant_id),
    UNIQUE (id, activity_id, tenant_id),
    CONSTRAINT chk_valid_checkin CHECK (checked_in_count <= number_of_invites),
    FOREIGN KEY (activity_id, tenant_id) REFERENCES activities(id, tenant_id) ON DELETE CASCADE,
    FOREIGN KEY (card_template_id, tenant_id) REFERENCES card_templates(id, tenant_id)
        ON DELETE SET NULL (card_template_id)
);

CREATE TABLE contributions (
    id                 SERIAL PRIMARY KEY,
    tenant_id          INT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    activity_id        INT NOT NULL,
    invitation_id      INT NOT NULL,
    pledged_amount     DECIMAL(12,2) NOT NULL DEFAULT 0.00 CHECK (pledged_amount >= 0),
    paid_amount        DECIMAL(12,2) NOT NULL DEFAULT 0.00 CHECK (paid_amount >= 0),
    payment_method     VARCHAR(50),
    payment_reference  VARCHAR(100),
    payment_note       VARCHAR(255),
    created_at         TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at         TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (invitation_id, activity_id, tenant_id)
        REFERENCES invitations(id, activity_id, tenant_id) ON DELETE CASCADE
);

CREATE TABLE card_render_queue (
    id             SERIAL PRIMARY KEY,
    tenant_id      INT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    activity_id    INT NOT NULL,
    invitation_id  INT NOT NULL UNIQUE,
    status         VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending','processing','completed','failed')),
    error_message  TEXT,
    created_at     TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at     TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (invitation_id, activity_id, tenant_id)
        REFERENCES invitations(id, activity_id, tenant_id) ON DELETE CASCADE
);

-- ---------------------------------------------------------------------------
-- GATE SCANNERS & AUDIT LOGS
-- ---------------------------------------------------------------------------
CREATE TABLE gate_scanners (
    id            SERIAL PRIMARY KEY,
    tenant_id     INT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    activity_id   INT NOT NULL,
    scanner_name  VARCHAR(100) NOT NULL,
    phone         VARCHAR(20),
    access_pin    VARCHAR(255) NOT NULL,          -- hash only
    gate_label    VARCHAR(60) DEFAULT 'Main Entrance',
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at    TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (id, tenant_id),
    FOREIGN KEY (activity_id, tenant_id) REFERENCES activities(id, tenant_id) ON DELETE CASCADE
);

CREATE TABLE gate_scan_logs (
    id               SERIAL PRIMARY KEY,
    tenant_id        INT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    activity_id      INT NOT NULL,
    invitation_id    INT,
    scanner_id       INT,
    scanned_qr_code  VARCHAR(255) NOT NULL,
    guests_admitted  INT NOT NULL DEFAULT 0 CHECK (guests_admitted >= 0),
    scan_result      VARCHAR(30) NOT NULL CHECK (scan_result IN
        ('valid','partial_admitted','already_fully_used','not_accepted',
         'invalid_qr','wrong_activity','exceeds_pax')),
    notes            VARCHAR(255),
    scanned_at       TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (activity_id, tenant_id) REFERENCES activities(id, tenant_id) ON DELETE CASCADE,
    FOREIGN KEY (invitation_id, tenant_id) REFERENCES invitations(id, tenant_id)
        ON DELETE SET NULL (invitation_id),
    FOREIGN KEY (scanner_id, tenant_id) REFERENCES gate_scanners(id, tenant_id)
        ON DELETE SET NULL (scanner_id)
);

-- ---------------------------------------------------------------------------
-- MESSAGING
-- ---------------------------------------------------------------------------
CREATE TABLE message_campaigns (
    id                  SERIAL PRIMARY KEY,
    tenant_id           INT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    activity_id         INT NOT NULL,
    target_card_type    VARCHAR(20) CHECK (target_card_type IN ('contribution','invitation','all')),
    campaign_name       VARCHAR(150) NOT NULL,
    channel             VARCHAR(20) NOT NULL CHECK (channel IN ('sms','whatsapp','email')),
    message_subject     VARCHAR(255),
    message_body        TEXT NOT NULL,
    total_recipients    INT NOT NULL DEFAULT 0,
    total_credits_used  INT NOT NULL DEFAULT 0,
    status              VARCHAR(30) NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued','processing','completed','partial_failed')),
    scheduled_at        TIMESTAMPTZ,
    created_at          TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (id, tenant_id),
    FOREIGN KEY (activity_id, tenant_id) REFERENCES activities(id, tenant_id) ON DELETE CASCADE
);
CREATE TABLE sms(
id        SERIAL PRIMARY KEY,
sms       VARCHAR(100),
whatsapp  VARCHAR(100),
mobile_sms VARCHAR(100)
);
CREATE TABLE message_dispatches (
    id                   SERIAL PRIMARY KEY,
    tenant_id            INT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    activity_id          INT NOT NULL,
    invitation_id        INT NOT NULL,
    campaign_id          INT,
    dispatch_mode        VARCHAR(10) NOT NULL DEFAULT 'single' CHECK (dispatch_mode IN ('single','bulk')),
    channel              VARCHAR(20) NOT NULL CHECK (channel IN ('sms','whatsapp','email')),
    recipient            VARCHAR(150) NOT NULL,
    message_content      TEXT NOT NULL,
    media_image_url      TEXT,
    interactive_link     TEXT,
    credits_used         INT NOT NULL DEFAULT 1 CHECK (credits_used >= 1),
    provider_message_id  VARCHAR(255),
    status               VARCHAR(30) NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued','sent','delivered','read','failed')),
    error_reason         TEXT,
    sent_at              TIMESTAMPTZ,
    delivered_at         TIMESTAMPTZ,
    created_at           TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at           TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_single_has_no_campaign CHECK (dispatch_mode <> 'single' OR campaign_id IS NULL),
    FOREIGN KEY (invitation_id, activity_id, tenant_id)
        REFERENCES invitations(id, activity_id, tenant_id) ON DELETE CASCADE,
    FOREIGN KEY (campaign_id, tenant_id) REFERENCES message_campaigns(id, tenant_id)
        ON DELETE SET NULL (campaign_id)
);

-- ---------------------------------------------------------------------------
-- REPORT EXPORTS
-- ---------------------------------------------------------------------------
CREATE TABLE report_exports (
    id                  SERIAL PRIMARY KEY,
    tenant_id           INT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    activity_id         INT NOT NULL,
    report_type         VARCHAR(50) NOT NULL,
    file_format         VARCHAR(10) NOT NULL DEFAULT 'xlsx',
    file_url            TEXT NOT NULL,
    generated_by_email  VARCHAR(150),
    created_at          TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (activity_id, tenant_id) REFERENCES activities(id, tenant_id) ON DELETE CASCADE
);

-- ---------------------------------------------------------------------------
-- VIEWS  (security_invoker => RLS of the calling user applies)
-- ---------------------------------------------------------------------------
CREATE VIEW interactive_card_view WITH (security_invoker = true) AS
SELECT
    i.tenant_id, i.activity_id,
    i.public_slug, i.invitation_code, i.qr_code, i.card_type,
    i.rendered_card_image_url, i.invitee_name, i.number_of_invites,
    i.checked_in_count, i.status AS rsvp_status,
    a.title AS activity_title, a.activity_date, a.location_name,
    a.location_map_url, a.payment_instructions,
    t.header AS card_header, t.footer AS card_footer,
    COALESCE(SUM(c.pledged_amount),0) AS total_pledged,
    COALESCE(SUM(c.paid_amount),0)    AS total_paid,
    COALESCE(SUM(c.pledged_amount),0) - COALESCE(SUM(c.paid_amount),0) AS remaining_balance
FROM invitations i
JOIN activities a ON a.id = i.activity_id
LEFT JOIN card_templates t ON t.id = i.card_template_id
LEFT JOIN contributions c ON c.invitation_id = i.id
GROUP BY i.id, a.id, t.id;

CREATE VIEW xlsx_activity_export_view WITH (security_invoker = true) AS
SELECT
    i.tenant_id, i.activity_id,
    a.title AS activity_name,
    i.invitation_code AS card_code,
    UPPER(i.card_type) AS card_category,
    i.invitee_name AS guest_name,
    i.invitee_phone AS phone,
    i.invitee_email AS email,
    i.number_of_invites AS pax_allowed,
    i.checked_in_count AS pax_attended,
    COALESCE(SUM(c.pledged_amount),0) AS pledged_tzs,
    COALESCE(SUM(c.paid_amount),0)    AS contributed_tzs,
    COALESCE(SUM(c.pledged_amount),0) - COALESCE(SUM(c.paid_amount),0) AS balance_due_tzs,
    i.status AS attendance_status
FROM invitations i
JOIN activities a ON a.id = i.activity_id
LEFT JOIN contributions c ON c.invitation_id = i.id
GROUP BY i.id, a.title;

-- Platform-only: NEVER granted to tenant_app_user.
-- NOTE: this view runs as its owner (security_definer by default).
-- Do not add a GRANT SELECT to tenant_app_user on this view.
CREATE VIEW admin_pending_payments_view AS
SELECT
    pt.id AS payment_id, pt.status AS payment_status, pt.payment_channel,
    ppa.network_or_provider, ppa.till_number,
    pt.receipt_reference, pt.payer_phone, pt.payer_name, pt.amount_paid_tzs,
    pt.receipt_screenshot_url, pt.created_at AS submitted_at,
    co.id AS order_id, co.order_number, co.total_amount_tzs AS expected_amount_tzs,
    co.sms_credits_ordered, co.whatsapp_credits_ordered, co.email_credits_ordered,
    tn.id AS tenant_id, tn.name AS tenant_name, tn.phone AS tenant_phone
FROM payment_transactions pt
JOIN credit_orders co ON co.id = pt.order_id
JOIN tenants tn ON tn.id = pt.tenant_id
JOIN platform_payment_accounts ppa ON ppa.id = pt.payment_account_id;

-- ---------------------------------------------------------------------------
-- INDEXES  (UNIQUE columns already have indexes; only non-redundant ones here)
-- ---------------------------------------------------------------------------
CREATE INDEX idx_credit_orders_tenant        ON credit_orders(tenant_id, status);
CREATE INDEX idx_payment_tx_order            ON payment_transactions(order_id);
CREATE INDEX idx_payment_tx_tenant           ON payment_transactions(tenant_id, status);
CREATE INDEX idx_activities_tenant           ON activities(tenant_id);
CREATE INDEX idx_templates_activity_type     ON card_templates(tenant_id, activity_id, card_type);
CREATE INDEX idx_invitations_activity_type   ON invitations(tenant_id, activity_id, card_type);
CREATE INDEX idx_invitations_template        ON invitations(card_template_id);
CREATE INDEX idx_contributions_invitation    ON contributions(tenant_id, invitation_id);
CREATE INDEX idx_contributions_activity      ON contributions(activity_id);
CREATE INDEX idx_card_render_queue_pending   ON card_render_queue(created_at) WHERE status = 'pending';
CREATE INDEX idx_gate_scanners_activity      ON gate_scanners(tenant_id, activity_id);
CREATE INDEX idx_gate_scan_logs_activity     ON gate_scan_logs(tenant_id, activity_id, scanned_at DESC);
CREATE INDEX idx_gate_scan_logs_invitation   ON gate_scan_logs(invitation_id);
CREATE INDEX idx_campaigns_activity          ON message_campaigns(tenant_id, activity_id);
CREATE INDEX idx_dispatches_activity_channel ON message_dispatches(tenant_id, activity_id, channel);
CREATE INDEX idx_dispatches_campaign         ON message_dispatches(campaign_id);
CREATE INDEX idx_dispatches_invitation       ON message_dispatches(invitation_id);
CREATE INDEX idx_report_exports_activity     ON report_exports(tenant_id, activity_id);

-- FIX 5: Case-insensitive email uniqueness (the column-level UNIQUE stays as a
-- fast exact-match lookup; these add case-insensitive protection).
-- If you prefer to drop the redundant case-sensitive constraints, do so AFTER
-- confirming your app never relies on them:
--   ALTER TABLE admins  DROP CONSTRAINT admins_email_key;
--   ALTER TABLE tenants DROP CONSTRAINT tenants_email_key;
CREATE UNIQUE INDEX ux_admins_email_lower  ON admins  (LOWER(email));
CREATE UNIQUE INDEX ux_tenants_email_lower ON tenants (LOWER(email));

-- ============================================================================
-- 03_functions_triggers.sql
-- Functions that touch wallets / queues are SECURITY DEFINER so tenants never
-- need direct write access to those tables.
-- ============================================================================

CREATE OR REPLACE FUNCTION trigger_set_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- A. New tenant -> wallet + channel settings
CREATE OR REPLACE FUNCTION init_tenant_resources()
RETURNS TRIGGER
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
    INSERT INTO tenant_wallets (tenant_id) VALUES (NEW.id);
    INSERT INTO sending_channels (tenant_id) VALUES (NEW.id);
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_init_tenant_resources
AFTER INSERT ON tenants
FOR EACH ROW EXECUTE FUNCTION init_tenant_resources();

-- B1. Validate a submitted payment (forces pending, checks account/order)
CREATE OR REPLACE FUNCTION validate_payment_submission()
RETURNS TRIGGER
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
DECLARE
    v_type   VARCHAR(30);
    v_active BOOLEAN;
    v_status VARCHAR(25);
BEGIN
    IF NEW.status <> 'pending' OR NEW.confirmed_by_admin_id IS NOT NULL
       OR NEW.confirmed_at IS NOT NULL THEN
        RAISE EXCEPTION 'New payments must be created as pending and unconfirmed';
    END IF;

    SELECT payment_type, is_active INTO v_type, v_active
    FROM platform_payment_accounts WHERE id = NEW.payment_account_id;
    IF NOT FOUND OR NOT v_active THEN
        RAISE EXCEPTION 'Payment account % is not available', NEW.payment_account_id;
    END IF;
    IF v_type <> NEW.payment_channel THEN
        RAISE EXCEPTION 'payment_channel % does not match account type %', NEW.payment_channel, v_type;
    END IF;

    SELECT status INTO v_status FROM credit_orders WHERE id = NEW.order_id;
    IF v_status NOT IN ('awaiting_payment','payment_submitted') THEN
        RAISE EXCEPTION 'Order % is % and cannot accept payments', NEW.order_id, v_status;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_validate_payment_submission
BEFORE INSERT ON payment_transactions
FOR EACH ROW EXECUTE FUNCTION validate_payment_submission();

-- B2. Order -> payment_submitted
CREATE OR REPLACE FUNCTION mark_order_payment_submitted()
RETURNS TRIGGER
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
    UPDATE credit_orders
       SET status = 'payment_submitted', updated_at = CURRENT_TIMESTAMP
     WHERE id = NEW.order_id AND status = 'awaiting_payment';
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_mark_order_payment_submitted
AFTER INSERT ON payment_transactions
FOR EACH ROW EXECUTE FUNCTION mark_order_payment_submitted();

-- C. Admin confirms / rejects payment
CREATE OR REPLACE FUNCTION confirm_payment_and_credit_wallet()
RETURNS TRIGGER
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
DECLARE
    v_order credit_orders%ROWTYPE;
BEGIN
    IF OLD.status = 'confirmed' THEN
        IF NEW.status <> 'confirmed' OR NEW.amount_paid_tzs <> OLD.amount_paid_tzs
           OR NEW.order_id <> OLD.order_id OR NEW.tenant_id <> OLD.tenant_id THEN
            RAISE EXCEPTION 'Confirmed payment % cannot be modified or reverted', OLD.id;
        END IF;
        RETURN NEW;
    END IF;

    IF OLD.status = 'pending' AND NEW.status = 'confirmed' THEN
        IF NEW.confirmed_by_admin_id IS NULL THEN
            RAISE EXCEPTION 'confirmed_by_admin_id is required to confirm payment %', NEW.id;
        END IF;

        SELECT * INTO v_order FROM credit_orders WHERE id = NEW.order_id FOR UPDATE;

        IF v_order.status IN ('completed','cancelled') THEN
            RAISE EXCEPTION 'Order % is already %', v_order.id, v_order.status;
        END IF;
        IF NEW.amount_paid_tzs < v_order.total_amount_tzs THEN
            RAISE EXCEPTION 'Underpayment: paid % but order % requires %',
                NEW.amount_paid_tzs, v_order.id, v_order.total_amount_tzs;
        END IF;

        NEW.confirmed_at := COALESCE(NEW.confirmed_at, CURRENT_TIMESTAMP);

        UPDATE credit_orders
           SET status = 'completed', updated_at = CURRENT_TIMESTAMP
         WHERE id = v_order.id;

        UPDATE tenant_wallets
           SET sms_balance      = sms_balance      + v_order.sms_credits_ordered,
               whatsapp_balance = whatsapp_balance + v_order.whatsapp_credits_ordered,
               email_balance    = email_balance    + v_order.email_credits_ordered,
               updated_at = CURRENT_TIMESTAMP
         WHERE tenant_id = NEW.tenant_id;

    ELSIF OLD.status = 'pending' AND NEW.status = 'rejected' THEN
        -- reopen the order if no other pending payment remains
        -- FIX: use OLD.id (PK must not change); NEW.id is identical here.
        UPDATE credit_orders co
           SET status = 'awaiting_payment', updated_at = CURRENT_TIMESTAMP
         WHERE co.id = OLD.order_id
           AND co.status = 'payment_submitted'
           AND NOT EXISTS (SELECT 1 FROM payment_transactions p
                           WHERE p.order_id = OLD.order_id
                             AND p.id <> OLD.id AND p.status = 'pending');
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_confirm_payment_and_credit_wallet
BEFORE UPDATE ON payment_transactions
FOR EACH ROW EXECUTE FUNCTION confirm_payment_and_credit_wallet();

-- D. Deduct credits on dispatch (atomic, row-locked)
CREATE OR REPLACE FUNCTION deduct_wallet_on_dispatch()
RETURNS TRIGGER
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
DECLARE
    w tenant_wallets%ROWTYPE;
BEGIN
    SELECT * INTO w FROM tenant_wallets WHERE tenant_id = NEW.tenant_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Wallet not found for tenant %', NEW.tenant_id;
    END IF;

    IF NEW.channel = 'sms' THEN
        IF w.sms_balance < NEW.credits_used THEN RAISE EXCEPTION 'Insufficient SMS credits'; END IF;
        UPDATE tenant_wallets SET sms_balance = sms_balance - NEW.credits_used,
               updated_at = CURRENT_TIMESTAMP WHERE tenant_id = NEW.tenant_id;
    ELSIF NEW.channel = 'whatsapp' THEN
        IF w.whatsapp_balance < NEW.credits_used THEN RAISE EXCEPTION 'Insufficient WhatsApp credits'; END IF;
        UPDATE tenant_wallets SET whatsapp_balance = whatsapp_balance - NEW.credits_used,
               updated_at = CURRENT_TIMESTAMP WHERE tenant_id = NEW.tenant_id;
    ELSIF NEW.channel = 'email' THEN
        IF w.email_balance < NEW.credits_used THEN RAISE EXCEPTION 'Insufficient Email credits'; END IF;
        UPDATE tenant_wallets SET email_balance = email_balance - NEW.credits_used,
               updated_at = CURRENT_TIMESTAMP WHERE tenant_id = NEW.tenant_id;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_deduct_wallet_on_dispatch
BEFORE INSERT ON message_dispatches
FOR EACH ROW EXECUTE FUNCTION deduct_wallet_on_dispatch();

-- E. Invitations: auto-fill codes/slug/QR on insert; on accept attach template
CREATE OR REPLACE FUNCTION invitations_before_write()
RETURNS TRIGGER AS $$
DECLARE
    v_is_accepting BOOLEAN;
    v_template_id  INT;
BEGIN
    -- generated identifiers (NOT NULL columns, so must be filled before the row is checked)
    IF NEW.invitation_code IS NULL OR NEW.invitation_code = '' THEN
        NEW.invitation_code := UPPER(SUBSTRING(MD5(RANDOM()::TEXT || CLOCK_TIMESTAMP()::TEXT) FROM 1 FOR 10));
    END IF;
    IF NEW.public_slug IS NULL OR NEW.public_slug = '' THEN
        NEW.public_slug := REPLACE(gen_random_uuid()::TEXT, '-', '');
    END IF;
    IF NEW.qr_code IS NULL OR NEW.qr_code = '' THEN
        NEW.qr_code := 'QR-' || NEW.activity_id || '-' ||
            UPPER(SUBSTRING(MD5(RANDOM()::TEXT || CLOCK_TIMESTAMP()::TEXT) FROM 1 FOR 12));
    END IF;

    IF TG_OP = 'INSERT' THEN
        v_is_accepting := NEW.status IN ('accepted','confirmed');
    ELSE
        v_is_accepting := NEW.status IN ('accepted','confirmed')
                          AND OLD.status NOT IN ('accepted','confirmed');
    END IF;

    IF v_is_accepting THEN
        NEW.card_type := 'invitation';
        IF NEW.card_template_id IS NULL THEN
            SELECT id INTO v_template_id
            FROM card_templates
            WHERE activity_id = NEW.activity_id AND tenant_id = NEW.tenant_id
              AND card_type = 'invitation'
            ORDER BY id ASC LIMIT 1;
            NEW.card_template_id := v_template_id;
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_invitations_before_write
BEFORE INSERT OR UPDATE ON invitations
FOR EACH ROW EXECUTE FUNCTION invitations_before_write();

-- F. Queue card render when guest is accepted
CREATE OR REPLACE FUNCTION enqueue_card_image_render()
RETURNS TRIGGER
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
DECLARE
    v_is_accepting BOOLEAN;
BEGIN
    IF TG_OP = 'INSERT' THEN
        v_is_accepting := NEW.status IN ('accepted','confirmed');
    ELSE
        v_is_accepting := NEW.status IN ('accepted','confirmed')
                          AND OLD.status NOT IN ('accepted','confirmed');
    END IF;

    IF v_is_accepting THEN
        INSERT INTO card_render_queue (tenant_id, activity_id, invitation_id, status)
        VALUES (NEW.tenant_id, NEW.activity_id, NEW.id, 'pending')
        ON CONFLICT (invitation_id) DO UPDATE
            SET status = 'pending', error_message = NULL, updated_at = CURRENT_TIMESTAMP;
    END IF;
    RETURN NULL;
END;
$$;

CREATE TRIGGER trg_enqueue_card_image_render
AFTER INSERT OR UPDATE ON invitations
FOR EACH ROW EXECUTE FUNCTION enqueue_card_image_render();

-- G. Atomic gate QR scan (runs as caller, so RLS applies)
CREATE OR REPLACE FUNCTION process_gate_qr_scan(
    p_tenant_id   INT,
    p_activity_id INT,
    p_scanner_id  INT,
    p_qr_code     VARCHAR,
    p_admit_count INT DEFAULT 1
)
RETURNS TABLE (
    success       BOOLEAN,
    result_code   VARCHAR,
    message       TEXT,
    guest_name    VARCHAR,
    remaining_pax INT
) AS $$
DECLARE
    v_inv invitations%ROWTYPE;
BEGIN
    IF p_admit_count IS NULL OR p_admit_count < 1 THEN
        RETURN QUERY SELECT FALSE, 'invalid_count'::VARCHAR,
            'Admit count must be at least 1'::TEXT, NULL::VARCHAR, 0;
        RETURN;
    END IF;

    IF p_scanner_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM gate_scanners
        WHERE id = p_scanner_id AND tenant_id = p_tenant_id
          AND activity_id = p_activity_id AND is_active) THEN
        RETURN QUERY SELECT FALSE, 'invalid_scanner'::VARCHAR,
            'Scanner is not active for this event'::TEXT, NULL::VARCHAR, 0;
        RETURN;
    END IF;

    SELECT * INTO v_inv FROM invitations
    WHERE qr_code = p_qr_code AND tenant_id = p_tenant_id
    FOR UPDATE;

    IF NOT FOUND THEN
        INSERT INTO gate_scan_logs (tenant_id, activity_id, scanner_id, scanned_qr_code, scan_result, notes)
        VALUES (p_tenant_id, p_activity_id, p_scanner_id, p_qr_code, 'invalid_qr', 'QR code not found');
        RETURN QUERY SELECT FALSE, 'invalid_qr'::VARCHAR, 'Invalid QR code'::TEXT, NULL::VARCHAR, 0;
        RETURN;
    END IF;

    IF v_inv.activity_id <> p_activity_id THEN
        INSERT INTO gate_scan_logs (tenant_id, activity_id, invitation_id, scanner_id, scanned_qr_code, scan_result, notes)
        VALUES (p_tenant_id, p_activity_id, v_inv.id, p_scanner_id, p_qr_code, 'wrong_activity', 'Card is for another event');
        RETURN QUERY SELECT FALSE, 'wrong_activity'::VARCHAR, 'Card belongs to a different event'::TEXT, v_inv.invitee_name, 0;
        RETURN;
    END IF;

    IF v_inv.status NOT IN ('accepted','confirmed','checked_in') THEN
        INSERT INTO gate_scan_logs (tenant_id, activity_id, invitation_id, scanner_id, scanned_qr_code, scan_result, notes)
        VALUES (p_tenant_id, p_activity_id, v_inv.id, p_scanner_id, p_qr_code, 'not_accepted', 'Invitation not accepted');
        RETURN QUERY SELECT FALSE, 'not_accepted'::VARCHAR, 'Guest invitation is not accepted yet'::TEXT, v_inv.invitee_name, 0;
        RETURN;
    END IF;

    IF v_inv.checked_in_count >= v_inv.number_of_invites THEN
        INSERT INTO gate_scan_logs (tenant_id, activity_id, invitation_id, scanner_id, scanned_qr_code, scan_result, notes)
        VALUES (p_tenant_id, p_activity_id, v_inv.id, p_scanner_id, p_qr_code, 'already_fully_used', 'All allowed guests already checked in');
        RETURN QUERY SELECT FALSE, 'already_fully_used'::VARCHAR, 'Card already used! 0 entries remaining'::TEXT, v_inv.invitee_name, 0;
        RETURN;
    END IF;

    IF (v_inv.checked_in_count + p_admit_count) > v_inv.number_of_invites THEN
        INSERT INTO gate_scan_logs (tenant_id, activity_id, invitation_id, scanner_id, scanned_qr_code, scan_result, notes)
        VALUES (p_tenant_id, p_activity_id, v_inv.id, p_scanner_id, p_qr_code, 'exceeds_pax',
                FORMAT('Requested %s, remaining %s', p_admit_count, v_inv.number_of_invites - v_inv.checked_in_count));
        RETURN QUERY SELECT FALSE, 'exceeds_pax'::VARCHAR,
            FORMAT('Only %s guest(s) remaining on this card', v_inv.number_of_invites - v_inv.checked_in_count)::TEXT,
            v_inv.invitee_name, (v_inv.number_of_invites - v_inv.checked_in_count);
        RETURN;
    END IF;

    UPDATE invitations
       SET checked_in_count = checked_in_count + p_admit_count,
           status = 'checked_in',
           updated_at = CURRENT_TIMESTAMP
     WHERE id = v_inv.id;

    INSERT INTO gate_scan_logs (tenant_id, activity_id, invitation_id, scanner_id, scanned_qr_code, guests_admitted, scan_result)
    VALUES (p_tenant_id, p_activity_id, v_inv.id, p_scanner_id, p_qr_code, p_admit_count,
            CASE WHEN (v_inv.checked_in_count + p_admit_count) = v_inv.number_of_invites
                 THEN 'valid' ELSE 'partial_admitted' END);

    -- FIX 3: return the correct result_code for partial admission.
    RETURN QUERY
    SELECT TRUE,
           CASE WHEN (v_inv.checked_in_count + p_admit_count) = v_inv.number_of_invites
                THEN 'valid'::VARCHAR ELSE 'partial_admitted'::VARCHAR END,
           FORMAT('Welcome %s! Admitted %s guest(s)', v_inv.invitee_name, p_admit_count)::TEXT,
           v_inv.invitee_name,
           (v_inv.number_of_invites - (v_inv.checked_in_count + p_admit_count));
END;
$$ LANGUAGE plpgsql;

-- H. updated_at triggers on BASE TABLES only (excludes views)
-- FIX 2: idempotent — drop before create so this block can be re-run safely.
DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOR tbl IN
        SELECT c.table_name
        FROM information_schema.columns c
        JOIN information_schema.tables t
          ON t.table_schema = c.table_schema AND t.table_name = c.table_name
        WHERE c.table_schema = 'public'
          AND c.column_name = 'updated_at'
          AND t.table_type = 'BASE TABLE'
    LOOP
        EXECUTE format('DROP TRIGGER IF EXISTS set_timestamp_%I ON %I;', tbl, tbl);
        EXECUTE format(
            'CREATE TRIGGER set_timestamp_%I BEFORE UPDATE ON %I
             FOR EACH ROW EXECUTE FUNCTION trigger_set_timestamp();', tbl, tbl);
    END LOOP;
END $$;

-- ============================================================================
-- 04_security_rls.sql   ROLES, LEAST-PRIVILEGE GRANTS, ROW-LEVEL SECURITY
--
-- tenant_app_user   : used for tenant-scoped API requests. Must run
--                       SET app.current_tenant_id = '<id>'   (per session/txn).
-- platform_app_user : backend for registration/login, admin confirmation,
--                     public WhatsApp card links (by slug), render/send workers.
--                     BYPASSRLS (creating such a role needs a superuser).
-- CHANGE THE PASSWORDS before running.
-- ============================================================================

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tenant_app_user') THEN
        CREATE ROLE tenant_app_user LOGIN PASSWORD 'change_this_strong_password';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'platform_app_user') THEN
        CREATE ROLE platform_app_user LOGIN BYPASSRLS PASSWORD 'change_this_other_strong_password';
    END IF;
END $$;

GRANT CONNECT ON DATABASE cards TO tenant_app_user, platform_app_user;
GRANT USAGE ON SCHEMA public TO tenant_app_user, platform_app_user;

-- Platform backend: everything
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO platform_app_user;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO platform_app_user;

-- Tenant role: explicit, minimal grants (no admins, no admin view)
GRANT SELECT ON packages, platform_payment_accounts TO tenant_app_user;
GRANT SELECT ON tenants TO tenant_app_user;
GRANT UPDATE (name, phone) ON tenants TO tenant_app_user;

-- FIX 1: tenants must be able to CREATE credit orders (self-service purchase).
-- They can still only SELECT/INSERT — status transitions are driven by triggers
-- (SECURITY DEFINER) and by the platform backend, never by the tenant role.
GRANT SELECT ON tenant_wallets, card_render_queue TO tenant_app_user;
GRANT SELECT, INSERT ON credit_orders TO tenant_app_user;

GRANT SELECT, UPDATE (reply_to_email) ON sending_channels TO tenant_app_user;
GRANT SELECT, INSERT ON feedbacks, payment_transactions, gate_scan_logs, message_dispatches
    TO tenant_app_user;
GRANT SELECT, INSERT, UPDATE, DELETE ON
    tenant_settings, activities, card_templates, invitations, contributions,
    gate_scanners, message_campaigns, report_exports
    TO tenant_app_user;
GRANT SELECT ON interactive_card_view, xlsx_activity_export_view TO tenant_app_user;
-- NOTE: admin_pending_payments_view is intentionally NOT granted.
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO tenant_app_user;

-- Row-level security
ALTER TABLE tenants              ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_wallets       ENABLE ROW LEVEL SECURITY;
ALTER TABLE sending_channels     ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_settings      ENABLE ROW LEVEL SECURITY;
ALTER TABLE feedbacks            ENABLE ROW LEVEL SECURITY;
ALTER TABLE credit_orders        ENABLE ROW LEVEL SECURITY;
ALTER TABLE payment_transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE activities           ENABLE ROW LEVEL SECURITY;
ALTER TABLE card_templates       ENABLE ROW LEVEL SECURITY;
ALTER TABLE invitations          ENABLE ROW LEVEL SECURITY;
ALTER TABLE contributions        ENABLE ROW LEVEL SECURITY;
ALTER TABLE card_render_queue    ENABLE ROW LEVEL SECURITY;
ALTER TABLE gate_scanners        ENABLE ROW LEVEL SECURITY;
ALTER TABLE gate_scan_logs       ENABLE ROW LEVEL SECURITY;
ALTER TABLE message_campaigns    ENABLE ROW LEVEL SECURITY;
ALTER TABLE message_dispatches   ENABLE ROW LEVEL SECURITY;
ALTER TABLE report_exports       ENABLE ROW LEVEL SECURITY;

-- tenants: a tenant sees/updates only its own row (keyed on id)
DROP POLICY IF EXISTS tenant_isolation ON tenants;
CREATE POLICY tenant_isolation ON tenants FOR ALL TO tenant_app_user
    USING (id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::INT)
    WITH CHECK (id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::INT);

-- tenant_wallets / sending_channels / etc.: keyed on tenant_id (same policy shape)
DO $$
DECLARE
    t TEXT;
BEGIN
    FOR t IN SELECT unnest(ARRAY[
        'tenant_wallets','sending_channels','tenant_settings','feedbacks',
        'credit_orders','payment_transactions','activities','card_templates',
        'invitations','contributions','card_render_queue',
        'gate_scanners','gate_scan_logs','message_campaigns',
        'message_dispatches','report_exports'])
    LOOP
        EXECUTE format('DROP POLICY IF EXISTS tenant_isolation ON %I;', t);
        EXECUTE format($f$
            CREATE POLICY tenant_isolation ON %I FOR ALL TO tenant_app_user
            USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::INT)
            WITH CHECK (tenant_id = NULLIF(current_setting('app.current_tenant_id', TRUE), '')::INT);
        $f$, t);
    END LOOP;
END $$;