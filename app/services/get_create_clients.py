from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models import Clients


def get_or_create_client(db: Session, name: str, address: str | None, 
                         phone: str | None, email: str| None, client_rate:  float | None = None) -> Clients:
    name = (name or "").strip()
    address = (address or "").strip() or None

    client = (
        db.query(Clients)
        .filter(
            Clients.client_name == name,
            # NULL-safe comparison: matches None to None as well as equal strings
            Clients.client_address.is_not_distinct_from(address),
        )
        .first()
    )

    if client is None:
        # Timestamps are set here, so the insert doesn't depend on database defaults
        now = datetime.now(timezone.utc)
        client = Clients(
            client_name=name,
            client_address=address,
            email=email,
            phone=phone,
            markup_percentage=client_rate if client_rate is not None else 0.0,
            created_at=now,
            updated_at=now,
        )
        db.add(client)
        db.flush() 

    return client