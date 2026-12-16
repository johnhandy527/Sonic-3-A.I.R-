<?php
declare(strict_types=1);

const BUILD = 638063872;
const BOARD_LIMIT = 25;
const MAX_GHOST = 23 + 65536 * 14;

function respond(int $status, string $body = '', string $type = 'application/json'): never {
    http_response_code($status);
    header('Content-Type: ' . $type);
    header('Content-Length: ' . strlen($body));
    header('Cache-Control: no-store');
    header('X-Content-Type-Options: nosniff');
    echo $body;
    exit;
}

function query(PDO $db, string $sql, array $parameters = []): PDOStatement {
    $stmt = $db->prepare($sql);
    $stmt->execute($parameters);
    return $stmt;
}

function lockBoard(PDO $db, int $board): void {
    query($db, 'SELECT pg_advisory_xact_lock(CAST(? AS integer), CAST(? AS integer))', [BUILD, $board]);
}

function connect(): PDO {
    $config = [];
    foreach (['DB_HOST', 'DB_PORT', 'DB_NAME', 'DB_USERNAME', 'DB_PASSWORD'] as $name) {
        $value = getenv($name);
        if ($value === false || $value === '') {
            throw new RuntimeException('Database is not configured');
        }
        $config[$name] = $value;
    }
    $dsn = "pgsql:host={$config['DB_HOST']};port={$config['DB_PORT']};dbname={$config['DB_NAME']};connect_timeout=5";
    $ca = getenv('DB_CA_FILE');
    // The managed database uses a private CA. Require encryption; verify the server if a CA is supplied.
    $dsn .= $ca === false || $ca === '' ? ';sslmode=require' : ";sslmode=verify-full;sslrootcert=$ca";
    $db = new PDO($dsn, $config['DB_USERNAME'], $config['DB_PASSWORD'], [
        PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
        PDO::ATTR_EMULATE_PREPARES => false,
    ]);
    if ($db->query("SELECT to_regclass('runs')")->fetchColumn() === null) {
        $db->beginTransaction();
        lockBoard($db, -1);
        $db->exec(
            'CREATE TABLE IF NOT EXISTS runs (
                zone INTEGER NOT NULL, category INTEGER NOT NULL, runner TEXT NOT NULL,
                frames INTEGER NOT NULL, id TEXT NOT NULL, ghost BYTEA NOT NULL,
                PRIMARY KEY (zone, category, runner), UNIQUE (zone, category, id)
            )'
        );
        $db->exec('CREATE INDEX IF NOT EXISTS standings ON runs(zone, category, frames, id)');
        $db->commit();
    }
    return $db;
}

function frameCount(string $data, int $zone, int $category): int {
    if (strlen($data) < 23 || substr($data, 0, 8) !== 'S3AIRREC') {
        return 0;
    }
    $meta = unpack('vversion/Vbuild/vsettings/vzone/Ccategory/Vframes', $data, 8);
    $frames = $meta['frames'];
    if ($meta['version'] !== 0x106 || $meta['build'] !== BUILD || $meta['settings'] !== 0 ||
        $meta['zone'] !== $zone || $meta['category'] !== $category ||
        $frames < 1 || $frames > 65536 || strlen($data) !== 23 + $frames * 14) {
        return 0;
    }
    for ($offset = 23; $offset < strlen($data); $offset += 14) {
        $frame = unpack('vinput/Vx/Vy/vsprite/Crotation/Cflags', $data, $offset);
        if ($frame['x'] > 65535 || $frame['y'] > 65535 || ($frame['flags'] & ~0x3f) !== 0) {
            return 0;
        }
    }
    return $frames;
}

$path = $_SERVER['REQUEST_URI'] ?? '';
$method = $_SERVER['REQUEST_METHOD'] ?? '';
try {
    if ($path === '/health' && $method === 'GET') {
        connect()->query('SELECT 1');
        respond(200, '{"status":"ok"}');
    }
    if (preg_match('~^/v1/boards/([0-9]{1,10})/([0-9]{1,4})/([0-9]{1,2})(?:/([a-f0-9]{64}))?$~D', $path, $match) !== 1 ||
        (int)$match[1] !== BUILD) {
        respond(404);
    }
    $zone = (int)$match[2];
    $category = (int)$match[3];
    $id = $match[4] ?? '';
    $stage = intdiv($zone, 256);
    $act = $zone % 256;
    if (!in_array($category, [0x10, 0x11, 0x20, 0x30], true) ||
        !((($stage <= 9 || $stage === 11) && $act <= 1) || ($stage === 10 && $act === 0))) {
        respond(404);
    }

    if ($method === 'GET') {
        $db = connect();
        if ($id !== '') {
            $db->beginTransaction();
            $db->exec('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY');
            $size = query($db, 'SELECT octet_length(ghost) FROM runs WHERE zone=? AND category=? AND id=?',
                [$zone, $category, $id])->fetchColumn();
            if ($size === false) {
                $db->commit();
                respond(404);
            }
            if ($size < 23 || $size > MAX_GHOST) {
                throw new RuntimeException('Invalid stored ghost size');
            }
            // Keep PostgreSQL results small: larger TLS reads can stall in the WASI PHP runtime.
            $ghost = '';
            for ($offset = 1; $offset <= $size; $offset += 4096) {
                $part = query($db, "SELECT encode(substring(ghost FROM CAST(? AS integer) FOR 4096), 'hex')
                    FROM runs WHERE zone=? AND category=? AND id=?", [$offset, $zone, $category, $id])->fetchColumn();
                $ghost .= hex2bin($part);
            }
            $db->commit();
            if (strlen($ghost) !== (int)$size) {
                throw new RuntimeException('Incomplete stored ghost');
            }
            respond(200, $ghost, 'application/octet-stream');
        }
        $rows = query($db, 'SELECT id, LEFT(runner, 8) AS runner, frames FROM runs WHERE zone=? AND category=?
             ORDER BY frames, id LIMIT ' . BOARD_LIMIT, [$zone, $category])->fetchAll(PDO::FETCH_ASSOC);
        foreach ($rows as &$row) {
            $row['frames'] = (int)$row['frames'];
        }
        unset($row);
        respond(200, json_encode(['runs' => $rows], JSON_THROW_ON_ERROR));
    }

    if ($method !== 'POST' || $id !== '') {
        respond(405);
    }
    $token = $_SERVER['HTTP_X_RUNNER_TOKEN'] ?? '';
    $length = $_SERVER['CONTENT_LENGTH'] ?? '';
    if (!preg_match('/^[a-f0-9]{32}$/D', $token) || !preg_match('/^[0-9]{1,7}$/D', $length) ||
        isset($_SERVER['HTTP_TRANSFER_ENCODING']) ||
        strtolower(trim(explode(';', $_SERVER['CONTENT_TYPE'] ?? '', 2)[0])) !== 'application/octet-stream') {
        respond(400);
    }
    $size = (int)$length;
    if ($size < 23 || $size > MAX_GHOST) {
        respond(413);
    }
    $data = file_get_contents('php://input', false, null, 0, $size + 1);
    $frames = $data !== false && strlen($data) === $size ? frameCount($data, $zone, $category) : 0;
    if ($frames === 0) {
        respond(400);
    }
    $runner = hash('sha256', $token);
    $run = hash('sha256', $data);
    $db = connect();
    $db->beginTransaction();
    lockBoard($db, $zone * 256 + $category);
    if (query($db, 'SELECT 1 FROM runs WHERE zone=? AND category=? AND id=?', [$zone, $category, $run])->fetchColumn() === false) {
        query($db, "INSERT INTO runs VALUES (?, ?, ?, ?, ?, decode(?, 'hex')) ON CONFLICT (zone, category, runner) DO UPDATE
            SET frames=excluded.frames, id=excluded.id, ghost=excluded.ghost WHERE excluded.frames < runs.frames",
            [$zone, $category, $runner, $frames, $run, bin2hex($data)]);
        query($db, 'DELETE FROM runs WHERE zone=? AND category=? AND id IN (SELECT id FROM runs
            WHERE zone=? AND category=? ORDER BY frames, id OFFSET ' . BOARD_LIMIT . ')', [$zone, $category, $zone, $category]);
    }
    $listed = query($db, 'SELECT 1 FROM runs WHERE zone=? AND category=? AND runner=? AND id=?', [$zone, $category, $runner, $run])->fetchColumn() !== false;
    $db->commit();
    respond(200, json_encode(['listed' => $listed], JSON_THROW_ON_ERROR));
} catch (Throwable $error) {
    // Do not disclose database credentials or request data through the HTTP response.
    error_log('Leaderboard request failed: ' . get_class($error));
    respond(503);
}
