from pydantic import BaseModel



class GetBalance(BaseModel):
    sms_balance:str