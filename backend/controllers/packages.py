from config.db import createConnection
from fastapi import HTTPException

class PackageControllers:
    def __init__(
        self,
        admin_id=None,
        name=None,
        price=None,
        sms_credits=None,
        whatsapp_credits=None,
        email_credits=None,
        description=None
    ):
        self.admin_id = admin_id
        self.name = name
        self.price = price
        self.sms_credits = sms_credits
        self.whatsapp_credits = whatsapp_credits
        self.email_credits = email_credits
        self.description = description

    async def createPackage(self):
        conn = await createConnection()
        if not conn:
            raise HTTPException(status_code=500, detail="Database connection failed")

        try:
            async with conn.cursor() as cursor:
                check_query = "SELECT id FROM packages WHERE name = %s"
                await cursor.execute(check_query, [self.name])
                existing_package = await cursor.fetchone()

                if existing_package:
                    raise HTTPException(
                        status_code=409,
                        detail="Package with this name already exists"
                    )

                query = """
                    INSERT INTO packages (
                        created_by_admin_id, name, price_tzs, sms_credits, 
                        whatsapp_credits, email_credits, description
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING 
                        id, created_by_admin_id, name, price_tzs, sms_credits, 
                        whatsapp_credits, email_credits, description, is_active, created_at
                """
                values = [
                    self.admin_id,
                    self.name,
                    self.price,
                    self.sms_credits,
                    self.whatsapp_credits,
                    self.email_credits,
                    self.description
                ]
                await cursor.execute(query, values)
                new_package = await cursor.fetchone()
                await conn.commit()

                return {
                    "id": new_package[0],
                    "created_by_admin_id": new_package[1],
                    "name": new_package[2],
                    "price_tzs": float(new_package[3]),
                    "sms_credits": new_package[4],
                    "whatsapp_credits": new_package[5],
                    "email_credits": new_package[6],
                    "description": new_package[7],
                    "is_active": new_package[8],
                    "created_at": new_package[9].isoformat() if new_package[9] else None
                }
        finally:
            await conn.close()

    async def getAllPackages(self):
        conn = await createConnection()
        if not conn:
            raise HTTPException(status_code=500, detail="Database connection failed")

        try:
            async with conn.cursor() as cursor:
                query = """
                    SELECT 
                        id, name, price_tzs, description, sms_credits
                    FROM packages
                    ORDER BY price_tzs ASC
                """
                await cursor.execute(query)
                rows = await cursor.fetchall()

                return [
                    {
                        "id": row[0],
                        "name": row[1],
                        "price_tzs": float(row[2]),
                        "description": row[3],
                        "sms_credits": row[4]
                    }
                    for row in rows
                ]
        finally:
            await conn.close()

    async def getPackageById(self, package_id: int):
        conn = await createConnection()
        if not conn:
            raise HTTPException(status_code=500, detail="Database connection failed")

        try:
            async with conn.cursor() as cursor:
                query = """
                    SELECT 
                        name, price_tzs, description, sms_credits
                    FROM packages
                    WHERE id = %s
                """
                await cursor.execute(query, [package_id])
                package = await cursor.fetchone()

                if not package:
                    raise HTTPException(
                        status_code=404,
                        detail="Package not found"
                    )

                return {
                    "name": package[0],
                    "price_tzs": float(package[1]),
                    "description": package[2],
                    "sms_credits": package[3]
                }
        finally:
            await conn.close()
