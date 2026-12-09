from fastapi import APIRouter, Depends, HTTPException, Request

from middleware.auth import AuthMiddleware
from models.sms import BalanceResponse
from services.sms import get_balance

router_sms = APIRouter()
auth = AuthMiddleware()


@router_sms.get('/balance', response_model=BalanceResponse)
async def check_balance(request: Request, user: dict = Depends(auth)):
    if not isinstance(user.get("admin_id"), int):
        raise HTTPException(status_code=403, detail="Admin access required")
    return get_balance()
