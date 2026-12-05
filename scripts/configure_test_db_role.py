import re
import sys
from getpass import GetPassWarning, getpass
from pathlib import Path
from warnings import simplefilter

from psycopg import Error, connect, sql


ROLE = "inspection_app"


def main():
    project_ref = input("Identyfikator projektu Supabase: ").strip()
    host = input("Host z Connect → Session pooler → View parameters: ").strip()
    certificate = Path(input("Ścieżka do certyfikatu CA pobranego z Supabase: ").strip().strip('"')).expanduser()
    if not re.fullmatch(r"[a-z0-9]{20}", project_ref):
        raise SystemExit("Podaj 20-znakowy identyfikator projektu.")
    if not re.fullmatch(r"[a-z0-9-]+\.pooler\.supabase\.com", host):
        raise SystemExit("Podaj sam host Session pooler z panelu Supabase.")
    if not certificate.is_file():
        raise SystemExit("Nie znaleziono podanego certyfikatu CA.")

    options = dict(host=host, port=5432, dbname="postgres", sslmode="verify-full",
                   sslrootcert=str(certificate), connect_timeout=10)
    simplefilter("error", GetPassWarning)
    admin_password = getpass("Hasło administratora bazy (postgres): ")
    with connect(user=f"postgres.{project_ref}", password=admin_password, **options) as admin:
        del admin_password
        role_password = getpass(f"Nowe hasło dla {ROLE}: ")
        if not role_password or role_password != getpass("Powtórz nowe hasło: "):
            raise SystemExit("Hasła są puste lub się różnią. Zmiana została przerwana.")
        verifier = admin.pgconn.encrypt_password(role_password.encode(), ROLE.encode(), b"scram-sha-256")
        admin.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(
            sql.Identifier(ROLE), sql.Literal(verifier.decode("ascii")),
        ))

    print(f"Hasło roli {ROLE} zostało ustawione. Sprawdzam połączenie.")
    with connect(user=f"{ROLE}.{project_ref}", password=role_password, **options) as app:
        identity, case_count = app.execute("SELECT current_user, count(*) FROM public.panel_inspection").fetchone()
        if identity != ROLE:
            raise SystemExit("Połączenie zwróciło nieoczekiwaną rolę.")
    print(f"Połączenie działa. Rola widzi {case_count} spraw w bazie testowej.")


if __name__ == "__main__":
    if not sys.stdin.isatty():
        raise SystemExit("Uruchom skrypt w interaktywnym oknie PowerShella.")
    try:
        main()
    except (EOFError, KeyboardInterrupt, GetPassWarning):
        sys.exit("Przerwano wprowadzanie danych.")
    except Error:
        sys.exit("Nie udało się wykonać operacji. Sprawdź host, certyfikat i dane logowania.")
