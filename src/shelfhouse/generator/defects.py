from dataclasses import dataclass
from enum import StrEnum


class Defect(StrEnum):
    CUT_FILE = "cut_file"
    REPEATED_FILE = "repeated_file"
    REPEATED_LINE = "repeated_line"
    CONFLICTING_COPIES = "conflicting_copies"
    TRAINING_RECEIPT = "training_receipt"
    MONTH_FIRST_DATE = "month_first_date"
    WRONG_CLOCK = "wrong_clock"
    LOST_ZEROS = "lost_zeros"
    PRICE_WITHOUT_DECIMALS = "price_without_decimals"
    MISSING_QUANTITY = "missing_quantity"
    UNREADABLE_AMOUNTS = "unreadable_amounts"
    CUSTOMER_CODE_FORMAT = "customer_code_format"
    UNKNOWN_PRODUCT = "unknown_product"
    UNKNOWN_CUSTOMER = "unknown_customer"
    REPEATED_EVENT = "repeated_event"
    LATE_EVENT = "late_event"
    DECIMAL_COMMA = "decimal_comma"
    CUT_REGISTER = "cut_register"
    LATE_REGISTRATION = "late_registration"
    TARGET_IN_THOUSANDS = "target_in_thousands"
    LATE_TARGET = "late_target"


@dataclass(frozen=True, slots=True)
class Rates:
    cut_file: float = 0.008
    repeated_file: float = 0.008
    repeated_line: float = 0.003
    conflicting_copies: float = 0.0002
    training_receipt: float = 0.004
    month_first_till: float = 0.015
    clock_reset: float = 0.004
    spreadsheet: float = 0.01
    price_without_decimals: float = 0.002
    missing_quantity: float = 0.002
    unreadable_amounts: float = 0.0002
    customer_code_format: float = 0.05
    repeated_event: float = 0.015
    late_event: float = 0.025
    decimal_comma_app: float = 0.06
    cut_register: float = 0.004
    late_registration: float = 0.1
    target_in_thousands: float = 0.3
    late_target: float = 0.3


NO_DEFECTS = Rates(*(0.0 for _ in Rates.__dataclass_fields__))


@dataclass(frozen=True, slots=True)
class Finding:
    defect: Defect
    file: str
    document: str = ""
    line: int | None = None
