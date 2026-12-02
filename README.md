# AgriStore – Agriculture Fertilizer Store

## Run in VS Code (Windows)
1. Install Python 3.10 or newer.
2. Extract this ZIP and open the `AgriStore` folder in VS Code.
3. Open Terminal and run:
   ```bash
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   python app.py
   ```
4. Open http://127.0.0.1:5000

## Demo admin login
- Email: `admin@agristore.com`
- Password: `Admin@123`
- Choose **Admin** on the login page.

Customers should create an account using **Register** and then choose **Customer** on login.

## Important
- Passwords are stored as secure password hashes, not plain text. The admin dashboard displays order/customer/product details, not passwords.
- Checkout records a demo order and reduces stock. UPI, Net Banking and Card are payment-method selections only; no real money is collected.
- For real payments, integrate a payment gateway such as Razorpay or Cashfree on the server, verify signed payment webhooks, and only then mark an order as paid. Never collect/store raw card numbers, CVV, UPI PIN or banking passwords.
- Before deployment: set a strong `SECRET_KEY`, disable Flask debug mode, use HTTPS, validate uploaded image files if you add file uploads, and configure backups.
- Product images currently use remote image URLs. Admin can paste a public image URL when adding a product.
