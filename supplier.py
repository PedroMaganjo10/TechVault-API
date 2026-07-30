from typing import Optional, List, TYPE_CHECKING
from pydantic import field_validator, EmailStr
from sqlmodel import SQLModel, Field, Relationship
import re

# For forward reference of Product (avoids circular import)
if TYPE_CHECKING:
    from .product import Product

class SupplierBase(SQLModel):
    name: str = Field(unique=True, min_length=2, max_length=100)
    contact_person: str = Field(min_length=2, max_length=100)
    email: str = Field(unique=True)
    phone: str = Field(min_length=7, max_length=20)
    is_active: bool = Field(default=True)

class Supplier(SupplierBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    # Relationship to products
    products: List["Product"] = Relationship(back_populates="supplier")

class SupplierCreate(SupplierBase):
    @field_validator("email")
    def validate_email(cls, v: str) -> str:
        # Basic regex – could also use EmailStr but we keep custom
        if not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', v):
            raise ValueError("Invalid email format")
        return v

    @field_validator("phone")
    def validate_phone(cls, v: str) -> str:
        # Allows digits, spaces, +, -, parentheses (international format)
        if not re.match(r'^[\+\d\s\-\(\)]{7,20}$', v):
            raise ValueError("Phone number must contain only digits, spaces, +, -, ()")
        return v