from fastapi import APIRouter

from models.sms import BalanceResponse
from services.sms import get_balance

router_sms = APIRouter()


@router_sms.get('/balance', response_model=BalanceResponse)
def check_balance():
    return get_balance()
