"""Classify work arrangements and check eligibility from India for all job sources."""
import re

WORK_MODES = {
    "worldwide": "Remote worldwide",
    "remote_india": "Remote in India",
    "onsite": "On-site in India",
    "hybrid": "Hybrid in India",
}
PAKISTAN = "Pakistan location"
NOT_REMOTE = "Not fully remote"
UNCONFIRMED = "Eligibility for India unclear"
UNSELECTED = "Work arrangement outside preferences"
RESTRICTED = "Location restriction excludes India"
LOCATION_REASONS = {PAKISTAN, UNCONFIRMED, RESTRICTED, UNSELECTED}

PK = re.compile(r"\b(?:pakistan(?:i|is)?|karachi|lahore|islamabad|rawalpindi|peshawar|"
                r"faisalabad|multan|quetta|sialkot|gujranwala)\b|🇵🇰", re.I)
INDIA = (r"(?:india|bengaluru|bangalore|mumbai|pune|chennai|new delhi|delhi|ncr|gurugram|gurgaon|"
         r"noida|kolkata|ahmedabad|kochi|jaipur|indore|chandigarh|coimbatore|thiruvananthapuram|"
         r"hyderabad|secunderabad|navi mumbai|thane|mohali|mysuru|mysore|madurai|nagpur|bhopal|"
         r"lucknow|visakhapatnam|vijayawada|kozhikode|patna|vadodara|surat|bhubaneswar|"
         r"guwahati|gandhinagar|dehradun|faridabad|trivandrum|mangaluru|mangalore|rajkot|"
         r"kerala|karnataka|maharashtra|tamil nadu|telangana|gujarat|uttar pradesh|west bengal|"
         r"assam|bihar|jharkhand|punjab,? india|chhattisgarh|uttarakhand|odisha|andhra pradesh|rajasthan|madhya pradesh|goa|haryana)")
WORLD = (r"(?:world[ -]?wide|global(?:ly)?|anywhere in the world|"
         r"anywhere(?! (?:in|within|across|from)\b)|all countries|any country)")
WORLDWIDE = re.compile(rf"\b{WORLD}\b", re.I)
REMOTE = re.compile(r"\b(?:remote(?:ly)?|wfh|home[ -]based|work(?:ing)?[ -]from[ -](?:home|anywhere))\b", re.I)
OFFICE = re.compile(r"\b(?:hybrid(?![ -]cloud)|on[ -]?site|in[ -]office|office[ -]based|wfo|work[ -]from[ -](?:the[ -])?office|non[ -]?remote|"
                    r"not (?:a |fully )?remote|no remote|remote (?:option )?(?:is )?not (?:available|allowed))\b", re.I)
OFFICE_REQUIREMENT = re.compile(
    r"\b(?:this (?:job|role|position) is (?:a |an )?|work (?:mode|model|arrangement)\s*[:–-]\s*|"
    r"location\s*:\s*|must (?:be|work) )(?:hybrid|on[ -]?site|in[ -]office|office[ -]based)\b|"
    r"\b(?:wfo|work from (?:the )?office|on[ -]?site (?:role|position|job)|in-office role)\b|"
    r"\((?:hybrid|on[ -]?site)\)|\blocation\s*:\s*[^\n.;]{0,65}\b(?:hybrid|on[ -]?site)\b|"
    r"\b(?:on[ -]?site|hybrid) (?:in|at|from)\b|"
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
           r"new zealand|germany|poland|france|singapore|japan|ireland|spain|netherlands|brazil|mexico|"
           r"dubai|uae|united arab emirates|israel|malaysia|philippines|indonesia|bangladesh|china)")
FOREIGN_ONLY = re.compile(
    rf"\b{FOREIGN}[ -]+(?:based[ -]+)?(?:residents? |citizens? |candidates? |applicants? )?only\b|"
    rf"\b(?:only (?:in|within|for|from)|remote (?:in|within|from)|anywhere (?:in|within)|"
    rf"(?:must|need to|required to) (?:currently )?(?:be (?:based|located|resident)|reside|live|work) (?:in|within)|"
    rf"(?:authori[sz](?:ed|ation)|right|eligible|legally able) to work in)\s+{FOREIGN}\b"
    rf"(?![, /]+(?:and |or )?india\b)", re.I)
RESTRICTED_LINE = re.compile(
    rf"\b(?:remote\s*[-–—,:·(]|(?:job )?location\s*[:–-]|open only to (?:candidates in )?)"
    rf"\s*(?:[a-z][a-z .'-]{{1,45}},\s*)?{FOREIGN}\b|\b{FOREIGN}\s*[,–-]\s*remote\b", re.I)
# Bare "Remote" is a work arrangement. A country on a remote feed is a hiring restriction.
GENERIC_LOCATION = re.compile(r"\b(?:fully|100%|remote|job|work|from|home|wfh|location|unspecified)\b|[\W_]+", re.I)
REGIONAL = re.compile(r"\b(?:asia|apac|asia pacific)\b", re.I)
INDIAN_PLACE = re.compile(rf"\b{INDIA}\b|🇮🇳", re.I)
INDIA_CODE = re.compile(r"(?:(?i:remote|hybrid|on[- ]?site|wfo|wfh)\s*[-·,|:]\s*)?(?:IN|IND)")
INDIAN_OFFICE = re.compile(
    rf"\b(?:location|(?:role|job|position|you will be|must be) (?:is )?based (?:in|out of)|"
    rf"on[ -]?site|hybrid|work from office|wfo)[\s:·,()|–—-]*(?:in |at |from )?{INDIA}\b|"
    rf"\b{INDIA}[\s:·,()|–—-]+(?:hybrid|on[ -]?site|wfo)\b", re.I)
HYBRID = re.compile(r"\bhybrid\b|\b(?:[1-4]|one|two|three|four) days? (?:a |per )?week (?:in|at) (?:the |our )?office\b", re.I)
MODE_WORD = r"(?:remote|hybrid|on[ -]?site|wfo|wfh|work from (?:home|office))"
MODE_EDGES = re.compile(rf"^{MODE_WORD}[\s·,:(|–—-]+|[\s·,:(|–—-]+{MODE_WORD}\)?$", re.I)


def pakistan_listing(job):
    place = job.get("location") or ""
    title = job.get("title") or ""
    return bool(PK.search(place) or PK.search(title) or PK.search(job.get("company") or "")
                or PK.search(job.get("desc") or "") or re.search(r"\b(?:pk|pak)\b", place, re.I)
                or re.search(r"\b(?:PK|PAK)\b", title))


def _restricted(job, header, desc):
    if job.get("india_timezone_ok") is False:
        return True
    if any(EXCLUDES_INDIA.search(text) or FOREIGN_ONLY.search(text) for text in (header, desc)):
        return True
    for line in (header + "\n" + desc).splitlines():
        if RESTRICTED_LINE.search(line) and not INDIAN_PLACE.search(line):
            return True
        if (line.startswith("Headquarters:") and REMOTE.search(line)
                and not (INDIAN_PLACE.search(line) or WORLDWIDE.search(line))):
            return True
    return False


def _remote_mode(place, title, desc):
    if INDIAN_PLACE.search(place) or INDIA_CODE.fullmatch(place):
        return "remote_india"
    if WORLDWIDE.search(place):
        return "worldwide"
    # Do not override a named foreign location with general company policy.
    if GENERIC_LOCATION.sub("", REGIONAL.sub("", place)):
        return None
    if REMOTE.search(place) and INDIAN_PLACE.search(title):
        return "remote_india"
    regional = REGIONAL.search(place)
    for text in (title, desc):
        for evidence in ELIGIBLE_TEXT.finditer(text):
            if INDIAN_PLACE.search(evidence[0]):
                return "remote_india"
            if not regional:
                return "worldwide"
    return None


def classify_work(job):
    """Return (arrangement, rejection). Never use a worldwide label for office work."""
    place = job.get("location") or ""
    title = job.get("title") or ""
    desc = job.get("desc") or ""
    header = place + "\n" + title
    if pakistan_listing(job):
        return None, PAKISTAN
    if _restricted(job, header, desc):
        return None, RESTRICTED

    # Structured office fields take precedence over mentions of remote work in prose.
    office = OFFICE.search(place) or OFFICE.search(title) or OFFICE_REQUIREMENT.search(desc)
    if not office and (REMOTE.search(header) or REMOTE_ROLE.search(desc)):
        mode = _remote_mode(place, title, desc)
        return (mode, None) if mode else (None, UNCONFIRMED)

    in_india = INDIAN_PLACE.search(place) or INDIA_CODE.fullmatch(place)
    if not in_india and not GENERIC_LOCATION.sub("", OFFICE.sub("", place)):
        in_india = (INDIAN_OFFICE.search(title) or INDIAN_OFFICE.search(desc)
                    or (office and INDIAN_PLACE.search(title)))
    if not in_india:
        return None, UNCONFIRMED
    if office:
        return ("hybrid" if HYBRID.search(office[0]) else "onsite"), None
    return "unspecified", None


def remote_exclusion(job):
    """Check a job against just the two remote arrangements."""
    mode, reason = classify_work(job)
    return reason or (None if mode in ("worldwide", "remote_india") else NOT_REMOTE)


def location_label(location, mode):
    """Keep the original job location for rechecking and format it only for display."""
    place = (location or "").strip()
    if not mode:
        return place
    if mode == "unspecified":
        return "Work mode unspecified · " + (place or "India")
    if mode == "worldwide":
        return "Remote · Worldwide"
    label = {"remote_india": "Remote", "onsite": "On-site", "hybrid": "Hybrid"}[mode]
    region = MODE_EDGES.sub("", place).strip(" ()")
    if not INDIAN_PLACE.search(region):
        region = "India"
    return label + " · " + region
