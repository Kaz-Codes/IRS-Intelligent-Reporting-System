def _iso(value):
    
    
    return value.isoformat() if value else None


def serialize_event(event):
    return {
        "id": event.id,
        "event_type": event.event_type,
        "severity": event.severity,
        "tier": event.tier,
        "module": event.module,
        "title": event.title,
        "body": event.body,


        "entity_type": event.entity_type,
        "entity_id": event.entity_id,
        "branch": event.branch,
        "payload": event.payload or {},
        "created_at": _iso(event.created_at),
    }


def serialize_delivery(delivery):

    return {
        "id": delivery.id,
        "channel": delivery.channel,
        "status": delivery.status,
        
        
        "read_at": _iso(delivery.read_at),
        "is_read": delivery.read_at is not None,
        "created_at": _iso(delivery.created_at),


        "group_key": delivery.group_key,
        "event": serialize_event(delivery.event),
    }
