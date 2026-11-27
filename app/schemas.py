from decimal import Decimal
from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_validator
class Register(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    @field_validator("password")
    @classmethod
    def password_bytes(cls, v):
        if len(v.encode()) > 72:
            raise ValueError("Maximum 72 UTF-8 bytes")
        return v
class ItemWrite(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    category_id: int = Field(default=1, gt=0)
    is_available: bool = True
class OrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    item_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=100)
class Assign(BaseModel):
    order_id: int = Field(gt=0)
    courier_id: int = Field(gt=0)
