from datetime import datetime
from typing import Optional, TYPE_CHECKING
from pydantic import field_validator
from sqlmodel import SQLModel, Field, Relationship
import re

if TYPE_CHECKING:
    from .supplier import Supplier

ALLOWED_BRANDS = {"HP", "Dell", "Lenovo", "Apple", "Samsung", "Intel", "AMD", "Corsair", "Logitech", "Other"}
ALLOWED_CATEGORIES = ["Laptops", "Monitors", "Storage", "Processors", "Memory", "Keyboards", "Mice", "Accessories"]
CATEGORY_TO_SKU = {
    "Laptops": "LAP",
    "Monitors": "MON",
    "Storage": "STO",
    "Processors": "PRO",
    "Memory": "MEM",
    "Keyboards": "KEY",
    "Mice": "MOU",
    "Accessories": "ACC"
}

class ProductBase(SQLModel):
    name: str = Field(min_length=2, max_length=100)
    description: str = Field(min_length=10, max_length=500)
    brand: str = Field(min_length=2, max_length=50)
    category: str = Field(min_length=3, max_length=50)
    price: float = Field(gt=0)
    stock: int = Field(ge=0)
    warranty_months: int = Field(ge=0)
    sku: str = Field(unique=True, index=True)
    supplier_id: Optional[int] = Field(default=None, foreign_key="supplier.id")

class Product(ProductBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    supplier: Optional["Supplier"] = Relationship(back_populates="products")

class ProductCreate(ProductBase):
    @field_validator("name")
    def validate_name(cls, v: str) -> str:
        if not v[0].isupper():
            raise ValueError("Name must start with a capital letter")
        if re.search(r'[^a-zA-Z0-9\s-]', v):
            raise ValueError("Name cannot contain special characters (except spaces and hyphens)")
        if not any(word.strip() for word in re.split(r'[\s-]+', v)):
            raise ValueError("Name must contain at least one word")
        return v

    @field_validator("brand")
    def validate_brand(cls, v: str) -> str:
        for allowed in ALLOWED_BRANDS:
            if v.lower() == allowed.lower():
                return allowed
        return "Other"

    @field_validator("category")
    def validate_category(cls, v: str) -> str:
        for allowed in ALLOWED_CATEGORIES:
            if v.lower() == allowed.lower():
                return allowed
        raise ValueError(f"Category must be one of: {', '.join(ALLOWED_CATEGORIES)}")

    @field_validator("price")
    def validate_price(cls, v: float) -> float:
        if round(v, 2) != v:
            raise ValueError("Price must have at most 2 decimal places")
        if v < 100:
            raise ValueError("Price must be at least 100 KSh")
        if v > 500000:
            raise ValueError("Price cannot exceed 500,000 KSh")
        return round(v, 2)

    @field_validator("sku")
    def validate_sku(cls, v: str) -> str:
        pattern = r'^[A-Z]{3,4}-[A-Z]{2,4}-[0-9]{4}$'
        if not re.match(pattern, v):
            raise ValueError("SKU must follow format CAT-BRAND-XXXX (e.g., LAP-HP-0001)")
        cat_part = v.split('-')[0]
        valid_prefixes = set(CATEGORY_TO_SKU.values())
        if cat_part not in valid_prefixes:
            raise ValueError(f"SKU category prefix must be one of: {', '.join(valid_prefixes)}")
        return v

    @field_validator("warranty_months")
    def validate_warranty(cls, v: int, info) -> int:
        if v < 0 or v > 36:
            raise ValueError("Warranty must be between 0 and 36 months")
        price = info.data.get('price')
        if price and price > 50000 and v < 12:
            raise ValueError("Products with price > 50,000 KSh must have at least 12 months warranty")
        return v

# ===== Add this for PATCH endpoint =====
class ProductUpdate(SQLModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    description: Optional[str] = Field(default=None, min_length=10, max_length=500)
    brand: Optional[str] = Field(default=None, min_length=2, max_length=50)
    category: Optional[str] = Field(default=None, min_length=3, max_length=50)
    price: Optional[float] = Field(default=None, gt=0)
    stock: Optional[int] = Field(default=None, ge=0)
    warranty_months: Optional[int] = Field(default=None, ge=0)
    sku: Optional[str] = Field(default=None, unique=True, index=True)
    supplier_id: Optional[int] = None

    @field_validator("name")
    def validate_name(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            if not v[0].isupper():
                raise ValueError("Name must start with a capital letter")
            if re.search(r'[^a-zA-Z0-9\s-]', v):
                raise ValueError("Name cannot contain special characters (except spaces and hyphens)")
            if not any(word.strip() for word in re.split(r'[\s-]+', v)):
                raise ValueError("Name must contain at least one word")
        return v

    @field_validator("brand")
    def validate_brand(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            for allowed in ALLOWED_BRANDS:
                if v.lower() == allowed.lower():
                    return allowed
            return "Other"
        return v

    @field_validator("category")
    def validate_category(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            for allowed in ALLOWED_CATEGORIES:
                if v.lower() == allowed.lower():
                    return allowed
            raise ValueError(f"Category must be one of: {', '.join(ALLOWED_CATEGORIES)}")
        return v

    @field_validator("price")
    def validate_price(cls, v: Optional[float]) -> Optional[float]:
        if v is not None:
            if round(v, 2) != v:
                raise ValueError("Price must have at most 2 decimal places")
            if v < 100:
                raise ValueError("Price must be at least 100 KSh")
            if v > 500000:
                raise ValueError("Price cannot exceed 500,000 KSh")
            return round(v, 2)
        return v

    @field_validator("sku")
    def validate_sku(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            pattern = r'^[A-Z]{3,4}-[A-Z]{2,4}-[0-9]{4}$'
            if not re.match(pattern, v):
                raise ValueError("SKU must follow format CAT-BRAND-XXXX (e.g., LAP-HP-0001)")
            cat_part = v.split('-')[0]
            valid_prefixes = set(CATEGORY_TO_SKU.values())
            if cat_part not in valid_prefixes:
                raise ValueError(f"SKU category prefix must be one of: {', '.join(valid_prefixes)}")
        return v

    @field_validator("warranty_months")
    def validate_warranty(cls, v: Optional[int], info) -> Optional[int]:
        if v is not None:
            if v < 0 or v > 36:
                raise ValueError("Warranty must be between 0 and 36 months")
            price = info.data.get('price')
            if price and price > 50000 and v < 12:
                raise ValueError("Products with price > 50,000 KSh must have at least 12 months warranty")
        return v