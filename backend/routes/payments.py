from fastapi import APIRouter, Depends, HTTPException, Request, status
from middleware.auth import AuthMiddleware
from controllers.payments import PaymentsController
from models.payments import (
    PlatformPaymentAccount,
    PaymentTransactionCreate,
    PaymentTransactionReview,
    CreateOrderRequest,
)

router = APIRouter()
auth = AuthMiddleware()
controller = PaymentsController()


def require_tenant(user: dict):
    tenant_id = user.get("tenant_id")
    if not isinstance(tenant_id, int):
        raise HTTPException(status_code=401, detail="Tenant authentication required")
    return tenant_id


def require_admin(user: dict):
    admin_id = user.get("admin_id")
    if not isinstance(admin_id, int):
        raise HTTPException(status_code=401, detail="Admin authentication required")
    return admin_id


@router.get("/accounts", status_code=status.HTTP_200_OK)
async def list_accounts(active_only: bool = True):
    return await controller.list_payment_accounts(active_only=active_only)


@router.post("/accounts", status_code=status.HTTP_201_CREATED)
async def create_account(data: PlatformPaymentAccount, request: Request, user: dict = Depends(auth)):
    require_admin(user)
    return await controller.create_payment_account(data)


@router.post("/orders", status_code=status.HTTP_201_CREATED)
async def create_order(data: CreateOrderRequest, request: Request, user: dict = Depends(auth)):
    tenant_id = require_tenant(user)
    return await controller.create_order(tenant_id, data.package_id)


@router.get("/orders/my", status_code=status.HTTP_200_OK)
async def my_orders(request: Request, user: dict = Depends(auth)):
    tenant_id = require_tenant(user)
    return await controller.list_my_orders(tenant_id)


@router.get("/orders", status_code=status.HTTP_200_OK)
async def all_orders(request: Request, user: dict = Depends(auth)):
    require_admin(user)
    return await controller.list_all_orders()


@router.post("/submit", status_code=status.HTTP_201_CREATED)
async def submit_payment(data: PaymentTransactionCreate, request: Request, user: dict = Depends(auth)):
    tenant_id = require_tenant(user)
    return await controller.submit_payment(tenant_id, data)


@router.get("/my", status_code=status.HTTP_200_OK)
async def my_payments(request: Request, user: dict = Depends(auth)):
    tenant_id = require_tenant(user)
    return await controller.list_my_payments(tenant_id)


@router.get("/admin", status_code=status.HTTP_200_OK)
async def admin_payments(status_filter: str | None = None, user: dict = Depends(auth)):
    require_admin(user)
    return await controller.list_all_payments(status_filter=status_filter)


@router.post("/admin/{payment_id}/review", status_code=status.HTTP_200_OK)
async def review_payment(payment_id: int, data: PaymentTransactionReview, request: Request, user: dict = Depends(auth)):
    admin_id = require_admin(user)
    return await controller.review_payment(payment_id, admin_id, data.status, data.admin_remarks)


@router.get("/wallet/my", status_code=status.HTTP_200_OK)
async def my_wallet(request: Request, user: dict = Depends(auth)):
    tenant_id = require_tenant(user)
    return await controller.get_wallet(tenant_id)


@router.get("/access/my", status_code=status.HTTP_200_OK)
async def my_access(request: Request, user: dict = Depends(auth)):
    tenant_id = require_tenant(user)
    return await controller.access_status(tenant_id)
