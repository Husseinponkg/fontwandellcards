
from config.db import createConnection
from fastapi import HTTPException


def _row_dict(columns, row):
    return {columns[i]: row[i] for i in range(len(columns))}


class PaymentsController:
    async def create_payment_account(self, data):
        conn = await createConnection()
        try:
            cur = conn.cursor()
            await cur.execute(
                """
                INSERT INTO platform_payment_accounts
                    (payment_type, network_or_provider, till_number, account_name, ussd_instructions, is_active)
                VALUES (%s,%s,%s,%s,%s,%s)
                RETURNING id, payment_type, network_or_provider, till_number, account_name, ussd_instructions, is_active, created_at, updated_at
                """,
                (data.payment_type, data.network_or_provider, data.till_number, data.account_name, data.ussd_instructions, data.is_active),
            )
            row = await cur.fetchone()
            await conn.commit()
            cols = [d[0] for d in cur.description]
            await cur.close()
            return _row_dict(cols, row)
        except Exception as e:
            await conn.rollback()
            raise HTTPException(status_code=500, detail=str(e))
        finally:
            await conn.close()

    async def list_payment_accounts(self, active_only=False):
        conn = await createConnection()
        try:
            cur = conn.cursor()
            q = """
                SELECT id, payment_type, network_or_provider, till_number, account_name, ussd_instructions, is_active, created_at, updated_at
                FROM platform_payment_accounts
            """
            if active_only:
                q += " WHERE is_active = TRUE"
            q += " ORDER BY id DESC"
            await cur.execute(q)
            rows = await cur.fetchall()
            cols = [d[0] for d in cur.description]
            await cur.close()
            return [_row_dict(cols, r) for r in rows]
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
        finally:
            await conn.close()

    async def create_order(self, tenant_id: int, package_id: int):
        conn = await createConnection()
        try:
            cur = conn.cursor()
            await cur.execute(
                """SELECT id,name,price_tzs,sms_credits,whatsapp_credits,email_credits,is_active FROM packages WHERE id=%s""",
                (package_id,),
            )
            pkg = await cur.fetchone()
            if not pkg:
                raise HTTPException(status_code=404, detail="Package not found")
            if not pkg[6]:
                raise HTTPException(status_code=400, detail="Package is not active")
            # one card credit = 1500 TZS; package defines credits/price
            await cur.execute(
                """
                INSERT INTO credit_orders
                    (tenant_id, package_id, sms_credits_ordered, whatsapp_credits_ordered, email_credits_ordered, total_amount_tzs, status)
                VALUES (%s,%s,%s,%s,%s,%s,'awaiting_payment')
                RETURNING id, order_number, tenant_id, package_id, sms_credits_ordered, whatsapp_credits_ordered, email_credits_ordered, total_amount_tzs, status, created_at, updated_at
                """,
                (tenant_id, pkg[0], pkg[3], pkg[4], pkg[5], pkg[2]),
            )
            row = await cur.fetchone()
            await conn.commit()
            cols = [d[0] for d in cur.description]
            await cur.close()
            order = _row_dict(cols, row)
            order["package_name"] = pkg[1]
            order["price_tzs"] = float(pkg[2]) if pkg[2] is not None else None
            return order
        except HTTPException:
            raise
        except Exception as e:
            await conn.rollback()
            raise HTTPException(status_code=500, detail=str(e))
        finally:
            await conn.close()

    async def list_my_orders(self, tenant_id: int):
        conn = await createConnection()
        try:
            cur = conn.cursor()
            await cur.execute(
                """
                SELECT o.id,o.order_number,o.tenant_id,o.package_id,p.name as package_name,
                       o.sms_credits_ordered,o.whatsapp_credits_ordered,o.email_credits_ordered,
                       o.total_amount_tzs,o.status,o.created_at,o.updated_at
                FROM credit_orders o
                LEFT JOIN packages p ON p.id=o.package_id
                WHERE o.tenant_id=%s
                ORDER BY o.id DESC
                """,
                (tenant_id,),
            )
            rows = await cur.fetchall()
            cols = [d[0] for d in cur.description]
            await cur.close()
            return [_row_dict(cols, r) for r in rows]
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
        finally:
            await conn.close()

    async def list_all_orders(self):
        conn = await createConnection()
        try:
            cur = conn.cursor()
            await cur.execute(
                """
                SELECT o.id,o.order_number,o.tenant_id,t.name as tenant_name,t.email as tenant_email,
                       o.package_id,p.name as package_name,
                       o.sms_credits_ordered,o.whatsapp_credits_ordered,o.email_credits_ordered,
                       o.total_amount_tzs,o.status,o.created_at,o.updated_at
                FROM credit_orders o
                LEFT JOIN tenants t ON t.id=o.tenant_id
                LEFT JOIN packages p ON p.id=o.package_id
                ORDER BY o.id DESC
                """
            )
            rows = await cur.fetchall()
            cols = [d[0] for d in cur.description]
            await cur.close()
            return [_row_dict(cols, r) for r in rows]
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
        finally:
            await conn.close()

    async def submit_payment(self, tenant_id: int, data):
        conn = await createConnection()
        try:
            cur = conn.cursor()
            await cur.execute(
                "SELECT id, tenant_id, total_amount_tzs, status FROM credit_orders WHERE id=%s",
                (data.order_id,),
            )
            order = await cur.fetchone()
            if not order:
                raise HTTPException(status_code=404, detail="Order not found")
            if order[1] != tenant_id:
                raise HTTPException(status_code=403, detail="Not your order")
            if order[3] not in ('awaiting_payment', 'payment_submitted'):
                raise HTTPException(status_code=400, detail=f"Order cannot accept payment in status {order[3]}")
            await cur.execute(
                "SELECT id, payment_type, is_active FROM platform_payment_accounts WHERE id=%s",
                (data.payment_account_id,),
            )
            acct = await cur.fetchone()
            if not acct:
                raise HTTPException(status_code=404, detail="Payment account not found")
            if not acct[2]:
                raise HTTPException(status_code=400, detail="Payment account is inactive")
            if data.payment_channel != acct[1]:
                raise HTTPException(status_code=400, detail="Payment channel does not match selected account")
            await cur.execute(
                """
                INSERT INTO payment_transactions
                    (order_id, tenant_id, payment_account_id, payment_channel, receipt_reference, payer_phone, payer_name, amount_paid_tzs, receipt_screenshot_url, status)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'pending')
                RETURNING id, order_id, tenant_id, payment_account_id, payment_channel, receipt_reference, payer_phone, payer_name, amount_paid_tzs, receipt_screenshot_url, status, confirmed_by_admin_id, confirmed_at, admin_remarks, created_at, updated_at
                """,
                (data.order_id, tenant_id, data.payment_account_id, data.payment_channel, data.receipt_reference.strip(), data.payer_phone.strip(), data.payer_name, data.amount_paid_tzs, data.receipt_screenshot_url),
            )
            row = await cur.fetchone()
            cols = [d[0] for d in cur.description]
            payment = _row_dict(cols, row)
            await cur.execute("UPDATE credit_orders SET status='payment_submitted', updated_at=CURRENT_TIMESTAMP WHERE id=%s", (data.order_id,))
            await conn.commit()
            await cur.close()
            return payment
        except HTTPException:
            raise
        except Exception as e:
            await conn.rollback()
            msg = str(e)
            if 'receipt_reference' in msg.lower() and ('unique' in msg.lower() or 'duplicate' in msg.lower()):
                raise HTTPException(status_code=400, detail="Receipt reference already submitted")
            raise HTTPException(status_code=500, detail=msg)
        finally:
            await conn.close()

    async def list_my_payments(self, tenant_id: int):
        conn = await createConnection()
        try:
            cur = conn.cursor()
            await cur.execute(
                """
                SELECT pt.id,pt.order_id,pt.tenant_id,pt.payment_account_id,pa.till_number,pa.network_or_provider,pa.account_name,
                       pt.payment_channel,pt.receipt_reference,pt.payer_phone,pt.payer_name,pt.amount_paid_tzs,pt.receipt_screenshot_url,
                       pt.status,pt.confirmed_by_admin_id,pt.confirmed_at,pt.admin_remarks,pt.created_at,pt.updated_at
                FROM payment_transactions pt
                LEFT JOIN platform_payment_accounts pa ON pa.id=pt.payment_account_id
                WHERE pt.tenant_id=%s
                ORDER BY pt.id DESC
                """,
                (tenant_id,),
            )
            rows = await cur.fetchall()
            cols = [d[0] for d in cur.description]
            await cur.close()
            return [_row_dict(cols, r) for r in rows]
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
        finally:
            await conn.close()

    async def list_all_payments(self, status_filter: str | None = None):
        conn = await createConnection()
        try:
            cur = conn.cursor()
            q = """
                SELECT pt.id,pt.order_id,pt.tenant_id,t.name as tenant_name,t.email as tenant_email,
                       pt.payment_account_id,pa.till_number,pa.network_or_provider,pa.account_name,
                       pt.payment_channel,pt.receipt_reference,pt.payer_phone,pt.payer_name,pt.amount_paid_tzs,pt.receipt_screenshot_url,
                       pt.status,pt.confirmed_by_admin_id,pt.confirmed_at,pt.admin_remarks,pt.created_at,pt.updated_at,
                       o.order_number,o.total_amount_tzs as order_amount_tzs
                FROM payment_transactions pt
                LEFT JOIN tenants t ON t.id=pt.tenant_id
                LEFT JOIN platform_payment_accounts pa ON pa.id=pt.payment_account_id
                LEFT JOIN credit_orders o ON o.id=pt.order_id
            """
            params = []
            if status_filter:
                q += " WHERE pt.status=%s"
                params.append(status_filter)
            q += " ORDER BY pt.id DESC"
            await cur.execute(q, tuple(params))
            rows = await cur.fetchall()
            cols = [d[0] for d in cur.description]
            await cur.close()
            return [_row_dict(cols, r) for r in rows]
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
        finally:
            await conn.close()

    async def review_payment(self, payment_id: int, admin_id: int, status_value: str, admin_remarks: str | None):
        if status_value not in ('confirmed', 'rejected'):
            raise HTTPException(status_code=400, detail="status must be confirmed or rejected")
        conn = await createConnection()
        try:
            cur = conn.cursor()
            await cur.execute(
                """
                SELECT pt.id, pt.order_id, pt.tenant_id, pt.status,
                       o.sms_credits_ordered, o.whatsapp_credits_ordered, o.email_credits_ordered, o.status
                FROM payment_transactions pt
                JOIN credit_orders o ON o.id=pt.order_id AND o.tenant_id=pt.tenant_id
                WHERE pt.id=%s
                FOR UPDATE
                """,
                (payment_id,),
            )
            row = await cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Payment transaction not found")
            if row[3] != 'pending':
                raise HTTPException(status_code=400, detail=f"Payment is already {row[3]}")
            order_id, tenant_id = row[1], row[2]
            await cur.execute(
                """
                UPDATE payment_transactions
                SET status=%s, confirmed_by_admin_id=%s, confirmed_at=CURRENT_TIMESTAMP, admin_remarks=%s, updated_at=CURRENT_TIMESTAMP
                WHERE id=%s
                RETURNING id,status,confirmed_by_admin_id,confirmed_at,admin_remarks,order_id,tenant_id
                """,
                (status_value, admin_id, admin_remarks, payment_id),
            )
            updated = await cur.fetchone()
            cols = [d[0] for d in cur.description]
            result = _row_dict(cols, updated)
            if status_value == 'confirmed':
                await cur.execute(
                    """
                    INSERT INTO tenant_wallets (tenant_id, sms_balance, whatsapp_balance, email_balance, updated_at)
                    VALUES (%s,%s,%s,%s,CURRENT_TIMESTAMP)
                    ON CONFLICT (tenant_id) DO UPDATE SET
                        sms_balance = tenant_wallets.sms_balance + EXCLUDED.sms_balance,
                        whatsapp_balance = tenant_wallets.whatsapp_balance + EXCLUDED.whatsapp_balance,
                        email_balance = tenant_wallets.email_balance + EXCLUDED.email_balance,
                        updated_at = CURRENT_TIMESTAMP
                    """,
                    (tenant_id, row[4] or 0, row[5] or 0, row[6] or 0),
                )
                await cur.execute(
                    "UPDATE credit_orders SET status='completed', updated_at=CURRENT_TIMESTAMP WHERE id=%s",
                    (order_id,),
                )
            else:
                # keep order awaiting/submitted if there are other pending payments? simple: set awaiting_payment
                await cur.execute(
                    "UPDATE credit_orders SET status='awaiting_payment', updated_at=CURRENT_TIMESTAMP WHERE id=%s",
                    (order_id,),
                )
            await conn.commit()
            await cur.close()
            return result
        except HTTPException:
            raise
        except Exception as e:
            await conn.rollback()
            raise HTTPException(status_code=500, detail=str(e))
        finally:
            await conn.close()

    async def get_wallet(self, tenant_id: int):
        conn = await createConnection()
        try:
            cur = conn.cursor()
            await cur.execute(
                "SELECT tenant_id, sms_balance, whatsapp_balance, email_balance, updated_at FROM tenant_wallets WHERE tenant_id=%s",
                (tenant_id,),
            )
            row = await cur.fetchone()
            if not row:
                await cur.close()
                return {"tenant_id": tenant_id, "sms_balance": 0, "whatsapp_balance": 0, "email_balance": 0, "updated_at": None}
            cols = [d[0] for d in cur.description]
            await cur.close()
            return _row_dict(cols, row)
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
        finally:
            await conn.close()

    async def access_status(self, tenant_id: int):
        wallet = await self.get_wallet(tenant_id)
        conn = await createConnection()
        try:
            cur = conn.cursor()
            await cur.execute(
                """SELECT id,status,total_amount_tzs,created_at FROM credit_orders
                   WHERE tenant_id=%s ORDER BY id DESC LIMIT 1""",
                (tenant_id,),
            )
            order = await cur.fetchone()
            order_data = None
            if order:
                cols = [d[0] for d in cur.description]
                order_data = _row_dict(cols, order)
            await cur.execute(
                """SELECT id,status,amount_paid_tzs,admin_remarks,created_at FROM payment_transactions
                   WHERE tenant_id=%s ORDER BY id DESC LIMIT 1""",
                (tenant_id,),
            )
            pay = await cur.fetchone()
            pay_data = None
            if pay:
                cols = [d[0] for d in cur.description]
                pay_data = _row_dict(cols, pay)
            await cur.execute(
                """SELECT EXISTS(
                       SELECT 1 FROM payment_transactions
                       WHERE tenant_id=%s AND status='confirmed'
                   )""",
                (tenant_id,),
            )
            has_confirmed = bool((await cur.fetchone())[0])
            await cur.close()
        finally:
            await conn.close()
        sms_credits = int(wallet.get("sms_balance") or 0)
        whatsapp_credits = int(wallet.get("whatsapp_balance") or 0)
        has_paid_access = has_confirmed or (order_data or {}).get("status") == "completed"
        return {
            "has_access": has_paid_access,
            "can_send": has_paid_access and (sms_credits > 0 or whatsapp_credits > 0),
            "card_credits": sms_credits,
            "sms_credits": sms_credits,
            "whatsapp_credits": whatsapp_credits,
            "wallet": wallet,
            "latest_order": order_data,
            "latest_payment": pay_data,
            "credit_price_tzs": 1500,
            "credit_rule": "1 credit = 1 message sent to 1 recipient. SMS uses SMS credits and WhatsApp uses WhatsApp credits.",
        }
