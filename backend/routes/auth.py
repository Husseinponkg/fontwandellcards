from models.auth import RegisterTenant, LoginTenant, UpdateTenant, GetTenant, GetAllTenants, DeleteTenant
from fastapi import HTTPException, status, APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from controllers.auth import AuthController
from middleware.auth import AuthMiddleware


router = APIRouter()

@router.post("/register", response_model=RegisterTenant, status_code=status.HTTP_201_CREATED)
async def register_tenant(tenant: RegisterTenant):
    auth_controller = AuthController(
        name=tenant.name,
        email=tenant.email,
        password=tenant.password,
        phone=tenant.phone,
    )
    return await auth_controller.register_tenant()

@router.post("/login", response_model=LoginTenant, status_code=status.HTTP_200_OK)
async def login_tenant(tenant: LoginTenant):
    auth_controller = AuthController(
        email=tenant.email,
        password=tenant.password
    )
    return await auth_controller.login_tenant()

@router.put("/update", response_model=UpdateTenant, status_code=status.HTTP_200_OK)
async def update_tenant(tenant: UpdateTenant, request: Request, auth_middleware: AuthMiddleware = Depends()):
    tenant_id = request.state.user.get("tenant_id")
    auth_controller = AuthController(
        name=tenant.name,
        email=tenant.email,
        phone=tenant.phone
    )
    return await auth_controller.update_tenant(tenant_id, name=tenant.name, email=tenant.email, phone=tenant.phone)

@router.get("/get/{tenant_id}", response_model=GetTenant, status_code=status.HTTP_200_OK)
async def get_tenant(tenant_id: int, auth_middleware: AuthMiddleware = Depends()):
    auth_controller = AuthController()
    return await auth_controller.get_tenant(tenant_id)

@router.get("/get_all", response_model=GetAllTenants, status_code=status.HTTP_200_OK)
async def get_all_tenants(auth_middleware: AuthMiddleware = Depends()):
    auth_controller = AuthController()
    return await auth_controller.get_all_tenants()

@router.delete("/delete/{tenant_id}", response_model=DeleteTenant, status_code=status.HTTP_200_OK)
async def delete_tenant(tenant_id: int, auth_middleware: AuthMiddleware = Depends()):
    auth_controller = AuthController()
    return await auth_controller.delete_tenant(tenant_id)
