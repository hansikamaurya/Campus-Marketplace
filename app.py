import os
import uuid
import smtplib

from decimal import Decimal, InvalidOperation,  ROUND_HALF_UP
from email.message import EmailMessage

import mysql.connector

from flask import (
    Flask, render_template, request, redirect,
    session, url_for, flash, abort
)

from werkzeug.utils import secure_filename


# --------------------------------------------------
# 1. FLASK CONFIGURATION
# --------------------------------------------------

app = Flask(__name__)

app.secret_key = os.getenv(
    "FLASK_SECRET_KEY",
    "development-secret-key"
)


# --------------------------------------------------
# 2. MYSQL CONFIGURATION
# --------------------------------------------------

DB_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "user": os.getenv("MYSQL_USER", "root"),
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": os.getenv("MYSQL_DATABASE", "book_exchange")
}


def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


# --------------------------------------------------
# 3. IMAGE UPLOAD CONFIGURATION
# --------------------------------------------------

UPLOAD_FOLDER = os.path.join(
    app.root_path, "static", "uploads"
)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in ALLOWED_EXTENSIONS
    )


# --------------------------------------------------
# 4. LOGIN CHECK
# --------------------------------------------------

def login_required():
    if "username" not in session:
        return redirect(url_for("login"))

    return None



# --------------------------------------------------
# 5. EMAIL FUNCTION
# --------------------------------------------------


def send_marketplace_email(receiver, subject, body):

    sender = os.getenv("EMAIL_ADDRESS")
    app_password = os.getenv("EMAIL_APP_PASSWORD")

    if not sender or not app_password or not receiver:
        print("Email settings are missing.")
        return False

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = receiver
    message.set_content(body)

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
            smtp.login(sender, app_password)
            smtp.send_message(message)

        print("Email sent successfully to:", receiver)
        return True

    except Exception as error:
        print("Email sending failed:", repr(error))
        return False


# --------------------------------------------------
# 6. WELCOME PAGE
# --------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


# --------------------------------------------------
# 7. REGISTRATION
# --------------------------------------------------

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form["username"].strip()
        email = request.form["email"].strip()

        conn = get_db_connection()
        cursor = conn.cursor()

        try:

            cursor.execute(
                """
                INSERT INTO users (username, email)
                VALUES (%s, %s)
                """,
                (username, email)
            )

            conn.commit()

            flash("Account created successfully. Please log in.")

            return redirect(url_for("login"))

        except mysql.connector.IntegrityError:

            conn.rollback()
            flash("Username or email already exists.")

        finally:

            cursor.close()
            conn.close()

    return render_template("register.html")


# --------------------------------------------------
# 8. LOGIN
# --------------------------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        username = request.form["username"].strip()

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT username FROM users WHERE username = %s",
            (username,)
        )

        user = cursor.fetchone()

        cursor.close()
        conn.close()

        if user:

            session["username"] = username

            return redirect(url_for("home"))

        flash("Username does not exist. Please register.")

    return render_template("login.html")


# --------------------------------------------------
# 9. USER HOMEPAGE
# --------------------------------------------------

@app.route("/home")
def home():

    check = login_required()

    if check:
        return check

    return render_template(
        "home.html",
        username=session["username"]
    )


# --------------------------------------------------
# 10. ADD PRODUCT
# --------------------------------------------------

@app.route("/add", methods=["GET", "POST"])
def add_product():

    check = login_required()

    if check:
        return check

    if request.method == "POST":

        name = request.form["product_name"].strip()
        description = request.form["description"].strip()
        category = request.form["category"].strip()
        condition = request.form["condition"]

        image = request.files.get("image")

        try:

            price = Decimal(request.form["price"])

            if not price.is_finite() or price <= 0:
                raise InvalidOperation

        except (InvalidOperation, TypeError, ValueError):

            flash("Enter a valid price greater than zero.")
            return redirect(url_for("add_product"))

        if not name or not category:

            flash("Product name and category are required.")
            return redirect(url_for("add_product"))

        if not image or image.filename == "":

            flash("Please upload a product image.")
            return redirect(url_for("add_product"))

        if not allowed_file(image.filename):

            flash("Only PNG, JPG, JPEG and WEBP images are allowed.")
            return redirect(url_for("add_product"))

        safe_name = secure_filename(image.filename)

        extension = safe_name.rsplit(".", 1)[1].lower()

        image_filename = (
            uuid.uuid4().hex + "." + extension
        )

        image_path = os.path.join(
            app.config["UPLOAD_FOLDER"],
            image_filename
        )

        image.save(image_path)

        conn = get_db_connection()
        cursor = conn.cursor()

        try:

            cursor.execute(
                """
                INSERT INTO products
                (
                    product_name,
                    description,
                    category,
                    price,
                    condition_label,
                    image_filename,
                    seller,
                    status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'available')
                """,
                (
                    name,
                    description,
                    category,
                    price,
                    condition,
                    image_filename,
                    session["username"]
                )
            )

            conn.commit()

            flash("Your product listing has been added.")

        except Exception:

            conn.rollback()

            if os.path.exists(image_path):
                os.remove(image_path)

            raise

        finally:

            cursor.close()
            conn.close()

        return redirect(url_for("products"))

    return render_template("add_product.html")


# --------------------------------------------------
# 11. BROWSE PRODUCTS
# --------------------------------------------------

@app.route("/products")
def products():

    check = login_required()

    if check:
        return check

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT p.*, u.email AS seller_email
        FROM products p
        JOIN users u ON p.seller = u.username
        WHERE p.status = 'available'
        ORDER BY p.created_at DESC
        """
    )

    product_list = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "products.html",
        products=product_list
    )


# --------------------------------------------------
# 12. MY LISTINGS
# --------------------------------------------------

@app.route("/my-listings")
def my_listings():

    check = login_required()

    if check:
        return check

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT * FROM products
        WHERE seller = %s
        ORDER BY created_at DESC
        """,
        (session["username"],)
    )

    listings = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "my_listings.html",
        listings=listings
    )


# --------------------------------------------------
# 13. CHANGE LISTING STATUS
# --------------------------------------------------

@app.route("/listing-status/<int:product_id>", methods=["POST"])
def listing_status(product_id):

    check = login_required()

    if check:
        return check

    new_status = request.form.get("status")

    if new_status not in ("available", "unavailable"):
        abort(400)

    conn = get_db_connection()
    cursor = conn.cursor()

    try:

        cursor.execute(
            """
            UPDATE products
            SET status = %s
            WHERE id = %s
            AND seller = %s
            AND status != 'sold'
            """,
            (
                new_status,
                product_id,
                session["username"]
            )
        )

        conn.commit()

        changed = cursor.rowcount

    finally:

        cursor.close()
        conn.close()

    if changed:
        flash("Listing status updated.", "success")
    else:
        flash("That listing could not be changed. Sold listings cannot be reactivated.", "error")

    return redirect(url_for("my_listings"))


# --------------------------------------------------
# 14. PURCHASE PRODUCT
# --------------------------------------------------

@app.route("/purchase/<int:product_id>", methods=["POST"])
def purchase(product_id):

    check = login_required()

    if check:
        return check

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:

        # Start transaction
        conn.start_transaction()

        # Find and lock the product
        cursor.execute(
            """
            SELECT * FROM products
            WHERE id = %s
            FOR UPDATE
            """,
            (product_id,)
        )

        product = cursor.fetchone()

        if not product or product["status"] != "available":

            conn.rollback()

            flash("Sorry, this product is no longer available.")

            return redirect(url_for("products"))

        if product["seller"] == session["username"]:

            conn.rollback()

            flash("You cannot purchase your own listing.")

            return redirect(url_for("products"))

        # Calculate commission
        total = Decimal(str(product["price"]))


        # Original product price
        total = Decimal(str(product["price"]))

        # Calculate 3% fees
        buyer_fee = (total * Decimal("0.03")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        seller_fee = (total * Decimal("0.03")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        # Final amounts
        buyer_total = total + buyer_fee
        seller_amount = total - seller_fee

        # Total platform earnings
        commission = buyer_fee + seller_fee

        # Record transaction
        cursor.execute("""
            INSERT INTO transactions
            (product_id, buyer, seller, total_amount,
            buyer_fee, seller_fee, buyer_total,
            app_commission, seller_amount, payment_status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            product_id,
            session["username"],
            product["seller"],
            total,
            buyer_fee,
            seller_fee,
            buyer_total,
            commission,
            seller_amount,
            "Completed"
        ))
        transaction_id = cursor.lastrowid

        # Mark product as sold
        cursor.execute(
            """
            UPDATE products
            SET status = 'sold'
            WHERE id = %s AND status = 'available'
            """,
            (product_id,)
        )

        if cursor.rowcount != 1:

            conn.rollback()

            flash("This product has just been purchased by someone else.")

            return redirect(url_for("products"))

        # Save transaction before sending emails
        conn.commit()

        # Get seller email
        cursor.execute(
            """
            SELECT email FROM users
            WHERE username = %s
            """,
            (product["seller"],)
        )

        seller_row = cursor.fetchone()

        seller_email = (
            seller_row["email"] if seller_row else ""
        )

        # Get buyer email
        cursor.execute(
            """
            SELECT email FROM users
            WHERE username = %s
            """,
            (session["username"],)
        )

        buyer_row = cursor.fetchone()

        buyer_email = (
            buyer_row["email"] if buyer_row else ""
        )

        # Send seller notification
        seller_email_sent = send_marketplace_email(
            seller_email,
            "Your product has been purchased!",
            f"""
Hello {product['seller']},

Your product has been purchased on the Campus Marketplace.

Product: {product['product_name']}
Price: Rs. {total}

Buyer: {session['username']}
Buyer email: {buyer_email}

Calculated seller share: Rs. {seller_amount}
Platform commission (7%): Rs. {commission}

Please contact the buyer to arrange physical collection
of the product on campus.

Thank you!
Campus Marketplace
"""
        )

        # Send buyer confirmation
        buyer_email_sent = send_marketplace_email(
            buyer_email,
            "Purchase Confirmation - Campus Marketplace",
            f"""
Hello {session['username']},

Your purchase has been recorded successfully.

Product: {product['product_name']}
Price: Rs. {total}

Seller: {product['seller']}
Seller email: {seller_email}

Please contact the seller to arrange physical collection
of your product on campus.

Thank you!
Campus Marketplace
"""
        )

        # Prepare bill
        bill = {
            "transaction_id": transaction_id,
            "product_name": product["product_name"],
            "buyer": session["username"],
            "buyer_email": buyer_email,
            "seller": product["seller"],
            "seller_email": seller_email,
            "total": total,
            "commission": commission,
            "seller_amount": seller_amount,
            "emails_sent": (seller_email_sent and buyer_email_sent),
            "buyer_fee": buyer_fee,
            "seller_fee": seller_fee,
            "buyer_total": buyer_total,
            "commission": commission,
            "seller_amount": seller_amount
        }

        return render_template(
            "bill.html",
            bill=bill
        )

    except Exception:

        if conn.is_connected():
            conn.rollback()

        raise

    finally:

        cursor.close()
        conn.close()


# --------------------------------------------------
# 15. LOGOUT
# --------------------------------------------------

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("index"))


# --------------------------------------------------
# 16. IMAGE SIZE ERROR
# --------------------------------------------------

@app.errorhandler(413)
def file_too_large(error):

    flash("Image is too large. Maximum size is 5 MB.")

    return redirect(url_for("add_product"))


# --------------------------------------------------
# 17. RUN APPLICATION
# --------------------------------------------------

if __name__ == "__main__":

    app.run(debug=True)
