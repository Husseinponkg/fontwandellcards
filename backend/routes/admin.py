from fastapi import APIRouter, status
from fastapi.responses import JSONResponse
from models.admin import LoginAdmin, RegisterAdmin
from controllers.admin import AdminController


router = APIRouter(tags=["admins"])


@router.post("/login", status_code=status.HTTP_200_OK)
async def login_admin(admin: LoginAdmin):
    auth_controller = AdminController(email=admin.email, password=admin.password)
    result = await auth_controller.login_admin()
    return JSONResponse(status_code=200, content=result)


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register_admin(admin: RegisterAdmin):
    auth_controller = AdminController(
        name=admin.name,
        email=admin.email,
        password=admin.password,
    )
    result = await auth_controller.register_admin()
    return JSONResponse(status_code=201, content=result)


admin = router
