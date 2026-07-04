# PlateHub — Integrated Food Delivery, Reservations & Events

A simple demo of an integrated food-tech platform built with **Python (Flask)**,
**HTML**, **CSS**, and **SQLite**. It unifies three services that are usually
separate apps:

- 👤 **Client accounts** — sign up / log in (hashed passwords, session-based auth)
- 🍽️ **Food delivery** — browse restaurants, view menus, add items to a cart, checkout
- 📅 **Table reservations** — book a table at any partner restaurant
- 🎟️ **Event discovery** — browse and book tickets for local events
- ⭐ **Gamified reviews** — text reviews earn points based on descriptiveness,
  with a reviewer leaderboard and badges (Bronze / Silver / Gold)
- 📋 **My Bookings** — a single page showing every order, reservation, and
  event ticket tied to the logged-in account

## Project structure

```
food-platform/
├── app.py                 # Flask application (routes, DB logic, scoring)
├── requirements.txt
├── database.db             # created automatically on first run
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── restaurants.html
│   ├── restaurant_detail.html
│   ├── cart.html
│   ├── reservations.html
│   ├── events.html
│   └── reviews.html
└── static/
    ├── css/style.css
    └── js/script.js
```

## Run locally

```bash
pip install -r requirements.txt
python app.py
```

Then open **http://127.0.0.1:5000** in your browser.

The first run creates `database.db` automatically and seeds it with sample
restaurants, menu items, and events.

## Accounts

Ordering, reserving a table, booking event tickets, and writing reviews all
require a logged-in account. Click **Sign up** in the nav to create one
(name, email, password — passwords are hashed with Werkzeug, never stored in
plain text). Once logged in, click **My Bookings** to see every order,
reservation, and event ticket tied to your account in one place.

Because this adds a `users` table and new `user_id` foreign keys to the
existing tables, delete any old `database.db` file before running this
version so the schema is created fresh.

## Notes on the "geospatial search" and "gamified reviews"

- The restaurant search is a simplified **zone/cuisine filter** rather than a
  real lat/long radius search — swap in a real geocoding service (e.g. the
  Google Maps or Mapbox API) if you want true geospatial queries.
- The **gamification** logic lives in `score_review()` in `app.py`: it awards
  points for word count and rating, and assigns a badge tier. Tune the
  thresholds there to change how points are earned.
