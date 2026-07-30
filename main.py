from fastapi import FastAPI, Depends, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlmodel import Session, select, SQLModel, Field
from sqlalchemy.exc import IntegrityError
from typing import List, Optional
from datetime import datetime
import logging

from models import Product, ProductCreate, ProductUpdate
from models.supplier import Supplier, SupplierCreate
from database import get_session, engine

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="TechVault Inventory API", version="1.0")

# Create tables on startup
@app.on_event("startup")
def on_startup():
    SQLModel.metadata.create_all(engine)

# ============================================================
# GLOBAL EXCEPTION HANDLERS
# ============================================================

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    logger.warning(f"HTTP Exception: {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "status_code": exc.status_code,
            "message": exc.detail,
            "path": request.url.path,
            "timestamp": datetime.utcnow().isoformat()
        }
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = []
    for error in exc.errors():
        errors.append({
            "field": ".".join(str(loc) for loc in error["loc"]),
            "message": error["msg"],
            "type": error["type"]
        })
    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "status_code": 422,
            "message": "Validation error",
            "errors": errors,
            "path": request.url.path,
            "timestamp": datetime.utcnow().isoformat()
        }
    )

@app.exception_handler(IntegrityError)
async def integrity_error_handler(request: Request, exc: IntegrityError):
    logger.error(f"Integrity error: {exc}")
    # Detect duplicate violations
    message = "Duplicate entry or constraint violation"
    if "sku" in str(exc).lower():
        message = "SKU already exists"
    elif "email" in str(exc).lower():
        message = "Email already exists"
    elif "supplier" in str(exc).lower():
        message = "Supplier with this name or email already exists"
    return JSONResponse(
        status_code=409,
        content={
            "success": False,
            "status_code": 409,
            "message": message,
            "path": request.url.path,
            "timestamp": datetime.utcnow().isoformat()
        }
    )

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "status_code": 500,
            "message": "An internal error occurred",
            "path": request.url.path,
            "timestamp": datetime.utcnow().isoformat()
        }
    )

# ============================================================
# PRODUCT ENDPOINTS (Lab 5 CRUD)
# ============================================================

@app.post("/products", response_model=Product, status_code=201)
def create_product(product: ProductCreate, session: Session = Depends(get_session)):
    new_product = Product(**product.model_dump())
    session.add(new_product)
    session.commit()
    session.refresh(new_product)
    return new_product

@app.get("/products", response_model=List[Product])
def list_products(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    name: Optional[str] = None,
    category: Optional[str] = None,
    min_price: Optional[float] = Query(None, ge=0),
    max_price: Optional[float] = Query(None, ge=0),
    in_stock: Optional[bool] = None,
    session: Session = Depends(get_session)
):
    query = select(Product)
    if name:
        query = query.where(Product.name.contains(name))
    if category:
        query = query.where(Product.category == category)
    if min_price is not None:
        query = query.where(Product.price >= min_price)
    if max_price is not None:
        query = query.where(Product.price <= max_price)
    if in_stock is not None:
        if in_stock:
            query = query.where(Product.stock > 0)
        else:
            query = query.where(Product.stock == 0)
    return session.exec(query.offset(skip).limit(limit)).all()

@app.get("/products/{product_id}", response_model=Product)
def get_product(product_id: int, session: Session = Depends(get_session)):
    product = session.get(Product, product_id)
    if not product:
        raise HTTPException(404, "Product not found")
    return product

@app.patch("/products/{product_id}", response_model=Product)
def update_product(
    product_id: int,
    product_update: ProductUpdate,
    session: Session = Depends(get_session)
):
    product = session.get(Product, product_id)
    if not product:
        raise HTTPException(404, "Product not found")
    update_data = product_update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(product, key, value)
    product.updated_at = datetime.utcnow()
    session.commit()
    session.refresh(product)
    return product

@app.delete("/products/{product_id}", status_code=204)
def delete_product(product_id: int, session: Session = Depends(get_session)):
    product = session.get(Product, product_id)
    if not product:
        raise HTTPException(404, "Product not found")
    session.delete(product)
    session.commit()
    return None

@app.get("/products/search", response_model=List[Product])
def search_products(
    q: str = Query(..., min_length=1),
    session: Session = Depends(get_session)
):
    query = select(Product).where(
        (Product.name.contains(q)) | (Product.description.contains(q))
    )
    return session.exec(query).all()

@app.get("/categories")
def get_categories(session: Session = Depends(get_session)):
    query = select(Product.category).distinct()
    categories = session.exec(query).all()
    return {"categories": categories}

# ============================================================
# SUPPLIER ENDPOINTS (Lab 6)
# ============================================================

@app.post("/suppliers", response_model=Supplier, status_code=201)
def create_supplier(supplier: SupplierCreate, session: Session = Depends(get_session)):
    new_supplier = Supplier(**supplier.model_dump())
    session.add(new_supplier)
    session.commit()
    session.refresh(new_supplier)
    return new_supplier

# ============================================================
# BULK UPDATE (Lab 6 Exercise 3)
# ============================================================

@app.patch("/products/bulk-update")
def bulk_update_price(
    category: str,
    discount_percent: float,
    session: Session = Depends(get_session)
):
    if discount_percent < 0 or discount_percent > 100:
        raise HTTPException(400, "Discount percent must be between 0 and 100")
    
    # Validate category exists
    from models.product import ALLOWED_CATEGORIES
    matched_category = None
    for allowed in ALLOWED_CATEGORIES:
        if allowed.lower() == category.lower():
            matched_category = allowed
            break
    if not matched_category:
        raise HTTPException(400, f"Category '{category}' not found")
    
    products = session.exec(select(Product).where(Product.category == matched_category)).all()
    if not products:
        raise HTTPException(404, f"No products found in category '{matched_category}'")
    
    updated_count = 0
    skipped_count = 0
    for product in products:
        new_price = product.price * (1 - discount_percent / 100)
        if new_price < 100:
            skipped_count += 1
            continue
        product.price = round(new_price, 2)
        product.updated_at = datetime.utcnow()
        updated_count += 1
    
    session.commit()
    logger.info(f"Bulk update: {updated_count} updated, {skipped_count} skipped in {matched_category}")
    return {
        "success": True,
        "updated_count": updated_count,
        "skipped_count": skipped_count,
        "category": matched_category,
        "discount_percent": discount_percent,
        "timestamp": datetime.utcnow().isoformat()
    }

# ============================================================
# STOCK ADJUSTMENT (Lab 6 Exercise 4)
# ============================================================

class StockAdjustment(SQLModel):
    product_id: int
    quantity_to_add: int = Field(gt=0)

@app.patch("/products/adjust-stock")
def adjust_stock(
    adjustments: List[StockAdjustment],
    session: Session = Depends(get_session)
):
    success_updates = []
    failed_updates = []
    for adj in adjustments:
        product = session.get(Product, adj.product_id)
        if not product:
            failed_updates.append({
                "product_id": adj.product_id,
                "reason": "Product not found"
            })
            continue
        new_stock = product.stock + adj.quantity_to_add
        if new_stock > 5000:
            failed_updates.append({
                "product_id": adj.product_id,
                "reason": f"New stock would exceed 5000 (current: {product.stock}, add: {adj.quantity_to_add})"
            })
            continue
        product.stock = new_stock
        product.updated_at = datetime.utcnow()
        success_updates.append({
            "product_id": adj.product_id,
            "old_stock": product.stock - adj.quantity_to_add,
            "new_stock": product.stock,
            "added": adj.quantity_to_add
        })
    session.commit()
    return {
        "success": True,
        "successful_updates": success_updates,
        "failed_updates": failed_updates,
        "timestamp": datetime.utcnow().isoformat()
    }

# ============================================================
# HEALTH CHECK
# ============================================================

@app.get("/health")
def health_check():
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}