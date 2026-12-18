from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_MASTER
from app.database import SessionLocal
from app.enums import PortType, PortUsedAs
from app.masters.helpers import search_ports
from app.masters.routes.router import router
from app.masters.serializers import serialize_port_for_entry
from fastapi import Request, HTTPException
from typing import Optional
import logging

logger = logging.getLogger(__name__)


@router.get("/port-search")
def port_search(request: Request,
                q: Optional[str] = None,
                limit: int = 10,
                port_type: Optional[PortType] = None,
                used_as: Optional[PortUsedAs] = None):
    db = SessionLocal()

    try:
        request_user_data = authenticate(request)
        authorize(request_user_data, CAN_VIEW_MASTER, db)

        
        if limit < 1 or limit > 50:
            limit = 10

        ports = search_ports(db, q, limit, port_type, used_as)

        return {
            "status": 200,
            "message": "Ports fetched",
            "data": [serialize_port_for_entry(port) for port in ports]
        }

    except HTTPException:
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.masters.routes.port_search")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
