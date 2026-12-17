"""Chai Stall: a small web ordering application (Flask + PostgreSQL)."""
import os
import socket

from flask import Flask, jsonify
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text

VERSION = os.environ.get("APP_VERSION", "1.0.0")
db = SQLAlchemy()


class MenuItem(db.Model):
    __tablename__ = "menu_items"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    price = db.Column(db.Integer, nullable=False)  # rupees

    def to_dict(self):
        return {"id": self.id, "name": self.name, "price": self.price}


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
        return f"""<!doctype html><html><head><title>Chai Stall</title><style>
body{{font-family:Arial,sans-serif;background:#fff7ed;margin:0}}
header{{background:#9a3412;color:#fff;padding:22px 40px}} h1{{margin:0}}
main{{padding:24px 40px}} table{{border-collapse:collapse;min-width:420px;background:#fff}}
th,td{{border:1px solid #fed7aa;padding:8px 14px;text-align:left}} th{{background:#ffedd5}}
footer{{color:#78716c;padding:0 40px 20px;font-size:13px}}
</style></head><body><header><h1>Chai Stall</h1><p>Fresh chai and snacks, ordered online</p></header>
<main><h2>Menu</h2><table><tr><th>Item</th><th>Price</th></tr>{rows}</table></main>
<footer>version {VERSION} &middot; database: {db.engine.url.get_backend_name()} &middot; container {socket.gethostname()}</footer>
</body></html>"""

    @app.get("/api/menu")
    def menu():
        return jsonify([m.to_dict() for m in MenuItem.query.order_by(MenuItem.id)])

    @app.get("/health")
    def health():
        db.session.execute(text("SELECT 1"))
        return jsonify(status="ok", version=VERSION, database=db.engine.url.get_backend_name())

    return app

