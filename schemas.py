from pydantic import BaseModel, EmailStr, Field
from typing import List

class UserBase(BaseModel):
    username: str
    email: EmailStr
    role: str

class UserCreate(UserBase):
    password: str = Field(..., min_length=8, description="Пароль должен состоять из, как минимум, 8 символов")

class UserResponse(UserBase):
    id: int

    model_config = {"from_attributes": True}

class ProductBase(BaseModel):
    title: str = Field(..., min_length=2, max_length=100, description="Название товара")
    description: str = Field(..., max_length=1000, description="Описание")
    price: int = Field(..., gt=0, description="Цена не может быть 0 и меньше")
    quantity: int

class ProductCreate(ProductBase):
    pass

class ProductResponse(ProductBase):
    """
    Схема ответа для товара.
    Базовый quantity возвращается как int без ограничений (может быть равен 0).
    """

    id: int
    owner_id: int

    model_config = {"from_attributes": True}

class OrderCreate(BaseModel):
    product_id: int
    quantity: int

class OrderItemResponse(BaseModel):
    """Схема для конкретной строки в составе заказа"""

    product_id: int
    quantity: int
    price_at_purchase: int
    product: ProductResponse

    model_config = {"from_attributes": True}

class OrderResponse(BaseModel):
    """Финальная схема заказа, агрегирующая в себе всю информацию и список товаров"""

    id: int
    status: str
    user_id: int

    items: List[OrderItemResponse]

    model_config = {"from_attributes": True}

class ProductStat(BaseModel):
    """Статистика по конкретному популярному товару"""

    title: str
    total_sold: int
    revenue: int

class AdminStatsResponse(BaseModel):
    """Общие финансовые показатели маркетплейса для администратора"""

    total_revenue: int
    total_orders: int
    top_products: List[ProductStat]