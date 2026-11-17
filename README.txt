# Student Marketplace prototype

## Included
- Existing username/email registration and username login flow
- Product listings with image, description, category, price and condition
- My Listings page with `available`, `unavailable` and `sold` states
- Seller can take down an available listing or make an unavailable listing available again
- Purchase button creates a prototype bill: 7% app commission and 93% seller share
- Purchase changes the product status to `sold`, so it disappears from Browse Products
- No payment gateway and no real money is collected or transferred

## Folder structure
student_marketplace/
  app.py
  database_setup.sql
  templates/
  static/css/style.css
  static/uploads/

## Setup
1. Keep your MySQL database named `book_exchange`.
2. Run `database_setup.sql` in MySQL Workbench. If you already have a `users` table, keep it; it must have `username` and `email` columns.
3. Install dependencies:
   `pip install flask mysql-connector-python`
4. Set your MySQL password as an environment variable before starting the app.
   Windows Command Prompt:
   `set MYSQL_PASSWORD=your_mysql_password`
   `set FLASK_SECRET_KEY=put-a-long-random-secret-here`
5. From this folder, run:
   `python app.py`
6. Open `http://127.0.0.1:5000`

## Important notes
- This is a classroom prototype, not a live commerce platform.
- The bill is only a calculation/record. It does not charge the buyer or pay the seller.
- The app currently uses your existing simple username-only login. It is not suitable for real users or deployment.
- Uploaded image files are stored in `static/uploads/`.
- Product image uploads are limited to 5 MB and PNG/JPG/JPEG/WEBP.
- Do not deploy with Flask debug mode enabled.
