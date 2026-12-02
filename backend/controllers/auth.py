from config.db import createConnection
from fastapi import HTTPException, status
from fastapi.responses import JSONResponse
from middleware.auth import AuthMiddleware


class AuthController:
    def __init__(
        self,
        name=None,
        email=None,
        password=None,
        phone=None,
    ):
        self.name = name
        self.email = email
        self.password = password
        self.phone = phone
        self.auth_middleware = AuthMiddleware()

    async def register_tenant(self):
        try:
            if not self.email or not self.password:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Email and password are required",
                )
            hashed_password = await self.auth_middleware.hash_password(self.password)

            connection = await createConnection()
            cursor = connection.cursor()
            await cursor.execute(
                "INSERT INTO tenants (name, email, password, phone) VALUES (%s, %s, %s, %s)",
                (self.name, self.email, hashed_password, self.phone),
            )
            await connection.commit()
            await cursor.close()
            await connection.close()

            return JSONResponse(
                status_code=status.HTTP_201_CREATED,
                content={"message": "Tenant registered successfully"},
            )
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(e),
            )

    async def login_tenant(self):
        try:
            connection = await createConnection()
            cursor = connection.cursor()
            await cursor.execute(
                "SELECT id, password FROM tenants WHERE email = %s", (self.email,)
            )
            tenant = await cursor.fetchone()
            await cursor.close()
            await connection.close()

            if not tenant:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid email or password",
                )

            tenant_id, hashed_password = tenant

            is_valid_password = await self.auth_middleware.verify_password(
                self.password, hashed_password
            )
            if not is_valid_password:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid email or password",
                )

            payload = {"tenant_id": tenant_id, "email": self.email}
            token = await self.auth_middleware.generate_token(payload)

            return JSONResponse(
                status_code=status.HTTP_200_OK,
                content={"message": "Login successful", "token": token},
            )
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(e),
            )

    async def get_tenant(self, tenant_id):
        try:
            connection = await createConnection()
            cursor = connection.cursor()
            await cursor.execute(
                "SELECT id, name, email, phone FROM tenants WHERE id = %s", (tenant_id,)
            )
            tenant = await cursor.fetchone()
            await cursor.close()
            await connection.close()

            if not tenant:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Tenant not found",
                )

            tenant_info = {
                "id": tenant[0],
                "name": tenant[1],
                "email": tenant[2],
                "phone": tenant[3],
            }

            return JSONResponse(
                status_code=status.HTTP_200_OK,
                content={"message": "Tenant retrieved successfully", "tenant": tenant_info},
            )
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(e),
            )

    async def update_tenant(self, tenant_id, name=None, email=None, phone=None):
        try:
            connection = await createConnection()
            cursor = connection.cursor()

            update_fields = []
            update_values = []

            if name:
                update_fields.append("name = %s")
                update_values.append(name)
            if email:
                update_fields.append("email = %s")
                update_values.append(email)
            if phone:
                update_fields.append("phone = %s")
                update_values.append(phone)

            if not update_fields:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="No fields provided for update",
                )

            update_query = f"UPDATE tenants SET {', '.join(update_fields)} WHERE id = %s"
            update_values.append(tenant_id)

            await cursor.execute(update_query, tuple(update_values))
            await connection.commit()
            await cursor.close()
            await connection.close()

            return JSONResponse(
                status_code=status.HTTP_200_OK,
                content={"message": "Tenant updated successfully"},
            )
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(e),
            )

    async def delete_tenant(self, tenant_id):
        try:
            connection = await createConnection()
            cursor = connection.cursor()
            await cursor.execute("DELETE FROM tenants WHERE id = %s", (tenant_id,))
            await connection.commit()
            await cursor.close()
            await connection.close()

            return JSONResponse(
                status_code=status.HTTP_200_OK,
                content={"message": "Tenant deleted successfully"},
            )
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(e),
            )

    async def get_all_tenants(self):
        try:
            connection = await createConnection()
            cursor = connection.cursor()
            await cursor.execute("SELECT id, name, email, phone FROM tenants")
            tenants = await cursor.fetchall()
            await cursor.close()
            await connection.close()

            tenants_list = [
                {"id": t[0], "name": t[1], "email": t[2], "phone": t[3]}
                for t in tenants
            ]

            return JSONResponse(
                status_code=status.HTTP_200_OK,
                content={"message": "Tenants retrieved successfully", "tenants": tenants_list},
            )
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(e),
            )
