"""Chai Stall: a small web ordering application (Flask + PostgreSQL)."""
import os
import socket

from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text

VERSION = os.environ.get("APP_VERSION", "1.1.0")
db = SQLAlchemy()


class MenuItem(db.Model):
    __tablename__ = "menu_items"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    price = db.Column(db.Integer, nullable=False)  # rupees

    def to_dict(self):
        return {"id": self.id, "name": self.name, "price": self.price}


class Order(db.Model):
    __tablename__ = "orders"
    id = db.Column(db.Integer, primary_key=True)
    customer = db.Column(db.String(80), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="received")
    created_at = db.Column(db.DateTime, server_default=db.func.now())
    items = db.relationship("OrderItem", backref="order", cascade="all, delete-orphan")

    @property
    def total(self):
        return sum(i.quantity * i.menu_item.price for i in self.items)

    def to_dict(self):
        return {"id": self.id, "customer": self.customer, "status": self.status, "total": self.total,
                "items": [{"name": i.menu_item.name, "quantity": i.quantity} for i in self.items]}


class OrderItem(db.Model):
    __tablename__ = "order_items"
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id"), nullable=False)
    menu_item_id = db.Column(db.Integer, db.ForeignKey("menu_items.id"), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    menu_item = db.relationship("MenuItem")


ORDER_STATUSES = ["received", "preparing", "ready", "delivered"]

DEFAULT_MENU = [("Masala Chai", 20), ("Ginger Chai", 25), ("Elaichi Chai", 25),
                ("Samosa", 15), ("Bun Maska", 30)]


def create_app(database_url=None):
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url or os.environ.get(
        "DATABASE_URL", "sqlite:///chai.db")
    db.init_app(app)

    with app.app_context():
        db.create_all()
        if MenuItem.query.count() == 0:
            db.session.add_all(MenuItem(name=n, price=p) for n, p in DEFAULT_MENU)
            db.session.commit()

    @app.get("/")
    def index():
        rows = "".join(f"<tr><td>{m.name}</td><td>Rs {m.price}</td></tr>"
                       for m in MenuItem.query.order_by(MenuItem.id))
        orders = "".join(
            f"<tr><td>#{o.id}</td><td>{o.customer}</td><td>{', '.join(f'{i.quantity} x {i.menu_item.name}' for i in o.items)}</td>"
            f"<td>Rs {o.total}</td><td>{o.status}</td></tr>"
            for o in Order.query.order_by(Order.id.desc()).limit(10)) or "<tr><td colspan=5>No orders yet</td></tr>"
        return f"""<!doctype html><html><head><title>Chai Stall</title><style>
body{{font-family:Arial,sans-serif;background:#fff7ed;margin:0}}
header{{background:#9a3412;color:#fff;padding:22px 40px}} h1{{margin:0}}
main{{padding:24px 40px}} table{{border-collapse:collapse;min-width:420px;background:#fff}}
th,td{{border:1px solid #fed7aa;padding:8px 14px;text-align:left}} th{{background:#ffedd5}}
footer{{color:#78716c;padding:0 40px 20px;font-size:13px}}
</style></head><body><header><h1>Chai Stall</h1><p>Fresh chai and snacks, ordered online</p></header>
<main><h2>Menu</h2><table><tr><th>Item</th><th>Price</th></tr>{rows}</table>
<h2>Recent orders</h2><table><tr><th>Order</th><th>Customer</th><th>Items</th><th>Total</th><th>Status</th></tr>{orders}</table></main>
<footer>version {VERSION} &middot; database: {db.engine.url.get_backend_name()} &middot; container {socket.gethostname()}</footer>
</body></html>"""

    @app.get("/api/menu")
    def menu():
        return jsonify([m.to_dict() for m in MenuItem.query.order_by(MenuItem.id)])

    @app.post("/api/orders")
    def place_order():
        data = request.get_json(silent=True) or {}
        lines = data.get("items") or []
        if not data.get("customer") or not lines:
            return jsonify(error="customer and items are required"), 400
        order = Order(customer=data["customer"])
        for line in lines:
            item = db.session.get(MenuItem, line.get("menu_id"))
            if item is None or int(line.get("quantity", 0)) < 1:
                return jsonify(error=f"invalid item {line}"), 400
            order.items.append(OrderItem(menu_item=item, quantity=int(line["quantity"])))
        db.session.add(order)
        db.session.commit()
        return jsonify(order.to_dict()), 201

    @app.get("/api/orders")
    def list_orders():
        return jsonify([o.to_dict() for o in Order.query.order_by(Order.id)])

    @app.patch("/api/orders/<int:order_id>")
    def update_status(order_id):
        order = db.session.get(Order, order_id)
        if order is None:
            return jsonify(error="order not found"), 404
        status = (request.get_json(silent=True) or {}).get("status")
        if status not in ORDER_STATUSES:
            return jsonify(error=f"status must be one of {ORDER_STATUSES}"), 400
        order.status = status
        db.session.commit()
        return jsonify(order.to_dict())

    @app.get("/health")
    def health():
        db.session.execute(text("SELECT 1"))
        return jsonify(status="ok", version=VERSION, database=db.engine.url.get_backend_name())

    return app

