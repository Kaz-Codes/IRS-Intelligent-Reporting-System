from typing import Optional

from pydantic import BaseModel, Field

from app.enums import Currency, PortType, PortUsedAs, UnitOfMeasurement


class SupplierCreateSchema(BaseModel):
    name : str = Field(..., max_length=255)
    country : str = Field(..., max_length=255)
    city : Optional[str] = Field(None, max_length=255)
    contact_name : Optional[str] = Field(None, max_length=255)
    phone : Optional[str] = Field(None, max_length=50)
    email : Optional[str] = Field(None, max_length=255)
    default_currency : Optional[Currency] = None
    default_payment_terms : Optional[str] = Field(None, max_length=255)


class SupplierUpdateSchema(BaseModel):
    name : Optional[str] = Field(None, max_length=255)
    country : Optional[str] = Field(None, max_length=255)
    city : Optional[str] = Field(None, max_length=255)
    contact_name : Optional[str] = Field(None, max_length=255)
    phone : Optional[str] = Field(None, max_length=50)
    email : Optional[str] = Field(None, max_length=255)
    default_currency : Optional[Currency] = None
    default_payment_terms : Optional[str] = Field(None, max_length=255)


class BranchCreateSchema(BaseModel):
    name : str = Field(..., max_length=255)
    code : Optional[str] = Field(None, max_length=50)
    city : Optional[str] = Field(None, max_length=255)
    address : Optional[str] = Field(None, max_length=500)


class BranchUpdateSchema(BaseModel):
    name : Optional[str] = Field(None, max_length=255)
    code : Optional[str] = Field(None, max_length=50)
    city : Optional[str] = Field(None, max_length=255)
    address : Optional[str] = Field(None, max_length=500)


class WorksCreateSchema(BaseModel):
    name : str = Field(..., max_length=255)
    code : Optional[str] = Field(None, max_length=50)
    ntn_strn : Optional[str] = Field(None, max_length=100)
    note : Optional[str] = Field(None, max_length=500)


class WorksUpdateSchema(BaseModel):
    name : Optional[str] = Field(None, max_length=255)
    code : Optional[str] = Field(None, max_length=50)
    ntn_strn : Optional[str] = Field(None, max_length=100)
    note : Optional[str] = Field(None, max_length=500)


class PortCreateSchema(BaseModel):
    name : str = Field(..., max_length=255)
    country : Optional[str] = Field(None, max_length=255)
    port_type : PortType = PortType.SEA
    un_locode : Optional[str] = Field(None, max_length=20)
    used_as : PortUsedAs = PortUsedAs.BOTH


class PortUpdateSchema(BaseModel):
    name : Optional[str] = Field(None, max_length=255)
    country : Optional[str] = Field(None, max_length=255)
    port_type : Optional[PortType] = None
    un_locode : Optional[str] = Field(None, max_length=20)
    used_as : Optional[PortUsedAs] = None


class ClearingAgentCreateSchema(BaseModel):
    name : str = Field(..., max_length=255)
    licence_no : Optional[str] = Field(None, max_length=100)
    contact_name : Optional[str] = Field(None, max_length=255)
    phone : Optional[str] = Field(None, max_length=50)
    primary_port_id : Optional[int] = None


class ClearingAgentUpdateSchema(BaseModel):
    name : Optional[str] = Field(None, max_length=255)
    licence_no : Optional[str] = Field(None, max_length=100)
    contact_name : Optional[str] = Field(None, max_length=255)
    phone : Optional[str] = Field(None, max_length=50)
    primary_port_id : Optional[int] = None


class CustomerCreateSchema(BaseModel):
    name : str = Field(..., max_length=255)


class CustomerUpdateSchema(BaseModel):
    name : Optional[str] = Field(None, max_length=255)


class TransporterCreateSchema(BaseModel):
    name : str = Field(..., max_length=255)
    contact_name : Optional[str] = Field(None, max_length=255)
    phone : Optional[str] = Field(None, max_length=50)
    ntn : Optional[str] = Field(None, max_length=100)


class TransporterUpdateSchema(BaseModel):
    name : Optional[str] = Field(None, max_length=255)
    contact_name : Optional[str] = Field(None, max_length=255)
    phone : Optional[str] = Field(None, max_length=50)
    ntn : Optional[str] = Field(None, max_length=100)


class ItemCreateSchema(BaseModel):
    item_code : str = Field(..., max_length=100)
    name : str = Field(..., max_length=255)
    default_specification : Optional[str] = Field(None, max_length=500)
    default_unit_of_measurement : Optional[UnitOfMeasurement] = None
    category : Optional[str] = Field(None, max_length=255)
    hs_codes : list[str] = []


class ItemUpdateSchema(BaseModel):
    item_code : Optional[str] = Field(None, max_length=100)
    name : Optional[str] = Field(None, max_length=255)
    default_specification : Optional[str] = Field(None, max_length=500)
    default_unit_of_measurement : Optional[UnitOfMeasurement] = None
    category : Optional[str] = Field(None, max_length=255)
    
    
    hs_codes : Optional[list[str]] = None
