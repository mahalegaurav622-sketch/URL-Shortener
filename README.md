
# 🔗 URL Shortener

A Flask and MongoDB based URL Shortener application that converts long URLs into short links and tracks link performance.

## 🚀 Features

- Short URL generation
- Automatic redirection
- Admin login and dashboard
- URL analytics and click tracking
- Click history
- QR code generation
- URL expiry management
- Delete shortened URLs
- CSV and Excel export
- URL validation and security checks
- MongoDB database integration

## 🛠️ Technologies Used

- Python
- Flask
- MongoDB
- PyMongo
- HTML
- CSS
- JavaScript

## 📁 Project Structure

```text
URL-Shortener/
│
├── app.py
├── database.py
├── index.html
├── login.html
├── dashboard.html
├── analytics.html
├── history.html
├── result.html
├── qr_generator.py
├── generate_admin_hash.py
├── make_hash.py
├── test_password.py
├── README.md
│
└── urls.db
```

## ⚙️ Requirements

- Python installed
- MongoDB Server installed and running
- Required Python packages installed

## 🔐 Environment Variables

Set these environment variables before starting the application:

- `SECRET_KEY` – Flask session security key
- `MONGO_URI` – MongoDB connection URI

Never publish passwords, secret keys, or database credentials.

## ▶️ How to Run

1. Open the project folder in VS Code.
2. Open the terminal.
3. Start the Flask application:

```bash
python app.py
```

4. Open your browser:

http://127.0.0.1:5000

## 📊 Dashboard

The admin dashboard provides:

- Total URLs
- Total clicks
- Expired URLs
- Active URLs
- Popular URLs
- URL performance analytics

## 🔒 Security

The application includes:

- Password hashing
- Session-based admin protection
- CSRF protection
- Login rate limiting
- Security response headers
- URL validation
- MongoDB authentication support

## 👨‍💻 Developer

Gaurav Mahale

## 📌 Project Status

Local development and feature testing in progress.
