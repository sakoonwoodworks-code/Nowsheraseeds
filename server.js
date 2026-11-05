const http = require('http');
const fs = require('fs');
const path = require('path');
const url = require('url');

// Optional database connection for Hostinger MySQL
let db = null;
try {
    db = require('./config/database');
    if (process.env.DATABASE_URL || (process.env.DB_NAME && process.env.DB_USER)) {
        db.getConnection()
            .then(conn => {
                const targetDb = process.env.DB_NAME || 'DATABASE_URL';
                console.log(`✅ Connected to Hostinger MySQL Database: ${targetDb}`);
                conn.release();
            })
            .catch(err => {
                console.warn(`⚠️ Hostinger MySQL connection notice: ${err.message}`);
            });
    }
} catch (e) {
    console.log('ℹ️ Running in standalone static server mode.');
}

const PORT = process.env.PORT || 3000;
const PUBLIC_DIR = __dirname;

const MIME_TYPES = {
    '.html': 'text/html; charset=utf-8',
    '.css': 'text/css; charset=utf-8',
    '.js': 'application/javascript; charset=utf-8',
    '.json': 'application/json; charset=utf-8',
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.gif': 'image/gif',
    '.svg': 'image/svg+xml',
    '.ico': 'image/x-icon',
    '.webp': 'image/webp',
    '.woff': 'font/woff',
    '.woff2': 'font/woff2',
    '.ttf': 'font/ttf',
    '.otf': 'font/otf'
};

const server = http.createServer((req, res) => {
    const parsedUrl = url.parse(req.url, true);
    let pathname = decodeURIComponent(parsedUrl.pathname);

    // Health check endpoint
    if (pathname === '/api/health') {
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({
            status: 'online',
            company: 'Nowshera Seeds Corporation',
            database: process.env.DB_NAME ? 'configured' : 'standalone',
            timestamp: new Date().toISOString()
        }));
        return;
    }

    // Route mappings
    if (pathname === '/' || pathname === '') {
        pathname = '/index.html';
    } else if (pathname === '/login' || pathname === '/login/') {
        pathname = '/login.html';
    }

    const safePath = path.normalize(pathname).replace(/^(\.\.[\/\\])+/, '');
    let filePath = path.join(PUBLIC_DIR, safePath);

    fs.stat(filePath, (err, stats) => {
        if (err || !stats.isFile()) {
            const ext = path.extname(pathname).toLowerCase();
            // If requesting a missing asset (image, css, js, font), return 404
            if (ext && ext !== '.html') {
                res.writeHead(404, { 'Content-Type': 'text/plain' });
                res.end('404 Not Found');
                return;
            }
            // Fallback to index.html for SPA routes
            filePath = path.join(PUBLIC_DIR, 'index.html');
        }

        const ext = path.extname(filePath).toLowerCase();
        const contentType = MIME_TYPES[ext] || 'application/octet-stream';

        fs.readFile(filePath, (readErr, content) => {
            if (readErr) {
                res.writeHead(500, { 'Content-Type': 'text/plain' });
                res.end('500 Internal Server Error');
                return;
            }
            res.writeHead(200, {
                'Content-Type': contentType,
                'Cache-Control': ext === '.html' ? 'no-cache' : 'public, max-age=31536000'
            });
            res.end(content);
        });
    });
});

server.listen(PORT, '0.0.0.0', () => {
    console.log(`Nowshera Seeds Corporation server is running on port ${PORT}`);
});
