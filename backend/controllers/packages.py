from config.db import createConnection
from fastapi import HTTPException


class PackageControllers:
    def __init__(
        self,
        name=None,
        price_tzs=None,
        description=None,
        sms_credits=0,
        whatsapp_credits=0,
        email_credits=0,
        is_active=True,
        created_by_admin_id=None,
    ):
        self.name = name
        self.price_tzs = price_tzs
        self.description = description
        self.sms_credits = sms_credits
        self.whatsapp_credits = whatsapp_credits
        self.email_credits = email_credits
        self.is_active = is_active
        self.created_by_admin_id = created_by_admin_id

    async def createPackage(self):
        if not self.name or self.price_tzs is None:
            raise HTTPException(status_code=400, detail="name and price_tzs are required")
        conn = await createConnection()
        try:
            cur = conn.cursor()
            await cur.execute(
                """
                INSERT INTO packages
                    (created_by_admin_id, name, price_tzs, sms_credits, whatsapp_credits, email_credits, description, is_active)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id, created_by_admin_id, name, price_tzs, sms_credits, whatsapp_credits, email_credits, description, is_active, created_at, updated_at
                """,
                (
                    self.created_by_admin_id,
                    self.name,
                    self.price_tzs,
                    self.sms_credits,
                    self.whatsapp_credits,
                    self.email_credits,
                    self.description,
                    self.is_active,
                ),
            )
            row = await cur.fetchone()
            await conn.commit()
            await cur.close()
            return self._row_to_dict(row)
        except HTTPException:
            raise
        except Exception as e:
            await conn.rollback()
            raise HTTPException(status_code=500, detail=str(e))
        finally:
            await conn.close()

    async def getAllPackages(self):
        conn = await createConnection()
        try:
            cur = conn.cursor()
            await cur.execute(
                """
                SELECT id, created_by_admin_id, name, price_tzs, sms_credits, whatsapp_credits, email_credits, description, is_active, created_at, updated_at
                FROM packages
                ORDER BY id DESC
                """
            )
            rows = await cur.fetchall()
            await cur.close()
            return [self._row_to_dict(r) for r in rows]
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
        finally:
            await conn.close()

    async def getPackageById(self, package_id: int):
        conn = await createConnection()
        try:
            cur = conn.cursor()
            await cur.execute(
                """
                SELECT id, created_by_admin_id, name, price_tzs, sms_credits, whatsapp_credits, email_credits, description, is_active, created_at, updated_at
                FROM packages WHERE id = %s
                """,
                (package_id,),
            )
            row = await cur.fetchone()
            await cur.close()
            if not row:
                raise HTTPException(status_code=404, detail="Package not found")
            return self._row_to_dict(row)
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
        finally:
            await conn.close()

    async def deletePackage(self, package_id: int):
        conn = await createConnection()
        try:
            cur = conn.cursor()
            await cur.execute("DELETE FROM packages WHERE id = %s RETURNING id", (package_id,))
            row = await cur.fetchone()
            await conn.commit()
            await cur.close()
            if not row:
                raise HTTPException(status_code=404, detail="Package not found")
            return {"message": "Package deleted successfully", "id": row[0]}
        except HTTPException:
            raise
        except Exception as e:
            await conn.rollback()
            raise HTTPException(status_code=500, detail=str(e))
        finally:
            await conn.close()

    def _row_to_dict(self, row):
        if row is None:
            return None
        return {
            "id": row[0],
            "created_by_admin_id": row[1],
            "name": row[2],
            "price_tzs": float(row[3]) if row[3] is not None else None,
            "sms_credits": row[4],
            "whatsapp_credits": row[5],
            "email_credits": row[6],
            "description": row[7],
            "is_active": row[8],
            "created_at": row[9].isoformat() if row[9] else None,
            "updated_at": row[10].isoformat() if row[10] else None,
        }
