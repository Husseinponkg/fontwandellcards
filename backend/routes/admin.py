from  fastapi import FastAPI,APIRouter
from controllers.admin import AdminController
from models.admin import LoginAdmin,RegisterAdmin



router=APIRouter()


@router.post('/login')
async def loginadmin(data:LoginAdmin):
    admin_route=AdminController(
        data.email,
        data.password
    )
    return admin_route.login_admin()


@router.post("/register")
async def RegisterAdmin(data:RegisterAdmin):
    admin_reg=AdminController(
        data.name,
        data.email,
        data.password,
        data.created_at,
        data.updated_at
    )
    return admin_reg.register_admin()