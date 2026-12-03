import json
import sqlite3
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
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
        self.assertIn("Dear Asha", messages[0]["text"])
        self.assertIn("Dear John", messages[1]["text"])
        tokens = []
        for message in messages:
            link = message["text"].split("Card details: ", 1)[1]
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
        link = calls[0][1]["text"].split("Card details: ", 1)[1]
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
                return "https://events.test/cards/card/test-card"

        response = await cards.submit_feedback(FakeRequest(), "test-card")
        self.assertEqual(response.status_code, 303)
        invite = cards.load_guest_invite("test-card", token)
        self.assertEqual(invite["name"], "Asha M.")
        self.assertEqual(invite["phone"], recipient["to"])
        self.assertEqual(invite["response"], "attending")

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
