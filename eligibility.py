"""Conservative remote-work checks shared by every source and saved-job rematching."""
import re

PAKISTAN = "Pakistan location"
NOT_REMOTE = "Not fully remote"
UNCONFIRMED = "Remote eligibility for India unclear"
RESTRICTED = "Location restriction excludes India"
LOCATION_REASONS = {PAKISTAN, NOT_REMOTE, UNCONFIRMED, RESTRICTED}

PK = re.compile(r"\b(?:pakistan(?:i|is)?|karachi|lahore|islamabad|rawalpindi|peshawar|"
                r"faisalabad|multan|quetta|sialkot|gujranwala)\b|🇵🇰", re.I)
INDIA = (r"(?:india|bengaluru|bangalore|mumbai|pune|chennai|new delhi|delhi|ncr|gurugram|gurgaon|"
         r"noida|kolkata|ahmedabad|kochi|jaipur|indore|chandigarh|coimbatore|thiruvananthapuram|"
         r"kerala|karnataka|maharashtra|tamil nadu|telangana|gujarat|uttar pradesh|west bengal|"
         r"odisha|andhra pradesh|rajasthan|madhya pradesh|goa|haryana|punjab,? india)")
WORLD = (r"(?:world[ -]?wide|global(?:ly)?|anywhere in the world|"
         r"anywhere(?! (?:in|within|across|from)\b)|all countries|any country)")
SCOPE = re.compile(rf"\b(?:{INDIA}|{WORLD})\b|🇮🇳", re.I)
REMOTE = re.compile(r"\b(?:remote(?:ly)?|wfh|home[ -]based|work(?:ing)?[ -]from[ -](?:home|anywhere))\b", re.I)
OFFICE = re.compile(r"\b(?:hybrid|on[ -]?site|in[ -]office|office[ -]based|non[ -]?remote|"
                    r"not (?:a |fully )?remote|no remote|remote (?:option )?(?:is )?not (?:available|allowed))\b", re.I)
OFFICE_REQUIREMENT = re.compile(
    r"\b(?:this (?:job|role|position) is (?:a |an )?|work (?:mode|model|arrangement)\s*[:–-]\s*|"
    r"location\s*:\s*|must (?:be|work) )(?:hybrid|on[ -]?site|in[ -]office|office[ -]based)\b|"
    r"\b(?:not (?:a |fully |a fully )?remote|no remote (?:work|option)|hybrid (?:schedule|role|position|work model)|"
    r"\w+ days? (?:a |per )?week (?:in|at) (?:the |our )?office)\b", re.I)
REMOTE_ROLE = re.compile(
    r"\b(?:(?:100\s*%|fully|entirely|completely) remote|remote (?:job|position|role|opportunity|only)|"
    r"(?:position|job|role) is remote|(?:location|work mode|workplace)\s*[:–-]\s*remote|"
    r"work(?:ing)? remotely (?:from|in)|work from (?:home|anywhere)|wfh|remote (?:in|from) india)\b", re.I)
# Do not infer hiring eligibility from references to a team, clients or headquarters.
ELIGIBLE_TEXT = re.compile(
    rf"\b(?:remote(?:ly)?|work(?:ing)? from(?: anywhere)?|(?:candidates?|applicants?|you) (?:must be )?(?:based|located) in|"
    rf"(?:must|need to) (?:be (?:based|located)|reside|live) in|remote (?:role|position) based in|"
    rf"(?:hiring|open to|available to|accepting)(?: (?:remote )?(?:candidates|applicants|residents))?"
    rf"(?: (?:based )?(?:in|from))?|location|eligible countries|allowed countries|work location)"
    rf"[\s:·,()|–—-]*(?:(?:within|in|from|across|throughout) )?(?:all (?:of )?)?"
    rf"(?:{INDIA}|world[ -]?wide|anywhere in the world|any country|all countries)\b|"
    rf"\b(?:{INDIA}|world[ -]?wide)[\s:·,()|–—-]+(?:fully )?remote\b|"
    r"\bwork (?:remotely )?from anywhere(?:[.!\n]|$)", re.I)
EXCLUDES_INDIA = re.compile(
    r"\b(?:excluding|except(?: for)?|outside(?: of)?|other than|excludes?|not (?:in|available in|open to)|"
    r"no (?:applicants|candidates) from)\s*[:,-]?\s*(?:candidates (?:based )?(?:in|from) )?india\b|"
    r"\bindia (?:is )?(?:excluded|not eligible|not supported|not allowed)\b|"
    r"\b(?:except|excluding|not open to)\b[^.;\n]{0,50}\bindia\b", re.I)
FOREIGN = (r"(?:the )?(?:u\.?s\.?(?:a\.?)?|united states(?: of america)?|canada|north america|"
           r"latin america|latam|americas|u\.?k\.?|united kingdom|europe|eu|emea|australia|"
           r"new zealand|germany|poland|france|singapore|japan|ireland|spain|netherlands|brazil|mexico)")
FOREIGN_ONLY = re.compile(
    rf"\b{FOREIGN}[ -]+(?:based[ -]+)?(?:residents? |citizens? |candidates? |applicants? )?only\b|"
    rf"\b(?:only (?:in|within|for|from)|remote (?:in|within|from)|anywhere (?:in|within)|"
    rf"(?:must|need to|required to) (?:currently )?(?:be (?:based|located|resident)|reside|live|work) (?:in|within)|"
    rf"(?:authori[sz](?:ed|ation)|right|eligible|legally able) to work in)\s+{FOREIGN}\b"
    rf"(?![, /]+(?:and |or )?india\b)", re.I)
RESTRICTED_LINE = re.compile(
    rf"\b(?:remote\s*[-–—,:·(]|(?:job )?location\s*[:–-]|open only to (?:candidates in )?)"
    rf"\s*{FOREIGN}\b|\b{FOREIGN}\s*[,–-]\s*remote\b", re.I)
# Bare "Remote" is a work arrangement. A country on a remote feed is a hiring restriction.
GENERIC_LOCATION = re.compile(r"\b(?:fully|100%|remote|job|work|from|home|wfh|location|unspecified)\b|[\W_]+", re.I)
REGIONAL = re.compile(r"\b(?:asia|apac|asia pacific)\b", re.I)
INDIAN_PLACE = re.compile(rf"\b{INDIA}\b|🇮🇳", re.I)


def pakistan_listing(job):
    place = job.get("location") or ""
    title = job.get("title") or ""
    return bool(PK.search(place) or PK.search(title) or PK.search(job.get("company") or "")
                or PK.search(job.get("desc") or "") or re.search(r"\b(?:pk|pak)\b", place, re.I)
                or re.search(r"\b(?:PK|PAK)\b", title))


def remote_exclusion(job):
    """Return a report reason, or None for a remote role explicitly open from India."""
    place = job.get("location") or ""
    title = job.get("title") or ""
    desc = job.get("desc") or ""
    if pakistan_listing(job):
        return PAKISTAN
    if job.get("india_timezone_ok") is False:
        return RESTRICTED
    header = place + "\n" + title
    if OFFICE.search(header):
        return NOT_REMOTE
    if not (REMOTE.search(header) or REMOTE_ROLE.search(desc)):
        return NOT_REMOTE
    in_scope = SCOPE.search(place) or re.fullmatch(r"(?:Remote\s*[-·,|:]\s*)?IN", place)
    if not in_scope:
        regional = REGIONAL.search(place)
        if GENERIC_LOCATION.sub("", REGIONAL.sub("", place)):
            return UNCONFIRMED
        # A general company policy cannot turn an APAC posting into an India listing.
        evidence = (m for text in (title, desc) for m in ELIGIBLE_TEXT.finditer(text))
        if not (REMOTE.search(place) and re.search(r"\bindia\b", title, re.I)):
            if not any(not regional or INDIAN_PLACE.search(m[0]) for m in evidence):
                return UNCONFIRMED
    if OFFICE_REQUIREMENT.search(desc):
        return NOT_REMOTE
    if (EXCLUDES_INDIA.search(header) or EXCLUDES_INDIA.search(desc)
            or FOREIGN_ONLY.search(header) or FOREIGN_ONLY.search(desc)):
        return RESTRICTED
    for line in (header + "\n" + desc).splitlines():
        if RESTRICTED_LINE.search(line) and not re.search(r"\bindia\b", line, re.I):
            return RESTRICTED
        if line.startswith("Headquarters:") and REMOTE.search(line) and not SCOPE.search(line):
            return RESTRICTED
    return None
