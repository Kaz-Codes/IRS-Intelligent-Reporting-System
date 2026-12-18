_SPELLINGS = {
    
    
    "sa": "South Africa",
    "south arfica": "South Africa",
    "south - africa": "South Africa",


    "usa": "United States of America",
    "uae": "United Arab Emirates",
    "u.a.e": "United Arab Emirates",
    "u.a.e.": "United Arab Emirates",
    "saudia arabia": "Saudi Arabia",
    
    "pjilipines": "Philippines",
    "pjilippines": "Philippines",
    "austarila": "Australia",
    "el savador": "El Salvador",
    "el-salvador": "El Salvador",
    "guatemela": "Guatemala",
    "guaetemala": "Guatemala",
    "equador": "Ecuador",
    "cameron": "Cameroon",
    "beljium": "Belgium",
    "goudeloupe": "Guadeloupe",
    "indosesia": "Indonesia",
    "colambia": "Colombia",
    "nicragoa": "Nicaragua",
    "dominican - republic": "Dominican Republic",
    "hondoras": "Honduras",


    "ivory cost": "Côte d’Ivoire",
    "ivory coast": "Côte d’Ivoire",
    
    
    "cote d'ivoire": "Côte d’Ivoire",
    "cote d´ivoire": "Côte d’Ivoire",
    "cote d’ivoire": "Côte d’Ivoire",
    "cote d�ivoire": "Côte d’Ivoire",
    "côte d'ivoire": "Côte d’Ivoire",
}


_PLACES = {
    "durban": ("South Africa", "port"),
    "abidjan": ("Côte d’Ivoire", "port"),
    "abid jan": ("Côte d’Ivoire", "port"),
    "florida": ("United States of America", "state"),
    "california": ("United States of America", "state"),
}

COUNTRY_ALIASES = {**_SPELLINGS, **{k: v[0] for k, v in _PLACES.items()}}


PLACE_KINDS = {k: v[1] for k, v in _PLACES.items()}


def place_kind(raw):


    if not raw:
        return None
    return PLACE_KINDS.get(" ".join(str(raw).split()).lower(), "country")


def canonical_country(raw):


    if not raw:
        return None
    text = " ".join(str(raw).split())
    if not text:
        return None
    known = COUNTRY_ALIASES.get(text.lower())
    if known:
        return known
    if text.isupper() or text.islower():
        return " ".join(w.capitalize() for w in text.split())
    return text


def expand_country_filter(names):


    if not names:
        return names
    wanted = {n.strip().lower() for n in names}
    out = {n.strip().upper() for n in names}
    for raw, canonical in COUNTRY_ALIASES.items():
        if canonical.lower() in wanted:
            out.add(raw.upper())
    return sorted(out)
