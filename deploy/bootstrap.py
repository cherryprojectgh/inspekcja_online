import base64
import hashlib
import hmac
import os
from pathlib import Path
import secrets
import stat
import subprocess


ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ["docker", "compose", "--project-name", "inspekcja-online-test"]
PLATFORM_SQL = [
    "docker", "compose", "--project-directory", "/opt/postgresql-platform",
    "-f", "/opt/postgresql-platform/compose.yaml",
    "exec", "-T", "postgres", "psql", "-X", "-U", "platform_admin", "-d", "postgres",
]


def credentials(role, filename, secret_key):
    flags = os.O_RDWR | os.O_NOFOLLOW
    try:
        fd = os.open(ROOT / filename, flags | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        fd = os.open(ROOT / filename, flags)
    with os.fdopen(fd, "r+", encoding="utf-8") as file:
        info = os.fstat(file.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o600:
            raise SystemExit(f"{filename} musi być zwykłym plikiem roota z uprawnieniami 0600.")
        values = dict(line.rstrip("\n").split("=", 1) for line in file)
        if not values:
            values = {
                "DJANGO_SECRET_KEY": secret_key,
                "DJANGO_POSTGRES_USER": role,
                "DJANGO_POSTGRES_PASSWORD": secrets.token_hex(32),
            }
            file.writelines(f"{key}={value}\n" for key, value in values.items())
            file.flush()
            os.fsync(file.fileno())
        password = values.get("DJANGO_POSTGRES_PASSWORD", "")
        if (values.get("DJANGO_POSTGRES_USER") != role
                or not values.get("DJANGO_SECRET_KEY")
                or len(password) != 64
                or any(character not in "0123456789abcdef" for character in password)):
            raise SystemExit(f"Sprawdź konfigurację roli w {filename}.")
        return values


def scram_verifier(password):
    salt = secrets.token_bytes(16)
    iterations = 4096
    salted = hashlib.pbkdf2_hmac("sha256", password.encode("ascii"), salt, iterations)
    client_key = hmac.digest(salted, b"Client Key", "sha256")
    stored_key = hashlib.sha256(client_key).digest()
    server_key = hmac.digest(salted, b"Server Key", "sha256")
    salt64, stored64, server64 = (base64.b64encode(value).decode() for value in (salt, stored_key, server_key))
    return f"SCRAM-SHA-256${iterations}:{salt64}${stored64}:{server64}"


def main():
    if os.geteuid() != 0:
        raise SystemExit("Uruchom bootstrap przez sudo na Rocky Linux.")
    os.chdir(ROOT)

    app_role = "inspekcja_online_app"
    migrate_role = "inspekcja_online_migrate"
    app = credentials(app_role, ".env.rocky", secrets.token_hex(48))
    migrate = credentials(migrate_role, ".env.rocky-migrate", app["DJANGO_SECRET_KEY"])

    subprocess.run([*COMPOSE, "build", "web"], check=True)
    with (ROOT / "deploy/postgresql.sql").open("rb") as sql:
        subprocess.run(PLATFORM_SQL, stdin=sql, check=True)
    statements = ["BEGIN;"]
    for role, config in ((app_role, app), (migrate_role, migrate)):
        verifier = scram_verifier(config["DJANGO_POSTGRES_PASSWORD"])
        statements.append(f"ALTER ROLE {role} PASSWORD '{verifier}';")
    statements.append("COMMIT;")
    result = subprocess.run(
        [*PLATFORM_SQL, "-v", "ON_ERROR_STOP=1"], input="\n".join(statements),
        text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    if result.returncode:
        raise SystemExit("PostgreSQL odrzucił konfigurację poświadczeń ról testowych.")
    subprocess.run([*COMPOSE, "run", "--rm", "migrate"], check=True)
    subprocess.run([*COMPOSE, "run", "--rm", "web", "python", "manage.py", "seed_panel"], check=True)
    subprocess.run([*COMPOSE, "up", "-d", "web"], check=True)


if __name__ == "__main__":
    main()
