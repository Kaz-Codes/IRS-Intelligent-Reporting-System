from app.enums import PriceBasis


def order_of(consignment):

    return getattr(consignment, "batch_group", None)


def _field(consignment, name):
    order = order_of(consignment)
    return getattr(order, name, None) if order is not None else None


def _related_name(consignment, relation):
    order = order_of(consignment)
    if order is None:
        return None
    related = getattr(order, relation, None)
    return related.name if related is not None else None


def order_supplier(consignment):

    order = order_of(consignment)
    return getattr(order, "supplier", None) if order is not None else None


def order_supplier_name(consignment):
    return _related_name(consignment, "supplier")


def order_supplier_id(consignment):


    return _field(consignment, "supplier_id")


def order_branch(consignment):


    order = order_of(consignment)
    return getattr(order, "works_branch", None) if order is not None else None


def order_branch_name(consignment):
    return _related_name(consignment, "works_branch")


def order_branch_id(consignment):
    return _field(consignment, "works_branch_id")


def order_origin(consignment):
    return _field(consignment, "origin")


def order_currency(consignment):
    return _field(consignment, "currency")


def order_type(consignment):
    return _field(consignment, "consignment_type")


def order_incoterm(consignment):
    return _field(consignment, "incoterm")


def order_payment_instrument(consignment):
    return _field(consignment, "payment_instrument")


def order_instrument_number(consignment):
    return _field(consignment, "instrument_number")


def order_exchange_rate(consignment):
    return _field(consignment, "exchange_rate")


def order_rate_booked_on(consignment):
    return _field(consignment, "rate_booked_on")


def order_rate_source(consignment):
    return _field(consignment, "rate_source")


def order_line(line):

    return getattr(line, "order_item", None)


def _line_field(line, name):
    order_item = order_line(line)
    return getattr(order_item, name, None) if order_item is not None else None


def line_item_name(line):
    return _line_field(line, "item_name")


def line_item_code(line):
    return _line_field(line, "item_code")


def line_item_id(line):
    return _line_field(line, "item_id")


def line_placeholder_name(line):
    return _line_field(line, "placeholder_name")


def line_specification(line):
    return _line_field(line, "specification")


def line_hs_code(line):
    return _line_field(line, "hs_code")


def line_unit_price(line):
    return _line_field(line, "unit_price")


def line_price_basis(line):


    basis = _line_field(line, "price_basis")
    return basis or PriceBasis.QUANTITY.value


def line_weight_unit_price(line):
    return _line_field(line, "weight_unit_price")


def line_unit_weight(line):
    return _line_field(line, "unit_weight")


def line_effective_unit_price(line):


    if line_price_basis(line) == PriceBasis.WEIGHT.value:
        unit_weight = line_unit_weight(line)
        per_kg = line_weight_unit_price(line)
        if unit_weight is None or per_kg is None:
            return None
        return unit_weight * per_kg

    return line_unit_price(line)


def line_uom(line):
    return _line_field(line, "unit_of_measurement")


def line_requisition_type(line):
    return _line_field(line, "requisition_type")


def line_reference_number(line):
    return _line_field(line, "reference_number")


def line_job_number(line):
    return _line_field(line, "job_number")


def line_mo_number(line):
    return _line_field(line, "mo_number")


def line_description(line):
    return _line_field(line, "description")


def line_item_master(line):

    order_item = order_line(line)
    return getattr(order_item, "item", None) if order_item is not None else None


def line_category(line):

    master = line_item_master(line)
    return getattr(master, "category", None) if master is not None else None


def payment_reference_from(payment_instrument, instrument_number):


    number = (str(instrument_number).strip() if instrument_number is not None else "")
    if not number:
        return ""

    mode = (str(payment_instrument).strip().lower() if payment_instrument else "")
    if not mode:
        return number


    if number.lower().startswith(mode):
        return number.lower()

    return f"{mode}{number}"


def consignment_number_from(founding_consignment_id, batches_ever, batch_sequence):


    if founding_consignment_id is None:
        return ""

    number = str(founding_consignment_id)
    if (batches_ever or 1) > 1 and batch_sequence is not None:
        return f"{number}-{batch_sequence}"
    return number


def reference_label_from(payment_instrument, instrument_number,
                         founding_consignment_id, batches_ever, batch_sequence):


    return payment_reference_from(payment_instrument, instrument_number) \
        or consignment_number_from(founding_consignment_id, batches_ever,
                                   batch_sequence)


def payment_reference(consignment):

    return payment_reference_from(
        order_payment_instrument(consignment),
        order_instrument_number(consignment),
    )


def consignment_number(consignment):

    order = order_of(consignment)
    if order is None:
        return ""

    return consignment_number_from(
        getattr(order, "founding_consignment_id", None),
        getattr(order, "batches_ever", 1),
        getattr(consignment, "batch_sequence", None),
    )


def reference_label(consignment):

    return payment_reference(consignment) or consignment_number(consignment)
