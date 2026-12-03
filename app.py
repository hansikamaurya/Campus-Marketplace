import os
import uuid
import smtplib
from decimal import Decimal, InvalidOperation,  ROUND_HALF_UP
from email.message import EmailMessage
from dotenv import load_dotenv
import os
import mysql.connector
import razorpay
from flask import (
    Flask, render_template, request, redirect,
    session, url_for, flash, abort)
from werkzeug.utils import secure_filename

load_dotenv()

print("Password loaded:", bool(os.getenv("MYSQL_PASSWORD")))

 # 1. FLASK CONFIGURATION
 
app = Flask(__name__)

app.secret_key = os.getenv(
    "FLASK_SECRET_KEY",
    "development-secret-key"
)

 # 2. MYSQL CONFIGURATION
 
DB_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "user": os.getenv("MYSQL_USER", "root"),
    "password": os.getenv("MYSQL_PASSWORD"),
    "database": os.getenv("MYSQL_DATABASE", "book_exchange")
}

def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)

 # RAZORPAY TEST MODE CONFIGURATION
 
RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID", "").strip()
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "").strip()

# This project is configured for TEST keys only.
if RAZORPAY_KEY_ID and not RAZORPAY_KEY_ID.startswith("rzp_test_"):
    raise RuntimeError("CampusLoop is configured for Razorpay TEST MODE only. Use an rzp_test_ key.")

razorpay_client = (
    razorpay.Client(auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET))
    if RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET
    else None
)

 # 3. IMAGE UPLOAD CONFIGURATION
 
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

 # 4. LOGIN CHECK
 
def login_required():
    if "username" not in session:
        return redirect(url_for("login"))
    return None

 # 5. EMAIL FUNCTION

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

 # 6. WELCOME PAGE
 
@app.route("/")
def index():
    return redirect(url_for("products"))

 # 7. REGISTRATION
 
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

 # 8. LOGIN
 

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
            # Clear any old session before creating a new login session
            session.clear()
            session["username"] = user[0]

            return redirect(url_for("home"))

        flash("Username does not exist. Please register.")

    return render_template("login.html")


 # 9. RESUME PURCHASE AFTER LOGIN
 
@app.route("/resume-purchase")
def resume_purchase():
    if "username" not in session:
        return redirect(url_for("login"))
    product_id = session.get("pending_product_id")
    if product_id is None:
        return redirect(url_for("products"))
    # The original Buy Now action uses POST, so submit it after login.
    return render_template(
        "resume_purchase.html",
        product_id=product_id
    )

 # 10. USER HOMEPAGE
 
@app.route("/home")
def home():
    check = login_required()
    if check:
        return check

    return render_template(
        "home.html",
        username=session["username"]
    )

 # 10. ADD PRODUCT
 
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

 # 11. BROWSE PRODUCTS
 
@app.route("/products")
def products():
    # Product browsing is public; authentication is only required for actions
    # such as purchasing or managing listings.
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

 # 12. MY LISTINGS
 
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

 # 13. CHANGE LISTING STATUS
 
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

 # 14. PURCHASE PRODUCT - CREATE RAZORPAY TEST ORDER
 
@app.route("/purchase/<int:product_id>", methods=["POST"])
def purchase(product_id):
    check = login_required()
    if check:
        session["pending_product_id"] = product_id
        return check
    if razorpay_client is None:
        flash("Razorpay is not configured. Add your Razorpay TEST keys to the .env file.")
        return redirect(url_for("products"))
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT p.*, u.email AS seller_email
            FROM products p
            JOIN users u ON p.seller = u.username
            WHERE p.id = %s
            """,
            (product_id,)
        )
        product = cursor.fetchone()
        if not product or product["status"] != "available":
            flash("Sorry, this product is no longer available.")
            return redirect(url_for("products"))
        if product["seller"] == session["username"]:
            flash("You cannot purchase your own listing.")
            return redirect(url_for("products"))

        product_price = Decimal(str(product["price"]))
        buyer_fee = (product_price * Decimal("0.03")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        seller_fee = (product_price * Decimal("0.03")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        buyer_total = product_price + buyer_fee
        # Razorpay accepts the amount in paise, not rupees.
        amount_paise = int(
            (buyer_total * Decimal("100")).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
        )
        order = razorpay_client.order.create(data={
            "amount": amount_paise,
            "currency": "INR",
            "receipt": f"campusloop_{product_id}_{uuid.uuid4().hex[:10]}",
            "notes": {
                "product_id": str(product_id),
                "buyer": session["username"],
                "seller": product["seller"]
            }
        })
        # Keep the order details in Flask's signed session. The server
        # recalculates all prices from MySQL during payment verification.
        session["campusloop_pending_order"] = {
            "order_id": order["id"],
            "product_id": product_id,
            "buyer": session["username"]
        }
        return render_template(
            "razorpay_checkout.html",
            key_id=RAZORPAY_KEY_ID,
            order_id=order["id"],
            amount=amount_paise,
            amount_rupees=buyer_total,
            product=product
        )
    except Exception as error:
        app.logger.exception("Could not create Razorpay order: %s", error)
        flash("Could not start the payment. Please try again.")
        return redirect(url_for("products"))
    finally:
        cursor.close()
        conn.close()

 # 15. VERIFY PAYMENT AND COMPLETE PURCHASE
 
@app.route("/payment/verify", methods=["POST"])
def verify_payment():
    check = login_required()
    if check:
        return check
    if razorpay_client is None:
        flash("Razorpay is not configured.")
        return redirect(url_for("products"))
    pending = session.get("campusloop_pending_order")
    payment_id = request.form.get("razorpay_payment_id", "").strip()
    order_id = request.form.get("razorpay_order_id", "").strip()
    signature = request.form.get("razorpay_signature", "").strip()
    if (
        not pending or not payment_id or not order_id or not signature
        or order_id != pending.get("order_id")
        or pending.get("buyer") != session.get("username")
    ):
        flash("Payment details could not be verified. Please try again.")
        return redirect(url_for("products"))
    try:
        # Verify the signature using Razorpay's server-side SDK.
        razorpay_client.utility.verify_payment_signature({
            "razorpay_order_id": order_id,
            "razorpay_payment_id": payment_id,
            "razorpay_signature": signature
        })
        # Confirm payment status with Razorpay before marking the item sold.
        payment = razorpay_client.payment.fetch(payment_id)
        if payment.get("order_id") != order_id:
            raise ValueError("Payment does not belong to the pending order.")
        if payment.get("status") == "authorized":
            payment = razorpay_client.payment.capture(
                payment_id,
                payment.get("amount"),
                {"currency": "INR"}
            )
        if payment.get("status") != "captured":
            raise ValueError("Payment has not been captured.")
    except Exception as error:
        app.logger.warning("Razorpay verification failed: %s", error)
        flash("Payment could not be confirmed. No purchase was recorded.")
        return redirect(url_for("products"))
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        conn.start_transaction()
        # Prevent duplicate callbacks from creating duplicate transactions.
        cursor.execute(
            "SELECT id FROM transactions WHERE razorpay_payment_id = %s",
            (payment_id,)
        )
        existing = cursor.fetchone()
        if existing:
            conn.commit()
            session.pop("campusloop_pending_order", None)
            flash("This payment has already been processed.")
            return redirect(url_for("products"))
        cursor.execute(
            """
            SELECT p.*, u.email AS seller_email
            FROM products p
            JOIN users u ON p.seller = u.username
            WHERE p.id = %s
            FOR UPDATE
            """,
            (pending["product_id"],)
        )
        product = cursor.fetchone()
        if (
            not product
            or product["status"] != "available"
            or product["seller"] == session["username"]
        ):
            conn.rollback()
            flash("Payment was received, but this listing is no longer available. Please contact the project administrator for a refund.")
            return redirect(url_for("products"))
        total = Decimal(str(product["price"]))
        buyer_fee = (total * Decimal("0.03")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        seller_fee = (total * Decimal("0.03")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        buyer_total = total + buyer_fee
        seller_amount = total - seller_fee
        commission = buyer_fee + seller_fee
        # Ensure the paid amount matches the amount recalculated from the DB.
        expected_paise = int(
            (buyer_total * Decimal("100")).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
        )
        if int(payment.get("amount", -1)) != expected_paise:
            conn.rollback()
            raise ValueError("Paid amount does not match the product total.")
        cursor.execute(
            """
            INSERT INTO transactions
            (product_id, buyer, seller, total_amount,
             buyer_fee, seller_fee, buyer_total,
             app_commission, seller_amount, payment_status,
             razorpay_order_id, razorpay_payment_id, razorpay_signature)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                product["id"],
                session["username"],
                product["seller"],
                total,
                buyer_fee,
                seller_fee,
                buyer_total,
                commission,
                seller_amount,
                "Completed",
                order_id,
                payment_id,
                signature
            )
        )
        transaction_id = cursor.lastrowid
        cursor.execute(
            """
            UPDATE products
            SET status = 'sold'
            WHERE id = %s AND status = 'available'
            """,
            (product["id"],)
        )
        if cursor.rowcount != 1:
            conn.rollback()
            flash("This product has just been purchased by someone else.")
            return redirect(url_for("products"))
        conn.commit()
        session.pop("campusloop_pending_order", None)
        cursor.execute(
            "SELECT email FROM users WHERE username = %s",
            (session["username"],)
        )
        buyer_row = cursor.fetchone()
        buyer_email = buyer_row["email"] if buyer_row else ""
        seller_email = product.get("seller_email") or ""
        # Email notifications are optional; payment success does not depend on them.
        seller_email_sent = send_marketplace_email(
            seller_email,
            "Your product has been purchased!",
            f"""Hello {product['seller']},

Your product has been purchased on CampusLoop.

Product: {product['product_name']}
Product price: Rs. {total}
Buyer: {session['username']}
Buyer email: {buyer_email}
Seller amount after 3% platform fee: Rs. {seller_amount}
Total platform commission (6%): Rs. {commission}

Please contact the buyer to arrange physical collection on campus.

CampusLoop"""
        )

        buyer_email_sent = send_marketplace_email(
            buyer_email,
            "Purchase Confirmation - CampusLoop",
            f"""Hello {session['username']},

Your payment was verified and your purchase was recorded.

Product: {product['product_name']}
Product price: Rs. {total}
Seller: {product['seller']}
Seller email: {seller_email}
Razorpay payment ID: {payment_id}

Please contact the seller to arrange physical collection on campus.

CampusLoop"""
        )
        bill = {
            "transaction_id": transaction_id,
            "product_name": product["product_name"],
            "buyer": session["username"],
            "buyer_email": buyer_email,
            "seller": product["seller"],
            "seller_email": seller_email,
            "total": total,
            "buyer_fee": buyer_fee,
            "seller_fee": seller_fee,
            "buyer_total": buyer_total,
            "commission": commission,
            "seller_amount": seller_amount,
            "emails_sent": seller_email_sent and buyer_email_sent,
            "razorpay_order_id": order_id,
            "razorpay_payment_id": payment_id,
            "payment_status": payment.get("status", "captured").title()
        }
        return render_template("bill.html", bill=bill)
    except Exception as error:
        if conn.is_connected():
            conn.rollback()
        app.logger.exception("Could not complete paid purchase: %s", error)
        flash("Payment was verified, but CampusLoop could not finish recording the purchase. Please contact the project administrator.")
        return redirect(url_for("products"))
    finally:
        cursor.close()
        conn.close()

 # 16. PAYMENT CANCELLED
 
@app.route("/payment/cancel")
def payment_cancel():
    session.pop("campusloop_pending_order", None)
    flash("Payment was cancelled. The product has not been marked as sold.")
    return redirect(url_for("products"))

# 17. LOGOUT
 
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

# 18. IMAGE SIZE ERROR
 
@app.errorhandler(413)
def file_too_large(error):
    flash("Image is too large. Maximum size is 5 MB.")
    return redirect(url_for("add_product"))

 # 19. RUN APPLICATION
 
if __name__ == "__main__":
    app.run(debug=True)