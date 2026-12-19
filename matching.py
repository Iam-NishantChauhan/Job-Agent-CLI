"""Local skill extraction and shared job matching rules."""
import io
import re
import time
from functools import lru_cache

from eligibility import UNSELECTED, WORK_MODES, classify_work

# The vocabulary helps with resume import. Users can type any additional skill.
VOCAB = """
python,java,javascript,typescript,react,angular,vue,node,express,django,flask,fastapi,
spring,spring boot,go,rust,c++,c#,.net,sql,mysql,postgres,mongodb,redis,kafka,rabbitmq,
aws,azure,gcp,docker,kubernetes,terraform,jenkins,git,microservices,graphql,rest,html,css,
tailwind,next.js,redux,spark,airflow,elasticsearch,linux,ci/cd,machine learning,kotlin,
swift,android,ios,php,laravel,system design,dsa,data structures,algorithms,llm,rag,langchain,
openai,pytorch,tensorflow,scala,ruby,rails,elixir,haskell,perl,matlab,unity,solidity,
blockchain,computer vision,nlp,deep learning,data science,pandas,numpy,dbt,hadoop,flink,
cassandra,dynamodb,grpc,websocket,flutter,react native,svelte,nestjs,asp.net,objective-c,
embedded,cuda,excel,tableau,power bi,snowflake,looker,bigquery,data analysis,statistics,
figma,sketch,illustrator,photoshop,ux research,ui design,product design,graphic design,
product management,project management,agile,scrum,jira,seo,copywriting,content marketing,
google analytics,digital marketing,google ads,hubspot,salesforce,financial modeling,
accounting,bookkeeping,business development,customer success,recruiting,testing,selenium,
playwright,cypress,postman,junit,pytest,bash,ansible,grafana,prometheus,nginx,redis,
kafka,databricks,gitlab,github,github actions,langgraph,fastify,nuxt,prisma,deno,
supabase,firebase,scikit-learn,opencv,opencv.js,solr,redshift,sqlite,oracle,sap
"""
ALLSK = list(dict.fromkeys(s.strip() for s in VOCAB.split(",") if s.strip()))
ALIASES = {
    "javascript": ("js",), "typescript": ("ts",), "react": ("reactjs", "react.js"),
    "node": ("node.js", "nodejs", "node js", "node-js"), "vue": ("vuejs", "vue.js"),
    "express": ("expressjs", "express.js"), "next.js": ("nextjs", "next js"),
    "postgres": ("postgresql",), "go": ("golang",), "kubernetes": ("k8s",),
    "c#": ("c sharp",), ".net": ("dotnet",), "gcp": ("google cloud",),
    "aws": ("amazon web services",), "rest": ("restful",), "tailwind": ("tailwindcss",),
    "mongodb": ("mongo",), "ci/cd": ("ci cd", "ci-cd"), "llm": ("llms", "large language models"),
    "machine learning": ("ml",), "power bi": ("powerbi",), "excel": ("microsoft excel",),
}
CANONICAL = {alias: name for name, aliases in ALIASES.items() for alias in aliases}


def skills_list(values):
    if isinstance(values, str):
        values = re.split(r"[,\n]", values)
    cleaned = (" ".join(v.lower().split()) for v in values)
    return list(dict.fromkeys(CANONICAL.get(v, v) for v in cleaned if v))


@lru_cache(maxsize=2048)
def skill_pattern(skill):
    terms = (skill,) + ALIASES.get(skill, ())
    variants = [re.escape(t) for t in terms]
    # Avoid counting "go to market", "the rest of" or the .js in Node.js.
    if skill == "go":
        variants[0] = r"(?-i:Go|GO)(?![- ](?:to|live|ahead|beyond|for|above)\b)|go(?= (?:language|programming|developer|engineer|microservices)\b|[,/]|$)"
    if skill == "rest":
        variants[0] = r"(?-i:REST)|rest(?=[ -]api|$)"
    if skill in ("javascript", "typescript"):
        variants[1] = r"(?<!\.)" + variants[1]
    if skill == "javascript":
        variants[1] = r"(?<!node )(?<!node-)" + variants[1]
    # '+' can separate technologies (Node+React), while C++ and C# are distinct names.
    return terms, re.compile(r"(?<!\w)(?:" + "|".join(variants) + r")(?![\w#]|\+\+)", re.I)


def matched_skills(text, skills):
    lower = text.lower()
    hits = []
    for skill in skills_list(skills):
        terms, pattern = skill_pattern(skill)
        if any(term in lower for term in terms) and pattern.search(text):
            hits.append(skill)
    return hits


def resume_text(upload):
    data = upload.read()
    name = upload.filename.lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader
        return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
    if name.endswith(".docx"):
        import docx
        doc = docx.Document(io.BytesIO(data))
        return "\n".join([p.text for p in doc.paragraphs] +
                         [cell.text for table in doc.tables for row in table.rows for cell in row.cells])
    if name.endswith(".txt"):
        return data.decode("utf-8-sig", "replace")
    raise ValueError("Use PDF, DOCX or TXT.")


def parse_resume(text):
    years = re.findall(r"\b(\d{1,2}(?:\.\d+)?)\+?\s*(?:years?|yrs?|yoe)\b", text, re.I)
    return matched_skills(text, ALLSK), max((float(n) for n in years if float(n) <= 70), default=0)


YEARS = re.compile(
    r"(?<![\d.])(?P<low>\d{1,2}(?:\.\d+)?)\s*\+?"
    r"(?:\s*(?:-|–|—|to)\s*(?P<high>\d{1,2}(?:\.\d+)?)\+?)?"
    r"\s*(?:years?|yrs?|yoe)\b", re.I)
EXPERIENCE = re.compile(
    r"^\s*(?:['’]\s*)?(?:(?:of|in|with|relevant|professional|prior|industry|work|working|hands-on|"
    r"practical|equivalent|commercial|related|software|engineering|development|proven|total)\s+){0,6}"
    r"(?:experience|exp\b|building|developing|coding|programming|working|managing|leading|using|designing|selling)", re.I)


def required_years(text):
    """Read explicit numeric requirements. Titles and seniority labels have no weight."""
    required = []
    for match in YEARS.finditer(text):
        before = text[max(0, match.start()-65):match.start()].lower()
        after = text[match.end():match.end()+100].lower()
        if re.search(r"(?:preferred|optional|bonus|nice to have|up to|at most|maximum|max)[:\s-]*$", before):
            continue
        if re.search(r"^[^.;\n]{0,40}\b(preferred|optional|nice to have|a plus|a bonus)\b", after):
            continue
        if re.search(r"(?:we have|our team has|company has|over the last|for the past)\s*$", before):
            continue
        if (EXPERIENCE.search(after) or match.group().lower().endswith("yoe")
                or re.match(r"\s+(?:of\s+)?(?:[\w+#./-]+\s+){1,6}(?:experience|exp)\b", after)
                or re.search(r"(?:experience|exp\.?|minimum of|at least|minimum|required)\s*(?:of|:|=|-)?\s*$", before)
                or re.match(r"\s+(?:in|as|with)\s+\w", after)
                or ((match["high"] or "+" in match.group()) and re.match(r"\s*(?:$|[)\],|])", after))):
            required.append(float(match["low"]))
    return max(required, default=None)


def screen(job, profile, now=None):
    """Return (match, exclusion reason). Rank by count, then posting date in storage."""
    now = time.time() if now is None else now
    posted = job.get("posted")
    if not posted:
        return None, "Missing date"
    if not now - profile["max_days"] * 86400 <= posted <= now:
        return None, "Outside date range"
    if job.get("expires") and job["expires"] <= now:
        return None, "Expired"
    mode, reason = classify_work(job)
    if reason:
        return None, reason
    selected = profile.get("work_modes", WORK_MODES)
    if mode not in selected and not (mode == "unspecified" and WORK_MODES.keys() <= set(selected)):
        return None, UNSELECTED
    text = job["title"] + "\n" + job["desc"]
    hits = matched_skills(text, profile["skills"])
    if not hits:
        return None, "No matching skills"
    years = job.get("years")
    if years is None:
        years = required_years(text)
    if years is not None and years > profile["years"]:
        return None, "Experience required"
    return dict(job, score=len(hits), hits=", ".join(hits), years=years, work_mode=mode), None
