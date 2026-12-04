-- Rodar uma vez como root no MySQL. Troque TROQUE_A_SENHA antes.
CREATE DATABASE IF NOT EXISTS pam_agro CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE DATABASE IF NOT EXISTS pam_agro_test CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE USER IF NOT EXISTS 'pam_agro'@'localhost' IDENTIFIED BY 'TROQUE_A_SENHA';
GRANT ALL PRIVILEGES ON pam_agro.* TO 'pam_agro'@'localhost';
GRANT ALL PRIVILEGES ON pam_agro_test.* TO 'pam_agro'@'localhost';
