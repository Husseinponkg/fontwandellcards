import json
import sqlite3
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlsplit

from fastapi import HTTPException
from openpyxl import Workbook, load_workbook

from services import cards


class InvitationWorkflowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.temp_dir.name) / "cards.db")
        self.db_patch = patch.object(cards, "DB", self.db_path)
        self.db_patch.start()
        with cards.db() as con:
            con.execute(
                "INSERT INTO cards (id,data) VALUES (?,?)",
                ("test-card", json.dumps({
                    **cards.DEFAULTS, "title": "Family Celebration", "key": "private-key",
                })),
            )

    def tearDown(self):
        self.db_patch.stop()
        self.temp_dir.cleanup()

    @staticmethod
    def card_data():
        return {
            **cards.DEFAULTS,
            "kind": "invitation",
            "title": "Family Celebration",
            "date": "2026-12-10",
            "time": "4:00 PM",
            "venue": "Garden Hall",
            "rsvp": "",
        }

    def mock_nextsms(self, calls):
        def fake_call(method, path, **kwargs):
            payload = kwargs["json"]
            calls.append((path, payload))
            if "whatsapp" in path:
                numbers = payload["to"]
            elif "messages" in payload:
                numbers = [message["to"] for message in payload["messages"]]
            else:
                numbers = [payload["to"]]
            return {
                "messages": [
                    {
                        "to": str(number),
                        "messageId": f"message-{index}",
                        "status": {"name": "ACCEPTED", "groupName": "PENDING"},
                    }
                    for index, number in enumerate(numbers)
                ]
            }
        return fake_call

    def test_guest_workbook_normalizes_and_skips_duplicate_or_invalid_rows(self):
        workbook = Workbook()
        sheet = workbook.active
        sheet.append(["Name", "Phone Number"])
        sheet.append(["Asha", 754000111])
        sheet.append(["Asha duplicate", "0754000111"])
        sheet.append(["Missing phone", ""])
        output = BytesIO()
        workbook.save(output)

        guests, errors = cards.parse_guest_workbook(output.getvalue())

        self.assertEqual(guests, [{"name": "Asha", "phone": "255754000111"}])
        self.assertEqual(len(errors), 2)

    def test_db_adds_tenant_id_to_existing_cards_table(self):
        legacy_db_path = str(Path(self.temp_dir.name) / "legacy-cards.db")
        with sqlite3.connect(legacy_db_path) as con:
            con.execute("CREATE TABLE cards (id TEXT PRIMARY KEY, data TEXT NOT NULL)")
            con.execute(
                "INSERT INTO cards (id,data) VALUES (?,?)",
                ("legacy-card", json.dumps({"title": "Legacy event"})),
            )

        with patch.object(cards, "DB", legacy_db_path):
            with cards.db() as con:
                columns = {row[1] for row in con.execute("PRAGMA table_info(cards)")}
                tenant_id = con.execute(
                    "SELECT tenant_id FROM cards WHERE id='legacy-card'"
                ).fetchone()[0]

        self.assertIn("tenant_id", columns)
        self.assertIsNone(tenant_id)

    def test_sms_uses_single_and_multi_routes_with_individual_rsvp_links(self):
        calls = []
        recipients, _ = cards.parse_recipients("0712345678, Asha\n0754000111, John")
        with patch.object(cards, "ns_call", side_effect=self.mock_nextsms(calls)):
            cards.send_card(
                None, "test-card", self.card_data(), "https://events.test/cards/card/test-card",
                "sms", recipients, cards.default_text(self.card_data(), ""), {},
            )

        self.assertEqual(calls[0][0], "/api/sms/v2/text/multi")
        messages = calls[0][1]["messages"]
        self.assertIn("Hujambo Asha", messages[0]["text"])
        self.assertIn("Hujambo John", messages[1]["text"])
        self.assertIn("Wakati: Alhamisi, 10 Desemba 2026, 4:00 PM.", messages[0]["text"])
        self.assertEqual(cards.pretty_date("2026-12-10"), "Thursday, 10 December 2026")
        tokens = []
        for message in messages:
            link = message["text"].split("Fungua kadi: ", 1)[1]
            token = parse_qs(urlsplit(link).query)["guest"][0]
            tokens.append(token)
            self.assertEqual(cards.load_guest_invite("test-card", token)["phone"], message["to"])
        self.assertNotEqual(tokens[0], tokens[1])

        single_call = []
        with patch.object(cards, "ns_call", side_effect=self.mock_nextsms(single_call)):
            cards.send_card(
                None, "test-card", self.card_data(), "https://events.test/cards/card/test-card",
                "sms", recipients[:1], cards.default_text(self.card_data(), ""), {},
            )
        self.assertEqual(single_call[0][0], "/api/sms/v2/text/single")

    def test_guest_link_resolves_when_provider_returns_no_messages(self):
        recipient = cards.parse_recipients("0712345678, Asha")[0][0]
        with patch.object(cards, "ns_call", return_value={"messages": []}):
            cards.send_card(
                None, "test-card", self.card_data(), "https://events.test/cards/card/test-card",
                "sms", [recipient], cards.default_text(self.card_data(), ""), {},
            )

        with cards.db() as con:
            row = con.execute(
                "SELECT token_hash, guest_id FROM guest_tokens WHERE card_id='test-card' LIMIT 1"
            ).fetchone()
        self.assertIsNotNone(row)

    async def test_message_credit_helpers_use_channel_specific_balances(self):
        class FakeCursor:
            def __init__(self):
                self.statements = []

            async def execute(self, statement, params=None):
                self.statements.append((statement, params))

            async def fetchone(self):
                return (5,)

            async def close(self):
                pass

        class FakeConnection:
            def __init__(self):
                self.cursor_instance = FakeCursor()

            async def cursor(self):
                return self.cursor_instance

            async def commit(self):
                pass

            async def rollback(self):
                pass

            async def close(self):
                pass

        sms_connection = FakeConnection()
        whatsapp_connection = FakeConnection()
        with patch.object(cards, "createConnection", new=AsyncMock(side_effect=[
            sms_connection,
            whatsapp_connection,
        ])):
            sms_balance = await cards.require_card_access(41, amount=2, channel="sms")
            whatsapp_balance = await cards.require_card_access(41, amount=2, channel="whatsapp")

        self.assertEqual(sms_balance, 5)
        self.assertEqual(whatsapp_balance, 5)
        sms_statement = sms_connection.cursor_instance.statements[0][0]
        whatsapp_statement = whatsapp_connection.cursor_instance.statements[0][0]
        self.assertIn("sms_balance", sms_statement)
        self.assertIn("whatsapp_balance", whatsapp_statement)

    def test_legacy_test_field_still_uses_live_sms_endpoint(self):
        calls = []
        recipient = cards.parse_recipients("0712345678, Asha")[0][0]
        with patch.object(cards, "ns_call", side_effect=self.mock_nextsms(calls)):
            cards.send_card(
                None, "test-card", self.card_data(), "https://events.test/cards/card/test-card",
                "sms", [recipient], cards.default_text(self.card_data(), ""), {"test": "1"},
            )

        self.assertEqual(calls[0][0], "/api/sms/v2/text/single")
        with cards.db() as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sends").fetchone()[0], 1)

    def test_whatsapp_bulk_personalizes_each_guest_link(self):
        calls = []
        recipients, _ = cards.parse_recipients("0712345678, Asha\n0754000111, John")
        form = {
            "wa_account": "test-account",
            "wa_template": "invitation",
            "wa_params": "name,title,link",
        }
        with patch.object(cards, "ns_call", side_effect=self.mock_nextsms(calls)):
            cards.send_card(
                None, "test-card", self.card_data(), "https://events.test/cards/card/test-card",
                "whatsapp", recipients, "", form,
            )

        path, payload = calls[0]
        self.assertEqual(path, "/api/whatsapp/v2/text/single")
        self.assertEqual(len(payload["to"]), 2)
        links = [item["link"] for item in payload["personalisation"]]
        tokens = [parse_qs(urlsplit(link).query)["guest"][0] for link in links]
        self.assertNotEqual(tokens[0], tokens[1])
        self.assertEqual(
            [cards.load_guest_invite("test-card", token)["phone"] for token in tokens],
            [recipient["to"] for recipient in recipients],
        )

    async def test_rsvp_updates_invited_guest_and_keeps_phone_association(self):
        calls = []
        recipient = cards.parse_recipients("0712345678, Asha")[0][0]
        with patch.object(cards, "ns_call", side_effect=self.mock_nextsms(calls)):
            cards.send_card(
                None, "test-card", self.card_data(), "https://events.test/cards/card/test-card",
                "sms", [recipient], cards.default_text(self.card_data(), ""), {},
            )
        link = calls[0][1]["text"].split("Fungua kadi: ", 1)[1]
        token = parse_qs(urlsplit(link).query)["guest"][0]

        class FakeRequest:
            query_params = {}

            async def form(self):
                return {
                    "guest_token": token,
                    "guest_name": "Asha M.",
                    "guest_phone": "0000000000",
                    "response": "attending",
                    "message": "See you there",
                }

            def url_for(self, name, **kwargs):
                if name == "view":
                    return f"https://events.test/cards/card/{kwargs['card_id']}"
                if name == "rsvp_verification_qr":
                    return (
                        f"https://events.test/cards/verification/{kwargs['card_id']}/"
                        f"{kwargs['token']}/qr.png"
                    )
                if name == "event_verification_qr":
                    return (
                        f"https://events.test/cards/verification/{kwargs['card_id']}/qr.png"
                    )
                if name == "rsvp_verification":
                    return (
                        f"https://events.test/cards/verify/{kwargs['card_id']}/"
                        f"{kwargs['token']}"
                    )
                return "https://events.test/"

        response = await cards.submit_feedback(FakeRequest(), "test-card")
        self.assertEqual(response.status_code, 303)
        verification_token = parse_qs(urlsplit(response.headers["location"]).query)["verify"][0]
        invite = cards.load_guest_invite("test-card", token)
        self.assertEqual(invite["name"], "Asha M.")
        self.assertEqual(invite["phone"], recipient["to"])
        self.assertEqual(invite["response"], "attending")

        class PhoneLookupRequest(FakeRequest):
            async def form(self):
                return {"guest_phone": recipient["to"]}

        phone_lookup = await cards.event_verification_submit(
            PhoneLookupRequest(), "test-card",
        )
        self.assertIn(
            "Karibu kwenye Family Celebration! Umehakikiwa.",
            phone_lookup.body.decode(),
        )
        verification = cards.load_rsvp_verification("test-card", verification_token)
        self.assertEqual(verification, {"guest_name": "Asha M.", "response": "attending"})
        view_request = FakeRequest()
        view_request.query_params = {"verify": verification_token}
        with patch.object(cards, "BASE_URL", ""):
            page = await cards.view(view_request, "test-card")
        page_html = page.body.decode()
        self.assertIn("Karibu kwenye Family Celebration! Umehakikiwa.", page_html)
        self.assertIn('class="rsvp-confirmation-mark" aria-hidden="true">✓', page_html)
        self.assertIn(
            f"https://events.test/cards/verification/test-card/{verification_token}/qr.png",
            page_html,
        )
        self.assertIn(
            "https://events.test/cards/verification/test-card/qr.png",
            page_html,
        )

        verification_page = await cards.rsvp_verification(
            FakeRequest(), "test-card", verification_token,
        )
        verification_html = verification_page.body.decode()
        self.assertEqual(verification_page.status_code, 200)
        self.assertIn("Karibu kwenye Family Celebration! Umehakikiwa.", verification_html)
        self.assertIn("Fontawantell Tech", verification_html)
        self.assertNotIn("RSVP and feedback", verification_html)
        self.assertNotIn("Open invitation", verification_html)

        qr_request = FakeRequest()
        with patch.object(cards, "BASE_URL", ""):
            with patch.object(cards, "public_url", wraps=cards.public_url) as build_url:
                qr_response = await cards.rsvp_verification_qr(
                    qr_request, "test-card", verification_token,
                )
        build_url.assert_called_once_with(
            qr_request,
            "rsvp_verification",
            card_id="test-card",
            token=verification_token,
        )
        self.assertEqual(qr_response.media_type, "image/png")
        self.assertTrue(qr_response.body.startswith(b"\x89PNG\r\n\x1a\n"))

        class DeclineRequest(FakeRequest):
            async def form(self):
                return {
                    "guest_token": token,
                    "guest_name": "Asha M.",
                    "guest_phone": recipient["to"],
                    "response": "declined",
                    "message": "",
                }

        await cards.submit_feedback(DeclineRequest(), "test-card")
        declined_page = await cards.rsvp_verification(
            FakeRequest(), "test-card", verification_token,
        )
        self.assertEqual(declined_page.status_code, 404)
        self.assertIn("Not verified", declined_page.body.decode())
        with self.assertRaises(HTTPException) as error:
            await cards.rsvp_verification_qr(
                FakeRequest(), "test-card", verification_token,
            )
        self.assertEqual(error.exception.status_code, 404)

    async def test_event_qr_checks_current_rsvp_by_phone(self):
        class FakeRequest:
            query_params = {}

            def __init__(self, values=None):
                self.values = values or {}

            async def form(self):
                return self.values

            def url_for(self, name, **kwargs):
                if name == "view":
                    return f"https://events.test/cards/card/{kwargs['card_id']}"
                if name == "event_verification":
                    return f"https://events.test/cards/verify-event/{kwargs['card_id']}"
                if name == "event_verification_submit":
                    return f"https://events.test/cards/verify-event/{kwargs['card_id']}"
                if name == "cards_static":
                    return f"https://events.test/cards/static/{kwargs['path']}"
                return "https://events.test/"

        with patch.object(cards, "BASE_URL", ""):
            with patch.object(cards, "public_url", wraps=cards.public_url) as build_url:
                qr_response = await cards.event_verification_qr(
                    FakeRequest(), "test-card",
                )
        build_url.assert_called_once_with(
            unittest.mock.ANY,
            "event_verification",
            card_id="test-card",
        )
        self.assertEqual(qr_response.media_type, "image/png")
        self.assertTrue(qr_response.body.startswith(b"\x89PNG\r\n\x1a\n"))

        lookup_page = await cards.event_verification(FakeRequest(), "test-card")
        lookup_html = lookup_page.body.decode()
        self.assertIn("RSVP phone number", lookup_html)
        self.assertIn('action="https://events.test/cards/verify-event/test-card"', lookup_html)

        unknown = await cards.event_verification_submit(
            FakeRequest({"guest_phone": "0712345678"}), "test-card",
        )
        self.assertIn(
            "We couldn't verify an attending RSVP",
            unknown.body.decode(),
        )

        await cards.submit_feedback(
            FakeRequest({
                "guest_name": "Walk-up Guest",
                "guest_phone": "0712345678",
                "response": "attending",
            }),
            "test-card",
        )
        verified = await cards.event_verification_submit(
            FakeRequest({"guest_phone": "+255 712 345 678"}), "test-card",
        )
        verified_html = verified.body.decode()
        self.assertIn("Karibu kwenye Family Celebration! Umehakikiwa.", verified_html)
        self.assertNotIn("Walk-up Guest", verified_html)
        self.assertNotIn("+255 712 345 678", verified_html)

        await cards.submit_feedback(
            FakeRequest({
                "guest_name": "Walk-up Guest",
                "guest_phone": "0712345678",
                "response": "declined",
            }),
            "test-card",
        )
        declined = await cards.event_verification_submit(
            FakeRequest({"guest_phone": "0712345678"}), "test-card",
        )
        self.assertIn(
            "We couldn't verify an attending RSVP",
            declined.body.decode(),
        )
        self.assertNotIn("Umehakikiwa", declined.body.decode())

    async def test_walk_up_attending_rsvp_receives_verification_token(self):
        class FakeRequest:
            query_params = {}

            async def form(self):
                return {
                    "guest_name": "Walk-up Guest",
                    "guest_phone": "0712345678",
                    "response": "attending",
                }

            def url_for(self, name, **kwargs):
                if name == "rsvp_verification":
                    return (
                        f"https://events.test/cards/verify/{kwargs['card_id']}/"
                        f"{kwargs['token']}"
                    )
                return f"https://events.test/cards/card/{kwargs.get('card_id', 'test-card')}"

        response = await cards.submit_feedback(FakeRequest(), "test-card")
        self.assertEqual(response.status_code, 303)
        verification_token = parse_qs(urlsplit(response.headers["location"]).query)["verify"][0]
        verification = cards.load_rsvp_verification("test-card", verification_token)
        self.assertEqual(
            verification,
            {"guest_name": "Walk-up Guest", "response": "attending"},
        )
        verification_page = await cards.rsvp_verification(
            FakeRequest(), "test-card", verification_token,
        )
        self.assertEqual(verification_page.status_code, 200)
        self.assertIn("Walk-up Guest", verification_page.body.decode())
        with patch.object(cards, "BASE_URL", ""):
            qr_response = await cards.rsvp_verification_qr(
                FakeRequest(), "test-card", verification_token,
            )
        self.assertEqual(qr_response.media_type, "image/png")

    def test_workbook_export_keeps_guest_values_as_text(self):
        contents = cards.workbook_bytes(
            "Attendance",
            ("Name", "Phone", "Status"),
            [("=1+1", "255712345678", "Attending")],
        )
        workbook = load_workbook(BytesIO(contents), data_only=False)
        values = list(workbook.active.values)
        self.assertEqual(values[0], ("Name", "Phone", "Status"))
        self.assertEqual(values[1], ("'=1+1", "255712345678", "Attending"))

    async def test_tenant_rsvp_report_counts_responses_and_excludes_other_tenants(self):
        with cards.db() as con:
            con.execute("UPDATE cards SET tenant_id=? WHERE id=?", (41, "test-card"))
            con.execute(
                "INSERT INTO cards (id,data,tenant_id) VALUES (?,?,?)",
                ("other-card", json.dumps({"title": "Private event"}), 99),
            )
            con.executemany(
                """INSERT INTO guests
                   (card_id,name,phone,response,message,responded_at)
                   VALUES (?,?,?,?,?,CURRENT_TIMESTAMP)""",
                [
                    ("test-card", "Asha", "255754000111", "attending", "Coming"),
                    ("test-card", "Musa", "255754000222", "declined", "Away"),
                    ("other-card", "Other tenant", "255754000333", "attending", "Private"),
                ],
            )
            con.execute(
                """INSERT INTO feedback (card_id,guest_name,guest_phone,response,message)
                   VALUES (?,?,?,?,?)""",
                ("test-card", "Neema", "255754000444", "declined", "Cannot attend"),
            )

        user = {"tenant_id": 41, "email": "tenant-41@example.test"}
        report = await cards.tenant_rsvps(user)

        self.assertEqual(report["summary"], {
            "total": 3,
            "attending": 1,
            "not_attending": 2,
        })
        self.assertEqual({row["name"] for row in report["records"]}, {"Asha", "Musa", "Neema"})

        export = await cards.tenant_rsvp_export(user)
        workbook = load_workbook(BytesIO(export.body), data_only=True)
        rows = list(workbook.active.values)
        self.assertEqual(rows[0], ("Event", "Guest", "Phone", "Response", "Message", "Response date"))
        self.assertEqual({row[1] for row in rows[1:]}, {"Asha", "Musa", "Neema"})

    async def test_tenant_can_delete_rsvp_responses_without_affecting_other_tenants(self):
        with cards.db() as con:
            con.execute("UPDATE cards SET tenant_id=? WHERE id=?", (41, "test-card"))
            con.execute(
                "INSERT INTO cards (id,data,tenant_id) VALUES (?,?,?)",
                ("other-card", json.dumps({"title": "Private event"}), 99),
            )
            own_guest_id = con.execute(
                """INSERT INTO guests
                   (card_id,name,phone,response,message,responded_at)
                   VALUES (?,?,?,?,?,CURRENT_TIMESTAMP)""",
                ("test-card", "Asha", "255754000111", "attending", "Coming"),
            ).lastrowid
            own_feedback_id = con.execute(
                """INSERT INTO feedback (card_id,guest_name,guest_phone,response,message)
                   VALUES (?,?,?,?,?)""",
                ("test-card", "Neema", "255754000222", "declined", "Away"),
            ).lastrowid
            other_feedback_id = con.execute(
                """INSERT INTO feedback (card_id,guest_name,guest_phone,response,message)
                   VALUES (?,?,?,?,?)""",
                ("other-card", "Other tenant", "255754000333", "attending", "Private"),
            ).lastrowid

        user = {"tenant_id": 41, "email": "tenant-41@example.test"}
        report = cards.tenant_rsvp_report(41)
        self.assertEqual(
            {(record["record_source"], record["record_id"]) for record in report["records"]},
            {("guest", own_guest_id), ("feedback", own_feedback_id)},
        )

        with patch.object(cards, "LEGACY_CARDS_OWNER_EMAIL", ""):
            self.assertEqual(
                await cards.delete_tenant_rsvp("guest", own_guest_id, user),
                {"deleted": True},
            )
            self.assertEqual(
                await cards.delete_tenant_rsvp("feedback", own_feedback_id, user),
                {"deleted": True},
            )
            with self.assertRaises(HTTPException) as error:
                await cards.delete_tenant_rsvp("feedback", other_feedback_id, user)

        self.assertEqual(error.exception.status_code, 404)
        with cards.db() as con:
            guest = con.execute(
                "SELECT response,message,responded_at FROM guests WHERE id=?",
                (own_guest_id,),
            ).fetchone()
            own_feedback = con.execute(
                "SELECT id FROM feedback WHERE id=?",
                (own_feedback_id,),
            ).fetchone()
            other_feedback = con.execute(
                "SELECT id FROM feedback WHERE id=?",
                (other_feedback_id,),
            ).fetchone()
            card = con.execute("SELECT id FROM cards WHERE id='test-card'").fetchone()

        self.assertEqual(guest, (None, "", None))
        self.assertIsNone(own_feedback)
        self.assertEqual(other_feedback, (other_feedback_id,))
        self.assertEqual(card, ("test-card",))

    def test_legacy_cards_are_assigned_once_only_for_configured_owner(self):
        with cards.db() as con:
            con.execute(
                "INSERT INTO cards (id,data) VALUES (?,?)",
                ("legacy-card", json.dumps({"title": "Legacy event"})),
            )

        with patch.object(cards, "LEGACY_CARDS_OWNER_EMAIL", "owner@example.com"):
            cards.assign_legacy_cards(41, "other@example.com")
            with cards.db() as con:
                self.assertIsNone(
                    con.execute("SELECT tenant_id FROM cards WHERE id='test-card'").fetchone()[0]
                )

            cards.assign_legacy_cards(41, "owner@example.com")
            cards.assign_legacy_cards(99, "owner@example.com")

        with cards.db() as con:
            owners = dict(con.execute("SELECT id,tenant_id FROM cards"))
        self.assertEqual(owners["test-card"], 41)
        self.assertEqual(owners["legacy-card"], 41)

    async def test_owner_downloads_guest_template_and_attendance_report(self):
        with cards.db() as con:
            con.execute(
                """INSERT INTO guests
                   (card_id,name,phone,response,message,invited_at,responded_at)
                   VALUES (?,?,?,?,?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)""",
                ("test-card", "Asha", "255754000111", "attending", "See you there"),
            )

        template = await cards.guest_template("test-card", "private-key")
        template_book = load_workbook(BytesIO(template.body), data_only=True)
        self.assertEqual(list(template_book.active.values), [("Name", "Phone")])

        report = await cards.attendance_report("test-card", "private-key")
        report_book = load_workbook(BytesIO(report.body), data_only=True)
        rows = list(report_book.active.values)
        self.assertEqual(rows[0][:3], ("Name", "Phone", "Attendance status"))
        self.assertEqual(rows[1][:3], ("Asha", "255754000111", "Attending"))


if __name__ == "__main__":
    unittest.main()
