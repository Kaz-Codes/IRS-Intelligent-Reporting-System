from app.masters.models import (
    Branch, ClearingAgent, Customer, Item, Port, Supplier, Transporter,
)
from app.masters.schemas import (
    BranchCreateSchema, BranchUpdateSchema, ClearingAgentCreateSchema,
    ClearingAgentUpdateSchema, CustomerCreateSchema, CustomerUpdateSchema,
    ItemCreateSchema, ItemUpdateSchema, PortCreateSchema, PortUpdateSchema,
    SupplierCreateSchema, SupplierUpdateSchema, TransporterCreateSchema,
    TransporterUpdateSchema,
)


MASTERS = {
    "supplier": {
        "model": Supplier,
        "create_schema": SupplierCreateSchema,
        "update_schema": SupplierUpdateSchema,
        "noun": "supplier",
        "inline": True,
        "has_hs": False,
        
        
        "search_fields": ["name", "country", "city", "contact_name", "phone",
                          "email", "default_currency", "default_payment_terms"],
    },
    "customer": {
        "model": Customer,
        "create_schema": CustomerCreateSchema,
        "update_schema": CustomerUpdateSchema,
        "noun": "customer",


        "inline": True,
        "has_hs": False,
        "search_fields": ["name"],
    },
    "branch": {
        "model": Branch,
        "create_schema": BranchCreateSchema,
        "update_schema": BranchUpdateSchema,
        "noun": "branch",
        "inline": False,
        "has_hs": False,
        "search_fields": ["name", "code", "city", "address"],
    },
    "port": {
        "model": Port,
        "create_schema": PortCreateSchema,
        "update_schema": PortUpdateSchema,
        "noun": "port",
        "inline": True,
        "has_hs": False,
        "search_fields": ["name", "country", "port_type", "un_locode"],
    },
    "agent": {
        "model": ClearingAgent,
        "create_schema": ClearingAgentCreateSchema,
        "update_schema": ClearingAgentUpdateSchema,
        "noun": "clearing agent",
        "inline": True,
        "has_hs": False,
        "search_fields": ["name", "licence_no", "contact_name", "phone"],
    },
    "transporter": {
        "model": Transporter,
        "create_schema": TransporterCreateSchema,
        "update_schema": TransporterUpdateSchema,
        "noun": "transporter",


        "inline": True,
        "has_hs": False,
        "search_fields": ["name", "contact_name", "phone", "ntn"],
    },
    "item": {
        "model": Item,
        "create_schema": ItemCreateSchema,
        "update_schema": ItemUpdateSchema,
        "noun": "item",
        "inline": True,
        "has_hs": True,
        "search_fields": ["item_code", "name", "default_specification",
                          "default_unit_of_measurement", "category"],
    },
}


MASTER_ORDER = ["customer", "supplier", "port", "agent", "transporter", "branch", "item"]


def get_master_config(master):
    from fastapi import HTTPException

    config = MASTERS.get(master)

    if config is None:
        raise HTTPException(
            status_code=404,
            detail="Unknown master list"
        )

    return config
