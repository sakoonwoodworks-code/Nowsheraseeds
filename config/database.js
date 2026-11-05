const mysql = require('mysql2/promise');

let db;
if (process.env.DATABASE_URL && process.env.DATABASE_URL.startsWith('mysql')) {
    db = mysql.createPool(process.env.DATABASE_URL);
} else {
    db = mysql.createPool({
        host: process.env.DB_HOST || '127.0.0.1',
        port: parseInt(process.env.DB_PORT || '3306', 10),
        user: process.env.DB_USER,
        password: process.env.DB_PASSWORD,
        database: process.env.DB_NAME,
        waitForConnections: true,
        connectionLimit: 10,
        queueLimit: 0
    });
}

module.exports = db;
module.exports.default = db;
