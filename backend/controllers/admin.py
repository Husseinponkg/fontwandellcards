from config.db import createConnection
from fastapi import HTTPException, status
from middleware.auth import AuthMiddleware


class AdminController:
    def __init__(
        self,
        name=None,
        email=None,
        password=None,
    ):
        self.name = name
        self.email = email
        self.password = password
        self.auth_middleware = AuthMiddleware()

    async def hash_password(self, password: str) -> str:
        return await self.auth_middleware.hash_password(password)

    async def verify_password(self, password: str, hashed_password: str) -> bool:
        return await self.auth_middleware.verify_password(password, hashed_password)

    async def register_admin(self):
        try:
            if not self.email or not self.password:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Email and password are required",
                )
            hashed_password = await self.hash_password(self.password)

            connection = await createConnection()
            cursor = connection.cursor()
            await cursor.execute(
                "INSERT INTO admins (name, email, password) VALUES (%s, %s, %s)",
                (self.name, self.email, hashed_password),
            )
            await connection.commit()
            await cursor.close()
            await connection.close()

            return {"message": "Admin registered successfully"}
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(e),
            )

    async def login_admin(self):
        try:
            connection = await createConnection()
            cursor = connection.cursor()
            await cursor.execute(
                "SELECT id, password FROM admins WHERE email = %s", (self.email,)
            )
            admin = await cursor.fetchone()
            await cursor.close()
            await connection.close()

            if not admin:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid email or password",
                )

            admin_id, hashed_password = admin
            if not await self.verify_password(self.password, hashed_password):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid email or password",
                )

            token = await self.auth_middleware.generate_token(
                {"admin_id": admin_id, "email": self.email}
            )

            return {
                "message": "Admin logged in successfully",
                "admin_id": admin_id,
                "token": token,
            }
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(e),
            )

    async def update_admin(self, admin_id, name=None, email=None, password=None):
        try:
            update_fields = []
            update_values = []

            if name:
                update_fields.append("name = %s")
                update_values.append(name)
            if email:
                update_fields.append("email = %s")
                update_values.append(email)
            if password:
                update_fields.append("password = %s")
                update_values.append(await self.hash_password(password))

            if not update_fields:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="No fields provided for update",
                )

            update_query = f"UPDATE admins SET {', '.join(update_fields)} WHERE id = %s"
            update_values.append(admin_id)

            connection = await createConnection()
            cursor = connection.cursor()
            await cursor.execute(update_query, tuple(update_values))
            await connection.commit()
            await cursor.close()
            await connection.close()

            return {"message": "Admin updated successfully"}
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(e),
            )

    async def delete_admin(self, admin_id):
        try:
            connection = await createConnection()
            cursor = connection.cursor()
            await cursor.execute("DELETE FROM admins WHERE id = %s", (admin_id,))
            await connection.commit()
            await cursor.close()
            await connection.close()

            return {"message": "Admin deleted successfully"}
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(e),
            )

    async def getalladmins(self):
        try:
            connection = await createConnection()
            cursor = connection.cursor()
            await cursor.execute("SELECT id, name, email FROM admins")
            admins = await cursor.fetchall()
            await cursor.close()
            await connection.close()

            return {
                "admins": [
                    {"id": admin[0], "name": admin[1], "email": admin[2]}
                    for admin in admins
                ]
            }
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(e),
            )

    async def get_admin(self, admin_id):
        try:
            connection = await createConnection()
            cursor = connection.cursor()
            await cursor.execute(
                "SELECT id, name, email FROM admins WHERE id = %s", (admin_id,)
            )
            admin = await cursor.fetchone()
            await cursor.close()
            await connection.close()

            if not admin:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Admin not found",
                )

            return {"id": admin[0], "name": admin[1], "email": admin[2]}
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(e),
            )
