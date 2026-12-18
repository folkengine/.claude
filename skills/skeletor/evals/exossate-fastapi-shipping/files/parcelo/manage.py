import secrets

import typer

from parcelo.repositories.db import User, session_scope
from parcelo.services.auth import hash_password
from parcelo.services.reconcile import reconcile_lost_parcels

cli = typer.Typer()


@cli.command()
def create_admin(email: str, password: str = typer.Option(..., prompt=True, hide_input=True)):
    salt = secrets.token_hex(8)
    with session_scope() as s:
        s.add(User(email=email.lower(), password_hash=f"{salt}${hash_password(password, salt)}", is_admin=True))
    typer.echo(f"created admin {email}")


@cli.command()
def reconcile():
    typer.echo(f"{reconcile_lost_parcels()} parcels marked lost")


if __name__ == "__main__":
    cli()
