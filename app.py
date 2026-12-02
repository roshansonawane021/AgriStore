import os, sqlite3
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key-before-deployment")
DB = os.path.join(app.root_path, "agristore.db")

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
          email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
          role TEXT NOT NULL CHECK(role IN ('admin','user'))
        );
        CREATE TABLE IF NOT EXISTS products(
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
          category TEXT NOT NULL, description TEXT, price REAL NOT NULL,
          stock INTEGER NOT NULL DEFAULT 0, image TEXT
        );
        CREATE TABLE IF NOT EXISTS orders(
          id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
          total REAL NOT NULL, payment_method TEXT NOT NULL,
          payment_status TEXT NOT NULL DEFAULT 'Demo - not verified',
          created_at TEXT NOT NULL,
          FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS order_items(
          id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL,
          product_id INTEGER NOT NULL, product_name TEXT NOT NULL,
          quantity INTEGER NOT NULL, unit_price REAL NOT NULL,
          FOREIGN KEY(order_id) REFERENCES orders(id),
          FOREIGN KEY(product_id) REFERENCES products(id)
        );
        """)
        admin = con.execute("SELECT id FROM users WHERE email=?", ("admin@agristore.com",)).fetchone()
        if not admin:
            con.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
                        ("Store Admin","admin@agristore.com",generate_password_hash("Admin@123"),"admin"))
        count = con.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        if count == 0:
            demo = [
              ("NPK 19:19:19","Water Soluble","Balanced water-soluble fertilizer for crop nutrition.",850,40,"https://images.unsplash.com/photo-1589923188900-85dae523342b?w=900"),
              ("Urea Fertilizer","Chemical Fertilizers","Nitrogen fertilizer. Follow label and local agricultural guidance.",620,75,"https://images.unsplash.com/photo-1574323347407-f5e1ad6d020b?w=900"),
              ("Vermicompost","Organic Fertilizers","Organic soil conditioner for gardens and farms.",350,55,"https://images.unsplash.com/photo-1500382017468-9049fed747ef?w=900"),
              ("Potash (MOP)","Chemical Fertilizers","Potassium fertilizer for agricultural use.",700,30,"https://images.unsplash.com/photo-1464226184884-fa280b87c399?w=900"),
              ("Drip Fertigation Mix","Water Soluble","Soluble nutrient blend for fertigation systems.",950,22,"https://images.unsplash.com/photo-1499529112087-3cb3b73?w=900")
            ]
            con.executemany("INSERT INTO products(name,category,description,price,stock,image) VALUES(?,?,?,?,?,?)", demo)

@app.context_processor
def inject_user():
    return {"current_user": session.get("user")}

def login_required(role=None):
    def deco(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            if not session.get("user"):
                flash("Please log in to continue.", "warning")
                return redirect(url_for("login"))
            if role and session["user"]["role"] != role:
                abort(403)
            return fn(*args, **kwargs)
        return wrapped
    return deco

@app.route("/")
def home():
    with db() as con:
        products = con.execute("SELECT * FROM products ORDER BY id DESC LIMIT 6").fetchall()
    return render_template("home.html", products=products)

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        name, email = request.form["name"].strip(), request.form["email"].strip().lower()
        password = request.form["password"]
        if len(password) < 8:
            flash("Use a password with at least 8 characters.", "danger")
        else:
            try:
                with db() as con:
                    con.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
                                (name,email,generate_password_hash(password),"user"))
                flash("Account created. Please log in.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("An account with this email already exists.", "danger")
    return render_template("register.html")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        role = request.form.get("role")
        with db() as con:
            user = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password) and user["role"] == role:
            session.clear()
            session["user"] = {"id":user["id"],"name":user["name"],"email":user["email"],"role":user["role"]}
            flash("Login successful! Welcome, " + user["name"] + ".", "success")
            return redirect(url_for("admin_dashboard" if role == "admin" else "shop"))
        flash("Invalid email, password, or account type.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("home"))

@app.route("/shop")
@login_required("user")
def shop():
    category = request.args.get("category","")
    with db() as con:
        if category:
            products = con.execute("SELECT * FROM products WHERE category=? ORDER BY name",(category,)).fetchall()
        else:
            products = con.execute("SELECT * FROM products ORDER BY name").fetchall()
        categories = con.execute("SELECT DISTINCT category FROM products ORDER BY category").fetchall()
    return render_template("shop.html", products=products, categories=categories, selected=category)

@app.route("/admin")
@login_required("admin")
def admin_dashboard():
    with db() as con:
        month = datetime.now().strftime("%Y-%m")
        stats = con.execute("""SELECT COUNT(*) orders, COALESCE(SUM(total),0) revenue
                               FROM orders WHERE substr(created_at,1,7)=?""",(month,)).fetchone()
        sold = con.execute("""SELECT COALESCE(SUM(oi.quantity),0) qty FROM order_items oi
                              JOIN orders o ON o.id=oi.order_id WHERE substr(o.created_at,1,7)=?""",(month,)).fetchone()["qty"]
        orders = con.execute("""SELECT o.id,o.total,o.payment_method,o.payment_status,o.created_at,
                                u.name customer,u.email,
                                GROUP_CONCAT(oi.product_name || ' × ' || oi.quantity, ', ') products
                                FROM orders o JOIN users u ON u.id=o.user_id
                                LEFT JOIN order_items oi ON oi.order_id=o.id
                                WHERE substr(o.created_at,1,7)=?
                                GROUP BY o.id ORDER BY o.created_at DESC""",(month,)).fetchall()
        products = con.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
    return render_template("admin.html", stats=stats, sold=sold, orders=orders, products=products)

@app.route("/admin/product", methods=["POST"])
@login_required("admin")
def add_product():
    name=request.form["name"].strip()
    category=request.form["category"].strip()
    description=request.form.get("description","").strip()
    image=request.form.get("image","").strip()
    try:
        price=float(request.form["price"]); stock=int(request.form["stock"])
        if price < 0 or stock < 0: raise ValueError()
        with db() as con:
            con.execute("INSERT INTO products(name,category,description,price,stock,image) VALUES(?,?,?,?,?,?)",
                        (name,category,description,price,stock,image))
        flash("Product added successfully.","success")
    except (ValueError,KeyError):
        flash("Enter a valid price and stock quantity.","danger")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/product/<int:pid>/delete", methods=["POST"])
@login_required("admin")
def delete_product(pid):
    with db() as con:
        used=con.execute("SELECT 1 FROM order_items WHERE product_id=?",(pid,)).fetchone()
        if used:
            flash("This product is in an order history and cannot be deleted. Set its stock to 0 instead.","warning")
        else:
            con.execute("DELETE FROM products WHERE id=?",(pid,))
            flash("Product deleted.","success")
    return redirect(url_for("admin_dashboard"))

@app.route("/checkout", methods=["GET","POST"])
@login_required("user")
def checkout():
    if request.method == "POST":
        method=request.form.get("payment_method")
        if method not in ("UPI","Net Banking","Debit/Credit Card"):
            flash("Select a payment method.","danger"); return redirect(url_for("checkout"))
        try:
            items=[]
            for key,value in request.form.items():
                if key.startswith("qty_") and int(value)>0:
                    items.append((int(key[4:]),int(value)))
            if not items: raise ValueError()
            with db() as con:
                total=0; details=[]
                for pid,qty in items:
                    p=con.execute("SELECT * FROM products WHERE id=?",(pid,)).fetchone()
                    if not p or qty>p["stock"]: raise ValueError("Insufficient stock for one or more products.")
                    total += p["price"]*qty; details.append((p,qty))
                cur=con.execute("INSERT INTO orders(user_id,total,payment_method,created_at) VALUES(?,?,?,?)",
                                 (session["user"]["id"],total,method,datetime.now().isoformat(timespec="seconds")))
                oid=cur.lastrowid
                for p,qty in details:
                    con.execute("INSERT INTO order_items(order_id,product_id,product_name,quantity,unit_price) VALUES(?,?,?,?,?)",
                                (oid,p["id"],p["name"],qty,p["price"]))
                    con.execute("UPDATE products SET stock=stock-? WHERE id=?",(qty,p["id"]))
            return render_template("order_success.html", order_id=oid, total=total, method=method)
        except (ValueError, TypeError) as e:
            flash(str(e) or "Please enter valid quantities.","danger")
            return redirect(url_for("shop"))
    with db() as con:
        products=con.execute("SELECT * FROM products WHERE stock>0 ORDER BY name").fetchall()
    return render_template("checkout.html", products=products)

@app.route("/my-orders")
@login_required("user")
def my_orders():
    with db() as con:
        orders=con.execute("""SELECT o.*,GROUP_CONCAT(oi.product_name || ' × ' || oi.quantity, ', ') products
                              FROM orders o LEFT JOIN order_items oi ON oi.order_id=o.id
                              WHERE o.user_id=? GROUP BY o.id ORDER BY o.created_at DESC""",
                           (session["user"]["id"],)).fetchall()
    return render_template("orders.html",orders=orders)

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
