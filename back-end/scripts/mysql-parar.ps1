# Desliga o MySQL com segurança (pede a senha do root, guardada em secrets\mysql-root.txt).
& "C:\Program Files\MySQL\MySQL Server 8.4\bin\mysqladmin.exe" -u root -p shutdown
