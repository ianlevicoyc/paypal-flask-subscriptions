-- Crear la base de datos
CREATE DATABASE IF NOT EXISTS payments;

-- Usar la base de datos
USE payments;

-- Tabla general de suscripciones
CREATE TABLE IF NOT EXISTS subscriptions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    subscription_id VARCHAR(120) NOT NULL UNIQUE,
    plan_id VARCHAR(120),
    user_email VARCHAR(150) NOT NULL,
    subscriber_email VARCHAR(150) NULL,
    status ENUM('ACTIVE','CANCELLED','SUSPENDED','APPROVAL_PENDING') NOT NULL DEFAULT 'APPROVAL_PENDING',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_id (id),
    INDEX idx_user_email (user_email),
    INDEX idx_status (status)
    
);

-- Tabla de pagos detallados
CREATE TABLE IF NOT EXISTS subscription_payments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    subscription_id VARCHAR(120) NOT NULL,
    amount DECIMAL(10,2) NULL,
    currency CHAR(3) DEFAULT 'USD',
    status VARCHAR(10) NULL,
    paid_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_sub_payment (subscription_id)
);

-- Tabla de eventos de webhooks
CREATE TABLE IF NOT EXISTS webhook_events (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    event_id VARCHAR(64) NOT NULL UNIQUE,
    event_type VARCHAR(64) NOT NULL,
    resource_id VARCHAR(128) NULL,
    summary VARCHAR(255) NULL,
    payload TEXT NOT NULL,
    received_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
