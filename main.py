from typing import List
from fastapi import FastAPI, HTTPException, Depends
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func
import bcrypt

from models import Base, User, Product, Order, OrderItems, Roles, Statuses
from database import engine, session_local
from schemas import UserCreate, ProductCreate, ProductResponse, UserResponse, OrderResponse, OrderCreate, \
    AdminStatsResponse, ProductStat

app = FastAPI()
Base.metadata.create_all(bind=engine)

def get_db():
    """
    Генератор для создания и автоматического закрытия сессии базы данных.
    Используется как зависимость в эндпоинтах.
    """
    db = session_local()
    try:
        yield db
    finally:
        db.close()


@app.post("/users/register", response_model=UserResponse)
def register(user: UserCreate, db: Session = Depends(get_db)) -> UserResponse:
    """
    Регистрация нового пользователя.
    Хеширует пароль bcrypt-ом и проверяет на уникальность никнейм и почту.
    """
    hashed_password = bcrypt.hashpw(user.password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

    existing_username = db.query(User).filter(User.username == user.username).first()
    if existing_username:
        raise HTTPException(status_code=400, detail="Этот никнейм уже занят")

    existing_email = db.query(User).filter(User.email == user.email).first()
    if existing_email:
        raise HTTPException(status_code=400, detail="Пользователь с такой почтой уже зарегистрирован")

    if user.role not in ["seller", "buyer"]:
        raise HTTPException(status_code=400, detail="Выберите верную роль")

    db_user = User(username=user.username, email=user.email, hashed_password=hashed_password, role=user.role)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)

    return db_user

@app.post("/products", response_model=ProductResponse)
def add_product(product: ProductCreate, owner_id: int, db: Session = Depends(get_db)) -> ProductResponse:
    """
    Добавление нового товара в магазин.
    Доступно только пользователям с ролью 'seller'.
    """
    user = db.query(User).filter(User.id == owner_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    if user.role != Roles.seller:
        raise HTTPException(status_code=403, detail="Только продавцы могут добавить товар")
    if product.quantity < 1:
        raise HTTPException(status_code=400, detail="Вы должны добавить хотя бы 1 товар")

    db_product = Product(title=product.title, description=product.description, quantity=product.quantity, price=product.price, owner_id=owner_id)
    db.add(db_product)
    db.commit()
    db.refresh(db_product)

    return db_product


@app.get("/orders/{order_id}", response_model=OrderResponse)
def get_order(order_id: int, db: Session = Depends(get_db)):
    """
    Получение информации о заказе по его ID.
    Использует жадную загрузку (joinedload) для предотвращения проблемы N+1
    при получении позиций items и связанных с ними product.
    """
    order = db.query(Order).options(
        joinedload(Order.items).joinedload(OrderItems.product)
    ).filter(Order.id == order_id).first()

    if not order:
        raise HTTPException(status_code=404, detail="Заказ не найден")

    return order

@app.post("/orders", response_model=OrderResponse, status_code=201)
def create_order(order: OrderCreate, user_id: int, db: Session = Depends(get_db)) -> OrderResponse:
    """
    Оформление заказа.
    Списывает количество со склада и фиксирует цену продажи в таблице OrderItems.
    """
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    if user.role != Roles.buyer:
        raise HTTPException(status_code=403, detail="Продавцы не могут покупать товары")

    product = db.query(Product).filter(Product.id == order.product_id).first()

    if not product:
        raise HTTPException(status_code=404, detail="Товар не найден")
    if product.quantity < order.quantity or product.quantity <= 0:
        raise HTTPException(status_code=400, detail="Недостаточно товара на складе")

    product.quantity -= order.quantity
    db_order = Order(user_id=user_id, status=Statuses.processing)
    db.add(db_order)
    db.flush()

    db_order_item = OrderItems(
        order_id=db_order.id,
        product_id=order.product_id,
        quantity=order.quantity,
        price_at_purchase=product.price
    )
    db.add(db_order_item)

    db.commit()
    db.refresh(db_order)

    return db_order

@app.get("/admin/stats", response_model=AdminStatsResponse)
def get_admin_stats(db: Session = Depends(get_db)) -> AdminStatsResponse:
    """
    Получение аналитики для администратора платформы.
    Рассчитывает общую выручку, количество заказов и выводит топ-3 продаваемых товаров.
    """

    revenue = db.query(func.sum(OrderItems.quantity * OrderItems.price_at_purchase)).scalar() or 0
    total_orders = db.query(func.count(Order.id)).scalar() or 0

    raw_top_products = (
        db.query(
            OrderItems.product_id,
            func.sum(OrderItems.quantity).label("total_sold"),
            func.sum(OrderItems.quantity * OrderItems.price_at_purchase).label("revenue")
        )
        .group_by(OrderItems.product_id)
        .order_by(func.sum(OrderItems.quantity).desc())
        .limit(3)
        .all()
    )

    products_list = []

    for row in raw_top_products:
        product = db.query(Product).filter(Product.id == row.product_id).first()

        stat_item = ProductStat(
            title=product.title if product else "Удалённый товар",
            total_sold=row.total_sold,
            revenue=row.revenue,
        )
        products_list.append(stat_item)

    return AdminStatsResponse(
        total_revenue=revenue,
        total_orders=total_orders,
        top_products=products_list,
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
