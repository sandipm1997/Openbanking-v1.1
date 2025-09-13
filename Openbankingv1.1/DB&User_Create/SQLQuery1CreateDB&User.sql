-- 1. Create the OpenBanking database
IF NOT EXISTS (SELECT name FROM sys.databases WHERE name = N'OpenBanking')
BEGIN
    CREATE DATABASE OpenBanking;
    PRINT 'Database OpenBanking created successfully.';
END
ELSE
    PRINT 'Database OpenBanking already exists.';

GO

-- 2. Create a SQL login (server-level)
IF NOT EXISTS (SELECT name FROM sys.server_principals WHERE name = N'openbanking_user')
BEGIN
    CREATE LOGIN openbanking_user WITH PASSWORD = 'StrongP@ssw0rd!';
    PRINT 'Login openbanking_user created successfully.';
END
ELSE
    PRINT 'Login openbanking_user already exists.';

GO

-- 3. Create a database user mapped to that login
USE OpenBanking;
GO

IF NOT EXISTS (SELECT name FROM sys.database_principals WHERE name = N'openbanking_user')
BEGIN
    CREATE USER openbanking_user FOR LOGIN openbanking_user;
    PRINT 'Database user openbanking_user created successfully.';
END
ELSE
    PRINT 'Database user openbanking_user already exists.';

GO

-- 4. Grant db_owner role
ALTER ROLE db_owner ADD MEMBER openbanking_user;
PRINT 'Granted db_owner role to openbanking_user.';

GO
