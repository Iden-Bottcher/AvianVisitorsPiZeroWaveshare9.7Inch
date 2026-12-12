<?php
declare(strict_types=1);
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');
header('Cross-Origin-Resource-Policy: same-origin');

function frame_capture_reply(int $status, array $body): never {
    http_response_code($status);
    echo json_encode($body, JSON_UNESCAPED_SLASHES);
    exit;
}

function frame_capture_write_state(string $path, array $state): bool {
    $temporary = $path . '.' . bin2hex(random_bytes(8)) . '.tmp';
    $json = json_encode($state, JSON_UNESCAPED_SLASHES);
    if (!is_string($json) || @file_put_contents($temporary, $json . "\n", LOCK_EX) === false) {
        @unlink($temporary);
        return false;
    }
    if (!@chmod($temporary, 0600)) {
        @unlink($temporary);
        return false;
    }
    if (!@rename($temporary, $path)) {
        @unlink($temporary);
        return false;
    }
    return true;
}

function frame_capture_restore_state(
    string $statePath,
    string $stateLockPath,
    string $signature,
    array $previousState
): void {
    $lock = @fopen($stateLockPath, 'c');
    if (!is_resource($lock) || !flock($lock, LOCK_EX)) {
        error_log('frame capture trigger: could not lock state for rollback');
        return;
    }
    $current = [];
    if (is_file($statePath)) {
        $saved = @file_get_contents($statePath);
        if (is_string($saved)) {
            $decoded = json_decode($saved, true);
            if (is_array($decoded)) $current = $decoded;
        }
    }
    if (($current['signature'] ?? null) === $signature) {
        if ($previousState) {
            if (!frame_capture_write_state($statePath, $previousState)) {
                error_log('frame capture trigger: could not restore previous state');
            }
        } elseif (is_file($statePath) && !@unlink($statePath)) {
            error_log('frame capture trigger: could not remove failed state');
        }
    }
    flock($lock, LOCK_UN);
    fclose($lock);
}

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    header('Allow: POST');
    frame_capture_reply(405, ['error' => 'POST required']);
}

$origin = (string)($_SERVER['HTTP_ORIGIN'] ?? '');
$originParts = parse_url($origin);
$requestParts = parse_url('http://' . (string)($_SERVER['HTTP_HOST'] ?? ''));
$requestHost = is_array($requestParts) ? ($requestParts['host'] ?? null) : null;
$originHost = is_array($originParts) ? ($originParts['host'] ?? null) : null;
$forwardedProto = strtolower(trim(explode(',', (string)($_SERVER['HTTP_X_FORWARDED_PROTO'] ?? ''), 2)[0]));
$requestScheme = strtolower((string)($_SERVER['REQUEST_SCHEME'] ?? ''));
if (!empty($_SERVER['HTTPS']) && strtolower((string)$_SERVER['HTTPS']) !== 'off') {
    $requestScheme = 'https';
} elseif (in_array($forwardedProto, ['http', 'https'], true)) {
    $requestScheme = $forwardedProto;
}
$requestScheme = in_array($requestScheme, ['http', 'https'], true) ? $requestScheme : 'http';
$originScheme = is_array($originParts) ? ($originParts['scheme'] ?? '') : '';
$originPort = is_array($originParts)
    ? ($originParts['port'] ?? ($originScheme === 'https' ? 443 : 80))
    : null;
$requestPort = is_array($requestParts)
    ? ($requestParts['port'] ?? ($requestScheme === 'https' ? 443 : 80))
    : null;
$fetchSite = (string)($_SERVER['HTTP_SEC_FETCH_SITE'] ?? '');
if (!is_array($originParts)
    || !in_array($originScheme, ['http', 'https'], true)
    || !is_string($originHost)
    || !is_string($requestHost)
    || strtolower($originHost) !== strtolower($requestHost)
    || $originScheme !== $requestScheme
    || $originPort !== $requestPort
    || (isset($originParts['user']) || isset($originParts['pass'])
        || isset($originParts['path']) || isset($originParts['query']) || isset($originParts['fragment']))
    || ($fetchSite !== '' && $fetchSite !== 'same-origin')) {
    frame_capture_reply(403, ['error' => 'same-origin request required']);
}

if ((string)($_SERVER['AVIAN_DIRECT_LOCAL'] ?? '') !== '1'
    || (string)($_SERVER['AVIAN_FORCE_AUTH'] ?? '') === '1') {
    require_once __DIR__ . '/admin-auth.php';
    avian_require_admin();
}

$contentType = strtolower(trim(explode(';', (string)($_SERVER['CONTENT_TYPE'] ?? ''), 2)[0]));
$contentLength = (int)($_SERVER['CONTENT_LENGTH'] ?? 0);
if ($contentType !== 'application/json' || $contentLength < 1 || $contentLength > 262144) {
    frame_capture_reply(400, ['error' => 'invalid request body']);
}
$raw = file_get_contents('php://input', false, null, 0, 262145);
if (!is_string($raw) || strlen($raw) > 262144) {
    frame_capture_reply(400, ['error' => 'invalid request body']);
}
try {
    $body = json_decode($raw, true, 32, JSON_THROW_ON_ERROR);
} catch (JsonException $error) {
    frame_capture_reply(400, ['error' => 'invalid JSON']);
}
if (!is_array($body)
    || !isset($body['hours'], $body['species'])
    || !is_int($body['hours'])
    || $body['hours'] < 1
    || $body['hours'] > 1000000
    || !is_array($body['species'])
    || !array_is_list($body['species'])
    || count($body['species']) > 1000) {
    frame_capture_reply(400, ['error' => 'invalid collage data']);
}

$species = [];
foreach ($body['species'] as $bird) {
    if (!is_array($bird)
        || !isset($bird['sci'], $bird['com'], $bird['n'])
        || !is_string($bird['sci'])
        || !is_string($bird['com'])
        || trim($bird['sci']) === ''
        || strlen($bird['sci']) > 200
        || strlen($bird['com']) > 200
        || !is_numeric($bird['n'])
        || !is_finite((float)$bird['n'])
        || (float)$bird['n'] < 0
        || (float)$bird['n'] > 1000000000
        || floor((float)$bird['n']) !== (float)$bird['n']) {
        frame_capture_reply(400, ['error' => 'invalid species entry']);
    }
    $species[] = [trim($bird['sci']), trim($bird['com']), (int)$bird['n']];
}
usort($species, static function (array $left, array $right): int {
    return [$left[0], $left[1], $left[2]] <=> [$right[0], $right[1], $right[2]];
});
$signature = hash('sha256', json_encode(
    [$body['hours'], $species],
    JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_THROW_ON_ERROR
));

$configuredStateDir = getenv('AVIAN_FRAME_CAPTURE_STATE_DIR');
if (!function_exists('posix_geteuid')) {
    error_log('frame capture trigger: POSIX user identity is unavailable');
    frame_capture_reply(503, ['error' => 'capture state unavailable']);
}
$stateDir = is_string($configuredStateDir) && $configuredStateDir !== ''
    ? $configuredStateDir
    : sys_get_temp_dir() . '/avian-frame-capture-' . (string)posix_geteuid();
if (!str_starts_with($stateDir, '/') || is_link($stateDir)
    || (!is_dir($stateDir) && !@mkdir($stateDir, 0700, true))
    || !is_dir($stateDir)
    || @fileowner($stateDir) !== posix_geteuid()) {
    error_log('frame capture trigger: unsafe or unavailable state directory');
    frame_capture_reply(503, ['error' => 'capture state unavailable']);
}
if (!@chmod($stateDir, 0700) || !is_writable($stateDir)) {
    error_log('frame capture trigger: state directory is not writable');
    frame_capture_reply(503, ['error' => 'capture state unavailable']);
}

$statePath = $stateDir . '/state.json';
$stateLockPath = $stateDir . '/state.lock';
$captureLockPath = $stateDir . '/capture.lock';
if (is_link($statePath) || is_link($stateLockPath) || is_link($captureLockPath)) {
    error_log('frame capture trigger: state path is a symlink');
    frame_capture_reply(503, ['error' => 'capture state unavailable']);
}
$stateLock = @fopen($stateLockPath, 'c');
if (!is_resource($stateLock) || !flock($stateLock, LOCK_EX)) {
    error_log('frame capture trigger: could not lock state');
    frame_capture_reply(503, ['error' => 'capture state unavailable']);
}

$previousState = [];
if (is_file($statePath)) {
    $saved = @file_get_contents($statePath);
    if (is_string($saved)) {
        try {
            $decoded = json_decode($saved, true, 8, JSON_THROW_ON_ERROR);
            if (is_array($decoded)) $previousState = $decoded;
        } catch (JsonException $error) {
            error_log('frame capture trigger: invalid saved state; rebuilding it');
        }
    } else {
        error_log('frame capture trigger: could not read saved state');
        frame_capture_reply(503, ['error' => 'capture state unavailable']);
    }
}
if (($previousState['signature'] ?? null) === $signature) {
    frame_capture_reply(202, ['ok' => true, 'duplicate' => true]);
}
if (isset($previousState['started_at'])
    && is_int($previousState['started_at'])
    && time() - $previousState['started_at'] < 5) {
    frame_capture_reply(429, ['error' => 'capture trigger rate limited']);
}

$root = dirname(__DIR__, 2);
$frameDir = $root . '/frame';
$python = $frameDir . '/.venv/bin/python';
$shooter = $frameDir . '/shoot.py';
$browserPath = $frameDir . '/.venv/ms-playwright';
$webRoot = (string)($_SERVER['AVIAN_EXTRACTED_ROOT'] ?? '');
$resolvedWebRoot = $webRoot !== '' ? realpath($webRoot) : false;
$publishedPath = $webRoot . '/frame.png';
$stagedPath = $webRoot . '/.frame-capture-' . bin2hex(random_bytes(16)) . '.png';
$nohup = '/usr/bin/nohup';
$flock = '/usr/bin/flock';
$chmod = '/usr/bin/chmod';
$mv = '/usr/bin/mv';
$rm = '/usr/bin/rm';
if (!function_exists('proc_open')
    || !is_executable($python)
    || !is_file($shooter)
    || !is_dir($browserPath)
    || !is_executable($nohup)
    || !is_executable($flock)
    || !is_executable($chmod)
    || !is_executable($mv)
    || !is_executable($rm)
    || !is_executable('/bin/sh')) {
    error_log('frame capture trigger: frame virtualenv or process tools are unavailable');
    frame_capture_reply(503, ['error' => 'frame capture is not installed']);
}
if (!str_starts_with($webRoot, '/')
    || str_contains($webRoot, '/..')
    || !is_dir($webRoot)
    || is_link($webRoot)
    || !is_string($resolvedWebRoot)
    || $resolvedWebRoot !== $webRoot
    || !is_writable($webRoot)
    || (is_link($publishedPath) || (file_exists($publishedPath) && !is_file($publishedPath)))) {
    error_log('frame capture trigger: public webroot is unsafe or not writable');
    frame_capture_reply(503, ['error' => 'public frame output is unavailable']);
}

$logPath = $stateDir . '/shoot.log';
$startedPath = $stateDir . '/started-' . bin2hex(random_bytes(8));
$savedState = ['signature' => $signature, 'started_at' => time()];
if (!frame_capture_write_state($statePath, $savedState)) {
    error_log('frame capture trigger: could not save capture state');
    frame_capture_reply(503, ['error' => 'capture state unavailable']);
}
flock($stateLock, LOCK_UN);
fclose($stateLock);

$innerCommand = 'umask 077; printf %s ' . escapeshellarg('started')
    . ' > ' . escapeshellarg($startedPath)
    . ' && ' . escapeshellarg($python)
    . ' ' . escapeshellarg($shooter)
    . ' --url ' . escapeshellarg($origin)
    . ' --out ' . escapeshellarg($stagedPath)
    . ' --window-hours ' . escapeshellarg((string)$body['hours'])
    . ' && ' . escapeshellarg($chmod) . ' 0644 ' . escapeshellarg($stagedPath)
    . ' && ' . escapeshellarg($mv) . ' -fT -- '
    . escapeshellarg($stagedPath) . ' ' . escapeshellarg($publishedPath)
    . ' || { result=$?; ' . escapeshellarg($rm) . ' -f -- '
    . escapeshellarg($stagedPath) . '; exit "$result"; }';
$command = 'umask 077; ' . escapeshellarg($nohup)
    . ' ' . escapeshellarg($flock)
    . ' -n ' . escapeshellarg($captureLockPath)
    . ' /bin/sh -c ' . escapeshellarg($innerCommand)
    . ' >> ' . escapeshellarg($logPath)
    . ' 2>&1 < /dev/null & worker_pid=$!; sleep 0.1; if [ -f '
    . escapeshellarg($startedPath)
    . ' ]; then exit 0; fi; wait "$worker_pid"; exit $?';
$environment = getenv();
if (!is_array($environment)) $environment = [];
$environment['PLAYWRIGHT_BROWSERS_PATH'] = $browserPath;
$environment['PYTHONUNBUFFERED'] = '1';
$descriptors = [
    0 => ['file', '/dev/null', 'r'],
    1 => ['file', '/dev/null', 'a'],
    2 => ['file', '/dev/null', 'a'],
];
$process = @proc_open(
    ['/bin/sh', '-c', $command],
    $descriptors,
    $pipes,
    $root,
    $environment,
    ['bypass_shell' => true]
);
$spawnStatus = is_resource($process) ? proc_close($process) : -1;
@unlink($startedPath);
if ($spawnStatus !== 0) {
    frame_capture_restore_state($statePath, $stateLockPath, $signature, $previousState);
    if ($spawnStatus === 1) {
        frame_capture_reply(409, ['error' => 'capture already running']);
    }
    error_log('frame capture trigger: could not start shoot.py');
    frame_capture_reply(503, ['error' => 'could not start shoot.py']);
}

frame_capture_reply(202, ['ok' => true, 'duplicate' => false]);
