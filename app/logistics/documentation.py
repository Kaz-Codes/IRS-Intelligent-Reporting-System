PRE_SAILING = "Pre sailing"
POST_SAILING = "Post sailing"


DOCUMENTS = (
    ("doc_drafts_customer", "Drafts Doc. (Customer)", PRE_SAILING),
    ("doc_gen3", "Gen 3 (customs)", PRE_SAILING),
    ("doc_gen4", "Gen 4", POST_SAILING),
    ("doc_gen5", "Gen 5", POST_SAILING),
    ("doc_fumigation_certificate", "Fumigation certificate", POST_SAILING),
    ("doc_certificate_of_origin", "Certificate of origin", POST_SAILING),
    ("doc_dhl_courier", "DHL courier status", POST_SAILING),
    ("doc_insurance", "Insurance", POST_SAILING),
    ("doc_handed_over_to_reviewer", "Handed over to Reviewer", POST_SAILING),
)

DOCUMENT_COLUMNS = tuple(column for column, _label, _stage in DOCUMENTS)
