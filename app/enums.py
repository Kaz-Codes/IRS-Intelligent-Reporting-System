from enum import Enum


class Currency(str, Enum):
    USD = "USD"
    EUR = "EUR"
    CNY = "CNY"
    JPY = "JPY"
    GBP = "GBP"
    AED = "AED"


class UnitOfMeasurement(str, Enum):
    PCS = "Pcs"
    SET = "Set"
    PAIR = "Pair"
    ROLL = "Roll"
    BOX = "Box"
    CARTON = "Carton"
    DRUM = "Drum"
    PALLET = "Pallet"
    KG = "Kg"
    GRAM = "Gram"
    TON = "Ton"
    LB = "Lb"
    METRE = "Metre"
    CENTIMETRE = "Centimetre"
    FOOT = "Foot"
    INCH = "Inch"
    SQ_METRE = "Sq. metre"
    CU_METRE = "Cu. metre"
    LITRE = "Litre"


class PortType(str, Enum):
    SEA = "Sea"
    AIR = "Air"
    DRY = "Dry"
    LAND = "Land"


class PortUsedAs(str, Enum):
    LOADING = "Loading"
    DELIVERY = "Delivery"
    BOTH = "Both"


class Status(str, Enum):


    PENDING_TO_BE_ORDER = "Pending to be order"
    TT_LC_IN_PROCESS = "TT/LC in Process"
    UNDER_PRODUCTION = "Under Production"
    
    
    UNDER_INSPECTION = "Under Inspection"
    READY_AWAITING_SAILING = "Ready Awaiting Sailing"
    IN_TRANSIT = "In Transit"
    ARRIVED_AT_PORT = "Arrived at Port"
    UNDER_CUSTOM_CLEARANCE = "Under Custom Clearance"
    UNDER_EXAMINATION = "Under Examination"
    UNDER_ASSESSMENT = "Under Assessment"


    UNDER_DE_STUFFING = "Under De-Stuffing"
    
    
    ASSIGNED_TO_GATE_OUT = "Assigned to Gate Out"
    ARRIVED_AT_HUB = "Arrived at HUB"
    ON_ROAD = "On Road"
    ARRIVED_AT_WORKS = "Arrived at Works"


    ORDER_CANCELLED = "Order Cancelled"


class RateSource(str, Enum):
    BANK_LC = "Bank LC opening rate"
    BANK_TT = "Bank TT rate"
    SBP_INTERBANK = "SBP inter bank"
    CONTRACT_OR_AGREED = "Contract/agreed rate"


class ModeOfShipment(str, Enum):
    SEA_FREIGHT_FCL = "Sea freight FCL"
    SEA_FREIGHT_LCL = "Sea freight LCL"
    AIR_FREIGHT = "Air freight"
    LAND_OR_COURIER = "Land/courier"


class ConsignmentType(str, Enum):
    EFS = "EFS"
    REGULAR_IMPORT = "Regular import"


class PaymentInstrument(str, Enum):
    LC = "LC"
    ADV = "Adv"
    DP = "DP"
    CAD = "CAD"


class PaymentStatus(str, Enum):
    PAID = "Paid"
    UNPAID = "Unpaid"


class RequisitionType(str, Enum):
    STORE = "Store"
    ENGINEERING = "Engineering"
    OTHERS = "Others"


class ChangeType(str, Enum):
    UPDATE = "Update"
    DELETE = "Delete"


class LogAction(str, Enum):
    LOGIN = "Login"
    LOGOUT = "Logout"
    CREATE = "Create"
    UPDATE = "Update"
    DELETE = "Delete"
    STATUS_CHANGE = "Status change"
    ETA_REVISION = "ETA revision"
    VERIFY = "Verify"
    REVERT = "Revert"
    RESTORE = "Restore"


class OrderType(str, Enum):
    EXPORT = "Export"
    LOCAL = "Local"


class Department(str, Enum):
    CEMENT = "Cement"
    SUGAR = "Sugar"
    GENERAL = "General"


class Incoterm(str, Enum):
    FOB = "FOB"
    CIF = "CIF"
    CFR = "CFR"
    EXW = "EXW"
    DAP = "DAP"


class PackingStatus(str, Enum):
    PACKING_UNDER_MANUFACTURING = "Packing under manufacturing"
    UNDER_PACKING = "Under Packing"
    UNDER_PAINT = "Under Paint"
    UNDER_FINAL_PACKING = "Under Final Packing"
    PACKED = "Packed"


class DocumentationStatus(str, Enum):
    DONE = "Done"
    IN_PROGRESS = "In Progress"
    PENDING = "Pending"


class LogisticsStatus(str, Enum):
    UNDER_PRODUCTION = "Under Production"
    UNDER_PACKING = "Under Packing"
    DISPATCHED = "Dispatched"
    TRANSPORTATION = "Transportation"
    UNDER_SHIPPING_ARRANGEMENT = "Under Shipping Arrangement"
    AT_HUB = "At HUB"
    AT_PORT = "At Port"
    ON_WATER = "On Water"
    DELIVERED = "Delivered"


UNDISPATCHED_STATUSES = (LogisticsStatus.UNDER_PRODUCTION.value, LogisticsStatus.UNDER_PACKING.value)


class MovementType(str, Enum):
    INTRAFACTORY = "Intrafactory"
    OUTBOUND = "Outbound"
    INBOUND = "Inbound"


class TruckingSource(str, Enum):
    MANUAL = "manual"
    FROM_LOGISTICS = "from-logistics"
    FROM_IMPORT_FOB = "from-import-fob"
    FROM_EXPORT = "from-export"


class ShiftingType(str, Enum):
    REGULAR = "Regular"
    SPECIAL = "Special"
    OTHERS = "Others"


class ContainerType(str, Enum):
    TWENTY_FT = "20ft"
    FORTY_FT = "40ft"
    FORTY_FT_HC = "40ft HC"
    OTHER = "Other"


class PaymentTerm(str, Enum):


    CUSTOMER_TO_PAY = "Customer to pay"
    IRS_TO_PAY = "IRS to pay"


class InvoicePaymentStatus(str, Enum):


    PAID = "Paid"
    UNPAID = "Un-Paid"
    DIRECT = "Direct"


class VehicleTrackingStatus(str, Enum):
    GOING_TO_LOAD = "Going to load"
    LOADING = "Loading"
    ON_ROAD = "On road"
    DELIVERED = "Delivered"


class ShipmentMode(str, Enum):
    EFS = "EFS"
    REGULAR = "Regular"
    PENDING = "Pending"


class JobKind(str, Enum):
    STANDARD = "standard"
    REWORK = "rework"


class ItemRank(str, Enum):
    A = "A"
    B = "B"
    C = "C"


class NotificationSeverity(str, Enum):
    INFO = "info"
    IMPORTANT = "important"
    CRITICAL = "critical"


class NotificationTier(str, Enum):
    OPERATIONAL = "operational"
    MANAGERIAL = "managerial"
    EXECUTIVE = "executive"


class NotificationModule(str, Enum):
    IMPORTS = "imports"
    LOGISTICS = "logistics"
    TRUCKING = "trucking"
    INVENTORY = "inventory"
    SYSTEM = "system"


class NotificationChannel(str, Enum):
    IN_APP = "in_app"
    WHATSAPP = "whatsapp"
    EMAIL = "email"


class NotificationDeliveryStatus(str, Enum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"
    READ = "read"


class PriceBasis(str, Enum):
    QUANTITY = "quantity"
    WEIGHT = "weight"
