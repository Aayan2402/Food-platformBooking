"""
PlateHub — Integrated Food Delivery, Reservations & Events platform.
A simple Flask + SQLite + HTML/CSS demo app.

Run:
    python app.py
Then open http://127.0.0.1:5000
"""

import os
import sqlite3
from datetime import datetime
from functools import wraps

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, g
)
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(BASE_DIR, "database.db")

app = Flask(__name__)
app.secret_key = "dev-secret-key-change-this-in-production"


# ---------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------

def get_db():
    """Return a connection to the SQLite database, stored on flask.g."""
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Create tables (if missing) and seed demo data (if empty)."""
    db = sqlite3.connect(DATABASE)
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS restaurants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            cuisine TEXT NOT NULL,
            zone TEXT NOT NULL,
            rating REAL NOT NULL DEFAULT 4.5,
            eta_minutes INTEGER NOT NULL DEFAULT 30,
            description TEXT
        );

        CREATE TABLE IF NOT EXISTS menu_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            restaurant_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            price REAL NOT NULL,
            category TEXT NOT NULL,
            FOREIGN KEY (restaurant_id) REFERENCES restaurants (id)
        );

        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            customer_name TEXT NOT NULL,
            restaurant_id INTEGER NOT NULL,
            items_summary TEXT NOT NULL,
            total REAL NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id)
        );

        CREATE TABLE IF NOT EXISTS reservations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            customer_name TEXT NOT NULL,
            restaurant_id INTEGER NOT NULL,
            party_size INTEGER NOT NULL,
            res_date TEXT NOT NULL,
            res_time TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (restaurant_id) REFERENCES restaurants (id),
            FOREIGN KEY (user_id) REFERENCES users (id)
        );

        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            venue TEXT NOT NULL,
            zone TEXT NOT NULL,
            event_date TEXT NOT NULL,
            price REAL NOT NULL,
            description TEXT
        );

        CREATE TABLE IF NOT EXISTS event_bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            customer_name TEXT NOT NULL,
            event_id INTEGER NOT NULL,
            tickets INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (event_id) REFERENCES events (id),
            FOREIGN KEY (user_id) REFERENCES users (id)
        );

        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            reviewer_name TEXT NOT NULL,
            restaurant_id INTEGER NOT NULL,
            rating INTEGER NOT NULL,
            body TEXT NOT NULL,
            points INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (restaurant_id) REFERENCES restaurants (id),
            FOREIGN KEY (user_id) REFERENCES users (id)
        );
        """
    )
    db.commit()

    # Seed only if empty, so re-running the app never duplicates data.
    if db.execute("SELECT COUNT(*) FROM restaurants").fetchone()[0] == 0:
        restaurants = [
            ("Basil & Ember", "Italian", "Downtown", 4.7, 25,
             "Wood-fired pizza and handmade pasta."),
            ("Saffron Route", "Indian", "Riverside", 4.6, 35,
             "Slow-cooked curries and tandoor specialties."),
            ("Nori Lane", "Japanese", "Uptown", 4.8, 30,
             "Fresh sushi and ramen bar."),
            ("Casa Verde", "Mexican", "Downtown", 4.4, 20,
             "Street tacos and house-made salsas."),
            ("The Grain Bowl", "Healthy", "Riverside", 4.5, 15,
             "Grain bowls, salads and cold-pressed juices."),
        ]
        db.executemany(
            "INSERT INTO restaurants (name, cuisine, zone, rating, eta_minutes, description) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            restaurants,
        )

        menu_items = [
            (1, "Margherita Pizza", 299, "Mains"),
            (1, "Truffle Tagliatelle", 449, "Mains"),
            (1, "Tiramisu", 179, "Dessert"),
            (2, "Butter Chicken", 349, "Mains"),
            (2, "Paneer Tikka", 279, "Starters"),
            (2, "Garlic Naan", 69, "Sides"),
            (3, "Salmon Nigiri Set", 549, "Mains"),
            (3, "Tonkotsu Ramen", 399, "Mains"),
            (3, "Miso Soup", 129, "Starters"),
            (4, "Al Pastor Tacos (3)", 249, "Mains"),
            (4, "Guacamole & Chips", 199, "Starters"),
            (5, "Quinoa Power Bowl", 289, "Mains"),
            (5, "Cold-Pressed Green Juice", 159, "Drinks"),
        ]
        db.executemany(
            "INSERT INTO menu_items (restaurant_id, name, price, category) VALUES (?, ?, ?, ?)",
            menu_items,
        )

        events = [
            ("Live Jazz Night", "Blue Room Lounge", "Downtown", "2026-07-18", 499.0,
             "An intimate evening of live jazz with a resident trio."),
            ("Riverside Food Festival", "Riverside Park", "Riverside", "2026-07-25", 0.0,
             "Outdoor food stalls from the city's best kitchens."),
            ("Comedy Open Mic", "The Attic Club", "Uptown", "2026-07-12", 249.0,
             "Local comedians take the stage for a night of laughs."),
        ]
        db.executemany(
            "INSERT INTO events (title, venue, zone, event_date, price, description) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            events,
        )

        db.commit()

    db.commit()
    db.close()


# ---------------------------------------------------------------------
# Gamified review scoring
# ---------------------------------------------------------------------

def score_review(body: str, rating: int) -> int:
    """
    Award points for a review based on how rich/descriptive it is.
    This is the 'gamified review system' the brief calls for: it rewards
    detailed, qualitative text over a bare star rating.
    """
    word_count = len(body.split())
    points = 10  # base points for leaving any review
    points += min(word_count * 2, 80)  # up to 80 bonus points for detail
    if word_count >= 40:
        points += 20  # thoughtful long-form bonus
    if rating in (1, 5):
        points += 5  # decisive opinions are useful signal too
    return points


def badge_for_points(total_points: int) -> str:
    if total_points >= 150:
        return "Gold Critic"
    if total_points >= 50:
        return "Silver Reviewer"
    return "Bronze Reviewer"


# ---------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------

def login_required(view_func):
    """Redirect to the login page (preserving the intended destination)
    if the visitor doesn't have an active session."""
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to do that.", "error")
            return redirect(url_for("login", next=request.path))
        return view_func(*args, **kwargs)
    return wrapped


@app.context_processor
def inject_current_user():
    """Make the logged-in user's name available to every template."""
    return {
        "current_user_id": session.get("user_id"),
        "current_user_name": session.get("user_name"),
    }


# Endpoints reachable without being logged in.
PUBLIC_ENDPOINTS = {"login", "register", "static"}


@app.before_request
def require_login_everywhere():
    """
    Gate the entire site behind login: anyone who isn't logged in is sent
    straight to the login page first, for any page including the homepage.
    """
    if request.endpoint is None:
        return  # e.g. 404s — let Flask handle them normally
    if request.endpoint in PUBLIC_ENDPOINTS:
        return
    if not session.get("user_id"):
        flash("Please log in to continue.", "error")
        return redirect(url_for("login", next=request.path))

    # Guard against a stale session cookie pointing at a user that no
    # longer exists (e.g. database.db was deleted/recreated during
    # development). Without this check, later inserts that reference
    # this user_id would fail with a FOREIGN KEY constraint error.
    db = get_db()
    user_exists = db.execute(
        "SELECT 1 FROM users WHERE id = ?", (session["user_id"],)
    ).fetchone()
    if user_exists is None:
        session.pop("user_id", None)
        session.pop("user_name", None)
        session["cart"] = []
        flash("Your session has expired. Please log in again.", "error")
        return redirect(url_for("login", next=request.path))


# ---------------------------------------------------------------------
# Routes — Auth (register / login / logout)
# ---------------------------------------------------------------------

@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("home"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not all([name, email, password]):
            flash("Please fill in your name, email and password.", "error")
            return redirect(url_for("register"))

        if len(password) < 6:
            flash("Password must be at least 6 characters.", "error")
            return redirect(url_for("register"))

        db = get_db()
        existing = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            flash("An account with that email already exists. Try logging in.", "error")
            return redirect(url_for("login"))

        db.execute(
            "INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (name, email, generate_password_hash(password),
             datetime.now().isoformat(timespec="seconds")),
        )
        db.commit()

        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        session["user_id"] = user["id"]
        session["user_name"] = user["name"]
        flash(f"Welcome to PlateHub, {user['name']}!", "success")
        return redirect(url_for("home"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("home"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Incorrect email or password.", "error")
            return redirect(url_for("login"))

        session["user_id"] = user["id"]
        session["user_name"] = user["name"]
        flash(f"Welcome back, {user['name']}!", "success")
        next_path = request.args.get("next")
        return redirect(next_path or url_for("home"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.pop("user_id", None)
    session.pop("user_name", None)
    flash("You've been logged out.", "success")
    return redirect(url_for("home"))


# ---------------------------------------------------------------------
# Routes — Home
# ---------------------------------------------------------------------

@app.route("/")
def home():
    db = get_db()
    featured = db.execute(
        "SELECT * FROM restaurants ORDER BY rating DESC LIMIT 3"
    ).fetchall()
    upcoming_events = db.execute(
        "SELECT * FROM events ORDER BY event_date ASC LIMIT 3"
    ).fetchall()
    return render_template("index.html", featured=featured, events=upcoming_events)


@app.route("/search")
def search():
    """Unified search bar on the homepage routes here."""
    query = request.args.get("q", "").strip()
    mode = request.args.get("mode", "delivery")
    if mode == "reserve":
        return redirect(url_for("reservations", q=query))
    if mode == "events":
        return redirect(url_for("events_page", q=query))
    return redirect(url_for("restaurants_page", q=query))


# ---------------------------------------------------------------------
# Routes — Restaurants / Delivery
# ---------------------------------------------------------------------

@app.route("/restaurants")
def restaurants_page():
    db = get_db()
    query = request.args.get("q", "").strip()
    zone = request.args.get("zone", "").strip()

    sql = "SELECT * FROM restaurants WHERE 1=1"
    params = []
    if query:
        sql += " AND (name LIKE ? OR cuisine LIKE ?)"
        params += [f"%{query}%", f"%{query}%"]
    if zone:
        sql += " AND zone = ?"
        params.append(zone)
    sql += " ORDER BY rating DESC"

    restaurants = db.execute(sql, params).fetchall()
    zones = [r["zone"] for r in db.execute("SELECT DISTINCT zone FROM restaurants").fetchall()]
    return render_template(
        "restaurants.html", restaurants=restaurants, zones=zones, query=query, zone=zone
    )


@app.route("/restaurants/<int:restaurant_id>")
def restaurant_detail(restaurant_id):
    db = get_db()
    restaurant = db.execute(
        "SELECT * FROM restaurants WHERE id = ?", (restaurant_id,)
    ).fetchone()
    if restaurant is None:
        flash("That restaurant could not be found.", "error")
        return redirect(url_for("restaurants_page"))

    menu = db.execute(
        "SELECT * FROM menu_items WHERE restaurant_id = ? ORDER BY category, name",
        (restaurant_id,),
    ).fetchall()
    reviews = db.execute(
        "SELECT * FROM reviews WHERE restaurant_id = ? ORDER BY created_at DESC",
        (restaurant_id,),
    ).fetchall()
    return render_template(
        "restaurant_detail.html", restaurant=restaurant, menu=menu, reviews=reviews
    )


@app.route("/cart/add/<int:item_id>", methods=["POST"])
def add_to_cart(item_id):
    db = get_db()
    item = db.execute("SELECT * FROM menu_items WHERE id = ?", (item_id,)).fetchone()
    if item is None:
        flash("That menu item is unavailable.", "error")
        return redirect(request.referrer or url_for("restaurants_page"))

    cart = session.get("cart", [])
    cart.append({
        "item_id": item["id"],
        "name": item["name"],
        "price": item["price"],
        "restaurant_id": item["restaurant_id"],
    })
    session["cart"] = cart
    flash(f"Added {item['name']} to your cart.", "success")
    return redirect(url_for("restaurant_detail", restaurant_id=item["restaurant_id"]))


@app.route("/cart")
def cart_page():
    cart = session.get("cart", [])
    total = sum(i["price"] for i in cart)
    return render_template("cart.html", cart=cart, total=total)


@app.route("/cart/remove/<int:index>", methods=["POST"])
def remove_from_cart(index):
    cart = session.get("cart", [])
    if 0 <= index < len(cart):
        cart.pop(index)
    session["cart"] = cart
    return redirect(url_for("cart_page"))


@app.route("/cart/checkout", methods=["POST"])
@login_required
def checkout():
    cart = session.get("cart", [])
    if not cart:
        flash("Your cart is empty.", "error")
        return redirect(url_for("cart_page"))

    restaurant_id = cart[0]["restaurant_id"]
    items_summary = ", ".join(i["name"] for i in cart)
    total = sum(i["price"] for i in cart)

    db = get_db()
    db.execute(
        "INSERT INTO orders (user_id, customer_name, restaurant_id, items_summary, total, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (session["user_id"], session["user_name"], restaurant_id, items_summary, total,
         datetime.now().isoformat(timespec="seconds")),
    )
    db.commit()

    session["cart"] = []
    flash("Order placed! Your food is on its way. See it under My Bookings.", "success")
    return redirect(url_for("my_bookings"))


# ---------------------------------------------------------------------
# Routes — Reservations
# ---------------------------------------------------------------------

@app.route("/reservations", methods=["GET", "POST"])
def reservations():
    db = get_db()

    if request.method == "POST":
        if not session.get("user_id"):
            flash("Please log in to reserve a table.", "error")
            return redirect(url_for("login", next=url_for("reservations")))

        restaurant_id = request.form.get("restaurant_id")
        party_size = request.form.get("party_size")
        res_date = request.form.get("res_date")
        res_time = request.form.get("res_time")

        if not all([restaurant_id, party_size, res_date, res_time]):
            flash("Please fill in every field to reserve a table.", "error")
        else:
            db.execute(
                "INSERT INTO reservations "
                "(user_id, customer_name, restaurant_id, party_size, res_date, res_time, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (session["user_id"], session["user_name"], restaurant_id, party_size, res_date, res_time,
                 datetime.now().isoformat(timespec="seconds")),
            )
            db.commit()
            flash("Table reserved! Find it under My Bookings.", "success")
        return redirect(url_for("reservations"))

    restaurants = db.execute("SELECT * FROM restaurants ORDER BY name").fetchall()
    upcoming = db.execute(
        """
        SELECT reservations.*, restaurants.name AS restaurant_name
        FROM reservations
        JOIN restaurants ON restaurants.id = reservations.restaurant_id
        ORDER BY res_date, res_time
        """
    ).fetchall()
    return render_template("reservations.html", restaurants=restaurants, reservations=upcoming)


# ---------------------------------------------------------------------
# Routes — Events
# ---------------------------------------------------------------------

@app.route("/events", methods=["GET"])
def events_page():
    db = get_db()
    events = db.execute("SELECT * FROM events ORDER BY event_date").fetchall()
    return render_template("events.html", events=events)


@app.route("/events/<int:event_id>/book", methods=["POST"])
@login_required
def book_event(event_id):
    db = get_db()
    tickets = request.form.get("tickets", "1")

    db.execute(
        "INSERT INTO event_bookings (user_id, customer_name, event_id, tickets, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (session["user_id"], session["user_name"], event_id, tickets,
         datetime.now().isoformat(timespec="seconds")),
    )
    db.commit()
    flash("Tickets booked! Find them under My Bookings.", "success")
    return redirect(url_for("events_page"))


# ---------------------------------------------------------------------
# Routes — Gamified Reviews
# ---------------------------------------------------------------------

@app.route("/reviews", methods=["GET", "POST"])
def reviews_page():
    db = get_db()

    if request.method == "POST":
        if not session.get("user_id"):
            flash("Please log in to write a review.", "error")
            return redirect(url_for("login", next=url_for("reviews_page")))

        restaurant_id = request.form.get("restaurant_id")
        rating = request.form.get("rating")
        body = request.form.get("body", "").strip()

        if not all([restaurant_id, rating, body]):
            flash("Please complete every field. Descriptive reviews earn more points!", "error")
            return redirect(url_for("reviews_page"))

        rating = int(rating)
        points = score_review(body, rating)

        db.execute(
            "INSERT INTO reviews (user_id, reviewer_name, restaurant_id, rating, body, points, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (session["user_id"], session["user_name"], restaurant_id, rating, body, points,
             datetime.now().isoformat(timespec="seconds")),
        )
        db.commit()
        flash(f"Thanks {session['user_name']}! You earned {points} points for that review.", "success")
        return redirect(url_for("reviews_page"))

    restaurants = db.execute("SELECT * FROM restaurants ORDER BY name").fetchall()
    recent_reviews = db.execute(
        """
        SELECT reviews.*, restaurants.name AS restaurant_name
        FROM reviews
        JOIN restaurants ON restaurants.id = reviews.restaurant_id
        ORDER BY reviews.created_at DESC
        LIMIT 20
        """
    ).fetchall()

    leaderboard_rows = db.execute(
        """
        SELECT reviewer_name, SUM(points) AS total_points, COUNT(*) AS review_count
        FROM reviews
        GROUP BY reviewer_name
        ORDER BY total_points DESC
        LIMIT 10
        """
    ).fetchall()
    leaderboard = [
        {
            "name": row["reviewer_name"],
            "total_points": row["total_points"],
            "review_count": row["review_count"],
            "badge": badge_for_points(row["total_points"]),
        }
        for row in leaderboard_rows
    ]

    return render_template(
        "reviews.html",
        restaurants=restaurants,
        reviews=recent_reviews,
        leaderboard=leaderboard,
        badge_for_points=badge_for_points,
    )


# ---------------------------------------------------------------------
# Routes — My Bookings (booking details for the logged-in customer)
# ---------------------------------------------------------------------

@app.route("/my-bookings")
@login_required
def my_bookings():
    db = get_db()
    user_id = session["user_id"]

    orders = db.execute(
        """
        SELECT orders.*, restaurants.name AS restaurant_name
        FROM orders
        JOIN restaurants ON restaurants.id = orders.restaurant_id
        WHERE orders.user_id = ?
        ORDER BY orders.created_at DESC
        """,
        (user_id,),
    ).fetchall()

    my_reservations = db.execute(
        """
        SELECT reservations.*, restaurants.name AS restaurant_name
        FROM reservations
        JOIN restaurants ON restaurants.id = reservations.restaurant_id
        WHERE reservations.user_id = ?
        ORDER BY res_date, res_time
        """,
        (user_id,),
    ).fetchall()

    my_event_bookings = db.execute(
        """
        SELECT event_bookings.*, events.title AS event_title, events.event_date,
               events.venue, events.zone
        FROM event_bookings
        JOIN events ON events.id = event_bookings.event_id
        WHERE event_bookings.user_id = ?
        ORDER BY events.event_date
        """,
        (user_id,),
    ).fetchall()

    return render_template(
        "my_bookings.html",
        orders=orders,
        reservations=my_reservations,
        event_bookings=my_event_bookings,
    )


@app.route("/my-bookings/orders/<int:order_id>/delete", methods=["POST"])
@login_required
def delete_order(order_id):
    db = get_db()
    result = db.execute(
        "DELETE FROM orders WHERE id = ? AND user_id = ?",
        (order_id, session["user_id"]),
    )
    db.commit()
    if result.rowcount:
        flash("Order removed from your bookings.", "success")
    else:
        flash("That order could not be found.", "error")
    return redirect(url_for("my_bookings"))


@app.route("/my-bookings/reservations/<int:reservation_id>/delete", methods=["POST"])
@login_required
def delete_reservation(reservation_id):
    db = get_db()
    result = db.execute(
        "DELETE FROM reservations WHERE id = ? AND user_id = ?",
        (reservation_id, session["user_id"]),
    )
    db.commit()
    if result.rowcount:
        flash("Reservation cancelled.", "success")
    else:
        flash("That reservation could not be found.", "error")
    return redirect(url_for("my_bookings"))


@app.route("/my-bookings/events/<int:booking_id>/delete", methods=["POST"])
@login_required
def delete_event_booking(booking_id):
    db = get_db()
    result = db.execute(
        "DELETE FROM event_bookings WHERE id = ? AND user_id = ?",
        (booking_id, session["user_id"]),
    )
    db.commit()
    if result.rowcount:
        flash("Event tickets cancelled.", "success")
    else:
        flash("That booking could not be found.", "error")
    return redirect(url_for("my_bookings"))


# ---------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
