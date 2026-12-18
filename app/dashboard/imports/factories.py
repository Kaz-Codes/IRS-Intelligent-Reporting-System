FACTORIES = (
    
    ("DCL", "DCL"),
    ("NBL-II", "NBL2"),
    ("BF", "BF"),
    ("NEN", "NEN"),
)


FACTORY_CODES = {name: code for name, code in FACTORIES}


FACTORY_ORDER = [code for _name, code in FACTORIES]


def factory_code(branch_name):


    if not branch_name:
        return None
    return FACTORY_CODES.get(branch_name, branch_name)
