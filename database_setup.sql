-- Run this in MySQL Workbench after selecting/creating the book_exchange database.
CREATE DATABASE IF NOT EXISTS book_exchange;
USE book_exchange;

-- Keep your existing users table if it already has username and email columns.
-- If you do not have it yet, use:
CREATE TABLE IF NOT EXISTS users (
    username VARCHAR(100) PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS products (
    product_id INT AUTO_INCREMENT PRIMARY KEY,
    product_name VARCHAR(150) NOT NULL,
    description TEXT,
    category VARCHAR(80) NOT NULL,
    price DECIMAL(10,2) NOT NULL,
    condition_label VARCHAR(40) NOT NULL,
    image_filename VARCHAR(255) NOT NULL,
    seller VARCHAR(100) NOT NULL,
    status ENUM('available', 'unavailable', 'sold') NOT NULL DEFAULT 'available',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_products_seller
        FOREIGN KEY (seller) REFERENCES users(username)
);

CREATE TABLE IF NOT EXISTS transactions (
    transaction_id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    buyer VARCHAR(100) NOT NULL,
    seller VARCHAR(100) NOT NULL,
    total_amount DECIMAL(10,2) NOT NULL,
    app_commission DECIMAL(10,2) NOT NULL,
    seller_amount DECIMAL(10,2) NOT NULL,
    payment_status VARCHAR(40) NOT NULL DEFAULT 'prototype_recorded',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id) REFERENCES products(product_id),
    FOREIGN KEY (buyer) REFERENCES users(username),
    FOREIGN KEY (seller) REFERENCES users(username)
);
