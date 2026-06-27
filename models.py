from sqlalchemy import ForeignKey
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import relationship, Mapped, mapped_column
import enum

from database import Base


class Roles(enum.Enum):
    seller = "seller"
    buyer = "buyer"

class User(Base):
    """
    Модель пользователя платформы.
    Хранит учетные данные и определяет права доступа через роли.
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    username: Mapped[str] = mapped_column(unique=True, index=True)
    email: Mapped[str] = mapped_column(unique=True, index=True)
    hashed_password: Mapped[str]
    role: Mapped[Roles] = mapped_column(SQLEnum(Roles), default=Roles.buyer)

    # Связи: у пользователя может быть много товаров или много заказов
    products = relationship("Product", back_populates="owner")
    orders = relationship("Order", back_populates="user")

class Product(Base):
    """
    Модель товара на витрине маркетплейса.
    Содержит информацию о цене, текущем остатке на складе и продавце.
    """

    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    title: Mapped[str]
    description: Mapped[str]
    price: Mapped[int] # Цена хранится в минимальных единицах (например, в копейках)
    quantity: Mapped[int]
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))

    owner = relationship("User", back_populates="products")
    orders: Mapped[list["OrderItems"]] = relationship(back_populates="product")

class Statuses(enum.Enum):
    processing = "processing"
    delivery = "delivery"
    waiting = "waiting"
    delivered = "delivered"

class Order(Base):
    """
    Модель заказа.
    Агрегирует общую информацию о покупке: кто совершил заказ и на каком этапе доставка.
    """

    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    status: Mapped[Statuses] = mapped_column(default="processing")

    # Связи: один заказ содержит много конкретных позиций товаров
    items: Mapped[list["OrderItems"]] = relationship(back_populates="order")
    user: Mapped["User"] = relationship(back_populates="orders")

class OrderItems(Base):
    """
    Промежуточная модель для реализации связи m2m.
    Фиксирует историческую цену товара на момент оформления транзакции,
    защищая историю заказов от последующих изменений цен продавцом.
    """

    __tablename__ = "order_items"

    order_id: Mapped[int] = mapped_column(ForeignKey('orders.id'), primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey('products.id'), primary_key=True)
    quantity: Mapped[int]
    price_at_purchase: Mapped[int]

    order: Mapped["Order"] = relationship(back_populates="items")
    product: Mapped["Product"] = relationship()